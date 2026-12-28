"""The console's web server. Standard library only, and only on this computer."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import crm

from . import __version__, arena
from .desk import DESK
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
            self._send_json({**STORE.metrics(), "arena": arena.RESULTS.summary()})
        elif path == "/api/arena":
            self._send_json(arena.RESULTS.last())
        elif path == "/api/customers":
            # Names only. The deal data stays inside the assistant.
            self._send_json({"customers": [{"id": a["id"], "company": a["company"]} for a in crm.ACCOUNTS.values()]})
        elif path == "/api/approvals":
            self._send_json({"pending": DESK.pending()})
        else:
            self._send_json({"error": "not found"}, 404)

    def _read_json(self):
        """The JSON object sent with a POST, or None (an error was already sent)."""
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > MAX_BODY:
                self._send_json({"error": "request too large"}, 413)
                return None
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("not an object")
            return data
        except ValueError:
            self._send_json({"error": "send a JSON object"}, 400)
            return None

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        data = self._read_json()
        if data is None:
            return
        if path == "/api/run":
            # Sample runs: nobody is asked, so every question to a person gets no.
            self._run(data, source="sample", approver=None)
        elif path == "/api/chat":
            self._run(data, source="chat", approver="desk")
        elif path == "/api/arena/run":
            results = arena.run_all()
            self._send_json({"ran": len(results)})
        elif path == "/api/reset":
            # Clears the audit trail, metrics and Arena results. Waiting approvals stay.
            STORE.reset()
            arena.RESULTS.reset()
            self._send_json({"ok": True})
        elif path.startswith("/api/approvals/"):
            self._decide(path.rsplit("/", 1)[1], data)
        else:
            self._send_json({"error": "not found"}, 404)

    def _run(self, data, source, approver):
        message = data.get("message")
        if not isinstance(message, str) or not message.strip():
            self._send_json({"error": "send a message"}, 400)
            return
        customer_id = data.get("customer_id")
        if not isinstance(customer_id, str) or not customer_id:
            customer_id = None
        request_id = STORE.new_request()
        if approver == "desk":
            info = {
                "request_id": request_id,
                "customer_id": customer_id if customer_id in crm.ACCOUNTS else None,
                "request": message.strip().splitlines()[0][:80],
            }
            approver = lambda action: DESK.ask(action, info)  # waits for a click
        self._send_json(run_request(message, customer_id, source=source, approver=approver, request_id=request_id))

    def _decide(self, item_id, data):
        if not item_id.isdigit() or data.get("decision") not in ("approve", "reject"):
            self._send_json({"error": "send decision approve or reject"}, 400)
            return
        if DESK.decide(int(item_id), data["decision"] == "approve"):
            self._send_json({"ok": True})
        else:
            self._send_json({"error": "no such waiting request"}, 404)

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
