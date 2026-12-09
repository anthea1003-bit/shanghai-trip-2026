#!/usr/bin/env python3
"""Serve this workspace under its Pages-style prefix without exposing its parent."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = '/shanghai-trip-2026/'

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        if not self.path.startswith(PREFIX):
            self.send_error(404)
            return
        super().do_GET()

    def translate_path(self, path):
        return super().translate_path('/' + path[len(PREFIX):])

if __name__ == '__main__':
    server = ThreadingHTTPServer(('127.0.0.1', 8791), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
