"""Finto server compatibile OpenAI per i collaudi di Groq e OpenRouter (rotte /models e /chat/completions in SSE).
Ogni istanza ha la sua chiave e il suo stato: si può farla rispondere, andare in limite (429) o rompersi (503), tutta o per un solo
modello (`state["per"]`). Con `start_openrouter` c'è anche la pagina di accesso con un clic (/auth e /auth/keys, PKCE vero)."""
import base64
import hashlib
import json
import os
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fake_brain import respond  # noqa: E402

ERR = {
    "429": (429, {"error": {"message": "Rate limit reached for requests per day", "code": "rate_limit_exceeded"}}, {}),
    "minuto": (429, {"error": {"message": "Rate limit reached for model `x` on tokens per minute (TPM): Limit 8000, Used 7000, Requested 2000. "
                                          "Please try again in 1.5s.", "code": "rate_limit_exceeded"}}, {"Retry-After": "2"}),
    "giorno": (429, {"error": {"message": "Rate limit reached for model `x` on tokens per day (TPD): Limit 200000. Please try again in 14m24s.",
                               "code": "rate_limit_exceeded"}}, {}),
    "conto": (429, {"error": {"message": "Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day", "code": 429}}, {}),
    "503": (503, {"error": {"message": "Service unavailable"}}, {}),
    "404": (404, {"error": {"message": "The model does not exist", "code": "model_not_found"}}, {}),
    "413": (413, {"error": {"message": "Request too large for model `x` on tokens per minute (TPM): Limit 8000, Requested 9012, please reduce your message size.",
                            "code": "rate_limit_exceeded"}}, {}),
}


def make(key: str, models: list[str]):
    state = {"mode": "ok", "calls": [], "per": {}, "key": key, "logins": {}}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, code, obj, headers=None):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(b)

        def _auth(self):
            if self.headers.get("Authorization") != f"Bearer {state['key']}":
                self._json(401, {"error": {"message": "Invalid API Key", "code": "invalid_api_key"}})
                return False
            return True

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path == "/auth":  # la pagina di OpenRouter: qui lo studente autorizza subito e torna indietro con il codice
                q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                code = f"codice-{len(state['logins']) + 1}"
                state["logins"][code] = q
                self.send_response(302)
                self.send_header("Location", q["callback_url"] + "?code=" + code)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if self._auth() and self.path.rstrip("/").endswith("/models"):
                if state["mode"] == "elenco rotto":  # una pagina al posto dell'elenco: la rete dell'università che chiede l'accesso
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"<html>Accedi alla rete</html>")
                    return
                self._json(200, {"data": [{"id": m} for m in models]})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            if self.path.endswith("/auth/keys"):
                q = state["logins"].pop(body.get("code"), None)
                want = base64.urlsafe_b64encode(hashlib.sha256(str(body.get("code_verifier")).encode()).digest()).decode().rstrip("=")
                if not q or q["code_challenge"] != want or q["code_challenge_method"] != "S256":
                    return self._json(403, {"error": {"message": "Invalid code or code_verifier", "code": 403}})
                return self._json(200, {"key": state["key"], "user_id": "u1"})
            if not self._auth():
                return
            msgs = body.get("messages", [])
            system = "".join(m["content"] for m in msgs if m["role"] == "system")
            text = "\n".join(m["content"] for m in msgs if m["role"] != "system")
            state["calls"].append({"model": body.get("model"), "models": body.get("models"), "provider": body.get("provider"), "json": body.get("response_format"),
                                   "effort": body.get("reasoning_effort"), "chars": len(system) + len(text), "text": text})
            # come OpenRouter con «models»: il primo che va risponde
            names = body.get("models") or [body.get("model")]
            modes = [state["mode"] if state["mode"] != "ok" else state["per"].get(m, "ok") for m in names]
            k = next((i for i, m in enumerate(modes) if m not in ERR), len(names) - 1)
            mode, model = modes[k], names[k]
            if mode == "nojson" and (body.get("response_format") or body.get("reasoning_effort")):
                return self._json(400, {"error": {"message": "response_format json_object is not supported by this model"}})
            if mode in ERR:
                return self._json(*ERR[mode])
            out = respond(system, text, 0)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            if mode == "a metà":  # comincia e poi si rompe
                self.wfile.write(b"data: " + json.dumps({"model": model, "choices": [{"delta": {"content": out[:20]}}]}).encode() + b"\n\n")
                self.wfile.write(b"data: " + json.dumps({"error": {"message": "Provider disconnected", "code": 502}}).encode() + b"\n\n")
                return
            if mode == "pensa":
                out = "<think>ragionamento lungo</think>\n" + out
            for i in range(0, len(out), 40):
                ev = {"model": model, "choices": [{"index": 0, "delta": {"content": out[i:i + 40]}}]}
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
