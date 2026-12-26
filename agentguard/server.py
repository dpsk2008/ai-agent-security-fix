"""The console's web server. Standard library only, and only on this computer."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__

HOST = "127.0.0.1"  # this computer only, never the network
PORT = 8000
STATIC = Path(__file__).parent / "static"


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, data, status=200):
        self._send(status, "application/json", json.dumps(data).encode("utf-8"))

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", (STATIC / "index.html").read_bytes())
        elif path == "/api/health":
            self._send_json({"status": "ok", "version": __version__})
        else:
            self._send_json({"error": "not found"}, 404)

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def create_server(port=PORT):
    return ThreadingHTTPServer((HOST, port), Handler)


def main():
    server = create_server()
    print(f"AgentGuard is running at http://{HOST}:{PORT}  (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
