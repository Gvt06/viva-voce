"""Collaudo nel browser di stop e pausa della voce, con Azure, Kokoro ed Edge finti e voce del browser simulata.
Uscire da dove la voce è partita la ferma; ridisegnare la stessa schermata no; la pausa tiene il segno e non chiede
altre frasi; la dettatura zittisce il docente; il docente non parla in un'altra schermata.
Uso: python tests/e2e_stop.py <cartella-screenshot>"""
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

from fake_azure import AzureFinto
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-stop-"))
(TMP / "dati" / "voce").mkdir(parents=True)
(TMP / "dati" / "voce" / "pronta.json").write_text(json.dumps({"ok": True, "rtf": 0.6}), "utf-8")
LOG, EDLOG = TMP / "voce.log", TMP / "edge.log"
PORT = 8818
AZ = AzureFinto()
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_AZURE_BASE=AZ.url, VIVAVOCE_HOME=str(TMP / "dati"),
           FAKE_CLAUDE_PY=sys.executable, PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"], FAKE_VOCE_LOG=str(LOG),
           VIVAVOCE_VOCE_WORKER=json.dumps([sys.executable, str(ROOT / "tests" / "fake_voce.py")]),
           VIVAVOCE_EDGE=json.dumps([sys.executable, str(ROOT / "tests" / "fake_edge.py")]), FAKE_EDGE_LOG=str(EDLOG), FAKE_EDGE_PASSO="0.8")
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
fails = []

# voce del browser simulata: ogni frase dura 0,6 s; cancel() interrompe quella in corso e svuota la coda (come Chrome)
MOCK = r"""
(() => {
  window.__bs = [];
  let q = [], cur = null, t = 0;
  class U { constructor(t){ this.text = t; } }
  window.SpeechSynthesisUtterance = U;
  const next = () => { cur = q.shift(); if (!cur) return; window.__bs.push('start:' + cur.text); cur.onstart && cur.onstart();
    t = setTimeout(() => { const u = cur; cur = null; u.onend && u.onend(); next(); }, 600); };
  const synth = {getVoices: () => [{name: 'Elsa', lang: 'it-IT'}], addEventListener(){},
    speak(u){ q.push(u); if (!cur) next(); },
    cancel(){ window.__bs.push('cancel'); clearTimeout(t); const all = [cur, ...q].filter(Boolean); q = []; cur = null; all.forEach(u => u.onerror && u.onerror({error: 'interrupted'})); }};
  Object.defineProperty(window, 'speechSynthesis', {value: synth, configurable: true});
  class SR { start(){ } stop(){ setTimeout(() => this.onend && this.onend(), 30); } abort(){ this.stop(); } }
  window.SpeechRecognition = SR; window.webkitSpeechRecognition = SR;
})();
"""
EXPLAIN = ("La gittata sistolica dipende dal precarico e dalla contrattilità del cuore. "
           "Quando aumenta il ritorno venoso aumenta anche la forza della contrazione successiva. "
           "Questo è il meccanismo di Frank e Starling, che adatta la gittata al ritorno venoso. "
           "Un aumento della contrattilità sposta la curva verso l'alto e a sinistra.")


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def kokoro():
    return len(LOG.read_text("utf-8").splitlines()) if LOG.exists() else 0


def edge():  # frasi lette da Edge
    return [json.loads(x)["testo"] for x in EDLOG.read_text("utf-8").splitlines() if '"legge"' in x] if EDLOG.exists() else []


try:
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(URL).read().decode()).group(1)

    def put(path, doc):
        urllib.request.urlopen(urllib.request.Request(URL + path, data=json.dumps(doc).encode(), method="PUT",
                                                      headers={"X-VV-Token": tok, "Content-Type": "application/json"}))
    put("api/settings", {"micChecked": True, "azureKey": "chiave-giusta", "azureRegion": "westeurope"})
    put("api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    put("api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": "Ciclo cardiaco",
                              "summary": "", "points": ["Sistole e diastole"], "questions": [], "links": [], "figures": [], "mastery": 0,
                              "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": 1,
                              "explain": {"text": EXPLAIN, "at": int(time.time() * 1000), "figCodes": {}}})
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        ctx.add_init_script(MOCK)
        page = ctx.new_page()

        def ev(js):
            return page.evaluate(js)

        def heard():  # quante frasi sono state chieste o dette, con qualsiasi voce
            return len(AZ.seen) + kokoro() + len(edge()) + ev("window.__bs.filter(x => x.startsWith('start:')).length")

        def until(fn, secs=10):
            t = time.time()
            while time.time() - t < secs:
                if fn():
                    return True
                time.sleep(0.1)
            return False

        def voce():
            return ev("document.body.dataset.voce")

        def speaking():
            return voce() == "on" and until(lambda: ev("document.body.classList.contains('speaking')"), 8)

        def silent(what):  # niente suona e nessuna frase nuova viene chiesta per 1,5 s
            n = heard(); time.sleep(1.5)
            ok(voce() == "off" and not ev("document.body.classList.contains('speaking')") and heard() == n, what)

        def explain():  # dalla pagina della materia, come uno studente
            page.goto(URL); page.wait_for_selector("#v-home .card")
            page.click("#v-home .card [data-act=open]"); page.click("[data-act=toggle][data-id=t1]")
            page.click("[data-act=explain][data-id=t1]"); page.wait_for_selector("#ex-vc")

        for voice, name in (("isabella", "Azure"), ("elsa", "Edge"), ("sara", "Kokoro"), ("browser", "browser")):
            print(f"== {name}")
            put("api/settings", {"kVoice": voice, "tts": True})
            put("api/current", None)
            explain()
            counts = (len(AZ.seen), len(edge()), kokoro(), ev("window.__bs.filter(x => x.startsWith('start:')).length"))
            page.click("#ex-vc [data-act=vPlay]")
            ok(speaking() and page.inner_text("#ex-vc [data-act=vPlay]") == "Pausa" and page.is_visible("#ex-vc [data-act=vStop]"),
               f"{name}: «Leggimela» becomes «Pausa» with «Ferma» beside it")
            got = (len(AZ.seen) > counts[0], len(edge()) > counts[1], kokoro() > counts[2], ev("window.__bs.filter(x => x.startsWith('start:')).length") > counts[3])
            ok(got == (voice == "isabella", voice == "elsa", voice == "sara", voice == "browser"), f"{name}: the chosen voice speaks {got}")
            time.sleep(0.3)
            page.click("#ex-vc [data-act=vPlay]")
            n = heard(); last = edge()[-1] if voice == "elsa" else ev("window.__bs.filter(x => x.startsWith('start:')).pop() || ''"); time.sleep(1.5)
            ok(page.inner_text("#ex-vc [data-act=vPlay]") == "Riprendi" and voce() == "pausa" and heard() == n
               and not ev("document.body.classList.contains('speaking')"), f"{name}: paused, no new sentences requested")
            n = heard()
            page.click("#ex-vc [data-act=vPlay]")
            ok(speaking() and page.inner_text("#ex-vc [data-act=vPlay]") == "Pausa", f"{name}: «Riprendi» continues")
            if voice == "browser":
                ok(ev("window.__bs.filter(x => x.startsWith('start:')).pop()") == last, "browser: resumes from the start of the current sentence")
            elif voice == "elsa":
                ok(until(lambda: heard() == n + 1) and edge()[-1] == last, "Edge: resumes from the start of the current sentence")
            else:
                ok(heard() == n, f"{name}: resumes the same audio, without asking for the sentence again")
            page.click("#ex-vc [data-act=vStop]")
            silent(f"{name}: «Ferma» stops")
            ok(page.inner_text("#ex-vc [data-act=vPlay]") == "Leggimela" and not page.is_visible("#ex-vc [data-act=vStop]"), f"{name}: back to «Leggimela»")

            # uscire dalla spiegazione con «←» la ferma; «Rigenera» anche
            page.click("#ex-vc [data-act=vPlay]"); speaking()
            page.click("#v-explain [data-act=open]")
            silent(f"{name}: leaving the explanation stops the voice")
            explain(); page.click("#ex-vc [data-act=vPlay]"); speaking()
            page.click("#ex-regen")
            silent(f"{name}: «Rigenera» stops the voice")
            explain(); page.click("#ex-vc [data-act=vPlay]"); speaking()
            page.click(".top nav >> text=Storico")
            silent(f"{name}: top menu stops the voice")

            # anteprima nelle Impostazioni: chiudere la finestra la ferma
            page.click("nav [data-act=settings]"); page.wait_for_selector("#st-vc")
            page.click("#st-vc [data-act=vPlay]")
            ok(speaking() and page.inner_text("#st-vc [data-act=vPlay]") == "Pausa", f"{name}: settings preview with «Pausa»")
            page.click("#m-body .row.end [data-act=close]")
            silent(f"{name}: closing the window stops the preview")

            # interrogazione: il docente parla; ridisegnare non lo ferma; uscire sì; la dettatura lo zittisce
            page.click(".top nav >> text=Materie"); page.wait_for_selector("#v-home .card")
            page.click("#v-home .card [data-act=quick]")
            until(lambda: page.inner_text("#ss-state") == "Tocca a te", 20)
            ok(speaking(), f"{name}: the teacher speaks")
            page.click("#ss-vc [data-act=vPlay]")
            ok(voce() == "pausa" and page.inner_text("#ss-vc [data-act=vPlay]") == "Riprendi", f"{name}: teacher can be paused")
            page.click("#ss-vc [data-act=vPlay]"); speaking()
            page.click("#mic")
            silent(f"{name}: starting dictation stops the teacher")
            page.click("#mic"); time.sleep(0.3)
            page.click("#ss-vc [data-act=vPlay]")
            ok(speaking(), f"{name}: «Ripeti la domanda» reads it again")
            page.click(".top nav >> text=Materie")
            silent(f"{name}: leaving the interrogation stops the teacher")

            # uscire mentre l'AI risponde: la voce non parte dopo, altrove; al ritorno «Ripeti»
            page.click("#v-home [data-go=setup]")  # «Torna all'interrogazione»
            page.wait_for_selector("#v-session:not([hidden])")
            page.fill("#ans", "Il ciclo cardiaco ha sistole e diastole."); page.click("#send")
            page.click(".top nav >> text=Materie")
            time.sleep(4)  # l'AI finta risponde intanto
            silent(f"{name}: the answer arrived while away: nothing is said on another screen")
            page.click("#v-home [data-go=setup]"); page.wait_for_selector("#v-session:not([hidden])")
            page.click("#ss-vc [data-act=vPlay]")
            ok(speaking(), f"{name}: back in the interrogation, «Ripeti la domanda» reads the new question")
            page.screenshot(path=str(OUT / f"s-{voice}.png"))
            page.click("#ss-vc [data-act=vStop]"); silent(f"{name}: «Ferma» in the interrogation")
            put("api/current", None)
        b.close()
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
