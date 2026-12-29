"""Le schermate principali non ricrescono: parole, cose da toccare e altezza, con 14 argomenti, su un telefono da 375×812 e su uno da 360×640.
I limiti sono in tests/ui.py. Uso: python tests/e2e_misure.py <cartella-screenshot>"""
import isola  # per primo: niente AI vere nei collaudi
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

import fake_openai
import ui

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-misure-"))
KEY, PORT, DAY = "sk-or-v1-finta-abcdef0123456789", 8847, 86400
obase, orr = fake_openai.start(KEY, ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free"])
clean = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if d and not any((Path(d) / n).exists() for n in ("claude", "claude.exe", "claude.cmd")))
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_HOME=str(TMP / "dati"), PATH=clean, VIVAVOCE_OPENROUTER_BASE=obase, VIVAVOCE_OPENROUTER_SITE=obase.removesuffix("/v1"))
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
SIZES = [(375, 812), (360, 640)]
CHAPTERS = {"Cuore": ["Ciclo cardiaco", "Curva pressione-volume", "Potenziale d'azione cardiaco", "Gittata cardiaca", "Legge di Frank-Starling", "Toni cardiaci"],
            "Circolo": ["Pressione arteriosa", "Barocettori", "Microcircolo e forze di Starling", "Ritorno venoso"],
            "Respiro": ["Volumi polmonari", "Compliance", "Scambi alveolari", "Trasporto dell'ossigeno"]}
fails, errs = [], []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def req(method, path, body=None):
    r = urllib.request.Request(URL + path, method=method, headers={"X-VV-Token": TOK, "Content-Type": "application/json"}, data=None if body is None else json.dumps(body).encode())
    return json.loads(urllib.request.urlopen(r).read() or b"{}")


def subject(sid, name, chapters, studied=0):
    now, groups = int(time.time()), {}
    for k, (chapter, title) in enumerate((c, t) for c, ts in chapters.items() for t in ts):
        groups[f"{sid}{k}"] = chapter
        row = {"id": f"{sid}{k}", "subjectId": sid, "materialId": None, "materials": [], "src": "programma", "title": title, "summary": "", "points": ["Definizione", "Valori normali"], "questions": [f"Mi parli di: {title}."],
               "links": [], "figures": [], "mastery": 0, "attempts": 0, "gaps": [], "hist": [], "interval": 0, "at": k}
        if k < studied:
            row |= {"attempts": 1, "mastery": 50, "last": 60, "lastAt": (now - 4 * DAY) * 1000, "due": time.strftime("%Y-%m-%d", time.localtime(now - DAY)), "interval": 1, "gaps": ["Valori normali"]}
        req("PUT", f"api/doc/topics/{sid}{k}", row)
    req("PUT", f"api/doc/subjects/{sid}", {"id": sid, "name": name, "at": 1, "style": "equilibrato", "notes": "", "groups": groups})


def sizes(page, what):
    """La stessa schermata sui due telefoni."""
    for w, h in SIZES:
        page.set_viewport_size({"width": w, "height": h})
        ok(*ui.small(page, what))
        page.screenshot(path=str(OUT / f"m-{what.replace(' ', '-')}-{w}.png"), full_page=True)


def new_student(page):
    page.goto(isola.door(URL))
    page.wait_for_selector(f"{ui.STEP}[data-step=empty]")
    sizes(page, "prima apertura")
    page.set_input_files("#h-files", str(ROOT / "tests" / "fixtures" / "prova_grafici.pdf"))
    page.wait_for_selector(f"{ui.STEP}[data-step=ai]")
    sizes(page, "file letto")
    orr["wait"] = 5  # l'AI ci pensa: si vede «Preparo le domande»
    req("PUT", "api/settings", {"openrouterKey": KEY, "tts": False, "micChecked": True})
    page.goto(isola.door(URL))
    page.wait_for_selector(f"{ui.STEP}[data-step=prep]")
    sizes(page, "prepara")
    orr["wait"] = 0
    ui.ready(page)
    sizes(page, "pronto")


def every_day(page):
    for s in req("GET", "api/state")["subjects"]:
        req("DELETE", f"api/doc/subjects/{s['id']}")
    subject("f", "Fisiologia", CHAPTERS, 2)
    subject("a", "Anatomia", {"Torace": ["Cuore e pericardio", "Polmoni"], "Addome": ["Fegato"]})
    subject("b", "Biochimica", {})
    ago = (int(time.time()) - DAY) * 1000
    req("PUT", "api/doc/sessions/x", {"id": "x", "subjectId": "f", "subjectName": "Fisiologia", "mode": "esame", "at": ago, "end": ago + 600000, "report": {"voto": 26}})
    page.goto(isola.door(URL))
    page.wait_for_selector("#v-home .items")
    sizes(page, "materie")
    ui.subject(page, "Fisiologia")
    ok(page.locator("#sj-list .sec").count() == len(CHAPTERS), "14 argomenti, raccolti nei loro capitoli")
    sizes(page, "materia")
    page.click("#sj-top [data-act=custom]")
    page.wait_for_selector("#su-go")
    sizes(page, "scegli le domande")
    ok(page.inner_text("#su-n").startswith("4"), "si parte da 4 domande")
    ui.settings(page)
    sizes(page, "impostazioni")
    page.keyboard.press("Escape")
    ui.menu(page, "history")
    sizes(page, "storico")
    page.evaluate("history.back()")  # anche nel programma: il tasto «indietro» del mouse risale, non esce
    page.wait_for_selector("#v-home:not([hidden]) .items")
    ok(page.url == URL, "«indietro» dallo storico torna alle materie")


try:
    for _ in range(50):
        try:
            urllib.request.urlopen(URL + "api/ping", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    TOK = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 375, "height": 812}, has_touch=True).new_page()
        page.set_default_timeout(15000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        new_student(page)
        every_day(page)
        ok(not errs, f"nessun errore nella pagina {errs}")
        b.close()
finally:
    srv.terminate()
print("Tutto bene" if not fails else f"{len(fails)} problemi")
sys.exit(bool(fails))
