"""Finto server compatibile OpenAI per i collaudi di Groq e OpenRouter (rotte /models e /chat/completions in SSE).
Ogni istanza ha la sua chiave e il suo stato: si può farla rispondere, andare in limite (429) o rompersi (503)."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fake_brain import respond  # noqa: E402


def make(key: str, models: list[str]):
    state = {"mode": "ok", "calls": []}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _auth(self):
            if self.headers.get("Authorization") != f"Bearer {key}":
                self._json(401, {"error": {"message": "Invalid API Key", "code": "invalid_api_key"}})
                return False
            return True

        def do_GET(self):
            if self._auth() and self.path.rstrip("/").endswith("/models"):
                self._json(200, {"data": [{"id": m} for m in models]})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            if not self._auth():
                return
            msgs = body.get("messages", [])
            system = "".join(m["content"] for m in msgs if m["role"] == "system")
            text = "\n".join(m["content"] for m in msgs if m["role"] != "system")
            state["calls"].append({"model": body.get("model"), "provider": body.get("provider"), "json": body.get("response_format")})
            if state["mode"] == "429":
                return self._json(429, {"error": {"message": "Rate limit reached for requests per day", "code": "rate_limit_exceeded"}})
            if state["mode"] == "nojson" and body.get("response_format"):
                return self._json(400, {"error": {"message": "response_format json_object is not supported by this model"}})
            if state["mode"] == "503":
                return self._json(503, {"error": {"message": "Service unavailable"}})
            out = respond(system, text, 0)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for i in range(0, len(out), 40):
                ev = {"choices": [{"index": 0, "delta": {"content": out[i:i + 40]}}]}
                self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\n\n")
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")

    return H, state


def start(key: str, models: list[str]):
    """Avvia un finto server in un thread: restituisce (indirizzo base, stato)."""
    h, state = make(key, models)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}/v1", state
