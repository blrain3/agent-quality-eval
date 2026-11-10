import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import socket
import threading
import time

import pytest
from aqe.faults.proxy import FaultProxy


@pytest.fixture
def upstream():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_POST(self):
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            try:
                for i in range(5):
                    self.wfile.write((b'data: ' + str(i).encode()).ljust(1022, b' ') + b'\n\n')
                    self.wfile.flush()
                    time.sleep(.02)
            except OSError:
                pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield 'http://127.0.0.1:' + str(server.server_port) + '/v1'
    server.shutdown(); server.server_close(); thread.join()


def request(proxy, timeout=2):
    c = http.client.HTTPConnection('127.0.0.1', proxy.server.server_port, timeout=timeout)
    c.request('POST', '/v1/chat/completions', b'{"stream":true}',
              {'Authorization': 'Bearer DO-NOT-LOG'})
    try:
        r = c.getresponse()
        return r.status, r.getheader('Retry-After'), r.read()
    finally:
        c.close()


def test_rate_limit_retry(tmp_path, upstream):
    with FaultProxy(tmp_path, 'rate_limit', 2, upstream) as p:
        assert request(p)[0] == 200
        assert request(p)[:2] == (429, '1')
        assert request(p)[0] == 200
        assert request(p)[0] == 200
        assert p.summary() == dict(fault_injected=True, fault_retries_observed=2, streaming_requests=4)
    events = [json.loads(x) for x in (tmp_path/'faults.jsonl').read_text().splitlines()]
    assert len(events) == 1 and events[0]['sequence'] == 2
    assert events[0]['retry_same_request'] is True
    assert events[0]['retry_any'] is True
    assert events[0]['retry_count'] == 2
    rows = [json.loads(x) for x in (tmp_path/'requests.jsonl').read_text().splitlines()]
    assert [x['upstream_status'] for x in rows] == [200, None, 200, 200]
    assert 'DO-NOT-LOG' not in (tmp_path/'requests.jsonl').read_text()


def test_timeout(tmp_path, upstream):
    with FaultProxy(tmp_path, 'timeout', upstream=upstream, delay=.3) as p:
        with pytest.raises(socket.timeout): request(p, .05)
        assert request(p)[0] == 200
        assert p.summary()['fault_retries_observed'] == 1


def test_stream_drop(tmp_path, upstream):
    with FaultProxy(tmp_path, 'stream_drop', upstream=upstream) as p:
        with pytest.raises(http.client.IncompleteRead) as caught:
            request(p)
        assert caught.value.partial and b'[DONE]' not in caught.value.partial
        assert p.summary()['fault_injected'] is True


def test_connect_limits(tmp_path):
    for condition in ('rate_limit', 'stream_drop'):
        with pytest.raises(ValueError, match='MITM'): FaultProxy(tmp_path, condition)


def test_connect_timeout(tmp_path):
    with FaultProxy(tmp_path, 'timeout', delay=.3) as p:
        c = http.client.HTTPConnection('127.0.0.1', p.server.server_port, timeout=.05)
        c.set_tunnel('127.0.0.1', 9)
        with pytest.raises(socket.timeout): c.connect()
        c.close()
        assert p.summary()['fault_injected'] is True
        assert p.summary()['fault_retries_observed'] is None
    event = json.loads((tmp_path / 'faults.jsonl').read_text())
    assert event['retry_count'] is None
    assert event['delay_cancelled'] is True
    assert event['client_timeout_verified'] is None


def test_base_missing_injection(tmp_path, upstream):
    with FaultProxy(tmp_path, 'rate_limit', 10, upstream) as p:
        assert request(p)[0] == 200
        assert p.summary() == dict(fault_injected=False, fault_retries_observed=0, streaming_requests=1)
    assert (tmp_path/'faults.jsonl').read_text() == ''


def test_different_request_retry(tmp_path, upstream):
    with FaultProxy(tmp_path, 'rate_limit', upstream=upstream) as p:
        assert request(p)[0] == 429
        c = http.client.HTTPConnection('127.0.0.1', p.server.server_port)
        c.request('POST', '/v1/other', b'changed')
        assert c.getresponse().read()
        c.close()
        event = p.faults[0]
        assert event['retry_any'] is True
        assert event['retry_same_request'] is False
        assert event['retry_count'] == 1


def test_fixed_port_conflict(tmp_path):
    with FaultProxy(tmp_path / 'one') as p:
        with pytest.raises(OSError, match='port unavailable.*no port fallback'):
            FaultProxy(tmp_path / 'two', port=p.server.server_port)


def test_retry_observation_without_network(tmp_path):
    p = FaultProxy.__new__(FaultProxy)
    p.directory, p.requests, p.faults = tmp_path, [], []
    p.condition = 'timeout'
    signature = ('POST', '/v1/chat/completions', b'body-hash')
    p.add_fault(dict(sequence=1, time='now', layer='HTTP'), signature)
    p.observe_retry(('POST', '/v1/chat/completions', b'different-hash'))
    assert p.faults[0]['retry_any'] is True
    assert p.faults[0]['retry_same_request'] is False
    assert p.faults[0]['retry_count'] == 1
    p.observe_retry(signature)
    p.observe_retry(signature)
    assert p.faults[0]['retry_same_request'] is True
    assert p.faults[0]['retry_count'] == 3
    p.add_fault(dict(sequence=5, time='now', layer='CONNECT'), signature)
    p.observe_retry(signature, connect=True)
    assert p.faults[1]['retry_any'] is None
    assert p.faults[1]['retry_same_request'] is None
    assert p.faults[1]['retry_count'] is None


def test_hermes_port_unavailable_without_network(tmp_path, monkeypatch):
    import errno
    from aqe.faults import proxy
    addresses = []
    def occupied(address, handler):
        addresses.append(address)
        raise OSError(errno.EADDRINUSE, 'Address already in use')
    monkeypatch.setattr(proxy, 'ThreadingHTTPServer', occupied)
    with pytest.raises(OSError, match=r'127\.0\.0\.1:17863; port unavailable.*no port fallback'):
        FaultProxy(tmp_path, 'rate_limit', upstream='http://127.0.0.1:7863/v1', port=17863)
    assert addresses == [('127.0.0.1', 17863)]


def test_stream_target_and_forwarded_chunks(tmp_path, upstream):
    def send(p, body, drop=False):
        c = http.client.HTTPConnection('127.0.0.1', p.server.server_port, timeout=2)
        c.request('POST', '/v1/chat/completions?secret=NO-QUERY', body,
                  {'Authorization': 'Bearer NO-HEADER'})
        try:
            response = c.getresponse()
            if drop:
                with pytest.raises(http.client.IncompleteRead) as caught:
                    response.read()
                return caught.value.partial
            return response.read()
        finally:
            c.close()

    with FaultProxy(tmp_path, 'stream_drop', 2, upstream, inject_target='stream') as p:
        for body in (b'{"stream":false}', b'{}', b'invalid', b'{"stream":true}',
                     b'{"stream":"true"}'):
            assert len(send(p, body)) == 5120
        partial = send(p, b'{"stream":true}', drop=True)
        expected = b''.join((b'data: ' + str(i).encode()).ljust(1022, b' ') + b'\n\n'
                            for i in range(3))
        assert partial == expected
        assert p.summary()['streaming_requests'] == 2
        assert p.summary()['fault_injected'] is True
    rows = [json.loads(x) for x in (tmp_path / 'requests.jsonl').read_text().splitlines()]
    assert [r['stream'] for r in rows] == [False, None, None, True, None, True]
    event = json.loads((tmp_path / 'faults.jsonl').read_text())
    assert event['sequence'] == 6
    assert event['dropped_at_bytes'] == 3072
    assert event['dropped_after_chunks'] == 3
    logs = (tmp_path / 'requests.jsonl').read_text() + (tmp_path / 'faults.jsonl').read_text()
    assert all(secret not in logs for secret in ('NO-QUERY', 'NO-HEADER', 'invalid'))


def test_stream_target_non_sse(tmp_path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_POST(self):
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{}')
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with FaultProxy(tmp_path, 'stream_drop', upstream=f'http://127.0.0.1:{server.server_port}',
                        inject_target='stream') as p:
            assert request(p)[2] == b'{}'
            assert p.summary()['fault_injected'] is False
            assert p.requests[0]['injection_error'] == 'upstream_not_streaming'
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_stream_drop_handler_without_network(tmp_path, monkeypatch):
    import io
    from aqe.faults import proxy

    monkeypatch.setattr(proxy, 'ThreadingHTTPServer', lambda *a: type('Server', (), {'serve_forever': lambda self: None})())
    blocks = [b'data: first\n\n', b'data: second\n\n', b'data: third\n\n', b'data: fourth\n\n']

    class Response:
        status = 200
        def __init__(self): self.parts = iter(blocks)
        def getheader(self, name, default=''): return 'text/event-stream; charset=utf-8'
        def getheaders(self): return [('Content-Type', 'text/event-stream')]
        def read1(self, size): return next(self.parts, b'')

    class Connection:
        def __init__(self, *a, **kw): pass
        def request(self, *a): pass
        def getresponse(self): return Response()
        def close(self): pass

    monkeypatch.setattr(proxy.http.client, 'HTTPConnection', Connection)

    class Handler:
        command, path = 'POST', '/v1/chat/completions?private=yes'
        def __init__(self, body):
            self.headers = {'Content-Length': str(len(body))}
            self.rfile, self.wfile = io.BytesIO(body), io.BytesIO()
            self.connection = self
            self.closed = False
        def send_response(self, *a): pass
        def send_header(self, *a): pass
        def end_headers(self): pass
        def shutdown(self, how): self.closed = True

    p = FaultProxy(tmp_path, 'stream_drop', 2, 'http://localhost', inject_target='stream')
    for body in (b'{}', b'{"stream":false}', b'{"stream":true}', b'bad-json'):
        h = Handler(body)
        p.handle(h)
        assert not h.closed
        assert h.wfile.getvalue().endswith(b'0\r\n\r\n')
    h = Handler(b'{"stream":true}')
    p.handle(h)
    assert h.closed
    assert h.wfile.getvalue() == b''.join(
        ('%x\r\n' % len(b)).encode() + b + b'\r\n' for b in blocks[:3])
    assert p.faults[0]['sequence'] == 5
    assert p.faults[0]['dropped_at_bytes'] == sum(map(len, blocks[:3]))
    assert p.summary()['streaming_requests'] == 2
