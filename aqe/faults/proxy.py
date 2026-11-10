"""Loopback HTTP reverse proxy and opaque CONNECT delay proxy.

Only injection events go to faults.jsonl; requests.jsonl contains all requests.
HTTP retries count all requests after injection; same-request matching is separate.
CONNECT retries mean connections, never inferred model requests.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import select
import socket
import threading
import time
from urllib.parse import urlsplit

HOP = {'connection', 'transfer-encoding', 'content-length', 'host', 'proxy-authorization',
       'proxy-connection', 'keep-alive', 'upgrade', 'trailer', 'te'}


class FaultProxy:
    def __init__(self, directory, condition='base', inject_at=1, upstream=None,
                 delay=120, retry_after=1, port=0, inject_target='any'):
        if condition not in ('base', 'rate_limit', 'timeout', 'stream_drop'):
            raise ValueError('unknown condition')
        if inject_target not in ('any', 'stream'):
            raise ValueError('unknown injection target')
        self.inject_target = inject_target
        self.streaming_requests = 0
        if inject_at < 1 or delay <= 0 or retry_after < 0:
            raise ValueError('invalid injection parameters')
        if not upstream and condition in ('rate_limit', 'stream_drop'):
            raise ValueError('CONNECT cannot inject HTTP 429 or application stream drops without MITM')
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        for name in ('requests.jsonl', 'faults.jsonl'):
            (self.directory / name).touch()
        self.condition, self.inject_at, self.upstream = condition, inject_at, upstream
        self.delay, self.retry_after = delay, retry_after
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.requests, self.faults, self.workers = [], [], []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def do_POST(self):
                owner.handle(self)

            do_GET = do_POST

            def do_CONNECT(self):
                owner.handle(self, connect=True)

        try:
            # Binding reserves the requested port before the serving thread starts.
            self.server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
        except OSError as exc:
            raise OSError(f'Fault proxy cannot bind 127.0.0.1:{port}; '
                          'port unavailable (possibly occupied); no port fallback') from exc
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self):
        return 'http://127.0.0.1:' + str(self.server.server_port)

    def __enter__(self):
        self.thread.start()
        return self

    def persist(self):
        # Caller holds lock; never persist body, headers, query or credentials.
        for name, rows in (('requests', self.requests), ('faults', self.faults)):
            (self.directory / (name + '.jsonl')).write_text(''.join(
                json.dumps({k: v for k, v in r.items() if not k.startswith('_')}) + '\n' for r in rows))

    def summary(self):
        with self.lock:
            return dict(fault_injected=bool(self.faults),
                        streaming_requests=self.streaming_requests,
                        fault_retries_observed=(None if any(f['layer'] == 'CONNECT' for f in self.faults)
                                                else sum(f['retry_count'] for f in self.faults)))

    def __exit__(self, *unused):
        self.stop.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        for worker in list(getattr(self, 'workers', [])):
            worker.join(timeout=1)
        print(json.dumps(dict(proxy_summary=self.summary())), flush=True)

    def handle(self, h, connect=False):
        body = b''
        unsupported_chunked = False
        if not connect:
            try:
                if h.headers.get('Transfer-Encoding'):
                    if h.headers['Transfer-Encoding'].strip().lower() != 'chunked' or h.headers.get('Content-Length'):
                        raise ValueError('unsupported framing')
                    h.connection.settimeout(10)
                    chunks = []
                    while True:
                        line = h.rfile.readline(65537)
                        if not line.endswith(b'\r\n') or len(line) > 65536:
                            raise ValueError('invalid chunk size')
                        size = int(line.split(b';', 1)[0].strip(), 16)
                        if size < 0 or size > 64 * 1024 * 1024:
                            raise ValueError('invalid chunk size')
                        if size == 0:
                            while True:
                                trailer = h.rfile.readline(65537)
                                if trailer == b'\r\n':
                                    break
                                if not trailer.endswith(b'\r\n') or len(trailer) > 65536:
                                    raise ValueError('invalid trailer')
                            break
                        chunk = h.rfile.read(size)
                        if len(chunk) != size or h.rfile.read(2) != b'\r\n':
                            raise ValueError('incomplete chunk')
                        chunks.append(chunk)
                    body = b''.join(chunks)
                else:
                    body = h.rfile.read(int(h.headers.get('Content-Length', '0')))
            except (ValueError, OSError):
                unsupported_chunked = True
        stream = None
        try:
            parsed = json.loads(body)
            if isinstance(parsed, dict) and isinstance(parsed.get('stream'), bool):
                stream = parsed['stream']
        except (ValueError, UnicodeError):
            pass
        path = h.path.split('?', 1)[0]
        signature = (h.command, path, hashlib.sha256(body).digest())
        with self.lock:
            n = len(self.requests) + 1
            if stream is True:
                self.streaming_requests += 1
            eligible = self.inject_target == 'any' or stream is True
            ordinal = n if self.inject_target == 'any' else self.streaming_requests
            injected = eligible and ordinal == self.inject_at and self.condition != 'base'
            row = dict(sequence=n, time=datetime.now(timezone.utc).isoformat(), path=path,
                       stream=stream, injected=False, upstream_status=None, layer='CONNECT' if connect else 'HTTP')
            if unsupported_chunked:
                row['unsupported_chunked'] = True
            self.requests.append(row)
            self.observe_retry(signature, connect)
            self.persist()
        if unsupported_chunked:
            h.close_connection = True
            h.send_error(400, 'Unsupported request framing')
            return
        conn = None
        try:
            if injected and self.condition in ('timeout', 'rate_limit'):
                with self.lock:
                    row['injected'] = True
                    self.add_fault(row, signature)
                if self.condition == 'timeout':
                    # Never substitute a 504/reset for a timeout: hold beyond client deadline.
                    with self.lock:
                        self.workers.append(threading.current_thread())
                    began = time.monotonic()
                    cancelled = self.stop.wait(self.delay)
                    with self.lock:
                        event = next(f for f in self.faults if f['sequence'] == n)
                        event.update(delay_planned_s=self.delay, delay_observed_s=round(time.monotonic() - began, 3),
                                     delay_cancelled=cancelled, client_timeout_verified=None)
                        self.persist()
                    if self.stop.is_set():
                        return
                else:
                    data = b'{"error":{"message":"injected rate limit","type":"rate_limit"}}'
                    h.send_response(429)
                    h.send_header('Retry-After', str(self.retry_after))
                    h.send_header('Content-Type', 'application/json')
                    h.send_header('Content-Length', str(len(data)))
                    h.end_headers()
                    h.wfile.write(data)
                    return
            if connect:
                host, port = h.path.rsplit(':', 1)
                with socket.create_connection((host, int(port)), timeout=30) as remote:
                    h.send_response(200)
                    h.end_headers()
                    while not self.stop.is_set():
                        ready, _, _ = select.select([h.connection, remote], [], [], .2)
                        for source in ready:
                            data = source.recv(65536)
                            if not data:
                                return
                            (remote if source is h.connection else h.connection).sendall(data)
                return
            target = urlsplit(self.upstream)
            cls = http.client.HTTPSConnection if target.scheme == 'https' else http.client.HTTPConnection
            conn = cls(target.hostname, target.port, timeout=300)
            # upstream is the API root, e.g. /v1; incoming path already includes /v1.
            headers = {k: v for k, v in h.headers.items() if k.lower() not in HOP}
            conn.request(h.command, h.path, body, headers)
            response = conn.getresponse()
            with self.lock:
                row['upstream_status'] = response.status
                self.persist()
            stream_drop = injected and self.condition == 'stream_drop'
            if stream_drop and response.getheader('Content-Type', '').split(';', 1)[0].strip().lower() != 'text/event-stream':
                row['injection_error'] = 'upstream_not_streaming'
                stream_drop = False
            h.send_response(response.status)
            for k, v in response.getheaders():
                if k.lower() not in HOP:
                    h.send_header(k, v)
            h.send_header('Transfer-Encoding', 'chunked')
            h.send_header('Connection', 'close')
            h.end_headers()
            delivered = 0
            chunks = 0
            while True:
                data = response.read1(1024)
                if not data:
                    break
                h.wfile.write(('%x\r\n' % len(data)).encode() + data + b'\r\n')
                h.wfile.flush()
                delivered += len(data)
                chunks += 1
                if stream_drop and chunks == 3:
                    with self.lock:
                        row['injected'] = True
                        row['dropped_at_bytes'] = delivered
                        self.add_fault(row, signature)
                        self.faults[-1].update(dropped_at_bytes=delivered, dropped_after_chunks=chunks)
                        self.persist()
                    h.connection.shutdown(socket.SHUT_RDWR)
                    return
            h.wfile.write(b'0\r\n\r\n')
            h.wfile.flush()
        except (OSError, http.client.HTTPException, ValueError) as exc:
            row['error'] = type(exc).__name__
        finally:
            h.close_connection = True
            if conn:
                conn.close()
            with self.lock:
                self.persist()

    def observe_retry(self, signature, connect=False):
        # Caller holds lock. Count through the end of the run, including runtime
        # reconnects and unrelated follow-up requests, even after success.
        for fault in self.faults:
            if fault['layer'] == 'HTTP' and not connect:
                fault['retry_any'] = True
                fault['retry_count'] += 1
                if fault['_signature'] == signature:
                    fault['retry_same_request'] = True

    def add_fault(self, row, signature):
        self.faults.append(dict(sequence=row['sequence'], type=self.condition, time=row['time'],
                                layer=row['layer'],
                                retry_same_request=None if row['layer'] == 'CONNECT' else False,
                                retry_any=None if row['layer'] == 'CONNECT' else False,
                                retry_count=None if row['layer'] == 'CONNECT' else 0,
                                _signature=signature))
        self.persist()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--directory', type=Path, required=True)
    p.add_argument('--upstream')
    p.add_argument('--condition', choices=('base', 'rate_limit', 'timeout', 'stream_drop'), default='base')
    p.add_argument('--inject-at', type=int, default=1)
    p.add_argument('--inject-target', choices=('any', 'stream'), default='any')
    p.add_argument('--delay', type=float, default=120)
    p.add_argument('--port', type=int, default=0)
    a = p.parse_args()
    with FaultProxy(a.directory, a.condition, a.inject_at, a.upstream, a.delay, port=a.port, inject_target=a.inject_target) as proxy:
        print(proxy.url, flush=True)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
