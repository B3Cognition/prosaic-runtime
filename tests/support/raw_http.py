"""Loopback endpoints for transport faults the HTTP fixture cannot produce: refused and reset connections."""
import socket
import struct
import threading

from prosaic_runtime import EndpointConfig, ProsaicRuntime, RuntimeConfig


def closed_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def endpoint_runtime(fx, url, **options):
    endpoint = fx.runtime.config.profiles['local']
    config = RuntimeConfig({'local': EndpointConfig(url, 'fixture-model', provider=fx.provider,
                                                    features=dict(endpoint.features))},
                           {}, 'local', frozenset(fx.tools))
    return ProsaicRuntime(config, custom_tools=fx.tools, **options)


class RawServer:
    """Loopback server: per connection, read one request, then send the next reply's bytes, or reset for None."""

    def __init__(self, replies):
        self.replies, self.requests = list(replies), []
        self.sock = socket.socket()
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen(8)
        self.thread = threading.Thread(target=self._serve, daemon=True)

    @property
    def url(self):
        return f'http://127.0.0.1:{self.sock.getsockname()[1]}/v1'

    def _serve(self):
        while self.replies:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with conn:
                data = b''
                while b'\r\n\r\n' not in data:
                    data += conn.recv(65536)
                head, _, body = data.partition(b'\r\n\r\n')
                length = int(next(line.split(b':', 1)[1] for line in head.split(b'\r\n')
                                  if line.lower().startswith(b'content-length')))
                while len(body) < length:
                    body += conn.recv(65536)
                self.requests.append(body)
                reply = self.replies.pop(0)
                if reply is None:
                    conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))  # Close with RST.
                else:
                    conn.sendall(reply)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.sock.close()
        self.thread.join(timeout=5)

