"""AI con una chiave gratuita: Gemini (Google AI Studio), Groq, OpenRouter.

Sul livello gratuito ogni modello ha i suoi limiti e i suoi server: se uno è pieno, lento o non esiste più si prova subito
il successivo, con la stessa chiave. Quello che non va resta in fondo alla fila per un po'. Se tutti chiedono una pausa
breve si aspetta, una volta sola. Fonti verificate il 24 dicembre 2026: PIANO.md, «Versione 1.6.0».
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .ai import AIError, _test_base, pause

DAY = re.compile(r"per[ _-]?day|\bdaily\b|\(rpd\)|\(tpd\)|limit: 0\b")
LONG = re.compile(r"request too large|reduce your message size|reduce the length|context[ _]length|maximum context|too many tokens")


def _wait(raw: str, headers) -> float:
    """Quanti secondi chiede di aspettare: intestazione Retry-After, retryDelay di Google, «try again in 1m20.5s» di Groq."""
    try:
        return max(0.0, float((headers or {}).get("Retry-After") or ""))
    except ValueError:
        pass
    m = re.search(r'"retryDelay":\s*"([\d.]+)s"', raw)
    if m:
        return float(m.group(1))
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)(ms|s))?", raw)
    if m and any(m.groups()):
        h, mi, s, unit = m.groups()
        return int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0) / (1000 if unit == "ms" else 1)
    return 0.0


class FreeAI:
    """Una AI gratuita con la sua chiave. Le sottoclassi dicono in che ordine provare i modelli (rank) e come chiedere (ask)."""
    name = label = key_setting = page = ""
    vision = False
    TRIES = 6                               # modelli provati per una risposta
    SILENCE = {"quick": 25, "default": 100}  # secondi senza una parola prima di cambiare modello
    SPEND = {"quick": 35, "default": 160}    # secondi oltre i quali non si provano altri modelli
    PATIENCE = {"quick": 12, "default": 65}  # la pausa più lunga che si aspetta, se la chiedono tutti
    ROLLING = False                          # il limite giornaliero si libera poco per volta, non a un'ora fissa

    def __init__(self, settings: dict):
        self.settings = settings
        self.last = ""                      # il modello che ha dato l'ultima risposta
        self._rest: dict[str, float] = {}   # modelli in fondo alla fila, fino a quando
        self._models: list | None = None
        self._models_key = ""

    def key(self) -> str:
        return (self.settings.get(self.key_setting) or "").strip()

    # ---------------------------------------------------------------- rete
    def _open(self, req: urllib.request.Request, timeout: float):
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            try:
                raw = e.read(20000).decode("utf-8", "replace")
            except OSError:
                raw = ""
            raise self.error(e.code, raw, e.headers) from None
        except TimeoutError:
            raise AIError("timeout", f"{self.label} non risponde in tempo.") from None
        except (OSError, http.client.HTTPException) as e:  # URLError è un OSError
            why = getattr(e, "reason", e)
            if isinstance(why, TimeoutError):
                raise AIError("timeout", f"{self.label} non risponde in tempo.") from None
            raise AIError("offline", f"Non riesco a raggiungere {self.label}: {why}") from None

    def _events(self, res, cancel):
        """Gli eventi JSON di una risposta in streaming."""
        try:
            for raw in res:
                if cancel and cancel.is_set():
                    raise AIError("cancelled", "Annullato.")
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                try:
                    yield json.loads(data)
                except ValueError:
                    continue
        except TimeoutError:
            raise AIError("timeout", f"{self.label} si è fermato a metà risposta.") from None
        except (OSError, http.client.HTTPException) as e:
            raise AIError("upstream", f"{self.label} ha interrotto la risposta: {e}") from None
        finally:
            try:
                res.close()
            except OSError:
                pass

    def error(self, code: int, raw: str, headers=None) -> AIError:
        try:
            d = json.loads(raw)
            d = d[0] if isinstance(d, list) and d else d
            err = d.get("error") if isinstance(d.get("error"), dict) else d
            msg = str(err.get("message") or "")
        except (ValueError, AttributeError):
            msg = ""
        low = raw.lower()
        if code == 413 or LONG.search(low):
            return AIError("too_large", f"Testo troppo lungo per {self.label}.")
        if code == 429 or "resource_exhausted" in low or "rate_limit" in low:
            return AIError("rate_limited", f"Limite gratuito di {self.label} raggiunto.", wait=_wait(raw, headers), day=bool(DAY.search(low)),
                           account="free-models-per-" in low)
        if code == 402:
            return AIError("rate_limited", f"{self.label}: questo modello non è gratuito ora.", day=True)
        if code == 401 or (code in (400, 403) and ("api key" in low or "api_key" in low or "unauthenticated" in low or "permission_denied" in low)):
            return AIError("bad_key", f"La chiave di {self.label} non è valida o non è abilitata.")
        if code in (403, 404):
            return AIError("bad_model", f"Modello non disponibile su {self.label}.")
        if code in (408, 500, 502, 503, 504, 529):
            return AIError("upstream", f"{self.label} è sovraccarico.", wait=3)
        return AIError("upstream", f"Errore di {self.label} ({code}): {msg[:200]}".rstrip(": "))

    # ---------------------------------------------------------------- modelli
    def _fetch_models(self) -> list:
        raise NotImplementedError

    def models(self, refresh: bool = False) -> list:
        if self._models is None or refresh or self._models_key != self.key():
            try:
                names = self._fetch_models()
            except (OSError, http.client.HTTPException, ValueError):  # elenco interrotto, o una pagina della rete al suo posto
                raise AIError("upstream", f"{self.label} non dà l'elenco dei modelli: controlla la connessione e riprova.") from None
            if self._models_key != self.key():
                self._rest.clear()
            self._models, self._models_key = names, self.key()
        return self._models

    def rank(self, tier: str) -> list[str]:
        """I modelli adatti, dal preferito in giù."""
        raise NotImplementedError

    def order(self, tier: str) -> list[str]:
        names = self.rank(tier)
        pref = self.settings.get(f"{self.name}{'Quick' if tier == 'quick' else ''}Model")
        if pref:
            names = [pref] + [n for n in names if n != pref]
        if not names:
            raise AIError("bad_key", f"Nessun modello gratuito disponibile su {self.label} con questa chiave.")
        now = time.time()
        return sorted(names, key=lambda n: self._rest.get(n, 0) > now)  # quelli in pausa in fondo, nello stesso ordine

    def model_for(self, tier: str) -> str:
        return self.order(tier)[0]

    def status(self, refresh: bool = False) -> dict:
        k = self.key()
        st = {"name": self.name, "label": self.label, "installed": True, "ready": False, "detail": "", "keySet": bool(k), "keyHint": "…" + k[-4:] if k else ""}
        if not self.key():
            st["detail"] = "Nessuna chiave: prendine una gratis e incollala qui."
            return st
        try:
            self.models(refresh)
            q, d = self.rank("quick"), self.rank("default")
            if not (q and d):
                raise AIError("bad_key", f"Nessun modello gratuito disponibile su {self.label} con questa chiave.")
            st["ready"] = True
            more = len({*q[:self.TRIES], *d[:self.TRIES]} - {q[0], d[0]})
            st["detail"] = (f"Chiave valida. Modelli: {q[0]} per le domande, {d[0]} per analisi e voto."
                            + (f" Se sono pieni passa da solo {'a un altro' if more == 1 else f'ad altri {more}'}." if more else ""))
        except AIError as e:
            st["detail"] = e.message
        return st

    # ---------------------------------------------------------------- risposta
    def ask(self, model: str, system: str, messages: list[dict], tier: str, images: list[Path], want_json: bool, on_text, cancel, timeout: float) -> str:
        raise NotImplementedError

    def complete(self, system: str, messages: list[dict], tier: str = "default", images: list[Path] | None = None,
                 want_json: bool = False, on_text=None, cancel: threading.Event | None = None, timeout: float = 0, patient: bool = True) -> str:
        """patient=False: se nessun modello risponde non aspetta, perché c'è un'altra AI pronta."""
        if not self.key():
            raise AIError("not_configured", f"Manca la chiave di {self.label}.")
        t0, errs = time.time(), {}
        for turn in (1, 2) if patient else (2,):
            for model in self.order(tier)[:self.TRIES]:
                if errs and time.time() - t0 > self.SPEND[tier]:
                    break
                try:
                    out = self.ask(model, system, messages, tier, images or [], want_json, on_text, cancel, timeout or self.SILENCE[tier])
                    for n in model.split():
                        self._rest.pop(n, None)
                    self.last = self.last_used or model
                    return out
                except AIError as e:
                    if e.code in ("cancelled", "bad_key", "refused", "too_large", "offline") or e.account:
                        raise self._say(e) from None
                    errs[model] = e
                    rest = 86400 if e.code == "bad_model" else (self.ROLLING and e.wait or self.day_left()) if e.day else max(e.wait, 45)
                    for n in model.split():  # OpenRouter: un gruppo di modelli
                        self._rest[n] = time.time() + rest
            waits = [e.wait for e in errs.values() if e.wait and not e.day]
            if turn == 2 or not waits or min(waits) > self.PATIENCE[tier] or time.time() - t0 + min(waits) > self.SPEND[tier]:
                break
            pause(min(waits) + 0.5, cancel)  # un modello si libera tra poco: aspetto quello, una volta sola
        raise self._tired(errs)

    last_used = ""  # il modello che dice di aver risposto (OpenRouter sceglie da solo tra quelli proposti)

    def day_left(self) -> float:
        """Secondi al rinnovo dei limiti giornalieri (Gemini: mezzanotte della California, verso le 9 italiane)."""
        return (8 * 3600 - time.time() % 86400) % 86400 + 60

    def _say(self, e: AIError) -> AIError:
        if e.account:  # il limite è di tutta la chiave, non di un modello
            e.message = (f"Per oggi le domande gratuite di {self.label} sono finite." if e.day else f"{self.label} chiede una pausa: riprova tra un minuto.")
        return e

    def _tired(self, errs: dict) -> AIError:
        """Nessun modello ha risposto: il motivo, in parole semplici."""
        es = list(errs.values())
        first, n = es[0], len(es)
        tried = f" (provati {n} modelli)" if n > 1 else ""
        if all(e.day for e in es):
            wait = min(e.wait for e in es) if self.ROLLING else 0
            when = f"riprova tra {max(1, round(wait / 60))} minuti" if 0 < wait < 7200 else "tornano domani"
            return AIError("rate_limited", f"Per oggi le domande gratuite di {self.label} sono finite: {when}.", day=True)
        if all(e.code == "bad_model" for e in es):
            return first
        busy = [e for e in es if e.code in ("upstream", "timeout")]
        if busy:
            plain = all("sovraccarico" in e.message or e.code == "timeout" for e in busy)
            return AIError("upstream", f"I server gratuiti di {self.label} sono pieni{tried}: riprova tra un minuto." if plain else busy[0].message + tried, wait=3)
        wait = min((e.wait for e in es if e.wait), default=60)
        return AIError("rate_limited", f"{self.label} chiede una pausa{tried}: riprova tra {'un minuto' if wait <= 60 else f'{round(wait / 60)} minuti'}.", wait=wait)


# =====================================================================  Gemini
class Gemini(FreeAI):
    name, label, key_setting, vision = "gemini", "Gemini", "geminiKey", True
    page = "https://aistudio.google.com/apikey"
    BAD = re.compile(r"(image|tts|audio|live|embedding|vision|learnlm|aqa|gemma|robotics|computer|\bexp\b|thinking-exp|latest|omni)", re.I)

    def __init__(self, settings: dict):
        super().__init__(settings)
        self.base = _test_base("VIVAVOCE_GEMINI_BASE", "https://generativelanguage.googleapis.com")

    def _req(self, path: str, body: dict | None = None, timeout: float = 30):
        return self._open(urllib.request.Request(f"{self.base}/v1beta/{path}", data=json.dumps(body).encode() if body is not None else None,
                                                 method="POST" if body is not None else "GET",
                                                 headers={"Content-Type": "application/json", "x-goog-api-key": self.key()}), timeout)

    def _fetch_models(self) -> list:
        with self._req("models?pageSize=200") as res:
            data = json.loads(res.read().decode("utf-8"))
        return [m["name"].split("/", 1)[-1] for m in data.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]

    def rank(self, tier: str) -> list[str]:
        """Per le domande prima i Flash-Lite (veloci, limiti più alti), per analisi e voto prima i Flash; i più recenti davanti."""
        def version(n):
            m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
            return float(m.group(1)) if m else 0.0
        best: dict[str, str] = {}
        for n in sorted((n for n in self.models() if n.startswith("gemini") and not self.BAD.search(n)), key=len):
            # versioni datate e numerate dello stesso modello hanno lo stesso limite: ne basta una
            best.setdefault(re.sub(r"(-\d{3}|-\d{2}-\d{2,4})+$", "", n), n)
        lite = tier == "quick"
        return sorted(best.values(), key=lambda n: ("flash" in n, ("lite" in n) == lite, "preview" not in n, version(n), -len(n)), reverse=True)

    def ask(self, model, system, messages, tier, images, want_json, on_text, cancel, timeout) -> str:
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in messages]
        for p in images:
            mt = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            contents[-1]["parts"].append({"inline_data": {"mime_type": mt, "data": base64.b64encode(p.read_bytes()).decode()}})
        gen = {"temperature": 0.5, "maxOutputTokens": 16384, **({"responseMimeType": "application/json"} if want_json else {})}
        res = self._req(f"models/{urllib.parse.quote(model)}:streamGenerateContent?alt=sse",
                        {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gen}, timeout)
        acc = finish = ""
        for ev in self._events(res, cancel):
            if ev.get("error"):  # la risposta era già cominciata
                raise self.error(int((ev["error"] or {}).get("code") or 500), json.dumps(ev))
            for c in ev.get("candidates", []):
                for part in (c.get("content") or {}).get("parts", []):
                    if part.get("text") and not part.get("thought"):
                        acc += part["text"]
                finish = c.get("finishReason") or finish
            if (ev.get("promptFeedback") or {}).get("blockReason"):
                raise AIError("refused", "Gemini ha bloccato la richiesta.")
            if on_text and acc:
                on_text(acc)
        if not acc.strip():
            if finish in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "RECITATION"):
                raise AIError("refused", "Gemini ha bloccato la risposta.")
            raise AIError("upstream", "Gemini non ha dato risposta.")
        return acc


# =====================================================================  Groq e OpenRouter (API compatibile OpenAI)
class Compat(FreeAI):
    """Fornitori con API compatibile OpenAI. Gli indirizzi sono fissi qui, mai dal client."""
    prefer: tuple = ()
    BAD = re.compile(r"(whisper|tts|guard|embed|audio|image|vision|orpheus|playai|compound|rerank|tool|coder|\bcode|decider|tiny|nano|math)", re.I)

    def _req(self, path: str, body: dict | None = None, timeout: float = 30):
        return self._open(urllib.request.Request(f"{self.base}/{path}", data=json.dumps(body).encode() if body is not None else None,
                                                 method="POST" if body is not None else "GET",
                                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key()}",
                                                          "User-Agent": "VivaVoce", "X-Title": "Viva voce"}), timeout)

    def _fetch_models(self) -> list:
        with self._req("models") as res:
            data = json.loads(res.read().decode("utf-8"))
        return [m["id"] for m in data.get("data", []) if isinstance(m, dict) and m.get("id") and m.get("active") is not False and not self.BAD.search(m["id"])]

    def rank(self, tier: str) -> list[str]:
        def place(n):
            return next((i for i, want in enumerate(self.prefer) if want in n), len(self.prefer))
        return sorted(self.models(), key=place)

    def extra(self, model: str, tier: str) -> dict:
        return {}

    def ask(self, model, system, messages, tier, images, want_json, on_text, cancel, timeout) -> str:
        # chi non legge le immagini lavora sul testo (descrizioni e didascalie): meglio che fermarsi
        body = {"model": model, "messages": [{"role": "system", "content": system}] + [{"role": m["role"], "content": m["content"]} for m in messages],
                "stream": True, "temperature": 0.5, **self.extra(model, tier)}
        if want_json:
            body["response_format"] = {"type": "json_object"}
        optional = [k for k in ("response_format", "reasoning_effort", "include_reasoning", "reasoning_format") if k in body]
        try:
            res = self._req("chat/completions", body, timeout)
        except AIError as e:
            if not (optional and "(400)" in e.message):
                raise
            for k in optional:  # alcuni modelli non accettano queste opzioni: parse_json regge anche il testo
                body.pop(k)
            res = self._req("chat/completions", body, timeout)
        acc, self.last_used = "", ""
        for ev in self._events(res, cancel):
            if ev.get("error"):
                err = ev["error"] if isinstance(ev["error"], dict) else {}
                code = str(err.get("code") or "")
                raise self.error(int(code) if code.isdigit() else 500, json.dumps(ev))
            self.last_used = str(ev.get("model") or self.last_used)
            for c in ev.get("choices") or []:
                acc += (c.get("delta") or {}).get("content") or ""
            shown = re.sub(r"<think>.*?(</think>\s*|$)", "", acc, flags=re.S)  # alcuni modelli scrivono il ragionamento
            if on_text and shown:
                on_text(shown)
        acc = re.sub(r"<think>.*?</think>\s*", "", acc, flags=re.S)
        if not acc.strip():
            raise AIError("upstream", f"{self.label} non ha dato risposta.")
        return acc


class Groq(Compat):
    """Gratis per ogni modello: 8.000 token al minuto e 200.000 al giorno. Una richiesta più grande non passa mai."""
    name, label, key_setting = "groq", "Groq", "groqKey"
    page = "https://console.groq.com/keys"
    prefer = ("gpt-oss-120b", "qwen3.8", "qwen3", "qwen", "gpt-oss-20b", "muse-spark", "minimax", "kimi", "llama")
    BAD = re.compile(Compat.BAD.pattern[:-1] + r"|safeguard|allam)", re.I)
    ROLLING = True
    MAX_CHARS = 21000  # circa 6.500 token in italiano: il resto serve alla risposta

    def __init__(self, settings: dict):
        super().__init__(settings)
        self.base = _test_base("VIVAVOCE_GROQ_BASE", "https://api.groq.com/openai/v1")

    def extra(self, model: str, tier: str) -> dict:
        if "gpt-oss" in model:
            return {"reasoning_effort": "low" if tier == "quick" else "medium", "include_reasoning": False}
        if "qwen" in model:
            return {"reasoning_effort": "none" if tier == "quick" else "low", "reasoning_format": "hidden"}
        return {}

    def complete(self, system, messages, **kw) -> str:
        if self.key() and len(system) + sum(len(m["content"]) for m in messages) > self.MAX_CHARS:
            raise AIError("too_large", "Testo troppo lungo per Groq gratuito.")
        return super().complete(system, messages, **kw)


class OpenRouter(Compat):
    """Circa 50 domande al giorno in tutto (20 al minuto), su modelli «:free». Si collega con un clic: accesso ufficiale
    per le app (OAuth PKCE, https://openrouter.ai/docs/guides/overview/auth/oauth), la chiave creata resta su questo computer."""
    name, label, key_setting = "openrouter", "OpenRouter", "openrouterKey"
    page = "https://openrouter.ai/settings/keys"
    prefer = ("glm-5", "deepseek", "glm-", "gpt-oss-120b", "qwen3", "intellect", "kimi", "mistral", "llama", "nemotron", "gemma", "gpt-oss")
    TRIES = 3  # gruppi: dentro un gruppo passa OpenRouter da un modello all'altro
    GROUP = 3
    LOGIN_S = 600

    def __init__(self, settings: dict):
        super().__init__(settings)
        self.base = _test_base("VIVAVOCE_OPENROUTER_BASE", "https://openrouter.ai/api/v1")
        self.site = _test_base("VIVAVOCE_OPENROUTER_SITE", "https://openrouter.ai")
        self.login = {"status": "", "error": "", "url": ""}
        self._try: dict | None = None

    def _fetch_models(self) -> list:
        return [n for n in super()._fetch_models() if n.endswith(":free")]

    def order(self, tier: str) -> list[str]:
        names = super().order(tier)
        return [" ".join(names[i:i + self.GROUP]) for i in range(0, len(names), self.GROUP)]

    def model_for(self, tier: str) -> str:
        return super().model_for(tier).split()[0]

    def extra(self, model: str, tier: str) -> dict:
        # solo modelli «:free», mai a pagamento; data_collection: deny esclude chi conserva i testi o li usa per addestrare
        names = model.split()
        return {"model": names[0], **({"models": names} if len(names) > 1 else {}), "provider": {"data_collection": "deny"}}

    def status(self, refresh: bool = False) -> dict:
        if self._try and time.time() - self._try["at"] > self.LOGIN_S:
            self._try, self.login = None, {"status": "", "error": "Tempo scaduto: premi di nuovo «Collega OpenRouter».", "url": ""}
        st = super().status(refresh)
        if not self.key():
            st["detail"] = "Non collegato."
        return {**st, "login": self.login["status"], "loginError": self.login["error"], "loginUrl": self.login["url"]}

    # ---------------------------------------------------------------- collegamento con un clic
    def start_login(self, port: int) -> str:
        """Indirizzo della pagina di OpenRouter in cui lo studente accede e autorizza. Il ritorno porta un codice che vale una volta."""
        verifier = secrets.token_urlsafe(48)
        self._try = {"state": secrets.token_urlsafe(24), "verifier": verifier, "at": time.time()}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        url = f"{self.site}/auth?" + urllib.parse.urlencode({
            "callback_url": f"http://localhost:{port}/openrouter/ritorno/{self._try['state']}", "code_challenge": challenge,
            "code_challenge_method": "S256", "key_label": "Viva voce"})
        self.login = {"status": "waiting", "error": "", "url": url}
        return url

    def finish_login(self, state: str, code: str) -> str:
        """Scambia il codice con una chiave; la restituisce. ValueError se non è il ritorno di questo tentativo."""
        t = self._try
        if not t or not hmac.compare_digest(state.encode(), t["state"].encode()) or time.time() - t["at"] > self.LOGIN_S:
            raise ValueError("Collegamento scaduto o già usato.")
        self._try = None
        try:
            if not code:
                raise AIError("auth_denied", "Collegamento annullato.")
            body = json.dumps({"code": code, "code_verifier": t["verifier"], "code_challenge_method": "S256"}).encode()
            with self._open(urllib.request.Request(f"{self.base}/auth/keys", data=body, method="POST",
                                                   headers={"Content-Type": "application/json", "User-Agent": "VivaVoce"}), 30) as r:
                key = str(json.loads(r.read().decode("utf-8")).get("key") or "")
            if not re.fullmatch(r"[\x21-\x7e]{10,300}", key):
                raise AIError("upstream", "OpenRouter non ha dato la chiave.")
        except AIError as e:
            msg = e.message if e.code == "auth_denied" else "Il collegamento con OpenRouter non è riuscito: riprova."
            self.login = {"status": "", "error": msg, "url": ""}
            raise AIError(e.code, msg) from None
        except (OSError, http.client.HTTPException, ValueError, AttributeError):
            self.login = {"status": "", "error": "OpenRouter ha dato una risposta non valida: riprova.", "url": ""}
            raise AIError("upstream", self.login["error"]) from None
        self.login = {"status": "", "error": "", "url": ""}
        return key
