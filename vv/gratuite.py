"""AI con una chiave gratuita: Gemini (Google AI Studio), Groq, OpenRouter.

Sul livello gratuito ogni modello ha i suoi limiti e i suoi server: se uno è pieno, lento o non esiste più si prova subito
il successivo, con la stessa chiave. Quello che non va resta in fondo alla fila per un po'; quello che non c'è più ne esce.
Se tutti chiedono una pausa breve si aspetta, una volta sola. Fonti verificate il 25 dicembre 2026: PIANO.md, «Versione 1.6.0».
"""
from __future__ import annotations

import base64
import contextlib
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

from . import attesa, segnala
from .ai import AIError, Shape, _test_base, log_fail, pause, shaped
from .nome import NOME

DAY = re.compile(r"per[ _-]?day|\bdaily\b|\(rpd\)|\(tpd\)|limit: 0\b")
LONG = re.compile(r"request too large|reduce your message size|reduce the length|context[ _]length|maximum context|too many tokens")
RESET = re.compile(r'x-ratelimit-reset":\s*"?(\d{13})\b', re.I)
SLEPT = "La connessione si è interrotta: riprova."
# in coda alla domanda, per chi non legge le immagini: senza questo descriverebbe grafici che non vede
NO_EYES = ("\n\n[Nota: le immagini non sono allegate, non puoi vederle. Usa solo titoli, didascalie e testo, senza inventare quello che mostrano "
           "(assi, valori, curve). Se ti chiedo se una figura è utile e non hai abbastanza per descriverla, scrivi \"utile\": false.]")
NAPS = 5  # quante volte si rifà una richiesta persa perché il telefono o il computer si è addormentato


def _wait(raw: str, headers) -> float:
    """Quanti secondi chiede di aspettare: intestazione Retry-After, X-RateLimit-Reset di OpenRouter (l'ora, in millisecondi),
    retryDelay di Google, «try again in 1m20.5s» di Groq."""
    try:
        return max(0.0, float((headers or {}).get("Retry-After") or ""))
    except ValueError:
        pass
    m = RESET.search(f'x-ratelimit-reset":{(headers or {}).get("X-RateLimit-Reset") or ""} {raw}')
    if m:
        return max(0.0, int(m.group(1)) / 1000 - time.time())
    m = re.search(r'"retryDelay":\s*"([\d.]+)s"', raw)
    if m:
        return float(m.group(1))
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)(ms|s))?", raw)
    if m and any(m.groups()):
        h, mi, s, unit = m.groups()
        return int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0) / (1000 if unit == "ms" else 1)
    return 0.0


def no_think(text: str) -> str:
    """Via il ragionamento scritto nel testo. GLM e DeepSeek spesso lo chiudono con </think> senza averlo aperto: vale solo ciò che segue."""
    out, inside, last = [], False, 0
    for m in re.finditer(r"<(/?)think(?:ing)?>", text):
        if not m.group(1):
            out += [] if inside else [text[last:m.start()]]
        elif not inside:
            out = []
        inside, last = not m.group(1), m.end()
    return ("".join(out) + ("" if inside else text[last:])).lstrip()


def _said(raw: str, *codes: str) -> str:
    """Il messaggio d'errore di un servizio, senza i codici mandati e senza niente che somigli a una chiave."""
    try:
        msg = " ".join(str(json.loads(raw)["error"]["message"]).split())
    except (ValueError, KeyError, TypeError):
        return ""
    for c in codes:
        msg = msg.replace(c, "…")
    return segnala.LONG.sub("…", segnala.KEYS.sub("…", msg))[:120]


class FreeAI:
    """Una AI gratuita con la sua chiave. Le sottoclassi dicono in che ordine provare i modelli (rank) e come chiedere (ask)."""
    name = label = key_setting = page = ""
    vision = False
    TRIES = 6                               # richieste per una risposta
    SILENCE = {"quick": 25, "default": 100}  # secondi senza una parola da mostrare prima di cambiare modello
    TOTAL = {"quick": 90, "default": 300}    # secondi per finire la risposta
    SPEND = {"quick": 35, "default": 160}    # secondi oltre i quali non si provano altri modelli
    PATIENCE = {"quick": 12, "default": 65}  # la pausa più lunga che si aspetta, se la chiedono tutti
    ROLLING = False                          # il limite giornaliero si libera poco per volta, non a un'ora fissa

    def __init__(self, settings: dict):
        self.settings = settings
        self.last = ""                      # il modello che ha dato l'ultima risposta
        self._rest: dict[str, float] = {}   # modelli in fondo alla fila, fino a quando
        self._gone: set[str] = set()        # modelli ritirati o vietati: fuori dalla fila finché non si rilegge l'elenco
        self._models: list | None = None
        self._models_key = ""

    def key(self) -> str:
        return (self.settings.get(self.key_setting) or "").strip()

    # ---------------------------------------------------------------- rete
    async def _open(self, req: urllib.request.Request, timeout: float):
        try:
            return await attesa.open(req, timeout)
        except attesa.Slept:
            raise AIError("slept", SLEPT) from None
        except urllib.error.HTTPError as e:
            try:
                raw = e.read(20000).decode("utf-8", "replace")
            except OSError:
                raw = ""
            err = self.error(e.code, raw, e.headers)
            err.http, err.raw = e.code, raw
            raise err from None
        except TimeoutError:
            raise AIError("timeout", f"{self.label} non risponde in tempo.") from None
        except (OSError, http.client.HTTPException) as e:  # URLError è un OSError
            why = getattr(e, "reason", e)
            if isinstance(why, TimeoutError):
                raise AIError("timeout", f"{self.label} non risponde in tempo.") from None
            raise AIError("offline", f"Non riesco a raggiungere {self.label}: controlla la connessione a internet.") from None

    async def _events(self, res, cancel, until):
        """Gli eventi JSON di una risposta in streaming, non oltre l'ora until(). Da usare con aclosing: chi smette a metà chiude subito la rete."""
        rows = attesa.Lines(res, cancel, until)
        try:
            while (raw := await rows.next()) is not None:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):  # righe vuote e commenti (": OPENROUTER PROCESSING")
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                try:
                    ev = json.loads(data)
                except ValueError:
                    continue
                yield ev
        except attesa.Cancelled:
            raise AIError("cancelled", "Annullato.") from None
        except attesa.Slept:
            raise AIError("slept", SLEPT) from None
        except TimeoutError:
            raise AIError("timeout", f"{self.label} non risponde in tempo.") from None
        except (OSError, http.client.HTTPException) as e:
            raise AIError("upstream", f"{self.label} ha interrotto la risposta: {e}") from None
        finally:
            rows.close()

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
    async def _fetch_models(self) -> list:
        raise NotImplementedError

    async def models(self, refresh: bool = False) -> list:
        k = self.key()
        if self._models is None or refresh or self._models_key != k:
            try:
                names = await self._fetch_models()
            except (OSError, http.client.HTTPException, ValueError):  # elenco interrotto, o una pagina della rete al suo posto
                raise AIError("upstream", f"{self.label} non dà l'elenco dei modelli: controlla la connessione e riprova.") from None
            if self._models_key != k:
                self._rest.clear()
            self._gone.clear()
            self._models, self._models_key = names, k
        return self._models

    def rank(self, tier: str) -> list[str]:
        """I modelli adatti, dal preferito in giù, tra quelli dell'ultimo elenco letto (models)."""
        raise NotImplementedError

    def order(self, tier: str) -> list[str]:
        names = self.rank(tier)
        pref = self.settings.get(f"{self.name}{'Quick' if tier == 'quick' else ''}Model")
        if pref:
            names = [pref] + [n for n in names if n != pref]
        names = [n for n in names if n not in self._gone] or names
        if not names:
            raise AIError("bad_key", f"Nessun modello gratuito disponibile su {self.label} con questa chiave.")
        now = time.time()
        return sorted(names, key=lambda n: self._rest.get(n, 0) > now)  # quelli in pausa in fondo, nello stesso ordine

    def group(self, names: list[str], tier: str) -> list[str]:
        """I modelli da proporre nella prossima richiesta, tra quelli non ancora provati."""
        return names[:1]

    async def status(self, refresh: bool = False) -> dict:
        k = self.key()
        st = {"name": self.name, "label": self.label, "installed": True, "ready": False, "detail": "", "keySet": bool(k), "keyHint": "…" + k[-4:] if k else ""}
        if not self.key():
            st["detail"] = "Nessuna chiave: prendine una gratis e incollala qui."
            return st
        try:
            await self.models(refresh)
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
    async def ask(self, names: list[str], system: str, messages: list[dict], tier: str, images: list[Path], want_json: bool, on_text, cancel, timeout: float,
                  shape: Shape | None) -> str:
        """Una richiesta. Lascia in self.last il modello che ha risposto; se si rompe a metà lo dice l'errore (e.model)."""
        raise NotImplementedError

    async def _awake(self, *args) -> str:
        """ask, rifatta uguale se nel frattempo il telefono si è addormentato: il modello non c'entra e non perde il posto."""
        for nap in range(NAPS + 1):
            try:
                return await self.ask(*args)
            except AIError as e:
                if e.code != "slept" or nap == NAPS:
                    raise

    def sees(self, model: str) -> bool:
        """Il modello legge anche le immagini."""
        return self.vision

    async def complete(self, system: str, messages: list[dict], tier: str = "default", images: list[Path] | None = None,
                       want_json: bool = False, on_text=None, cancel: threading.Event | None = None, timeout: float = 0, patient: bool = True,
                       shape: Shape | None = None, blind: bool = True) -> str:
        """patient=False: se nessun modello risponde non aspetta, perché c'è un'altra AI pronta. blind=False: solo chi vede le immagini."""
        if not self.key():
            raise AIError("not_configured", f"Manca la chiave di {self.label}.")
        t0, errs = time.time(), {}
        for turn in (1, 2) if patient else (2,):
            tried: set[str] = set()
            for _ in range(self.TRIES):
                await self.models()
                names = [n for n in self.order(tier) if n not in tried]
                if images:  # con dei grafici prima chi li vede; gli altri lavorano su didascalie e testo, e lo sanno (NO_EYES)
                    names = [n for n in names if self.sees(n)] or (names if blind else [])
                names = self.group(names, tier)
                if not names or (errs and time.time() - t0 > self.SPEND[tier]):
                    break
                try:
                    out = await shaped(lambda m, names=names: self._awake(names, system, m, tier, images or [], want_json, on_text, cancel, timeout or self.SILENCE[tier], shape),
                                       messages, shape)
                    self._rest.pop(self.last, None)
                    return out
                except AIError as e:
                    if e.account and e.day:
                        raise AIError(e.code, f"Per oggi le domande gratuite di {self.label} sono finite: tornano domani.", e.wait, day=True, account=True) from None
                    if e.code in ("cancelled", "bad_key", "refused", "too_large", "offline"):
                        raise
                    if e.account:  # il limite è di tutta la chiave: gli altri modelli non servono
                        errs[" ".join(names)] = e
                        break
                    who = e.model or (self.last if e.code == "invalid_json" else names[0] if e.code == "timeout" else "")
                    bad = [who] if who in names else names  # se si sa chi ha sbagliato, gli altri proposti restano buoni
                    log_fail(f"{self.label}, {' '.join(bad)}", e)
                    tried.update(bad)
                    errs[" ".join(bad)] = e
                    if e.code == "bad_model":
                        self._gone.update(bad)
                        continue
                    for n in bad:
                        self._rest[n] = time.time() + self._rest_for(e)
            waits = [e.wait for e in errs.values() if e.wait and not e.day]
            if turn == 2 or not waits or min(waits) > self.PATIENCE[tier] or time.time() - t0 + min(waits) > self.SPEND[tier]:
                break
            await pause(min(waits) + 0.5, cancel)  # un modello si libera tra poco: aspetto quello, una volta sola
        if not errs:
            raise AIError("no_vision", f"{self.label} ora non ha modelli gratuiti che leggono le immagini.")
        raise self._tired(errs)

    def _rest_for(self, e: AIError) -> float:
        """Per quanti secondi un modello resta in fondo alla fila."""
        if e.day:
            return self.ROLLING and e.wait or self.day_left()
        return 600 if e.code in ("timeout", "invalid_json") else max(e.wait, 45)

    def day_left(self) -> float:
        """Secondi al rinnovo dei limiti giornalieri (Gemini: mezzanotte della California, verso le 9 italiane)."""
        return (8 * 3600 - time.time() % 86400) % 86400 + 60

    def _tired(self, errs: dict) -> AIError:
        """Nessun modello ha risposto: il motivo, in parole semplici."""
        es = list(errs.values())
        first, n = es[0], len(" ".join(errs).split())
        tried = f" (provati {n} modelli)" if n > 1 else ""
        if all(e.day for e in es):
            wait = min(e.wait for e in es) if self.ROLLING else 0
            when = f"riprova tra {max(1, round(wait / 60))} minuti" if 0 < wait < 7200 else "tornano domani"
            return AIError("rate_limited", f"Per oggi le domande gratuite di {self.label} sono finite: {when}.", day=True)
        if all(e.code == "bad_model" for e in es) or all(e.code == "invalid_json" for e in es):
            return first
        if all(e.code in ("timeout", "invalid_json") for e in es):
            return AIError("timeout", f"{self.label} non risponde in tempo{tried}.")
        busy = [e for e in es if e.code in ("upstream", "timeout")]
        if busy:
            plain = all("sovraccarico" in e.message or e.code == "timeout" for e in busy)
            return AIError("upstream", f"I server gratuiti di {self.label} sono pieni{tried}: riprova tra un minuto." if plain else busy[0].message.rstrip(".") + tried + ".", wait=3)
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

    async def _req(self, path: str, body: dict | None = None, timeout: float = 30):
        return await self._open(urllib.request.Request(f"{self.base}/v1beta/{path}", data=json.dumps(body).encode() if body is not None else None,
                                                 method="POST" if body is not None else "GET",
                                                 headers={"Content-Type": "application/json", "x-goog-api-key": self.key()}), timeout)

    async def _fetch_models(self) -> list:
        data = json.loads(await attesa.read(await self._req("models?pageSize=200")))
        return [m["name"].split("/", 1)[-1] for m in data.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]

    def rank(self, tier: str) -> list[str]:
        """Per le domande prima i Flash-Lite (veloci, limiti più alti), per analisi e voto prima i Flash; i più recenti davanti."""
        def version(n):
            m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
            return float(m.group(1)) if m else 0.0
        best: dict[str, str] = {}
        for n in sorted((n for n in self._models or [] if n.startswith("gemini") and not self.BAD.search(n)), key=len):
            # versioni datate e numerate dello stesso modello hanno lo stesso limite: ne basta una
            best.setdefault(re.sub(r"(-\d{3}|-\d{2}-\d{2,4})+$", "", n), n)
        lite = tier == "quick"
        return sorted(best.values(), key=lambda n: ("flash" in n, ("lite" in n) == lite, "preview" not in n, version(n), -len(n)), reverse=True)

    async def ask(self, names, system, messages, tier, images, want_json, on_text, cancel, timeout, shape) -> str:
        t0, begun, self.last = time.time(), False, names[0]
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in messages]
        for p in images:
            mt = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            contents[-1]["parts"].append({"inline_data": {"mime_type": mt, "data": base64.b64encode(p.read_bytes()).decode()}})
        gen = {"temperature": 0.5, "maxOutputTokens": 16384, **({"responseMimeType": "application/json"} if want_json else {})}
        res = await self._req(f"models/{urllib.parse.quote(names[0])}:streamGenerateContent?alt=sse",
                              {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gen}, timeout)
        acc = finish = ""
        async with contextlib.aclosing(self._events(res, cancel, lambda: t0 + (self.TOTAL[tier] if begun else timeout))) as evs:
            async for ev in evs:
                if ev.get("error"):  # la risposta era già cominciata
                    raise self.error(int((ev["error"] or {}).get("code") or 500), json.dumps(ev))
                for c in ev.get("candidates", []):
                    for part in (c.get("content") or {}).get("parts", []):
                        if part.get("text") and not part.get("thought"):
                            acc += part["text"]
                    finish = c.get("finishReason") or finish
                if (ev.get("promptFeedback") or {}).get("blockReason"):
                    raise AIError("refused", "Gemini ha bloccato la richiesta.")
                begun = begun or bool((shape.live(acc) if shape else acc).strip())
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
    info: dict[str, dict] = {}  # quello che l'elenco dei modelli dice di ognuno
    BAD = re.compile(r"(whisper|tts|guard|embed|audio|image|vision|orpheus|playai|compound|rerank|tool|coder|\bcode|decider|tiny|nano|math)", re.I)

    async def _req(self, path: str, body: dict | None = None, timeout: float = 30):
        return await self._open(urllib.request.Request(f"{self.base}/{path}", data=json.dumps(body).encode() if body is not None else None,
                                                 method="POST" if body is not None else "GET",
                                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key()}",
                                                          "User-Agent": "VivaVoce", "X-Title": NOME}), timeout)

    async def _fetch_models(self) -> list:
        data = json.loads(await attesa.read(await self._req("models")))
        self.info = {m["id"]: m for m in data.get("data", []) if isinstance(m, dict) and m.get("id")}
        return [n for n, m in self.info.items() if m.get("active") is not False and not self.BAD.search(n)]

    def sees(self, model: str) -> bool:
        return "image" in ((self.info.get(model, {}).get("architecture") or {}).get("input_modalities") or [])

    def rank(self, tier: str) -> list[str]:
        def place(n):
            return next((i for i, want in enumerate(self.prefer) if want in n), len(self.prefer))
        return sorted(self._models or [], key=place)

    def extra(self, names: list[str], tier: str) -> dict:
        return {}

    async def ask(self, names, system, messages, tier, images, want_json, on_text, cancel, timeout, shape) -> str:
        t0, begun, used, acc = time.time(), False, "", ""
        asked = [{"role": "system", "content": system}] + [{"role": m["role"], "content": m["content"]} for m in messages]
        if images and self.sees(names[0]):
            asked[-1]["content"] = [{"type": "text", "text": asked[-1]["content"]}] + [
                {"type": "image_url", "image_url": {"url": f"data:image/{'png' if p.suffix.lower() == '.png' else 'jpeg'};base64,{base64.b64encode(p.read_bytes()).decode()}"}} for p in images]
        elif images:
            asked[-1]["content"] += NO_EYES
        body = {"model": names[0], "messages": asked,
                "stream": True, "temperature": 0.5, **self.extra(names, tier)}
        if want_json:
            body["response_format"] = {"type": "json_object"}
        optional = [k for k in ("response_format", "reasoning", "reasoning_effort", "include_reasoning", "reasoning_format") if k in body]
        try:
            res = await self._req("chat/completions", body, timeout)
        except AIError as e:
            if not (optional and "(400)" in e.message):
                raise
            for k in optional:  # alcuni modelli non accettano queste opzioni: parse_json regge anche il testo
                body.pop(k)
            res = await self._req("chat/completions", body, timeout)
        try:
            async with contextlib.aclosing(self._events(res, cancel, lambda: t0 + (self.TOTAL[tier] if begun else timeout))) as evs:
                async for ev in evs:
                    used = str(ev.get("model") or used)
                    if ev.get("error"):
                        err = ev["error"] if isinstance(ev["error"], dict) else {}
                        code = str(err.get("code") or "")
                        raise self.error(int(code) if code.isdigit() else 500, json.dumps(ev))
                    for c in ev.get("choices") or []:  # delta.reasoning, il ragionamento a parte, non si legge
                        acc += (c.get("delta") or {}).get("content") or ""
                    shown = no_think(acc)
                    begun = begun or bool((shape.live(shown) if shape else shown).strip())
                    if on_text and shown:
                        on_text(shown)
            acc = no_think(acc)
            if not acc:
                raise AIError("upstream", f"{self.label} non ha dato risposta.")
        except AIError as e:
            e.model = used
            raise
        self.last = used or names[0]
        return acc


class Groq(Compat):
    """Gratis per ogni modello: 8.000 token al minuto, 200.000 token e 100 richieste al giorno (https://console.groq.com/docs/rate-limits).
    Una richiesta più grande non passa mai."""
    name, label, key_setting = "groq", "Groq", "groqKey"
    page = "https://console.groq.com/keys"
    prefer = ("gpt-oss-120b", "qwen3.8", "qwen3", "qwen", "gpt-oss-20b", "muse-spark", "minimax", "kimi", "llama")
    BAD = re.compile(Compat.BAD.pattern[:-1] + r"|safeguard|allam)", re.I)
    ROLLING = True
    MAX_CHARS = 21000  # circa 6.500 token in italiano: il resto serve alla risposta

    def __init__(self, settings: dict):
        super().__init__(settings)
        self.base = _test_base("VIVAVOCE_GROQ_BASE", "https://api.groq.com/openai/v1")

    def extra(self, names: list[str], tier: str) -> dict:
        model = names[0]
        if "gpt-oss" in model:
            return {"reasoning_effort": "low" if tier == "quick" else "medium", "include_reasoning": False}
        if "qwen" in model:
            return {"reasoning_effort": "none" if tier == "quick" else "low", "reasoning_format": "hidden"}
        return {}

    async def complete(self, system, messages, **kw) -> str:
        if self.key() and len(system) + sum(len(m["content"]) for m in messages) > self.MAX_CHARS:
            raise AIError("too_large", "Testo troppo lungo per Groq gratuito.")
        return await super().complete(system, messages, **kw)

    # ---------------------------------------------------------------- dalla voce al testo
    EARS = ("whisper-large-v3-turbo", "whisper-large-v3")  # gratis per ognuno: 100 registrazioni e 2 ore al giorno (console.groq.com/docs/rate-limits)
    SOUNDS = ("webm", "mp4", "ogg", "wav")

    async def transcribe(self, sound: bytes, kind: str, about: str = "") -> str:
        """Le parole di una risposta registrata. about: la domanda del docente, perché scriva bene i termini di cui si parla."""
        if kind not in self.SOUNDS or not sound:
            raise ValueError("Registrazione non valida.")
        if not self.key():
            raise AIError("not_configured", "Groq non è collegato.")
        for model in self.EARS:
            try:
                return await self._listen(model, sound, kind, about)
            except AIError as e:
                if e.code not in ("rate_limited", "bad_model", "upstream") or model == self.EARS[-1]:
                    raise
        raise AssertionError  # pragma: no cover

    async def _listen(self, model: str, sound: bytes, kind: str, about: str) -> str:
        fields = {"model": model, "language": "it", "temperature": "0", "response_format": "verbose_json", "prompt": " ".join(about.split())[:400]}
        mark = secrets.token_hex(16)
        part = f"--{mark}\r\nContent-Disposition: form-data; name="
        form = [f'{part}"{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items() if v]
        form += [f'{part}"file"; filename="risposta.{kind}"\r\nContent-Type: audio/{kind}\r\n\r\n'.encode(), sound, f"\r\n--{mark}--\r\n".encode()]
        req = urllib.request.Request(f"{self.base}/audio/transcriptions", data=b"".join(form), method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={mark}", "Authorization": f"Bearer {self.key()}", "User-Agent": "VivaVoce"})
        try:
            d = json.loads(await attesa.read(await self._open(req, 45)))
        except (OSError, http.client.HTTPException, ValueError):  # caduta la rete a metà, o una pagina della rete al posto della risposta
            raise AIError("offline", "La trascrizione si è interrotta: controlla la connessione e riprova.") from None
        # dove non parla nessuno il modello inventa («Grazie», «Sottotitoli a cura di…»): è la regola di Whisper per riconoscerlo
        said = [s for s in d.get("segments") or [] if not (s.get("no_speech_prob", 0) > 0.6 and s.get("avg_logprob", 0) < -1)]
        return " ".join("".join(str(s.get("text") or "") for s in said).split())


class OpenRouter(Compat):
    """Modelli «:free»: 50 richieste al giorno (1.000 per chi ha comprato almeno 10 crediti) e 20 al minuto; il giorno ricomincia a
    mezzanotte UTC (https://openrouter.ai/docs/api_reference/limits). Si collega con un clic: accesso ufficiale per le app
    (OAuth PKCE, https://openrouter.ai/docs/guides/overview/auth/oauth), la chiave creata resta su questo computer."""
    name, label, key_setting = "openrouter", "OpenRouter", "openrouterKey"
    page = "https://openrouter.ai/settings/keys"
    # davanti quelli che il 25 dicembre 2026 rispettavano la privacy (data_collection: deny); gli altri possono non avere fornitori
    prefer = ("glm-5", "gemma-4-31b", "gemma", "deepseek", "glm-", "gpt-oss-120b", "qwen3", "intellect", "kimi", "mistral", "llama", "particle", "gpt-oss",
              "nemotron-3.5-super", "nemotron")
    # via anche i doppioni «~marca/modello-latest» e i modelli piccolissimi (1.7b)
    BAD = re.compile(Compat.BAD.pattern[:-1] + r"|^~|(?<![\d.a-z])\d(?:\.\d+)?b\b)", re.I)
    TRIES = 3
    LOGIN_S = 600
    # perché il collegamento non è riuscito, in parole semplici. Il nome (loginCode) dice alla pagina come si rimedia
    WHY = {"denied": "Su OpenRouter non hai dato il permesso, quindi non si è collegato niente.",
           "late": "Sono passati più di 10 minuti e il permesso è scaduto.",
           "no_try": "Questo browser non ha un collegamento in corso. Succede se hai cominciato in un'altra finestra o in un altro browser.",
           "offline": "La connessione è caduta proprio adesso. Il permesso vale ancora: controlla la rete e riprova.",
           "refused": "OpenRouter non ha accettato il permesso. Succede se è già stato usato.",
           "upstream": "OpenRouter ha avuto un problema e non ha dato la chiave.",
           "half": "Il collegamento con OpenRouter non è finito."}

    def __init__(self, settings: dict):
        super().__init__(settings)
        self.base = _test_base("VIVAVOCE_OPENROUTER_BASE", "https://openrouter.ai/api/v1")
        self.site = _test_base("VIVAVOCE_OPENROUTER_SITE", "https://openrouter.ai")
        self.login: dict = {}  # status «waiting» con url, oppure code, error e detail
        self._try: dict | None = None
        self._code = ""  # quello dell'ultimo ritorno, finché può servire: se è caduta la rete si riprova con lo stesso
        self.blocked = False  # lo studente ha scelto anche i modelli che si addestrano (_more), ma il suo account su OpenRouter li vieta

    @property
    def vision(self) -> bool:
        """Tra i modelli gratuiti di oggi c'è chi legge le immagini (finché non si sa l'elenco, si prova)."""
        return self._models is None or any(map(self.sees, self._models))

    def _more(self) -> bool:
        """«Usa anche i modelli che possono usare i tuoi testi per addestrarsi»: spento finché non lo sceglie lo studente."""
        return self.settings.get("openrouterMore") is True

    async def _fetch_models(self) -> list:
        names = [n for n in await super()._fetch_models() if n.endswith(":free")]
        self.blocked = self._more() and await self._account_blocks()
        return [n for n in names if not self._slow(n)] or names

    async def _account_blocks(self) -> bool:
        """L'account vieta i modelli gratuiti che possono addestrarsi sui testi: si cambia solo sul sito di OpenRouter
        (https://openrouter.ai/docs/guides/privacy/provider-logging). Se non si riesce a saperlo, si prova lo stesso."""
        try:
            return json.loads(await attesa.read(await self._req("key", timeout=10)))["data"]["data_policy"]["free_model_training_disabled"] is True
        except (AIError, OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
            return False

    def _thinks(self, n: str) -> dict:
        """Come ragiona un modello: {} se non ragiona; mandatory, default_enabled e supported_efforts se lo fa."""
        return self.info.get(n, {}).get("reasoning") or {}

    def _slow(self, n: str) -> bool:
        """Ragiona per forza e non può farlo poco: resta muto per minuti (Flint, provato il 25 dicembre 2026: 94 secondi senza una parola)."""
        r = self._thinks(n)
        return bool(r.get("mandatory")) and not {"low", "minimal"} & set(r.get("supported_efforts") or [])

    def rank(self, tier: str) -> list[str]:
        """Per le battute prima chi non ragiona se non glielo si chiede: risponde subito."""
        return sorted(super().rank(tier), key=lambda n: tier == "quick" and bool(self._thinks(n)) and self._thinks(n).get("default_enabled") is not False)

    def group(self, names: list[str], tier: str) -> list[str]:
        """Tre modelli per richiesta: dall'uno all'altro passa OpenRouter. Nelle battute chi può non ragionare sta con chi può non ragionare.
        Se vanno bene anche quelli che si addestrano, il terzo è un Nemotron di Nvidia: se gli altri sono pieni risponde lui, senza un secondo giro."""
        same = [n for n in names if tier != "quick" or self._must(n) == self._must(names[0])]
        ready = self._more() and not self.blocked
        nvidia = [n for n in same[2:] if ready and "nemotron" in n and self._rest.get(n, 0) <= time.time()]
        return [*same[:2], *(nvidia or same[2:])[:1]]

    def _must(self, n: str) -> bool:
        return bool(self._thinks(n).get("mandatory"))

    def extra(self, names: list[str], tier: str) -> dict:
        # solo modelli «:free», mai a pagamento; data_collection: deny esclude chi usa i testi per addestrare (non chi li conserva soltanto: Google, per Gemma, 55 giorni)
        think = {"enabled": False} if tier == "quick" and not self._must(names[0]) else {"effort": "low"}
        return {**({"models": names} if len(names) > 1 else {}), "provider": {"data_collection": "allow" if self._more() else "deny"}, "reasoning": {**think, "exclude": True}}

    def error(self, code: int, raw: str, headers=None) -> AIError:
        low = raw.lower()
        if code == 404 and "data policy" in low:
            e = AIError("bad_model", "Il tuo account OpenRouter non permette ancora questi modelli gratuiti." if self._more()
                        else "OpenRouter ora non ha modelli gratuiti che rispettano la tua privacy.")
            e.offer = "site" if self._more() else "more"
            return e
        if code == 404 and "image input" in low:
            return AIError("upstream", "OpenRouter ora non ha chi legge le immagini.", wait=3)
        if code == 429 and "upstream" in low:  # non è il limite dello studente: sono pieni i server del modello
            return AIError("upstream", "OpenRouter è sovraccarico.", wait=_wait(raw, headers) or 3)
        return super().error(code, raw, headers)

    def day_left(self) -> float:
        return -time.time() % 86400 + 60

    def _tired(self, errs: dict) -> AIError:
        """Se chi non usa i testi è pieno, altri modelli gratuiti risponderebbero: lo propone la pagina, lo decide lo studente."""
        e = super()._tired(errs)
        if not e.day and e.code != "invalid_json" and not any(x.account for x in errs.values()):
            e.offer = "more" if not self._more() else "site" if self.blocked or any(x.offer == "site" for x in errs.values()) else "wait"
        return e

    async def status(self, refresh: bool = False) -> dict:
        if self._try and self.login.get("status") and time.time() - self._try["at"] > self.LOGIN_S:  # niente _try: il codice si sta scambiando con la chiave
            self._failed("late")
        st = await super().status(refresh)
        if not self.key():
            st["detail"] = "Non collegato."
        return {**st, **{k: self.login.get(v, "") for k, v in {"login": "status", "loginUrl": "url", "loginCode": "code", "loginError": "error", "loginDetail": "detail"}.items()},
                "more": self._more(), "blocked": self._more() and self.blocked}

    # ---------------------------------------------------------------- collegamento con un clic
    def start_login(self, back: str) -> str:
        """Indirizzo della pagina di OpenRouter in cui lo studente accede e autorizza. Il ritorno, a back ({} diventa lo «state»), porta un codice che
        vale una volta. Il suo sito può togliere i parametri che mettiamo in back: lo «state» ufficiale invece torna uguale."""
        verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe(24)
        self._try, self._code = {"state": state, "verifier": verifier, "at": time.time()}, ""
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        url = f"{self.site}/auth?" + urllib.parse.urlencode({
            "callback_url": back.format(state), "state": state, "code_challenge": challenge,
            "code_challenge_method": "S256", "key_label": NOME})
        self.login = {"status": "waiting", "url": url}
        return url

    def resume(self, t: dict | None) -> None:
        """Nel sito la pagina se ne va e poi si riapre: il tentativo t era in archivio. Se quello che arriva non è il ritorno, è rimasto a metà."""
        self._try = t
        if t and time.time() - t["at"] <= self.LOGIN_S:
            self._failed("half")

    def _failed(self, why: str, detail: str = "") -> AIError:
        self.login = {"code": why, "error": self.WHY[why], "detail": detail}
        e = AIError(why, self.WHY[why])
        e.detail = detail
        return e

    async def finish_login(self, state: str, code: str) -> str:
        """Scambia il codice con una chiave; la restituisce. Se manca lo «state» (OpenRouter non lo riporta a chi nega il permesso) basta che ci sia un
        tentativo in corso: un codice chiesto da un altro OpenRouter lo rifiuta, perché la prova (il verifier) è la nostra."""
        t = self._try
        if not t:
            raise self._failed("no_try")
        if time.time() - t["at"] > self.LOGIN_S:
            self._try = None
            raise self._failed("late")
        if state and not hmac.compare_digest(state.encode(), t["state"].encode()):
            raise AIError("no_try", self.WHY["no_try"])  # è di un altro tentativo: quello in corso resta com'è
        self._try, self._code = None, code
        if not code:
            raise self._failed("denied")
        host = urllib.parse.urlparse(self.base).hostname
        try:
            body = json.dumps({"code": code, "code_verifier": t["verifier"], "code_challenge_method": "S256"}).encode()
            res = await self._open(urllib.request.Request(f"{self.base}/auth/keys", data=body, method="POST",
                                                          headers={"Content-Type": "application/json", "User-Agent": "VivaVoce"}), 30)
            key = str(json.loads(await attesa.read(res)).get("key") or "")
        except (OSError, http.client.HTTPException, AIError) as e:
            if not getattr(e, "http", 0):  # il codice non è arrivato, o non si sa: si riprova con lo stesso
                self._try = t
                raise self._failed("offline", f"{host}: nessuna risposta") from None
            said = _said(e.raw, code, t["verifier"])
            why = "upstream" if e.http == 429 or e.http >= 500 else "late" if "expired" in said.lower() else "refused"
            if not state:  # forse non era il ritorno vero, che può ancora arrivare
                self._try = t
            raise self._failed(why, f"{host}, HTTP {e.http}: {said}".rstrip(": ")) from None
        except (ValueError, AttributeError):
            key = ""
        if not re.fullmatch(r"[\x21-\x7e]{10,300}", key):
            raise self._failed("upstream", f"{host}: risposta senza chiave")
        self.login, self._code = {}, ""
        return key

    async def again(self) -> str:
        """La rete era caduta durante lo scambio: il permesso vale ancora, si riprova con lo stesso codice."""
        return await self.finish_login("", self._code)
