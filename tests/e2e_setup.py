"""Collaudo del primo avvio su un computer senza Claude Code (solo Linux: simula installer, terminale e login).
Clic su «Collega Claude Code» -> installazione -> finestra di accesso -> collegato -> «Chiudi Viva voce» spegne il programma.
Uso: python tests/e2e_setup.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import ui

if not sys.platform.startswith("linux"):
    print("Collaudo del primo avvio: solo su Linux (simula terminale e installer). Saltato.")
    sys.exit(0)

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
PORT = 8814
TMP = Path(tempfile.mkdtemp(prefix="vv-setup-"))
home, data, fakebin = TMP / "home", TMP / "dati", TMP / "bin"
for d in (home, data, fakebin):
    d.mkdir()
# finto terminale: esegue lo script di accesso in sottofondo, come farebbe una finestra vera
term = fakebin / "xterm"
term.write_text('#!/bin/sh\nshift\n"$@" </dev/null >/dev/null 2>&1 &\n')
term.chmod(term.stat().st_mode | stat.S_IEXEC)
# PATH senza nessun claude vero
clean_path = os.pathsep.join([str(fakebin)] + [d for d in os.environ["PATH"].split(os.pathsep) if d and not (Path(d) / "claude").exists()])
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", HOME=str(home), PATH=clean_path, VIVAVOCE_HOME=str(data), VIVAVOCE_TEST_INSTALLER=str(ROOT / "tests" / "fake_installer.py"),
           FAKE_CLAUDE_LOGGED="0", FAKE_CLAUDE_LOGIN_FILE=str(TMP / "accesso-fatto"))
env.pop("ANTHROPIC_API_KEY", None)
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try:
        urllib.request.urlopen(URL + "api/ping", timeout=1)
        break
    except Exception:
        time.sleep(0.2)

fails, errors = [], []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True).new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.click("[data-act=noFiles]", timeout=30000); page.click("[data-act=startText]")
        page.fill("#f-name", "Fisiologia"); page.fill("#f-mtext", "§L Rene :: il glomerulo filtra; il tubulo riassorbe\n" + "Il rene filtra il sangue. " * 30)
        page.click("#f-add")
        page.wait_for_selector("#v-home [data-step=ai]", timeout=20000)
        ok(page.locator("#v-home [data-act=connectClaude]").count() == 1 and "Ho letto il suo testo" in page.inner_text("#v-home"), "letto il testo, senza AI: la home propone anche «Collega Claude»")
        page.screenshot(path=str(OUT / "s1-primo-avvio.png"), full_page=True)
        page.click("[data-act=connectClaude]")
        page.wait_for_selector(".prov .busybar", timeout=10000)
        ok("Scarico Claude Code" in page.inner_text(".prov[data-prov=claude]"), "installazione partita da sola")
        page.screenshot(path=str(OUT / "s2-installazione.png"))
        page.wait_for_function("document.querySelector('.prov[data-prov=claude]') && document.querySelector('.prov[data-prov=claude]').textContent.includes('Accedi nella pagina')", timeout=30000)
        ok(True, "installato: si apre l'accesso e Viva voce aspetta")
        page.screenshot(path=str(OUT / "s3-accesso.png"))
        ui.chip(page, "AI: Claude Code", 40000)
        ok((home / ".local" / "bin" / "claude").exists(), "Claude Code installato nella cartella dell'utente")
        ui.ready(page)
        ok(page.is_hidden("#modal") and "Sono pronto" in page.inner_text("#v-home"), "dopo l'accesso, senza toccare nulla: la finestra si chiude e le domande si preparano")
        page.screenshot(path=str(OUT / "s4-collegato.png"))
        ui.settings(page, "ai")
        ok("Collegato" in page.inner_text(".prov[data-prov=claude]"), "nelle Impostazioni: collegato")
        page.click("#m-body .back"); page.click("#m-body [data-k=aiuto]")
        page.click("[data-act=quitApp]")
        page.click("#a-yes")
        page.wait_for_selector(".closed", timeout=5000)
        for _ in range(40):
            if srv.poll() is not None:
                break
            time.sleep(0.25)
        ok(srv.poll() is not None, "«Chiudi Viva voce» spegne il programma")
        ok(not (data / "avvio.json").exists(), "nessun file di avvio rimasto")
        b.close()
finally:
    if srv.poll() is None:
        srv.terminate()
print("RESULT:", "ALL OK" if not fails and not errors else f"{len(fails)} failed, {len(errors)} page errors {errors[:3]}")
sys.exit(1 if fails or errors else 0)
