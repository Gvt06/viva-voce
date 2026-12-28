"""Il motore di Viva voce dentro il browser: lo stesso codice di vv/, con le attese, la rete e l'archivio del browser.

Gira da solo in un Web Worker (nucleo.js). Qui non c'è PyMuPDF: i file li legge un altro Worker (lettore.py), che poi si spegne.
"""
from __future__ import annotations

import asyncio
import collections
import hashlib
import io
import json
import os
import pickle
import queue
import re
import sys
import time
import types
import urllib.error
import urllib.request
from pathlib import Path

import sito  # le funzioni di nucleo.js
from js import AbortController, Object, navigator
from pyodide.ffi import JsException, to_js

sys.modules["pymupdf"] = types.ModuleType("pymupdf")
from vv import attesa, store  # noqa: E402

ROOT = Path("/dati")
FIGS = ROOT / "figure"
CHUNK = 4 << 20
TEXTS = ("txt", "md", "markdown", "html", "htm", "srt", "vtt", "csv", "rtf", "xlsx")  # si leggono qui, senza PyMuPDF
PC_ONLY = re.compile(r"/api/(claude|chatgpt|edge|voce|azure|novita|quit|bye|keypage)\b")
TOO_HEAVY = "«%s» è troppo pesante per la memoria di questo dispositivo: dividilo in più file, o caricalo da un computer."
NO_READER = "Per leggere il primo file devo scaricare il lettore, una volta sola: controlla la connessione e riprova."
FULL = "Lo spazio di questo browser è finito: quello che fai adesso non resta. Salva una copia, poi elimina qualche materiale o libera spazio."
ELSEWHERE = "Viva voce è aperto in un'altra scheda: continua lì."


# ------------------------------------------------------------------ attese e rete (le stesse funzioni di vv/attesa.py)
def _js(x):
    return to_js(x, dict_converter=Object.fromEntries)


async def wait(secs, cancel=None):
    end = time.time() + secs
    while (left := end - time.time()) > 0:
        if cancel and cancel.is_set():
            raise attesa.Cancelled
        await asyncio.sleep(min(left, 0.2))


def _task(promise):
    f = asyncio.ensure_future(promise)
    f.add_done_callback(lambda x: x.cancelled() or x.exception())  # se nessuno aspetta più, l'errore non interessa
    return f


async def _within(promise, secs: float, ctl):
    """Il risultato di una promessa, non oltre secs."""
    f, end = _task(promise), time.time() + secs
    while True:
        before = time.time()
        done, _ = await asyncio.wait({f}, timeout=1)
        slept = time.time() - before > attesa.ASLEEP
        if done:
            try:
                return f.result()
            except JsException as e:
                raise attesa.Slept if slept else urllib.error.URLError(str(e)[:200]) from None
        if slept or time.time() > end:
            ctl.abort()
            raise attesa.Slept if slept else TimeoutError


class Reply:
    def __init__(self, res, ctl):
        self.res, self.ctl = res, ctl


async def open_(req, timeout):
    ctl = AbortController.new()
    # solo le intestazioni che servono: con una in più il servizio può rifiutare le chiamate che arrivano da una pagina
    heads = {k: v for k, v in req.header_items() if k.lower() in ("authorization", "content-type", "accept")}
    opts = {"method": req.get_method(), "headers": heads, "signal": ctl.signal, "credentials": "omit", "cache": "no-store", "referrerPolicy": "no-referrer"}
    if req.data is not None:
        opts["body"] = req.data
    res = await _within(sito.chiama(req.full_url, _js(opts)), timeout, ctl)
    if not res.ok:
        raw = (await _within(sito.tutto(res), 20, ctl)).to_bytes()
        raise urllib.error.HTTPError(req.full_url, res.status, "", {k: v for k in ("Retry-After", "X-RateLimit-Reset") if (v := res.headers.get(k))}, io.BytesIO(raw))
    return Reply(res, ctl)


async def read(res):
    return (await _within(sito.tutto(res.res), 60, res.ctl)).to_bytes()


class Lines(attesa.Lines):
    def __init__(self, res, cancel, until):
        self.cancel, self.until, self.ctl = cancel, until, res.ctl
        self.stream, self.rows, self.rest, self.step, self.end = res.res.body.getReader(), collections.deque(), b"", None, False

    async def _get(self):
        while not self.rows:
            if self.end:
                return None
            self.step = self.step or _task(sito.tratto(self.stream))
            done, _ = await asyncio.wait({self.step}, timeout=0.2)
            if not done:
                raise queue.Empty
            step, self.step = self.step, None
            try:
                got = step.result()
            except JsException as e:
                raise OSError(str(e)[:200]) from None  # la rete è caduta a metà
            if got.done:
                self.end = True
                self.rows.extend([self.rest] if self.rest else [])
            else:
                *rows, self.rest = (self.rest + got.value.to_bytes()).split(b"\n")
                self.rows.extend(rows)
        return self.rows.popleft()

    def close(self):
        self.ctl.abort()


async def fetch_google(link, cancel=None, on_pct=None):
    """Come quella di vv/domande.py. Qui i passaggi da un indirizzo all'altro li fa il browser, e quelli ammessi li decide la CSP del sito.
    Se il documento è privato Google porta alla pagina d'accesso, che a una pagina è vietata: si vede solo che non è arrivato niente."""
    url, fmt = domande.google_export(link)
    try:
        res = await open_(urllib.request.Request(url), domande.GOOGLE_TIMEOUT)
        if "text/html" in (res.res.headers.get("Content-Type") or ""):
            raise ValueError(domande.PRIVATE)
        rows, got, size, end = [], None, 0, time.time() + 60
        lines = Lines(res, cancel, lambda: end)
        try:
            while (got := await lines.next()) is not None:
                rows.append(got)
                size += len(got) + 1
                if size > domande.MAX_FILE:
                    raise ValueError(domande.TOO_BIG)
        finally:
            lines.close()
    except attesa.Cancelled:
        raise domande.Cancelled from None
    except urllib.error.HTTPError as e:
        raise ValueError(domande.PRIVATE if e.code in (401, 403, 404) else f"Google ha risposto con un errore ({e.code}): riprova tra poco.") from None
    except OSError as e:
        private = type(e) is urllib.error.URLError and navigator.onLine
        raise ValueError(domande.PRIVATE if private else "Non riesco a raggiungere Google: controlla la connessione e riprova.") from None
    return f"google.{fmt}", b"\n".join(rows)


async def together(coros):
    return await asyncio.gather(*coros)


TASKS: set = set()


def start(coro):
    t = asyncio.ensure_future(coro)
    TASKS.add(t)  # senza un riferimento il lavoro può sparire a metà
    t.add_done_callback(TASKS.discard)


# ------------------------------------------------------------------ i file dello studente
class File:
    """Un file scelto dallo studente. Resta nel browser: qui gira solo il nome con cui l'ha messo da parte nucleo.js."""

    def __init__(self, key: str, size: int):
        self.key, self.size = key, size

    def __len__(self):
        return self.size

    async def slice(self, a: int, b: int) -> bytes:
        try:
            return (await sito.byte(self.key, a, b)).to_bytes()
        except JsException:  # il browser lascia leggere un file solo finché sul disco resta com'era
            raise ValueError("Il file è cambiato dopo che l'hai scelto, o non c'è più: sceglilo di nuovo.") from None


class Disk(io.RawIOBase):
    """Lo stesso file, come un file aperto di Python."""

    def __init__(self, f: File):
        self.f, self.at = f, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, n, whence=0):
        self.at = n + (0, self.at, self.f.size)[whence]
        return self.at

    def readinto(self, b):
        got = sito.subito(self.f.key, self.at, min(self.at + len(b), self.f.size)).to_bytes()
        b[:len(got)] = got
        self.at += len(got)
        return len(got)


def seekable(data):
    return io.BufferedReader(Disk(data), 1 << 20) if isinstance(data, File) else io.BytesIO(data)


async def digest(data):
    if not isinstance(data, File):
        return hashlib.sha1(data).hexdigest()
    h = hashlib.sha1()
    for a in range(0, data.size, CHUNK):
        h.update(await data.slice(a, a + CHUNK))
    return h.hexdigest()


async def reader(fn, *args):
    name = args[0] if isinstance(args[0], str) else ""
    data = next(a for a in args if isinstance(a, (bytes, File)))
    if name.rsplit(".", 1)[-1].lower() in TEXTS:
        return fn(*[await a.slice(0, a.size) if isinstance(a, File) else a for a in args])
    job = pickle.dumps((fn.__module__, fn.__name__, [None if a is data else a for a in args]))
    try:
        out, files = (await sito.leggi(data.key, to_js(job))).to_py()
    except JsException as e:
        segnala.note(f"lettore: {e.name}")
        if e.name == "QuotaExceededError":
            raise AIError("full", FULL) from None
        raise ValueError(NO_READER if e.name == "NetworkError" else TOO_HEAVY % (name or "Il file")) from None
    for path, raw in files:  # le foto delle domande vere: servono tra un momento, poi si buttano
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(raw)
    out = pickle.loads(out)  # noqa: S301 - lo ha appena scritto l'altro Worker, con questo stesso codice
    if isinstance(out, Exception):
        raise out
    return out


in_use = 0


async def figures(paths, use):
    """I grafici stanno in IndexedDB: si prendono solo per il tempo che servono."""
    global in_use
    in_use += 1
    try:
        names = [p.name for p in paths if not p.exists()]
        for name, raw in (await sito.figure(to_js(names))).to_py() if names else []:
            (FIGS / name).write_bytes(raw)
        return await attesa.value(use())
    finally:
        in_use -= 1
        for p in [] if in_use else FIGS.iterdir():  # solo quando non li usa più nessuno: l'analisi e l'esame possono volere lo stesso
            p.unlink()


# ------------------------------------------------------------------ archivio
PENDING: dict[str, dict] = {"dati": {}, "figure": {}, "arrivi": {}}  # quello che va scritto o tolto (None) alla prossima occasione


def write(path: Path, data: str | bytes) -> None:
    if path.parent == FIGS:
        PENDING["figure"][path.name] = data
        return
    path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
    PENDING["dati"][f"file/{path.relative_to(ROOT).as_posix()}"] = data


def remove(path: Path) -> None:
    if path.parent == FIGS:
        PENDING["figure"][path.name] = None
        return
    path.unlink(missing_ok=True)
    PENDING["dati"][f"file/{path.relative_to(ROOT).as_posix()}"] = None


class Archive(store.Store):
    """I dati stanno in memoria; saved() scrive in IndexedDB solo quello che è cambiato, tutto insieme o niente."""

    def __init__(self, docs: list, settings: str):
        self.docs, self.known, self.old_settings, self.late = docs, {}, settings, {}
        self.turn = asyncio.Lock()
        super().__init__(ROOT)

    def _load(self):
        super()._load()  # verbali e interrogazione in corso: boot li ha già rimessi al loro posto
        for coll, k, text in self.docs:
            if coll in self.data:
                self.data[coll][k] = json.loads(text)
        self.data["settings"] = json.loads(self.old_settings)
        self.known, self.docs = {c: dict(self.data[c]) for c in store.COLLS}, []

    def _save(self):
        pass  # lo fa saved(): dopo ogni richiesta, prima di rispondere

    async def saved(self):
        async with self.turn:  # uno per volta: chi arriva durante una scrittura aspetta la sua
            now = {c: dict(self.data[c]) for c in store.COLLS}
            settings = json.dumps(self.data["settings"], ensure_ascii=False)
            files = {s: dict(d) for s, d in PENDING.items()}
            rows = [["dati", f"doc/{c}/{k}", json.dumps(v, ensure_ascii=False)] for c in now for k, v in now[c].items() if self.known[c].get(k) is not v]
            rows += [["dati", f"doc/{c}/{k}", None] for c in now for k in self.known[c] if k not in now[c]]
            rows += [["dati", "settings", settings]] if settings != self.old_settings else []
            rows += [[s, k, v] for s in files for k, v in files[s].items()]
            if not rows:
                return
            late, self.late = self.late, {(s, k): v for s, k, v in rows}
            try:
                await self._write(rows, late)
            except JsException as e:
                if not late:  # una volta sola: anche il registro occupa spazio, e cambiando ogni volta non farebbe passare le eliminazioni
                    segnala.note(f"archivio: {e.name}")
                raise (AIError("elsewhere", ELSEWHERE) if e.name == "NotAllowedError" else AIError("full", FULL)) from None
            self.known, self.old_settings, self.late = now, settings, {}
            for s in files:
                for k, v in files[s].items():
                    if PENDING[s].get(k) is v:  # se nel frattempo è cambiato di nuovo, resta da scrivere
                        PENDING[s].pop(k, None)


    async def _write(self, rows, late: dict) -> None:
        """late: quello che l'altra volta non è entrato. Se manca spazio si scrive in tre volte, ognuna tutta o niente: via i file già letti, poi
        quello di adesso (se lo studente elimina qualcosa, si libera davvero), poi quello rimasto indietro e l'elenco degli errori."""
        try:
            await sito.salva(to_js(rows))
            return
        except JsException as e:
            if e.name != "QuotaExceededError":
                raise
        read = [r for r in rows if r[0] == "arrivi"]
        behind = [r for r in rows if r not in read and (r[1] == "file/errori.json" or (r[0], r[1]) in late and late[r[0], r[1]] == r[2])]
        for part in (read, [r for r in rows if r not in read and r not in behind], behind):
            if part:
                await sito.salva(to_js(part))


# ------------------------------------------------------------------ richieste della pagina
RUNNING: dict = {}


def _bridge():
    class Bridge(server.make_handler(APP)):
        """La stessa classe che sul computer risponde al browser: qui legge e scrive messaggi, non una connessione."""

        def __init__(self, n: int, method: str, path: str, body):
            self.n, self.command, self.path, self.body, self.live, self.gone, self.cancel = n, method, path, body, False, False, None
            self.headers, self.unread = {"Host": "localhost", "X-VV-Token": APP.token}, len(body)
            self.wfile, self.status, self.heads, self.out = self, 0, {}, []

        def _body(self, most=0):
            return self.body

        def _err(self, status, message, code="error"):
            super()._err(507 if code == "full" else status, message, code)  # 507: la pagina mostra l'avviso dello spazio (pagina.js)

        def send_response(self, code, message=None):
            self.status, self.heads, self.out = code, {}, []

        def send_header(self, k, v):
            self.heads[k] = v

        def end_headers(self):
            self.live = "Content-Length" not in self.heads  # arriva poco per volta
            if self.live:
                sito.inizio(self.n, self.status, _js(self.heads))

        def write(self, b):
            if self.gone:
                raise BrokenPipeError
            if self.live:
                sito.pezzo(self.n, to_js(b))
            else:
                self.out.append(b)
            return len(b)

        def flush(self):
            pass

        async def reply(self):
            if PC_ONLY.match(self.path):
                self._err(404, "Questa funzione c'è solo nel programma per computer.", "pc")
            else:
                await self._answer(getattr(self, "_" + self.command.lower()))
            if self.live:
                return
            if isinstance(self.body, File):  # letto, o impossibile da leggere: non va ripreso
                PENDING["arrivi"].update({self.body.key + x: None for x in ("", "/letto", "/pagina", "/volte")})
            openrouter = APP.router.openrouter
            if openrouter._try != APP.store.settings.get("openrouterTry"):  # la pagina va sul sito di OpenRouter e poi torna: il tentativo deve restare
                APP.store.update_settings({"openrouterTry": openrouter._try})
            try:
                await APP.store.saved()
            except AIError as e:  # il lavoro resta in memoria: si riprova alla prossima richiesta. Chi legge soltanto ha comunque la sua risposta
                if self.command != "GET":
                    self._err(409, e.message, e.code)
            sito.inizio(self.n, self.status, _js(self.heads))
            sito.pezzo(self.n, to_js(b"".join(self.out)))
    return Bridge


async def request(n: int, method: str, path: str, body: str, key: str, size: int) -> None:
    h = RUNNING[n] = BRIDGE(n, method, path, File(key, size) if key else body.encode("utf-8") if isinstance(body, str) else body.to_bytes())
    try:
        await h.reply()
        sito.fine(n)
    except Exception as e:  # la pagina deve avere sempre una risposta
        segnala.crash("sito")
        sito.rotto(n, str(e)[:200])
    finally:
        RUNNING.pop(n, None)


def abort(n: int) -> None:
    if h := RUNNING.get(n):
        h.gone = True
        if h.cancel:
            h.cancel.set()


# ------------------------------------------------------------------ avvio
async def boot(rows, back: str, env) -> str:
    """rows: quello che c'è in archivio. back: l'indirizzo a cui torna OpenRouter. Restituisce i nomi dei grafici ancora in uso."""
    global APP, BRIDGE, AIError, domande, segnala, server
    os.environ.update(env.to_py())
    for name, fn in {"wait": wait, "open": open_, "read": read, "Lines": Lines, "together": together, "start": start, "digest": digest,
                     "seekable": seekable, "reader": reader, "figures": figures}.items():
        setattr(attesa, name, fn)
    store.atomic_write, store.remove = write, remove  # prima di importare il resto, che prende questi nomi
    from vv import domande, segnala, server
    from vv.ai import AIError, Router
    Router.ORDER, Router.QUICK = ("openrouter", "groq"), ("groq", "openrouter")  # per l'analisi prima chi vede i grafici
    for d in ("materiali", "figure", "sessioni", "backup", "ai-lavoro"):
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    docs, settings = [], "{}"
    for k, v in rows.to_py():
        kind, _, rest = k.partition("/")
        if kind == "doc":
            docs.append([*rest.split("/", 1), v])
        elif kind == "file":
            (ROOT / rest).write_bytes(v.encode("utf-8") if isinstance(v, str) else v)
        elif k == "settings":
            settings = v
    APP = server.App(ROOT, Archive(docs, settings))
    APP.back = back
    APP.router.by_name = {n: p for n, p in APP.router.by_name.items() if n in Router.ORDER}
    APP.router.openrouter.resume(APP.store.settings.get("openrouterTry"))
    domande.fetch_google = fetch_google
    server.open_url = lambda *a, **k: False  # la pagina di OpenRouter la apre il browser
    BRIDGE = _bridge()
    return json.dumps([f.get("file") for f in APP.store.all("figures")])
