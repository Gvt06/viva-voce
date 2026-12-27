"""Il sito nei collaudi: costruito in una cartella temporanea, servito su questo computer e aperto in un browser vero."""
from __future__ import annotations

import isola  # noqa: F401  (per primo)
import json
import re
import shutil
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "sito")]
import costruisci  # noqa: E402
import servi  # noqa: E402

FAILS: list[str] = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


@contextmanager
def site():
    """(indirizzo dell'app, cartella del sito): si può cambiare un file per simulare un guasto."""
    tmp = Path(tempfile.mkdtemp(prefix="vv-sito-"))
    out = costruisci.build(tmp / "sito")
    h = out / "_headers"  # le AI finte stanno su questo computer: solo nei collaudi la pagina può chiamarle
    h.write_text(re.sub(r"connect-src 'self'", "connect-src 'self' http://127.0.0.1:*", h.read_text("utf-8")), "utf-8")
    srv = servi.serve(out)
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
        try:
            yield ctx
        finally:
            ctx.close()
    shutil.rmtree(tmp, ignore_errors=True)


def watch(page) -> list[str]:
    """Gli errori della pagina e degli aiutanti: alla fine non ce ne devono essere. In Safari una pagina chiusa mentre carica dà «access control checks»."""
    bad: list[str] = []
    note = lambda kind, text: None if "access control checks" in text or "Load failed" in text else bad.append(f"{kind}: {text[:300]}")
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
        if x := fn():
            return x
        time.sleep(0.15)
    raise AssertionError(f"non è successo in {secs:.0f} s: {what}")


def end():
    if FAILS:
        print(f"\n{len(FAILS)} controlli falliti:", *FAILS, sep="\n  ")
        sys.exit(1)
    print("Tutto bene.")
