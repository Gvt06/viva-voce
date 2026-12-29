"""Collaudo della dettatura che non trascrive (come Edge in Italia nel 2026): microfono finto che «parla»,
riconoscimento vocale finto che non restituisce nulla. Viva voce deve mostrare il livello del microfono,
smettere di ascoltare e spiegare cosa fare (Chrome, oppure Windows + H).
Uso: python tests/e2e_dettatura.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

import ui

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-dett-"))
voice = TMP / "voce.wav"  # 12 s di tono continuo: per il livello del microfono è «qualcuno che parla»
with wave.open(str(voice), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * 220 * i / 16000))) for i in range(16000 * 12)))
PORT = 8815
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_HOME=str(TMP / "dati"), PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"],
           FAKE_CLAUDE_PY=sys.executable)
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
MOCK = r"""
(() => {
  class U { constructor(t){ this.text = t; } }
  window.SpeechSynthesisUtterance = U;
  Object.defineProperty(window, 'speechSynthesis', {configurable: true, value: {getVoices: () => [], cancel(){}, addEventListener(){},
    speak(u){ setTimeout(() => { u.onstart && u.onstart(); u.onend && u.onend(); }, 5); }}});
  class SR { start(){ window.__srStarts = (window.__srStarts || 0) + 1; } stop(){ setTimeout(() => this.onend && this.onend(), 20); }
             abort(){ setTimeout(() => this.onend && this.onend(), 20); } }
  window.SpeechRecognition = SR; window.webkitSpeechRecognition = SR;
})();
"""
fails = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


try:
    import re
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)

    def put(path, doc):
        urllib.request.urlopen(urllib.request.Request(URL + path, data=json.dumps(doc).encode(), method="PUT",
                                                      headers={"X-VV-Token": tok, "Content-Type": "application/json"}))
    put("api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    put("api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": "Ciclo cardiaco",
                              "summary": "", "points": ["Sistole e diastole"], "questions": [], "links": [], "figures": [], "mastery": 0,
                              "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": 1})
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                     f"--use-file-for-fake-audio-capture={voice}"])
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True, permissions=["microphone"])
        ctx.add_init_script(MOCK)
        page = ctx.new_page()
        page.goto(isola.door(URL))
        ui.home(page)
        page.click("#v-home .item[data-act=open]")
        page.click("#v-subject .th")
        page.click("#v-subject .tb [data-act=one]")
        page.wait_for_selector("#mc-try")
        ok("Google, Microsoft o Apple" in page.inner_text("#m-body"), "before speaking, who writes down the voice is named")
        page.click("#mc-try")
        page.wait_for_function("document.querySelector('#mc-out').textContent.includes('Ti sento ma la dettatura non scrive')", timeout=15000)
        ok(True, "microphone check: hears the voice, says dictation does not write and what to do")
        page.screenshot(path=str(OUT / "d0-prova-microfono.png"))
        ok(page.is_hidden("#mc-go") and page.inner_text("#mc-skip") == "Salta" and page.inner_text("#mc-try") == "Riprova", "and the two ways out: try again, or go on without it")
        page.click("#mc-skip")
        page.wait_for_function("document.querySelector('#ss-state').textContent === 'Tocca a te'", timeout=20000)
        page.click("#mic")
        page.wait_for_function("parseFloat(document.querySelector('#mic-level').style.width) > 5", timeout=6000)
        ok(page.evaluate("document.body.classList.contains('listening')"), "while listening the microphone level is shown and moves")
        page.screenshot(path=str(OUT / "d1-livello.png"))
        page.wait_for_function("document.querySelector('#note').textContent.includes('non sta trascrivendo')", timeout=15000)
        txt = page.inner_text("#note")
        ok("Windows + H" in txt or "Dettatura del Mac" in txt, f"tells what to do: {txt[:140]}")
        page.wait_for_function("document.querySelector('#ss-state').textContent === 'Tocca a te'", timeout=5000)
        ok(page.evaluate("document.activeElement.id") == "ans", "stops listening and puts the cursor in the answer box")
        page.screenshot(path=str(OUT / "d2-avviso.png"))
        b.close()
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
