"""Finto server compatibile OpenAI per i collaudi di Groq e OpenRouter (rotte /models e /chat/completions in SSE).
Ogni istanza ha la sua chiave e il suo stato: si può farla rispondere, andare in limite (429) o rompersi (503), tutta o per un solo
modello (`state["per"]`), oppure farla ragionare ad alta voce (GREZZO) o tacere («commenti»). Con `start_openrouter` c'è anche la pagina di accesso con un clic (/auth e /auth/keys, PKCE vero)."""
import base64
import hashlib
import json
import os
import sys
import threading
import time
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
    # chi può conservare i testi o usarli per addestrare risponde solo se lo permettono la richiesta e l'account (state["vieta"])
    "privacy": (404, {"error": {"message": "No endpoints found matching your data policy (Free model training). Configure: https://openrouter.ai/settings/privacy", "code": 404}}, {}),
    "cieco": (404, {"error": {"message": "No endpoints found that support image input", "code": 404}}, {}),
    "pieno": (429, {"error": {"message": "Provider returned error", "code": 429, "metadata": {
        "raw": "z-ai/glm-5.3:free is temporarily rate-limited upstream. Please retry shortly.", "limit_source": "upstream_provider_shared_pool"}}}, {"Retry-After": "1"}),
    "al minuto": (429, {"error": {"message": "Rate limit exceeded: free-models-per-min.", "code": 429}}, {"X-RateLimit-Limit": "20", "X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "tra 2 s"}),
    "413": (413, {"error": {"message": "Request too large for model `x` on tokens per minute (TPM): Limit 8000, Requested 9012, please reduce your message size.",
                            "code": "rate_limit_exceeded"}}, {}),
}

# lo scambio del codice con la chiave che non riesce (i messaggi sono quelli della guida di OpenRouter)
NO_KEY = {"codice scaduto": (403, {"error": {"message": "Authorization code expired", "code": 403}}),
          "guasto": (500, {"error": {"message": "Internal Server Error", "code": 500}}),
          "senza chiave": (200, {"user_id": "u1"})}

# quello che un modello scrive a volte al posto della battuta: non deve mai arrivare allo studente
GREZZO = "RAGIONAMENTO: lo studente comincia ora. Devo salutarlo e fargli la prima domanda."


def make(key: str, models: list[str]):
    # meta: {modello: altri campi dell'elenco}; vieta: l'account non permette i modelli gratuiti che si addestrano; keys: quante volte si è letto /key
    state = {"mode": "ok", "calls": [], "per": {}, "key": key, "logins": {}, "meta": {}, "vieta": False, "keys": 0, "asks": [], "paths": [], "wait": 0,
             "heard": [], "said": [(" Il ciclo cardiaco comincia con la sistole atriale.", 0.01, -0.2)]}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def end_headers(self):  # come i servizi veri: rispondono anche a una pagina di un altro sito
            self.send_header("Access-Control-Allow-Origin", "*")
            super().end_headers()

        def do_OPTIONS(self):
            state["asks"].append(self.headers.get("Access-Control-Request-Headers") or "")
            self.send_response(204)
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "authorization, content-type")
            self.end_headers()

        def _json(self, code, obj, headers=None):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            for k, v in (headers or {}).items():
                self.send_header(k, str(round((time.time() + 2) * 1000)) if v == "tra 2 s" else v)
            self.end_headers()
            self.wfile.write(b)

        def _auth(self):
            if self.headers.get("Authorization") != f"Bearer {state['key']}":
                self._json(401, {"error": {"message": "Invalid API Key", "code": "invalid_api_key"}})
                return False
            return True

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            state["paths"].append(self.path)
            if u.path == "/auth":  # la pagina di OpenRouter: qui lo studente autorizza subito e torna indietro con il codice
                q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                code = f"codice-{len(state['logins']) + 1}"
                state["logins"][code] = q
                self.send_response(302)
                back, mode = q["callback_url"], state["mode"]
                got = {"code": code, **({"state": q["state"]} if "state" in q else {})}  # la guida: «state» torna uguale
                if mode == "rifiuta":  # e non torna se lo studente non dà il permesso
                    got = {"error": "access_denied"}
                if mode in ("senza i miei", "solo codice"):  # i parametri che avevamo messo nell'indirizzo di ritorno spariscono
                    back = back.split("?")[0]
                if mode == "solo codice":
                    got = {"code": code}
                if mode == "gemello":  # per il browser 127.0.0.1 e localhost sono due siti diversi
                    back = back.replace("//127.0.0.1", "//localhost")
                self.send_header("Location", back + ("&" if "?" in back and mode != "?code=" else "?") + urllib.parse.urlencode(got))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if not self._auth():
                return
            if u.path.endswith("/key"):
                state["keys"] += 1
                policy = None if state["vieta"] is None else {"free_model_training_disabled": state["vieta"], "paid_model_training_disabled": True}
                return self._json(200, {"data": {"label": "Viva voce", "data_policy": policy}})
            if self.path.rstrip("/").endswith("/models"):
                if state["mode"] == "elenco rotto":  # una pagina al posto dell'elenco: la rete dell'università che chiede l'accesso
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"<html>Accedi alla rete</html>")
                    return
                self._json(200, {"data": [{"id": m, **state["meta"].get(m, {})} for m in models]})

        def _listen(self, raw):
            """La trascrizione di Groq: un modulo con più campi, tra cui la registrazione."""
            if not self._auth():
                return
            mark, got = self.headers["Content-Type"].split("boundary=")[1].encode(), {}
            for piece in raw.split(b"--" + mark)[1:-1]:
                head, _, value = piece[2:-2].partition(b"\r\n\r\n")
                got[head.split(b'name="')[1].split(b'"')[0].decode()] = (head.decode(), value)
            text = {k: v.decode() for k, (_, v) in got.items() if k != "file"}
            state["heard"].append({**text, "file": got["file"][1], "head": got["file"][0]})
            mode = state["mode"] if state["mode"] != "ok" else state["per"].get(text["model"], "ok")
            if mode in ERR:
                return self._json(*ERR[mode])
            time.sleep(state["wait"])
            said = state["said"]  # (parole, quanto è probabile che lì non parli nessuno, quanto è sicuro)
            return self._json(200, {"text": " ".join(t for t, *_ in said), "language": "Italian",
                                    "segments": [{"text": t, "no_speech_prob": n, "avg_logprob": p} for t, n, p in said]})

        def do_POST(self):
            state["paths"].append(self.path)
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n)
            if state["mode"] == "giù":  # nessuna risposta, come quando cade la rete
                self.close_connection = True
                return
            if self.path.endswith("/audio/transcriptions"):
                return self._listen(raw)
            body = json.loads(raw or b"{}")
            if self.path.endswith("/auth/keys"):
                if state["mode"] in NO_KEY:
                    return self._json(*NO_KEY[state["mode"]])
                q = state["logins"].pop(body.get("code"), None)
                want = base64.urlsafe_b64encode(hashlib.sha256(str(body.get("code_verifier")).encode()).digest()).decode().rstrip("=")
                if not q or q["code_challenge"] != want or q["code_challenge_method"] != "S256":
                    return self._json(403, {"error": {"message": "Invalid code or code_verifier", "code": 403}})
                return self._json(200, {"key": state["key"], "user_id": "u1"})
            if not self._auth():
                return
            msgs, imgs = [dict(m) for m in body.get("messages", [])], []
            for m in msgs:  # testo e immagini nello stesso messaggio, come nelle API vere
                if isinstance(m["content"], list):
                    imgs += [x["image_url"]["url"] for x in m["content"] if x["type"] == "image_url"]
                    m["content"] = "".join(x["text"] for x in m["content"] if x["type"] == "text")
            if not all(base64.b64decode(u.removeprefix("data:image/png;base64,"), validate=True).startswith(b"\x89PNG") for u in imgs):
                return self._json(400, {"error": {"message": "Invalid image", "code": 400}})
            system = "".join(m["content"] for m in msgs if m["role"] == "system")
            text = "\n".join(m["content"] for m in msgs if m["role"] != "system")
            state["calls"].append({"model": body.get("model"), "models": body.get("models"), "provider": body.get("provider"), "json": body.get("response_format"),
                                   "effort": body.get("reasoning_effort"), "reasoning": body.get("reasoning"), "chars": len(system) + len(text), "text": text, "images": len(imgs)})
            # come OpenRouter con «models»: il primo che va risponde
            names = body.get("models") or [body.get("model")]
            modes = [state["mode"] if state["mode"] != "ok" else state["per"].get(m, "ok") for m in names]
            if (body.get("provider") or {}).get("data_collection") == "allow" and not state["vieta"]:
                modes = ["ok" if m == "privacy" else m for m in modes]
            sees = lambda m: "image" in ((state["meta"].get(m) or {}).get("architecture") or {}).get("input_modalities", [])
            if imgs:
                modes = [mode if sees(m) else "cieco" for m, mode in zip(names, modes)]
            k = next((i for i, m in enumerate(modes) if m not in ERR), len(names) - 1)
            mode, model = modes[k], names[k]
            if mode == "nojson" and (body.get("response_format") or body.get("reasoning_effort") or body.get("reasoning")):
                return self._json(400, {"error": {"message": "response_format json_object is not supported by this model"}})
            if mode in ERR:
                return self._json(*ERR[mode])
            time.sleep(state["wait"])
            out = respond(system, text, len(imgs))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()

            def say(**delta):
                self.wfile.write(b"data: " + json.dumps({"model": model, "choices": [{"index": 0, "delta": {"content": "", **delta}}]}).encode() + b"\n\n")
                self.wfile.flush()
            for _ in range(2):
                self.wfile.write(b": OPENROUTER PROCESSING\n\n")
            if mode in ("commenti", "ragiona sempre"):  # vivo ma muto: senza un tempo massimo l'attesa non finirebbe
                try:
                    for _ in range(400):
                        self.wfile.write(b": OPENROUTER PROCESSING\n\n")
                        self.wfile.flush()
                        if mode == "ragiona sempre":
                            say(reasoning=GREZZO)
                        time.sleep(0.1)
                except OSError:
                    state["left"] = state.get("left", 0) + 1  # il programma ha chiuso il collegamento
                return
            if mode == "vuota":
                self.wfile.write(b"data: " + json.dumps({"model": model, "choices": [{"delta": {"content": ""}, "finish_reason": "length"}]}).encode() + b"\n\ndata: [DONE]\n\n")
                return
            if mode == "ragiona":  # il ragionamento a parte, poi la risposta
                for _ in range(5):
                    say(reasoning=GREZZO)
            if mode == "solo chiusura":  # GLM e DeepSeek: niente <think>, solo </think>; dentro c'è anche una bozza
                out = f"{GREZZO}\nDOCENTE: {GREZZO}\n</think>\n{out}"
            if mode == "premessa":
                out = f"{GREZZO}\n\n{out}"
            if mode == "disordinata":  # il JSON su più righe, dentro un riquadro, con una frase dopo
                a, _, b = out.partition("<<<JSON>>>\n")
                out = f"{a}<<<JSON>>>\n```json\n{json.dumps(json.loads(b), indent=6, ensure_ascii=False)}\n```\nSpero vada bene così."
            if mode == "senza segno":
                out = out.replace("<<<JSON>>>\n", "")
            if mode == "sempre grezzo" or (mode == "grezzo" and "[Attenzione:" not in text):
                out = GREZZO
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
