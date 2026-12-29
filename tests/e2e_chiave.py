"""Collaudo nel browser: con una chiave API di Anthropic nel computer, lo studente sceglie piano o chiave.
La scelta nelle Impostazioni non le chiude; una richiesta all'AI prima della scelta apre la domanda; il claude finto
riceve la chiave solo dopo «Usa la chiave».
Uso: python tests/e2e_chiave.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import ui

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-chiave-"))
LOG = TMP / "claude.log"
PORT = 8819
env = dict(os.environ, VIVAVOCE_HOME=str(TMP / "dati"), FAKE_CLAUDE_PY=sys.executable, FAKE_CLAUDE_LOG=str(LOG),
           PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"], ANTHROPIC_API_KEY="sk-finta-di-prova")
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try:
        urllib.request.urlopen(URL + "api/ping", timeout=1)
        break
    except Exception:
        time.sleep(0.2)
fails = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def calls():
    return [json.loads(x) for x in LOG.read_text("utf-8").splitlines()] if LOG.exists() else []


try:
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)
    prov = json.loads(urllib.request.urlopen(urllib.request.Request(URL + "api/providers?refresh=1", headers={"X-VV-Token": tok})).read())
    if [p for p in prov["providers"] if p["name"] == "claude"][0].get("version") != "0.0.0-finto":
        sys.exit("Il comando claude trovato non è quello finto dei test: mi fermo per non consumare il tuo piano.")

    def put(path, doc):
        urllib.request.urlopen(urllib.request.Request(URL + path, data=json.dumps(doc).encode(), method="PUT",
                                                      headers={"X-VV-Token": tok, "Content-Type": "application/json"}))
    put("api/settings", {"micChecked": True, "onboarded": True})
    put("api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    put("api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": "Ciclo cardiaco",
                              "summary": "", "points": ["Sistole e diastole"], "questions": [], "links": [], "figures": [], "mastery": 0,
                              "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": 1})
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True).new_page()
        page.goto(isola.door(URL)); ui.ready(page); ui.later(page)

        print("== una richiesta all'AI prima della scelta")
        ui.subject(page, "Fisiologia"); page.click("[data-act=toggle][data-id=t1]")
        page.click("[data-act=explain][data-id=t1]")
        page.wait_for_selector("#modal [data-bill=modal]", timeout=15000)
        ok("chiave API di Anthropic" in page.inner_text("#m-body") and page.locator("#m-body button.pri").count() == 1,
           "the question opens, with one primary button")
        ok(not calls(), "no request reached Claude before the choice")
        page.screenshot(path=str(OUT / "k1-piano-o-chiave.png"))
        page.click("#m-body [data-k=piano]")
        page.wait_for_selector("#modal", state="hidden")
        try:  # la nota arriva dopo il controllo delle AI, che su un PC lento dura più di mezzo secondo
            page.wait_for_function("document.querySelector('#note').textContent.includes('Riprova')", timeout=10000)
        except Exception:
            pass
        ok("Riprova" in page.inner_text("#note"), f"after the choice: retry ({page.inner_text('#note')!r})")
        page.click("#ex-regen")
        page.wait_for_function("document.querySelector('#ex-body') && document.querySelector('#ex-body').innerText.length > 20", timeout=20000)
        ok(calls() and not calls()[-1]["has_api_key"], "plan chosen: the key does not reach Claude Code")

        print("== nelle Impostazioni")
        ui.settings(page, "ai")
        page.wait_for_selector(".prov[data-prov=claude]")
        ok("Paghi con il tuo piano" in page.inner_text(".prov[data-prov=claude]"), "settings show the plan is used")
        page.click(".prov[data-prov=claude] [data-act=claudeBill]")
        page.wait_for_function("document.querySelector('.prov[data-prov=claude]').innerText.includes('la chiave API')", timeout=10000)
        ok(not page.is_hidden("#modal") and page.inner_text("#m-title") == "AI che ti interroga", "choosing inside Settings keeps them open")
        page.screenshot(path=str(OUT / "k2-impostazioni-chiave.png"))
        page.click("[data-act=close] >> nth=0")
        n = len(calls())
        page.click("#ex-regen")
        until = time.time() + 20
        while time.time() < until and len(calls()) == n:
            time.sleep(0.2)
        ok(len(calls()) > n and calls()[-1]["has_api_key"], "key chosen: Claude Code receives it")
        b.close()
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
