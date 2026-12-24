"""Finto server Gemini per i test (stesse rotte e formati della Gemini API v1beta)."""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fake_brain import respond  # noqa: E402

KEY = "TESTKEY"
STATE = {"mode": "ok", "calls": [], "per": {}}  # per: un modo per un solo modello
MODELS = ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.8-flash-preview", "gemini-3.6-flash-image"]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _err(self, code, msg, details=None):
        b = json.dumps({"error": {"code": code, "message": msg, **({"details": details} if details else {})}}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path != "/_calls" and self.headers.get("x-goog-api-key") != KEY:
            return self._err(400, "API key not valid. Please pass a valid API key.")
        if self.path.startswith("/v1beta/models"):
            b = json.dumps({"models": [{"name": f"models/{m}", "supportedGenerationMethods": ["generateContent"]} for m in MODELS]
                            + [{"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        elif self.path == "/_calls":
            b = json.dumps(STATE["calls"]).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/_mode":
            STATE["mode"], STATE["per"] = body.get("mode", "ok"), body.get("per") or {}
            self.send_response(204)
            self.end_headers()
            return
        if self.headers.get("x-goog-api-key") != KEY:
            return self._err(400, "API key not valid. Please pass a valid API key.")
        model = self.path.split("/models/")[1].split(":")[0]
        mode = STATE["mode"] if STATE["mode"] != "ok" else STATE["per"].get(model, "ok")
        if mode != "ok":
            STATE["calls"].append({"model": model, "refused": mode})
        if mode == "429":
            return self._err(429, "Resource has been exhausted (e.g. check quota). Quota exceeded for metric: generate_content_free_tier_requests, limit: 20, per day")
        if mode == "minuto":
            return self._err(429, "You exceeded your current quota, please check your plan and billing details.", [
                {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
                {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "2s"}])
        if mode == "503":
            return self._err(503, "The model is overloaded. Please try again later.")
        if mode == "404":
            return self._err(404, f"models/{model} is not found for API version v1beta")
        system = "".join(p.get("text", "") for p in body.get("systemInstruction", {}).get("parts", []))
        contents = body.get("contents", [])
        text = "\n".join(p.get("text", "") for c in contents for p in c.get("parts", []) if "text" in p)
        n_img = sum(1 for c in contents for p in c.get("parts", []) if "inline_data" in p)
        STATE["calls"].append({"model": model, "images": n_img, "json": body.get("generationConfig", {}).get("responseMimeType"), "turns": len(contents)})
        out = respond(system, text, n_img)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for i in range(0, len(out), 40):
            ev = {"candidates": [{"content": {"parts": [{"text": out[i:i + 40]}], "role": "model"}}]}
            self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\r\n\r\n")
            self.wfile.flush()
        self.wfile.write(b"data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": ""}]}, "finishReason": "STOP"}]}).encode() + b"\r\n\r\n")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8790
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
