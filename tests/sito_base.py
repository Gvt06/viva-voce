"""Il sito nei collaudi: costruito in una cartella temporanea, servito su questo computer e aperto in un browser vero."""
from __future__ import annotations

import isola  # noqa: F401  (per primo)
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
from contextlib import contextmanager, suppress
from pathlib import Path

import pymupdf
from playwright.sync_api import Error as PageError
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "sito")]
import costruisci  # noqa: E402
import servi  # noqa: E402

FAILS: list[str] = []
DIED = 75  # il codice d'uscita se il browser si chiude da solo: run_all.py rifà quella parte una volta
PATHS: list[str] = []  # quello che le pagine hanno chiesto al sito
# il lettore salva ogni mezzo secondo e non ogni quattro: su un computer veloce il PDF di prova finirebbe prima di vedere una pagina
OFTEN = {"lettore.js": lambda t: t.replace("await py.pyimport('lettore')", "await (py.runPython('import lettore; lettore.EVERY = 0.5'), py.pyimport('lettore'))")}
DOWN = threading.Event()  # il sito non risponde: come senza rete, ma uguale in tutti i browser
LOST: dict[str, int] = {}  # file che arrivano a metà, perché la rete è caduta, e per quante volte


# tutto l'elemento è sullo schermo, e niente gli sta sopra
seen = lambda page, q: page.evaluate("""q => { const e = document.querySelector(q), r = e.getBoundingClientRect(); if (!r.width || r.top < 0 || r.bottom > innerHeight + 1) return false;
  const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !!top && (e === top || e.contains(top)); }""", q)


# WebKit su Windows a volte arrotonda al secondo prima l'ora di un file che finisce in un secondo esatto, crede che sia cambiato e non lo legge più
for f in (ROOT / "tests" / "fixtures").iterdir():
    os.utime(f, (int(f.stat().st_mtime) + .5,) * 2)


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def attempt(what: str, run) -> None:
    """Una parte del collaudo: se si ferma lo dice, e quelle dopo si provano lo stesso, con la rete."""
    DOWN.clear()
    LOST.clear()
    try:
        run()
    except Exception:  # noqa: BLE001
        traceback.print_exc(file=sys.stdout)
        ok(False, f"{what}: si è fermata a metà")


class Seen(servi.Handler):
    def do_GET(self):
        name = self.path.split("?")[0].rsplit("/", 1)[-1]
        if DOWN.is_set() or LOST.get(name):
            self.close_connection = True
            if LOST.get(name):
                LOST[name] -= 1
                self.send_response(200)
                self.send_header("Content-Type", self.guess_type(self.path))
                self.send_header("Content-Length", "99")
                self.end_headers()
                self.wfile.write(b"a meta")
            return
        PATHS.append(self.path)
        super().do_GET()


@contextmanager
def site(packs: dict | None = None, swap: dict | None = None):
    """(indirizzo dell'app, cartella del sito): si può cambiare un file per simulare un guasto. packs: i pacchetti facoltativi, di solito finti;
    swap: file del sito da cambiare (nome → testo nuovo, o funzione che lo ricava da quello vero), per esempio l'aiutante della voce."""
    tmp = Path(tempfile.mkdtemp(prefix="vv-sito-"))
    out = costruisci.build(tmp / "sito", packs or {})
    for name, text in (swap or {}).items():
        f = out / "app" / name
        new = text(f.read_text("utf-8")) if callable(text) else text
        assert not callable(text) or new != f.read_text("utf-8"), f"{name}: non c'è più quello che il collaudo voleva cambiare"
        f.write_text(new, "utf-8")
    if swap:
        costruisci.worker(out / "app")
    h = out / "_headers"  # le AI finte stanno su questo computer; quelle vere nei collaudi non si possono chiamare nemmeno per sbaglio
    h.write_text(re.sub(r"connect-src [^;]+", "connect-src 'self' http://127.0.0.1:*", h.read_text("utf-8")), "utf-8")
    srv = servi.serve(out, handler=Seen)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}/app/", out
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)


@contextmanager
def browser(name: str = "chromium", **opts):
    """Un browser con una cartella sua, come quello di uno studente: in incognito Safari non mette da parte i file."""
    tmp = tempfile.mkdtemp(prefix="vv-browser-")
    with sync_playwright() as pw:
        ctx = getattr(pw, name).launch_persistent_context(tmp, **opts)
        ctx.set_default_timeout(90000)
        said: list[str] = []

        def hear(m):
            if m.type in ("error", "warning"):
                said.append(f"{m.type}: {m.text[:300]}")
            if m.text.startswith("nucleo"):  # l'aiutante è caduto o non è partito, e riparte da solo: non è un errore, ma si vuole sapere
                print("  nota:", m.text[:300], flush=True)
        ctx.on("console", hear)
        try:
            yield ctx
        except Exception as e:  # che cosa si vedeva quando la prova si è fermata, e che cosa aveva detto il browser
            print("  il browser:", *said[-6:], sep="\n    ", flush=True)
            for i, p in enumerate(ctx.pages):
                f = Path(tempfile.gettempdir()) / f"vv-fermo-{name}-{i}.png"
                with suppress(PageError):
                    p.screenshot(path=str(f))
                    print("  schermata:", f, flush=True)
            if not FAILS and re.search("has been closed|crashed", str(e)):
                print("  Il browser si è chiuso da solo:", str(e)[:200], flush=True)
                raise SystemExit(DIED) from e
            raise
        finally:
            with suppress(PageError):  # se è già chiuso
                ctx.close()
    shutil.rmtree(tmp, ignore_errors=True)


def watch(page) -> list[str]:
    """Gli errori della pagina e degli aiutanti: alla fine non ce ne devono essere. In Safari una pagina chiusa mentre carica dà «access control checks»."""
    bad: list[str] = []
    # «juggler» è Playwright dentro Firefox. Safari scrive tra gli errori anche le risposte 401 e 429 delle AI finte, e quelle che non arrivano perché la prova ha tolto la rete
    # Firefox si lamenta dell'icona, se la pagina se ne va mentre la carica
    fine = re.compile(r"juggler|icona-180\.png\W+A ServiceWorker intercepted|access control checks|Load failed|Failed to load resource: (the server responded with a status of 4(01|29)|Server returned nothing|The network connection was lost|Transferred a partial file|WebKit encountered an internal error)")
    note = lambda kind, text: None if fine.search(text) else bad.append(f"{kind}: {text[:300]}")
    page.on("pageerror", lambda e: note("errore", str(e)))
    page.on("console", lambda m: note(m.type, m.text) if m.type == "error" or m.text.startswith("lettore") else None)
    return bad


CALL = """async ([method, path, body]) => {
  const r = await VV_NET(path, {method, body: body == null ? undefined : JSON.stringify(body)});
  const t = await r.text(); let j = t; try { j = JSON.parse(t); } catch {}
  return [r.status, j];
}"""


def call(page, method, path, body=None):
    return page.evaluate(CALL, [method, path, body])


def loaded(page, secs: float = 90) -> None:
    """La pagina ha i dati. La prima volta Python si prepara: su un computer carico ci mette."""
    until(lambda: page.evaluate("!!window.VV_SITE?.app?.S.loaded"), "il sito pronto", secs)


def upload(page, url, name: str, path: str):
    """Un file del sito dei collaudi, caricato come se lo avesse scelto lo studente."""
    return page.evaluate("""async ([url, name, path]) => {
      const b = await (await fetch(url)).blob(), r = await VV_NET(path, {method: 'POST', body: new File([b], name)});
      return [r.status, await r.json()];
    }""", [url, name, path])


def until(fn, what: str, secs: float = 60):
    """fn() finché dà qualcosa. Non wait_for_function di Playwright: usa eval, che la CSP del sito vieta."""
    stop = time.time() + secs
    while time.time() < stop:
        try:
            if x := fn():
                return x
        except PageError as e:  # la pagina sta cambiando: si guarda tra un momento
            if "context was destroyed" not in str(e) and "navigat" not in str(e):
                raise
        time.sleep(0.15)
    raise AssertionError(f"non è successo in {secs:.0f} s: {what}")


def helped(page, secs: float = 60) -> None:
    """L'aiutante del sito (il service worker) è al lavoro: da qui in poi i grafici non passano dal server e la voce si può tenere."""
    try:
        until(lambda: page.evaluate("!!navigator.serviceWorker.controller"), "l'aiutante del sito", secs)
    except AssertionError as e:
        now = page.evaluate("navigator.serviceWorker.getRegistration().then(r => r ? ['installing', 'waiting', 'active'].map(k => r[k]?.state || '-').join() : 'nessuno')")
        raise AssertionError(f"{e} ({now})") from None


def big_pdf(n: int, sheets: bool = False) -> bytes:
    """Tante pagine con testo, un grafico ogni quattro e una lezione ogni dodici. sheets: ogni lezione ha una riga che per l'AI finta è un argomento."""
    doc = pymupdf.open()
    for i in range(n):
        p = doc.new_page(width=595, height=842)
        head = f"Lezione {i // 12 + 1} - Argomento numero {i // 12 + 1}" if i % 12 == 0 else f"Pagina {i + 1}"
        extra = [f"§L Argomento numero {i // 12 + 1} :: punto primo del {i // 12 + 1}; punto secondo del {i // 12 + 1}"] if sheets and i % 12 == 0 else []
        for k, line in enumerate([head, *extra, *(f"Riga {i}.{k}: il docente spiega con calma e porta molti esempi presi dalla vita." for k in range(24))]):
            p.insert_text((40, 40 + 14 * k), line, fontsize=16 if k == 0 and i % 12 == 0 else 10)
        if i % 4 == 0:
            sh = p.new_shape()
            for k in range(30):
                sh.draw_line((60 + 14 * k, 700 - (k * 37 + i * 11) % 180), (74 + 14 * k, 700 - ((k + 1) * 37 + i * 11) % 180))
            sh.draw_rect((55, 500, 520, 710))
            sh.finish(color=(0.1, 0.2, 0.7), width=2)
            sh.commit()
    return doc.tobytes(deflate=True)


def end():
    if FAILS:
        print(f"\n{len(FAILS)} controlli falliti:", *FAILS, sep="\n  ")
        sys.exit(1)
    print("Tutto bene.")
