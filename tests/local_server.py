"""A web server on this computer that has the files a test gives it."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@contextmanager
def serve(files: dict[str, bytes]) -> Iterator[str]:
    """Its address. A path that `files` lacks is a 404. It can give a part."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = files.get(self.path)
            status = 200 if body else 404
            asked = self.headers.get("Range", "").removeprefix("bytes=")
            if body and asked:
                first, _, last = asked.partition("-")
                # "-500" is the last 500 bytes, and "10-19" ten from the eleventh.
                start = int(first) if first else -int(last)
                end = int(last) + 1 if first else None
                status, body = 206, body[start:end]
            self.send_response(status)
            self.send_header("Content-Length", str(len(body or b"")))
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
