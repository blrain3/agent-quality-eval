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
            self.wfile.write(b'data: {"delta":"hello"}\n\n')
            self.wfile.flush()
            time.sleep(.05)
            try:
                self.wfile.write(b'data: [DONE]\n\n')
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
        assert p.summary() == dict(fault_injected=True, fault_retries_observed=2)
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
        assert p.summary() == dict(fault_injected=False, fault_retries_observed=0)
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
