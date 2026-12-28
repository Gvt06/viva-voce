"""Finto OpenAI per i collaudi di «Sign in with ChatGPT»: discovery, JWKS, authorize (con ritorno su 127.0.0.1), token
(PKCE, rinnovo con rotazione), revoca, /v1/models e /v1/responses in streaming. Firma gli id_token con una chiave RSA
generata al momento. Non contatta nessuno e non consuma nessun piano.
Uso: base, st = start(); VIVAVOCE_CHATGPT_AUTH=base, VIVAVOCE_CHATGPT_API=base + "/v1".
st["mode"]: "ok", "free" (account gratuito: invalid_grant allo scambio del codice), "cut" (connessione caduta a metà risposta), "deny" (l'utente rifiuta), "noplan" (niente permesso del piano), "badsig" (firma sbagliata),
"limit" (limite d'uso a metà risposta), "dead" (token di rinnovo scaduto), "evil_client" (client diverso al ritorno)."""
import isola  # noqa: F401  (quando gira in un processo a parte)
import base64
import hashlib
import json
import os
import secrets
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fake_brain import respond  # noqa: E402

SMALL_PRIMES = [p for p in range(3, 2000) if all(p % q for q in range(2, int(p ** 0.5) + 1))]


def _prime(bits: int) -> int:
    while True:
        n = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if any(n % p == 0 for p in SMALL_PRIMES):
            continue
        d, r = n - 1, 0
        while d % 2 == 0:
            d, r = d // 2, r + 1
        for _ in range(20):
            x = pow(secrets.randbelow(n - 3) + 2, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(r - 1):
                x = pow(x, 2, n)
                if x == n - 1:
                    break
            else:
                break
        else:
            return n


def _rsa(bits: int = 1024):
    e = 65537
    while True:
        p, q = _prime(bits // 2), _prime(bits // 2)
        phi = (p - 1) * (q - 1)
        if p != q and phi % e:
            return p * q, e, pow(e, -1, phi)


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _int(n: int) -> str:
    return b64(n.to_bytes((n.bit_length() + 7) // 8, "big"))


def start():
    n, e, d = _rsa()
    other_n, _, other_d = _rsa()  # per la modalità «badsig»: firma con una chiave che il JWKS non conosce
    st = {"mode": "ok", "codes": {}, "refresh": {}, "access": set(), "calls": [], "authorize": [], "revoked": [], "clients": 0}

    def sign(claims: dict) -> str:
        head = b64(json.dumps({"alg": "RS256", "kid": "k1", "typ": "JWT"}).encode())
        body = b64(json.dumps(claims).encode())
        k = (n.bit_length() + 7) // 8
        info = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(f"{head}.{body}".encode()).digest()
        em = int.from_bytes(b"\x00\x01" + b"\xff" * (k - len(info) - 3) + b"\x00" + info, "big")
        mod, priv = (other_n, other_d) if st["mode"] == "badsig" else (n, d)
        return f"{head}.{body}.{b64(pow(em, priv, mod).to_bytes(k, 'big'))}"

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, code, obj, headers=None):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _bearer(self):
            tok = self.headers.get("Authorization", "").removeprefix("Bearer ")
            return tok in st["access"]

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            if u.path == "/.well-known/openid-configuration":
                return self._json(200, {"issuer": base, "authorization_endpoint": base + "/api/accounts/authorize",
                                        "token_endpoint": base + "/api/accounts/oauth/token", "jwks_uri": base + "/jwks",
                                        "revocation_endpoint": base + "/revoke"})
            if u.path == "/jwks":
                return self._json(200, {"keys": [{"kty": "RSA", "kid": "k1", "alg": "RS256", "n": _int(n), "e": _int(e)}]})
            if u.path == "/api/accounts/authorize":
                st["authorize"].append(q)
                redirect = q.get("redirect_uri", "")
                if not redirect.startswith("http://127.0.0.1:") or not redirect.endswith("/auth/callback"):
                    return self._json(400, {"error": "invalid_redirect"})
                if st["mode"] == "deny":
                    loc = redirect + "?" + urllib.parse.urlencode({"error": "access_denied", "state": q.get("state", "")})
                else:
                    client = q["client_id"]
                    if client == "dynamic_agent_client":
                        st["clients"] += 1
                        client = f"oaiapp_finto{st['clients']}"
                    code = secrets.token_urlsafe(12)
                    st["codes"][code] = {"client": client, "redirect": redirect, "challenge": q.get("code_challenge"),
                                         "nonce": q.get("nonce"), "resource": q.get("resource")}
                    scope = q.get("scope", "") if st["mode"] != "noplan" else "openid profile email offline_access"
                    back = {"code": code, "state": q.get("state", ""), "scope": scope,
                            "client_id": "oaiapp_altro" if st["mode"] == "evil_client" else client}
                    loc = redirect + "?" + urllib.parse.urlencode(back)
                self.send_response(302)
                self.send_header("Location", loc)
                self.end_headers()
                return
            if u.path == "/test/mode":  # solo per i collaudi nel browser: il finto è in un altro processo
                st["mode"] = q.get("m", "ok")
                return self._json(200, {"mode": st["mode"]})
            if u.path == "/v1/models":
                if not self._bearer():
                    return self._json(401, {"error": {"code": "subscription_sharing_invalid_user", "message": "token"}})
                return self._json(200, {"data": [{"id": "gpt-finto-mini", "visibility": "list"}, {"id": "gpt-finto", "visibility": "list"},
                                                 {"id": "gpt-nascosto", "visibility": "hidden"}]})
            self._json(404, {"error": "not_found"})

        def do_POST(self):
            u = urllib.parse.urlparse(self.path)
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if u.path == "/api/accounts/oauth/token":
                f = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode()).items()}
                if f.get("grant_type") == "authorization_code":
                    c = st["codes"].pop(f.get("code", ""), None)
                    ok = c and c["client"] == f.get("client_id") and c["redirect"] == f.get("redirect_uri") \
                        and c["challenge"] == b64(hashlib.sha256(f.get("code_verifier", "").encode()).digest()) \
                        and f.get("resource") == c["resource"] and "client_secret" not in f
                    if not ok or st["mode"] == "free":  # free: account gratuito, OpenAI non concede il piano
                        return self._json(400, {"error": "invalid_grant"})
                    claims = {"iss": base, "aud": c["client"], "sub": "utente-finto", "email": "studente@esempio.it",
                              "exp": time.time() + 3600, "iat": time.time(), "nonce": c["nonce"]}
                    scope = "openid profile email offline_access resource.invoke" + ("" if st["mode"] == "noplan" else " chatgpt.tokens.use.direct")
                    return self._json(200, self._tokens(c["client"], scope, id_token=sign(claims)))
                if f.get("grant_type") == "refresh_token":
                    rt = f.get("refresh_token", "")
                    if st["mode"] == "dead" or st["refresh"].get(rt) != f.get("client_id"):
                        return self._json(400, {"error": "invalid_grant"})
                    client = st["refresh"].pop(rt)  # rotazione: il vecchio non vale più
                    return self._json(200, self._tokens(client, "openid offline_access resource.invoke chatgpt.tokens.use.direct"))
                return self._json(400, {"error": "unsupported_grant_type"})
            if u.path == "/revoke":
                f = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode()).items()}
                st["revoked"].append(f)
                st["refresh"].pop(f.get("token", ""), None)
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if u.path == "/v1/responses":
                if not self._bearer():
                    return self._json(401, {"error": {"code": "subscription_sharing_invalid_user", "message": "token"}})
                body = json.loads(raw)
                st["calls"].append(body)
                roles = {m.get("role") for m in body.get("input", [])}
                if body.get("store") is not False or body.get("stream") is not True or "system" in roles or "temperature" in body:
                    return self._json(400, {"error": {"code": "subscription_sharing_unsupported_capability", "message": "campo"}})
                texts = [c.get("text", "") for m in body["input"] for c in m.get("content", []) if c.get("type") in ("input_text", "output_text")]
                n_img = sum(1 for m in body["input"] for c in m.get("content", []) if c.get("type") == "input_image")
                from vv.ai import _render_conversation  # noqa: E402
                msgs = [{"role": m["role"], "content": "".join(c.get("text", "") for c in m["content"] if "text" in c)} for m in body["input"]]
                out = respond(body.get("instructions", ""), _render_conversation(msgs) if texts else "", n_img)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                if st["mode"] == "cut":  # la connessione cade a metà risposta
                    self.send_header("Content-Length", "100000")
                    self.end_headers()
                    self.wfile.write(f"data: {json.dumps({'type': 'response.output_text.delta', 'delta': out[:40]})}\n\n".encode())
                    self.close_connection = True
                    return
                self.end_headers()
                for i in range(0, len(out), 40):
                    if st["mode"] == "limit" and i >= 40:
                        ev = {"type": "response.failed", "response": {"error": {"code": "subscription_sharing_usage_limit_exceeded", "message": "limite"}}}
                        self.wfile.write(f"event: response.failed\ndata: {json.dumps(ev)}\n\n".encode())
                        return
                    ev = {"type": "response.output_text.delta", "delta": out[i:i + 40]}
                    self.wfile.write(f"event: {ev['type']}\ndata: {json.dumps(ev)}\n\n".encode())
                    self.wfile.flush()
                self.wfile.write(b'event: response.completed\ndata: {"type": "response.completed", "response": {"status": "completed"}}\n\n')
                return
            self._json(404, {"error": "not_found"})

        def _tokens(self, client, scope, id_token=None):
            at, rt = "at-" + secrets.token_urlsafe(12), "rt-" + secrets.token_urlsafe(12)
            st["access"].add(at)
            st["refresh"][rt] = client
            out = {"access_token": at, "refresh_token": rt, "token_type": "Bearer", "expires_in": 3600, "scope": scope,
                   "earliest_refresh_at": int(time.time()) + 600}
            if id_token:
                out["id_token"] = id_token
            return out

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return base, st


if __name__ == "__main__":  # per i collaudi nel browser, in un processo a parte: stampa l'indirizzo e resta acceso
    b, _ = start()
    print(b, flush=True)
    threading.Event().wait()
