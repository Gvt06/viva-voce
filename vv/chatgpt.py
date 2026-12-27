"""ChatGPT con «Sign in with ChatGPT»: lo studente usa il proprio piano ChatGPT, con il flusso ufficiale di OpenAI per le
app open source e locali (registrazione dinamica, PKCE, ritorno su 127.0.0.1). Vedi PIANO.md, «Versione 1.5.0».

- L'accesso si fa nel browser, sulle pagine di OpenAI: Viva voce non vede mai la password.
- I token restano su questo computer, in ~/VivaVoce/chatgpt/accesso.json (solo il proprietario può leggerlo):
  mai in dati.json, nei backup, nel registro o nella pagina.
- Le richieste vanno a https://api.openai.com/v1/responses con store=false e stream=true, come chiede la guida.
"""
import base64
import hashlib
import hmac
import html
import http.client
import http.server
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from .ai import AIError, _test_base, lines
from .nome import NOME

AUTH = _test_base("VIVAVOCE_CHATGPT_AUTH", "https://auth.openai.com")
API = _test_base("VIVAVOCE_CHATGPT_API", "https://api.openai.com/v1")
ISSUERS = {"https://auth.openai.com", AUTH}  # nei collaudi l'emittente è il finto locale
SCOPE = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
PLAN_SCOPE = "chatgpt.tokens.use.direct"
PORTS = (1455, 1457, 0)  # 1455 come nella guida; se è occupata (per esempio da Codex) un'altra: cambia solo la porta
USAGE_PAGE = "https://chatgpt.com/settings/usage"
LOGIN_WAIT = 600  # secondi per completare l'accesso nel browser
SHA256_INFO = bytes.fromhex("3031300d060960864801650304020105000420")  # DigestInfo di SHA-256 (PKCS#1 v1.5)

# prova vera con un account gratuito: allo scambio del codice OpenAI risponde invalid_grant
# (il piano nelle altre app richiede Plus o Pro, help.openai.com/articles/20001542)
FREE_MSG = "ChatGPT non ha autorizzato l'uso del tuo piano. Di solito succede con un account gratuito: serve ChatGPT Plus o Pro."
# Errori della guida «errors-and-recovery» → errori di Viva voce
PLAN_ERRORS = {
    "subscription_sharing_usage_limit_exceeded": ("usage_limit", "Hai raggiunto il limite d'uso del tuo piano ChatGPT per ora. "
                                                                 "Puoi controllarlo in «Gestisci l'uso»."),
    "subscription_sharing_user_not_eligible": ("not_eligible", FREE_MSG),
    "subscription_sharing_invalid_user": ("not_logged_in", "L'accesso a ChatGPT è scaduto: premi «Continue with ChatGPT»."),
    "subscription_sharing_usage_unavailable": ("upstream", "Il piano ChatGPT non è disponibile ora: riprova tra poco."),
    "subscription_sharing_user_unavailable": ("upstream", "Il piano ChatGPT non è disponibile ora: riprova tra poco."),
    "subscription_sharing_unsupported_capability": ("upstream", "ChatGPT non accetta questa richiesta."),
    "subscription_sharing_route_not_supported": ("upstream", "ChatGPT non accetta questa richiesta."),
}
REFRESH_DEAD = {"invalid_grant", "invalid_refresh_token", "token_expired", "refresh_token_expired",
                "refresh_token_invalidated", "refresh_token_reused"}


class _LoopbackServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = False  # su Windows il riuso farebbe condividere la porta con un altro programma
    daemon_threads = True


def _b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def rs256_ok(signing_input: bytes, sig: bytes, n: int, e: int) -> bool:
    """Firma RS256 (PKCS#1 v1.5 con SHA-256) controllata con la sola libreria standard."""
    k = (n.bit_length() + 7) // 8
    if len(sig) != k or int.from_bytes(sig, "big") >= n:
        return False
    em = pow(int.from_bytes(sig, "big"), e, n).to_bytes(k, "big")
    t = SHA256_INFO + hashlib.sha256(signing_input).digest()
    return hmac.compare_digest(em, b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_open = urllib.request.build_opener(_NoRedirect).open


def _post_form(url: str, form: dict, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(), method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    try:
        with _open(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            d = {}
        code = d.get("error") if isinstance(d.get("error"), str) else (d.get("error") or {}).get("code")
        raise AIError("auth_" + str(code or e.code), f"OpenAI ha rifiutato l'accesso ({code or e.code}).") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise AIError("upstream", f"Non riesco a raggiungere OpenAI: {getattr(e, 'reason', e)}") from None


def _get_json(url: str, token: str = "", timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    with _open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


class ChatGPT:
    name = "chatgpt"
    label = "ChatGPT"
    vision = True

    def __init__(self, root: Path, settings: dict):
        self.dir = root / "chatgpt"
        self.file = self.dir / "accesso.json"
        self.settings = settings
        self.lock = threading.Lock()  # ogni scrittura dei token, uno alla volta: il token di rinnovo cambia a ogni uso
        self._login_lock = threading.RLock()
        self.login = {"status": "idle", "error": "", "url": ""}
        self._login_srv = None
        self._attempt = None
        self._models: list[str] | None = None
        self._disc: dict | None = None

    # ---------------------------------------------------------------- archivio locale dei token
    def _read(self) -> dict:
        try:
            return json.loads(self.file.read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def _write(self, data: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / f".accesso-{secrets.token_hex(4)}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # solo il proprietario
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f)
            for i in range(20):
                try:
                    os.replace(tmp, self.file)
                    return
                except PermissionError:
                    time.sleep(0.05 * (i + 1))
            os.replace(tmp, self.file)
        finally:
            tmp.unlink(missing_ok=True)

    def host_id(self) -> str:
        """Identificativo anonimo e stabile di questo computer (urn:uuid): non è una credenziale e non dice chi sei."""
        p = self.dir / "computer.txt"
        try:
            v = p.read_text("utf-8").strip()
            if v.startswith("urn:uuid:"):
                return v
        except OSError:
            pass
        v = f"urn:uuid:{uuid.uuid4()}"
        self.dir.mkdir(parents=True, exist_ok=True)
        p.write_text(v, "utf-8")
        return v

    # ---------------------------------------------------------------- stato
    def secrets(self) -> list[str]:
        """Quello che non deve comparire in una segnalazione (vv/segnala.py)."""
        return [str(v) for k, v in self._read().items() if k.endswith("_token") or k == "email"]

    def ready(self) -> bool:
        return bool(self._read().get("refresh_token"))

    def status(self, refresh: bool = False) -> dict:
        d = self._read()
        st = {"name": self.name, "label": self.label, "installed": True, "ready": bool(d.get("refresh_token")),
              "login": self.login["status"], "loginError": self.login["error"], "loginCode": self.login.get("code", ""), "usagePage": USAGE_PAGE,
              "account": d.get("email", ""), "firstUse": bool(d.get("refresh_token")) and not d.get("seen"),
              "loginUrl": self.login.get("url", "")}
        st["detail"] = (f"Collegato come {d['email']}." if d.get("email") else "Collegato al tuo account ChatGPT.") if st["ready"] \
            else "Non collegato: premi «Continue with ChatGPT» e accedi nel browser."
        return st

    def test(self) -> dict:
        """«Prova collegamento»: rinnova il token e legge i modelli, senza domande all'AI."""
        st = self.status()
        if st["ready"]:
            try:
                self._models = None
                st["detail"] += f" Modello: {self.model_for('default')}."
            except AIError as e:
                st["ready"], st["detail"] = False, e.message  # il risultato della prova, non lo stato del collegamento
        return st

    def seen(self) -> None:
        """Lo studente ha letto l'avviso «Stai usando il tuo piano ChatGPT»."""
        with self.lock:
            d = self._read()
            if d:
                self._write({**d, "seen": True})

    # ---------------------------------------------------------------- accesso
    def discovery(self) -> dict:
        if self._disc is None:
            try:
                d = _get_json(f"{AUTH}/.well-known/openid-configuration")
            except Exception as e:
                raise AIError("upstream", f"Non riesco a raggiungere OpenAI: {e}") from None
            # il codice, il token di rinnovo e le chiavi di firma vanno solo all'host di accesso di OpenAI
            self._disc = {k: v for k, v in d.items() if k not in ("token_endpoint", "jwks_uri", "revocation_endpoint")
                          or (isinstance(v, str) and v.startswith(AUTH + "/"))}
        return self._disc

    def start_login(self, open_url) -> str:
        """Prepara un tentativo (state, nonce, PKCE), apre la pagina di OpenAI e aspetta il ritorno su 127.0.0.1."""
        with self._login_lock:
            url = self._start_login()
        open_url(url)
        return url

    def _start_login(self) -> str:
        self.stop_login()
        saved = self._read()
        verifier, state, nonce = secrets.token_urlsafe(64), secrets.token_urlsafe(24), secrets.token_urlsafe(24)
        attempt = {"state": state, "nonce": nonce, "verifier": verifier, "client": saved.get("client_id", ""), "done": False}
        srv = None
        for port in PORTS:
            try:
                srv = _LoopbackServer(("127.0.0.1", port), self._handler(attempt))
                break
            except OSError:
                continue
        if srv is None:
            raise AIError("upstream", "Non riesco ad aprire la porta locale per l'accesso a ChatGPT.")
        attempt["redirect"] = f"http://127.0.0.1:{srv.server_address[1]}/auth/callback"
        q = {"response_type": "code", "client_id": attempt["client"] or "dynamic_agent_client", "redirect_uri": attempt["redirect"],
             "scope": SCOPE, "resource": API, "state": state, "nonce": nonce, "code_challenge_method": "S256",
             "code_challenge": _b64url(hashlib.sha256(verifier.encode()).digest()), "ext_agent_host_id": self.host_id()}
        if not attempt["client"]:
            q["agent_name_hint"] = NOME
        url = f"{AUTH}/api/accounts/authorize?" + urllib.parse.urlencode(q)
        self._login_srv, self._attempt = srv, attempt
        self.login = {"status": "waiting", "error": "", "url": url}
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        t = threading.Timer(LOGIN_WAIT, lambda: self.stop_login(srv, "Tempo scaduto: premi di nuovo «Continue with ChatGPT»."))
        t.daemon = True
        t.start()
        return url

    def stop_login(self, srv=None, error: str = "") -> None:
        with self._login_lock:
            cur = self._login_srv
            if cur is None or (srv is not None and srv is not cur):
                return
            self._login_srv = self._attempt = None
            threading.Thread(target=lambda: (cur.shutdown(), cur.server_close()), daemon=True).start()
            if self.login["status"] == "waiting":
                self.login = {"status": "error" if error else "idle", "error": error, "url": ""}

    def _handler(self, attempt: dict):
        owner = self

        class Callback(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):  # mai nel registro: l'indirizzo contiene il codice d'accesso
                pass

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                if u.path == "/auth/fatto" and attempt.get("page"):
                    self._page(*attempt["page"])
                    owner.stop_login(self.server)
                    return
                if u.path != "/auth/callback" or attempt["done"]:
                    self.send_error(404)
                    return
                q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                if not hmac.compare_digest(q.get("state", "").encode(), attempt["state"].encode()):
                    self.send_error(400)  # non è il ritorno del nostro tentativo: lo ignoro e continuo ad aspettare
                    return
                with owner._login_lock:
                    if attempt["done"]:
                        self.send_error(404)
                        return
                    attempt["done"] = True
                code = ""
                try:
                    owner._finish(attempt, q)
                    ok, msg = True, f"Fatto: ChatGPT è collegato. Torna su {NOME}, puoi chiudere questa pagina."
                except AIError as e:
                    ok, msg, code = False, e.message, e.code
                except Exception:  # risposta imprevista: nessun dettaglio, potrebbe contenere dati dell'accesso
                    ok, msg = False, "Risposta di accesso non valida: riprova."
                with owner._login_lock:
                    if owner._attempt is attempt:
                        owner.login = {"status": "done" if ok else "error", "error": "" if ok else msg, "code": code, "url": ""}
                # il codice d'accesso esce dalla barra dell'indirizzo con un reindirizzamento, senza script (CSP intatta)
                attempt["page"] = (ok, msg)
                self.send_response(303)
                self.send_header("Location", "/auth/fatto")
                self._safe_headers()
                self.end_headers()
                t = threading.Timer(30, lambda: owner.stop_login(self.server))  # se il browser non segue il reindirizzamento
                t.daemon = True
                t.start()

            def _safe_headers(self):
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Length", "0")

            def _page(self, ok: bool, msg: str):
                body = (f"<!DOCTYPE html><meta charset='utf-8'><title>{NOME}</title><body style='font:18px system-ui;"
                        f"margin:3em auto;max-width:34em'><h1>{'Collegato' if ok else 'Non collegato'}</h1><p>{html.escape(msg)}</p>").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        return Callback

    def _finish(self, attempt: dict, q: dict) -> None:
        if q.get("error"):
            raise AIError("auth_denied", "Accesso annullato: ChatGPT non è stato collegato.")
        client, issued = attempt["client"], q.get("client_id", "")
        if client and issued and issued != client:
            raise AIError("auth_client", "OpenAI ha risposto con un'app diversa: accesso rifiutato per sicurezza.")
        client = client or issued
        if not client or client == "dynamic_agent_client" or not q.get("code"):
            raise AIError("auth_client", f"OpenAI non ha registrato {NOME}: riprova.")
        try:
            tok = _post_form(self.discovery().get("token_endpoint") or f"{AUTH}/api/accounts/oauth/token", {
                "grant_type": "authorization_code", "client_id": client, "code": q["code"], "code_verifier": attempt["verifier"],
                "redirect_uri": attempt["redirect"], "resource": API})
        except AIError as e:
            if e.code != "auth_invalid_grant":
                raise
            # account senza Plus o Pro: tengo solo l'app registrata, così il prossimo tentativo non ne crea un'altra
            with self.lock:
                d = self._read()
                if self._attempt is attempt and not d.get("client_id"):
                    self._write({**d, "client_id": client})
            raise AIError("not_eligible", FREE_MSG) from None
        if PLAN_SCOPE not in str(tok.get("scope", "")).split():
            raise AIError("not_eligible", f"Non hai concesso l'uso del piano ChatGPT: {NOME} non può usarlo. "
                                          "Riprova e conferma, oppure usa un'altra AI.")
        claims = self._check_id_token(tok.get("id_token", ""), client, attempt["nonce"])
        self._models = None
        # un solo account alla volta: i token nuovi sostituiscono i vecchi, mai mescolati
        with self.lock:
            if self._attempt is not attempt:  # nel frattempo è partito un altro accesso, o lo studente è uscito
                raise AIError("auth_stale", "Questo accesso è stato sostituito da uno più recente.")
            self._write({"client_id": client, "sub": claims["sub"], "email": str(claims.get("email") or "")[:120],
                         "access_token": tok.get("access_token", ""), "refresh_token": tok.get("refresh_token", ""),
                         "expires_at": time.time() + int(tok.get("expires_in") or 3600), "seen": False})

    def _check_id_token(self, idt: str, client: str, nonce: str) -> dict:
        """Firma (JWKS di OpenAI), emittente, destinatario, scadenza e nonce, come chiede la guida."""
        bad = AIError("auth_token", "Risposta di accesso non valida: riprova.")
        try:
            h64, p64, s64 = idt.split(".")
            head, claims = json.loads(_unb64(h64)), json.loads(_unb64(p64))
        except ValueError:
            raise bad from None
        if not isinstance(head, dict) or not isinstance(claims, dict) or head.get("alg") != "RS256":
            raise bad
        try:
            keys = _get_json(self.discovery().get("jwks_uri") or f"{AUTH}/.well-known/jwks.json").get("keys", [])
        except Exception:
            raise AIError("upstream", "Non riesco a controllare l'accesso con OpenAI: riprova.") from None
        key = next((k for k in keys if k.get("kid") == head.get("kid") and k.get("kty") == "RSA"), None)
        if not key or not rs256_ok(f"{h64}.{p64}".encode(), _unb64(s64), int.from_bytes(_unb64(key["n"]), "big"),
                                   int.from_bytes(_unb64(key["e"]), "big")):
            raise bad
        aud = claims.get("aud")
        if claims.get("iss") not in ISSUERS or (client not in aud if isinstance(aud, list) else aud != client) \
                or float(claims.get("exp") or 0) < time.time() - 60 or not hmac.compare_digest(str(claims.get("nonce") or ""), nonce) \
                or not claims.get("sub"):
            raise bad
        return claims

    def logout(self) -> None:
        self.stop_login()
        with self.lock:
            d = self._read()
            self._write({k: d[k] for k in ("client_id",) if k in d})  # il client registrato resta: al prossimo accesso si riusa
            self._models = None
        if d.get("refresh_token"):
            try:
                ep = self.discovery().get("revocation_endpoint")
                if ep:
                    _post_form(ep, {"token": d["refresh_token"], "token_type_hint": "refresh_token", "client_id": d.get("client_id", "")})
            except Exception:
                pass  # già cancellati qui; senza rete la revoca non arriva, e il token scade da solo

    # ---------------------------------------------------------------- token di accesso
    def token(self) -> str:
        with self.lock:
            d = self._read()
            if not d.get("refresh_token"):
                raise AIError("not_logged_in", "ChatGPT non è collegato: premi «Continue with ChatGPT».")
            if d.get("access_token") and d.get("expires_at", 0) > time.time() + 60:
                return d["access_token"]
            try:
                tok = _post_form(self.discovery().get("token_endpoint") or f"{AUTH}/api/accounts/oauth/token", {
                    "grant_type": "refresh_token", "client_id": d["client_id"], "refresh_token": d["refresh_token"], "resource": API})
            except AIError as e:
                if e.code.removeprefix("auth_") in REFRESH_DEAD:
                    self._write({"client_id": d["client_id"]})
                    raise AIError("not_logged_in", "L'accesso a ChatGPT è scaduto: premi «Continue with ChatGPT».") from None
                raise
            d.update(access_token=tok.get("access_token", ""), refresh_token=tok.get("refresh_token") or d["refresh_token"],
                     expires_at=time.time() + int(tok.get("expires_in") or 3600))
            self._write(d)
            return d["access_token"]

    def _expire_if(self, err: AIError) -> AIError:
        """Accesso revocato da ChatGPT con il token ancora valido: il prossimo uso rinnova, e se il rinnovo è rifiutato si riaccede."""
        if err.code == "not_logged_in":
            with self.lock:
                d = self._read()
                if d.get("refresh_token"):
                    self._write({**d, "expires_at": 0})
        return err

    # ---------------------------------------------------------------- modelli e richieste
    def models(self) -> list[str]:
        if self._models is None:
            try:
                data = _get_json(f"{API}/models", self.token())
            except urllib.error.HTTPError as e:
                raise self._expire_if(_plan_error(e)) from None
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, http.client.HTTPException) as e:
                raise AIError("upstream", f"Non riesco a raggiungere ChatGPT: {getattr(e, 'reason', e)}") from None
            self._models = [m["id"] for m in data.get("data", []) if isinstance(m, dict) and m.get("id") and m.get("visibility", "list") == "list"]
        return self._models

    def model_for(self, tier: str) -> str:
        pref = self.settings.get("chatgptQuickModel" if tier == "quick" else "chatgptModel")
        names = self.models()
        if pref and pref in names:
            return pref
        if not names:
            raise AIError("not_eligible", "Il tuo piano ChatGPT non offre modelli da usare in altre app.")
        if tier == "quick":
            return next((n for n in names if "mini" in n), names[0])
        return next((n for n in names if "mini" not in n), names[0])

    def complete(self, system: str, messages: list[dict], tier: str = "default", images: list[Path] | None = None,
                 want_json: bool = False, on_text=None, cancel: threading.Event | None = None, timeout: int = 300) -> str:
        inp = []
        for i, m in enumerate(messages):
            mine = m["role"] == "assistant"
            content = [{"type": "output_text" if mine else "input_text", "text": m["content"]}]
            if i == len(messages) - 1 and not mine:
                content += [{"type": "input_image", "image_url": "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()}
                            for p in images or []]
            inp.append({"type": "message", "role": "assistant" if mine else "user", "content": content})
        instr = system + ("\n\nRispondi solo con il JSON richiesto, senza testo prima o dopo." if want_json else "")
        body = {"model": self.model_for(tier), "instructions": instr, "input": inp, "store": False, "stream": True}
        req = urllib.request.Request(f"{API}/responses", data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.token()}",
                                              "Accept": "text/event-stream"})
        try:
            res = _open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise self._expire_if(_plan_error(e)) from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise AIError("upstream", f"Non riesco a raggiungere ChatGPT: {getattr(e, 'reason', e)}") from None
        acc, done, end = "", False, time.time() + timeout
        try:
            for raw in lines(res, cancel, lambda: end):
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                try:
                    ev = json.loads(line[5:].strip())
                except ValueError:
                    continue
                t = ev.get("type", "")
                if t == "response.output_text.delta":
                    acc += str(ev.get("delta") or "")
                    if on_text:
                        on_text(acc)
                elif t == "response.completed":
                    done = True
                    break
                elif t in ("response.failed", "response.incomplete", "error"):
                    err = (ev.get("response") or {}).get("error") or ev.get("error") or ev
                    raise _plan_code(str(err.get("code") or ""), str(err.get("message") or ""))
        except TimeoutError:
            raise AIError("timeout", "ChatGPT non risponde in tempo.") from None
        except (OSError, http.client.HTTPException) as e:
            raise AIError("upstream", f"ChatGPT si è interrotto a metà risposta: {getattr(e, 'reason', e)}") from None
        if not done or not acc.strip():  # la guida: è un successo solo con response.completed
            raise AIError("upstream", "ChatGPT non ha completato la risposta: riprovo.")
        return acc


def _plan_code(code: str, msg: str) -> AIError:
    if code in PLAN_ERRORS:
        c, m = PLAN_ERRORS[code]
        return AIError(c, m)
    return AIError("upstream", ("ChatGPT non ha dato risposta. " + re.sub(r"\s+", " ", msg)[:160]).strip())


def _plan_error(e: urllib.error.HTTPError) -> AIError:
    try:
        d = json.loads(e.read().decode("utf-8", "replace"))
    except Exception:
        d = {}
    err = d.get("error") if isinstance(d.get("error"), dict) else {}
    if err.get("code"):
        return _plan_code(str(err["code"]), str(err.get("message") or ""))
    if e.code == 401:
        return AIError("not_logged_in", "L'accesso a ChatGPT è scaduto: premi «Continue with ChatGPT».")
    if e.code == 429:
        return AIError("usage_limit", PLAN_ERRORS["subscription_sharing_usage_limit_exceeded"][1])
    return AIError("upstream", f"ChatGPT non risponde ({e.code}).")
