"""Misura dei tempi dell'interfaccia (non fa parte dei collaudi): apertura, cambio schermata, avvio dell'interrogazione.
Server vero, Claude Code finto, browser senza grafica. Mediana di 7 prove. Uso: python tests/misura_tempi.py"""
import isola  # noqa: F401  (per primo: niente Codex vero)
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="vv-misura-"))
PORT = 8817
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_HOME=str(TMP), FAKE_CLAUDE_PY=sys.executable,
           PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"])
env.pop("ANTHROPIC_API_KEY", None)
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try:
        urllib.request.urlopen(URL + "api/ping", timeout=1)
        break
    except Exception:
        time.sleep(0.2)
N = 7
try:
    import re
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(URL).read().decode()).group(1)

    def put(path, doc):
        urllib.request.urlopen(urllib.request.Request(URL + path, data=json.dumps(doc).encode(), method="PUT",
                                                      headers={"X-VV-Token": tok, "Content-Type": "application/json"}))
    put("api/settings", {"micChecked": True, "tts": False})
    put("api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    for i in range(12):
        put(f"api/doc/topics/t{i}", {"id": f"t{i}", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma",
                                     "title": f"Argomento {i}", "summary": "", "points": ["Punto"], "questions": [], "links": [], "figures": [],
                                     "mastery": 0, "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": 1})
    res = {"apertura": [], "cambio schermata": [], "avvio interrogazione (schermata)": [], "avvio interrogazione (prima domanda)": []}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 1280, "height": 900})
        page.goto(URL); page.wait_for_selector("#v-home .card")
        for _ in range(N):
            t = time.perf_counter(); page.goto(URL); page.wait_for_selector("#v-home .card", state="visible")
            res["apertura"].append(time.perf_counter() - t)
            time.sleep(0.6)  # come una persona: si clicca dopo aver visto la schermata
            t = time.perf_counter(); page.click(".top nav >> text=Storico"); page.wait_for_selector("#v-history:not([hidden])", state="visible")
            res["cambio schermata"].append(time.perf_counter() - t)
            page.click(".top nav >> text=Materie"); page.wait_for_selector("#v-home .card", state="visible")
            time.sleep(0.6)  # come una persona: si clicca dopo aver visto la schermata
            t = time.perf_counter(); page.click("#v-home .card [data-act=quick]"); page.wait_for_selector("#v-session:not([hidden])", state="visible")
            res["avvio interrogazione (schermata)"].append(time.perf_counter() - t)
            page.wait_for_selector("#ss-state:text('Tocca a te')", timeout=30000)
            res["avvio interrogazione (prima domanda)"].append(time.perf_counter() - t)
            put("api/current", None)
        b.close()
    for k, v in res.items():
        print(f"{k}: {statistics.median(v) * 1000:.0f} ms (min {min(v) * 1000:.0f}, max {max(v) * 1000:.0f})")
finally:
    srv.terminate()
