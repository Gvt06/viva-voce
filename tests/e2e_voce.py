"""Collaudo nel browser delle voci del docente (Azure e Kokoro finti), dei giorni di studio e del testo letto ad alta voce.
Uso: python tests/e2e_voce.py <cartella-screenshot>"""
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

import ui

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-voce-"))
(TMP / "dati" / "voce").mkdir(parents=True)
(TMP / "dati" / "voce" / "pronta.json").write_text(json.dumps({"ok": True, "rtf": 0.6}), "utf-8")  # voce già scaricata
LOG = TMP / "voce.log"
PORT = 8816
AZ = AzureFinto()
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_AZURE_BASE=AZ.url, VIVAVOCE_HOME=str(TMP / "dati"), FAKE_CLAUDE_PY=sys.executable,
           PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"], FAKE_VOCE_LOG=str(LOG),
           VIVAVOCE_VOCE_WORKER=json.dumps([sys.executable, str(ROOT / "tests" / "fake_voce.py")]))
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


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def spoken():
    return [json.loads(x) for x in LOG.read_text("utf-8").splitlines()] if LOG.exists() else []


try:
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)

    def put(path, doc):
        urllib.request.urlopen(urllib.request.Request(URL + path, data=json.dumps(doc).encode(), method="PUT",
                                                      headers={"X-VV-Token": tok, "Content-Type": "application/json"}))
    put("api/settings", {"micChecked": True})
    put("api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    put("api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": "Ciclo cardiaco",
                              "summary": "", "points": ["Sistole e diastole"], "questions": [], "links": [], "figures": [], "mastery": 0,
                              "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": 1})
    put("api/doc/sessions/s-ieri", {"id": "s-ieri", "at": int(time.time() * 1000) - 86400000, "subjectId": "s1", "subjectName": "Fisiologia",
                                    "mode": "esame", "report": {"voto": 27}})
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        page = b.new_page(viewport={"width": 1280, "height": 900})
        page.goto(isola.door(URL))
        ui.home(page)

        # testo letto ad alta voce: niente elenchi né simboli (F3)
        js = (ROOT / "web" / "app.js").read_text("utf-8")  # il codice vero, non una copia
        fns = re.search(r"const cleanSay = .*?(?=const parseTurn)", js, re.S).group(0)
        said = page.evaluate(fns + "; cleanSay('DOCENTE: **Bene**.\\n- prima cosa\\n2) seconda → terza\\nPressione ≈120 & volume [ok]')")
        ok(said == "Bene.\nprima cosa\nseconda, terza\nPressione circa 120 e volume ok", f"spoken text without lists and symbols: {said!r}")
        ok(page.evaluate(fns + "; sayOf('DOCENTE: Mi dica.\\n<<<JSON>>>\\n{\"valuta\": null}')") == "Mi dica.", "sayOf stops at the JSON")
        ok(page.evaluate(fns + "; [sayOf('Devo salutare lo studente.\\nDOCENTE: Mi dica.'), sayOf('Devo salutare lo studente'), sayOf('{\"valuta\": null}')]") == ["Mi dica.", "", ""],
           "what the AI writes before «DOCENTE:» is never shown nor read")

        # giorni di studio (E2): gentili e nascondibili
        page.screenshot(path=str(OUT / "v0-home-vivace.png"), full_page=True)
        ui.menu(page, "history")
        days = page.inner_text("#v-history .days")
        ok("Negli ultimi 7 giorni hai studiato un giorno" in days and page.locator("#v-history .dots i.on").count() == 1, f"study days: {days[:80]}")

        # Impostazioni: Sara predefinita, anteprima di Nicola con la voce offline
        ui.settings(page, "voce")
        page.wait_for_selector("[data-act=kvPick]")
        ok(page.get_attribute("[data-act=kvPick][data-k=sara]", "aria-pressed") == "true", "Sara is the default voice")
        ok("già su questo computer" in page.text_content("#kv-line"), f"Kokoro already here: {page.text_content('#kv-line')}")
        ok(page.locator("#st-voice").count() == 0, "browser voice list hidden while Kokoro is chosen")
        page.screenshot(path=str(OUT / "v1-impostazioni-voce.png"))
        n0, t0 = len(spoken()), int(time.time() * 1000)
        with page.expect_response("**/api/voce/parla") as r:
            page.click("[data-act=kvPick][data-k=nicola]")
        ok(r.value.request.post_data_json["turn"] >= t0 - 50, "each reading is numbered with the time of the click: with two windows the last one wins")
        ok(r.value.ok and r.value.headers["content-type"] == "audio/wav", "choosing Nicola plays a preview")
        ok(spoken()[n0]["sid"] == 36, f"preview with Nicola's voice: {spoken()[n0:]}")
        dur = page.evaluate("""async () => { const r = await fetch('/api/voce/parla', {method: 'POST', headers: {'X-VV-Token': sessionStorage.getItem('vv-token'),
          'Content-Type': 'application/json'}, body: JSON.stringify({text: 'Prova di decodifica', voice: 'sara'})});
          return (await new AudioContext().decodeAudioData(await r.arrayBuffer())).duration; }""")
        ok(dur > 0.5, f"the browser decodes the float WAV ({dur:.2f} s)")
        page.click("[data-act=kvPick][data-k=browser]")
        ok(page.locator("#st-voice").count() == 1, "choosing the browser voice shows its list")
        page.click("[data-act=kvPick][data-k=sara]")

        # voce naturale: procedura guidata in tre passi, chiave sbagliata spiegata, poi giusta
        page.click("[data-act=kvPick][data-k=isabella]")
        page.wait_for_selector("text=Isabella parla con Microsoft Edge, che qui non c'è")
        for _ in range(5):  # le Impostazioni possono ridisegnarsi proprio ora (stato delle AI)
            if page.get_attribute("#v-more", "open") is None:
                page.click("#v-more summary")
            if page.is_visible("[data-act=azWizard]"):
                break
            time.sleep(0.3)
        page.click("[data-act=azWizard]")
        page.wait_for_selector("#az-key", state="detached")
        ok("Passo 1 di 3" in page.inner_text("#m-body") and "Azure for Students" in page.inner_text("#m-body"), "wizard step 1: free account, students first")
        ok(page.locator("#m-body .btn.pri").count() == 1, "one main button per step")
        page.click("[data-act=azWizard][data-k='2']")
        ok("Free F0" in page.inner_text("#m-body") and page.locator("a.pri[href*='CognitiveServicesSpeechServices']").count() == 1,
           "step 2: create the Speech resource on the free F0 tier")
        page.screenshot(path=str(OUT / "v4-azure-passo2.png"))
        page.click("[data-act=azWizard][data-k='3']")
        page.fill("#az-key", "chiave-sbagliata"); page.fill("#az-region", "West Europe")
        page.click("[data-act=azTry]")
        page.wait_for_selector("#az-msg.err-t")
        ok("Chiavi ed endpoint" in page.inner_text("#az-msg"), f"wrong key explained: {page.inner_text('#az-msg')}")
        page.fill("#az-key", "chiave-giusta")
        page.click("[data-act=azTry]")
        page.wait_for_selector("#az-msg.ok-t")
        ok("Funziona" in page.inner_text("#az-msg") and AZ.seen[-1]["voice"] == "it-IT-IsabellaNeural", "Prova voce: Isabella speaks")
        page.screenshot(path=str(OUT / "v5-azure-funziona.png"))
        page.click("#m-body [data-act=voiceHelp]")
        page.wait_for_selector("#az-used")
        ok(page.get_attribute("[data-act=kvPick][data-k=isabella]", "aria-pressed") == "true", "Isabella becomes the voice")
        ok("su 500.000" in page.inner_text("#az-used"), f"free characters shown: {page.inner_text('#az-used')}")
        for _ in range(5):  # solo per lo screenshot: le Impostazioni possono ridisegnarsi proprio ora (stato delle AI)
            try:
                page.locator("#az-used").scroll_into_view_if_needed(timeout=2000)
                break
            except Exception:
                time.sleep(0.3)
        page.screenshot(path=str(OUT / "v6-impostazioni-azure.png"))
        n = len(AZ.seen)
        page.click("[data-act=kvPick][data-k=diego]")
        for _ in range(40):
            if len(AZ.seen) > n:
                break
            time.sleep(0.1)
        ok(AZ.seen[-1]["voice"] == "it-IT-DiegoNeural", "choosing Diego plays a preview")
        page.click("[data-act=kvPick][data-k=isabella]")
        page.click("#m-body [data-act=close]"); ui.menu(page, "home")

        # interrogazione: Isabella legge il docente frase per frase
        n0 = len(AZ.seen)
        page.click("#v-home .step [data-act=quick]")
        for _ in range(80):  # niente wait_for_function: la CSP della pagina (rimasta attiva) vieta eval
            if page.inner_text("#ss-state") == "Tocca a te":
                break
            time.sleep(0.25)
        for _ in range(40):
            if len(AZ.seen) > n0:
                break
            time.sleep(0.25)
        texts = [x["text"] for x in AZ.seen[n0:]]
        ok(texts and all(x["voice"] == "it-IT-IsabellaNeural" for x in AZ.seen[n0:]), f"the teacher speaks with Isabella: {texts}")
        ok(texts and not any("DOCENTE" in t or "<<<" in t or "{" in t for t in texts), "only the spoken part reaches the voice")
        ok(len(texts) >= 1 and all(len(t) < 250 for t in texts), "one sentence at a time")
        page.screenshot(path=str(OUT / "v2-interrogazione-vivace.png"))

        # Azure guasto: la stessa frase passa a Sara (già scaricata), senza fermarsi
        AZ.fail = 429
        page.goto(isola.door(URL))
        ui.home(page)
        ui.settings(page, "voce")
        page.wait_for_selector("#st-vc [data-act=vPlay]")
        k0 = len(spoken())
        page.click("#st-vc [data-act=vPlay]")
        for _ in range(40):
            if len(spoken()) > k0:
                break
            time.sleep(0.25)
        ok(spoken()[k0:] and spoken()[k0]["sid"] == 35 and spoken()[k0]["text"].startswith("Buongiorno"), f"Azure 429: the same sentence goes to Sara: {spoken()[k0:k0 + 1]}")
        page.wait_for_selector("text=in pausa")
        ok("Per ora parla Sara" in page.inner_text("#m-body"), "settings explain the pause and who speaks now")
        AZ.fail = 0
        page.click("#m-body [data-act=close]")

        # nascondi i giorni di studio
        page.goto(isola.door(URL)); ui.home(page); ui.menu(page, "history")
        page.click("#v-history .days [data-act=hideDays]")
        page.wait_for_selector("#v-history .days", state="detached", timeout=5000)
        ok(True, "study days can be hidden")
        page.goto(isola.door(URL)); ui.home(page); ui.menu(page, "history")
        ok(page.is_visible("#v-history h1") and page.locator("#v-history .days").count() == 0, "and stay hidden")
        ui.menu(page, "home")
        page.emulate_media(color_scheme="dark")
        page.screenshot(path=str(OUT / "v3-home-scuro.png"), full_page=True)
        b.close()
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
