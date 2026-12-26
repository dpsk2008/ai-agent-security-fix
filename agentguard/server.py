"""The console's web server. Standard library only, and only on this computer."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__
from .runner import run_request
from .store import STORE

HOST = "127.0.0.1"  # this computer only, never the network
PORT = 8000
STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000  # bytes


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
        elif path == "/api/events":
            self._send_json({"events": STORE.events()})
        elif path == "/api/metrics":
            self._send_json(STORE.metrics())
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/api/run":
            self._send_json({"error": "not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > MAX_BODY:
                self._send_json({"error": "request too large"}, 413)
                return
            data = json.loads(self.rfile.read(length) or b"{}")
            message = str(data["message"])
        except (ValueError, KeyError, TypeError):
            self._send_json({"error": "send JSON with a message"}, 400)
            return
        customer_id = data.get("customer_id") or None
        # Step 2 only: nobody is at the Approval Desk yet, so questions to a person get no.
        self._send_json(run_request(message, customer_id, source="sample"))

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
