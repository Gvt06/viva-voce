"""Collaudo nel browser di «Segnala un problema» e dell'avviso di versione nuova (GitHub finto): dal menu, accanto agli errori, da tastiera,
con il programma chiuso, su schermo stretto. Uso: python tests/e2e_segnala.py <cartella-screenshot>"""
import isola  # per primo: niente programmi veri nei collaudi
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
sys.path.insert(0, str(ROOT / "tests"))
import fake_github  # noqa: E402

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-segnala-"))
PORT, KEY = 8853, "gsk_ChiaveFinta0123456789abcdef"
clean = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if d and not any((Path(d) / n).exists() for n in ("claude", "claude.exe", "claude.cmd")))
env = dict(os.environ, VIVAVOCE_HOME=str(TMP), PATH=clean, VIVAVOCE_GITHUB=fake_github.start(), VIVAVOCE_GROQ_BASE="http://127.0.0.1:9", VIVAVOCE_VOCE_BASE="http://127.0.0.1:9")
env.pop("ANTHROPIC_API_KEY", None)
fake_github.STATE["rel"] = fake_github.release("9.0.1")
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
fails, errs = [], []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def until(fn, secs=15):
    t = time.time()
    while time.time() - t < secs:
        try:
            if fn():
                return True
        except Exception:  # la finestra si sta ridisegnando
            pass
        time.sleep(0.1)
    return False


try:
    until(lambda: urllib.request.urlopen(URL + "api/ping", timeout=1).status == 200, 40)
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)

    def put(path, doc):
        urllib.request.urlopen(urllib.request.Request(URL + path, data=json.dumps(doc).encode(), method="PUT", headers={"X-VV-Token": tok, "Content-Type": "application/json"}))
    put("api/settings", {"micChecked": True, "onboarded": True, "tts": False, "groqKey": KEY})
    put("api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    put("api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": "Ciclo cardiaco", "summary": "", "points": ["Sistole e diastole"],
                              "questions": ["Che cosa succede durante la sistole?"], "links": [], "figures": [], "mastery": 0, "attempts": 0, "gaps": [], "hist": [], "at": 1})
    put("api/doc/sessions/s-ieri", {"id": "s-ieri", "at": 1, "subjectId": "s1", "subjectName": "Fisiologia", "mode": "esame", "report": {"voto": 27}})  # le proposte arrivano dopo la prima interrogazione
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=URL.rstrip("/"))
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        out = lambda: page.inner_text("#tl-out")  # noqa: E731

        print("== avviso di versione nuova")
        page.goto(isola.door(URL))
        ok(until(lambda: "È uscita la versione 9.0.1: ora il docente aspetta" in page.inner_text("#news")), "one line with what changes")
        ok(page.get_attribute("#news a", "href").startswith("https://github.com/Gvt06/viva-voce/releases/"), "«Scarica» goes to the official file")
        page.screenshot(path=str(OUT / "s1-versione-nuova.png"))
        page.route("https://github.com/**", lambda r: r.fulfill(body="finto"))
        page.click("#news a")
        ok(until(lambda: "materie e progressi restano" in page.inner_text("#news")) and fake_github.STATE["seen"].__len__() == 1, "after the click: what to do next. One request in all")
        page.goto(isola.door(URL)); page.wait_for_selector("#news")
        page.click("#news [data-act=newsLater]")
        ok(until(lambda: not page.query_selector("#news")), "«Più tardi»: gone")
        page.goto(isola.door(URL)); ui.home(page); page.wait_for_timeout(600)
        ok(not page.query_selector("#news") and len(fake_github.STATE["seen"]) == 1, "and it does not come back today")

        print("== segnala un problema: dal menu")
        ui.menu(page, "tell")
        ok(until(lambda: "DATI TECNICI" in out()) and page.evaluate("document.activeElement.id") == "tl-said", "the window opens on the box to write in")
        page.keyboard.type(f"Ho premuto «Interrogami» e non succede niente. La chiave è {KEY}")
        ok(until(lambda: "Ho premuto «Interrogami» e non succede niente." in out()), "the whole text is on screen while writing")
        ok(KEY not in out() and "[tolto]" in out() and str(TMP) not in out() and "Fisiologia" not in out(), "without the key typed by mistake, the folder or the subject")
        page.screenshot(path=str(OUT / "s2-segnala.png"))
        page.click("[data-act=tellCopy]")
        ok(until(lambda: "Copiato" in page.inner_text("#tl-msg")) and page.evaluate("navigator.clipboard.readText()").replace("\r\n", "\n").strip() == out().strip(), "«Copia» copies exactly that text")
        with page.expect_download() as d:
            page.click("[data-act=tellSave]")
        ok(re.fullmatch(r"segnalazione-\d{4}-\d\d-\d\d\.txt", d.value.suggested_filename) and Path(d.value.path()).read_text("utf-8").strip() == out().strip(), "«Salva file» saves exactly that text")
        page.keyboard.press("Escape")
        ok(page.is_hidden("#tell") and page.evaluate("document.activeElement.closest('#menu') !== null"), "Esc closes it and the keyboard goes back to the menu")

        print("== accanto agli errori")
        ui.settings(page, "aiuto"); page.wait_for_selector("#st-news")
        ok(re.search(r"Versione \d+\.\d+\.\d+", page.inner_text("#m-body")) and page.is_checked("#st-news"), "Impostazioni: the version, and the switch for the notice")
        page.uncheck("#st-news")
        until(lambda: json.loads((TMP / "dati.json").read_text("utf-8"))["settings"].get("updates") is False)
        ok(json.loads((TMP / "dati.json").read_text("utf-8"))["settings"].get("updates") is False, "the notice can be turned off")
        page.keyboard.press("Escape")
        page.route("**/api/doc/subjects/**", lambda r: r.fulfill(status=500, json={"error": "Errore inatteso: finto", "code": "internal"}))
        page.click("#v-home .item[data-act=open]"); ui.more(page, "editSubj"); page.click("#m-body details.opt > summary"); page.fill("#f-notes", "Nota scritta a mano"); page.click("#f-save")
        page.wait_for_selector(".errbox [data-act=tell]")
        page.screenshot(path=str(OUT / "s3-errore.png"))
        page.click(".errbox [data-act=tell]")
        ok(until(lambda: "La chiave è" in out() and "Schermata: subject" in out()), "from the error box: what was written before is still there")
        page.click("[data-act=tellClose]")
        ok(page.is_visible(".errbox") and page.is_hidden("#tell"), "closing it, the error and the window below are still there")
        page.unroute("**/api/doc/subjects/**")
        page.goto(isola.door(URL)); ui.home(page)
        ok(page.url == URL, f"l'indirizzo con cui si è aperta non resta scritto ({page.url})")
        page.reload(); ui.home(page)
        ok(page.is_visible("#v-home .step"), "ricaricando, la pagina funziona ancora")
        bare = ctx.new_page()
        bare.goto(URL)
        ok(until(lambda: "dalla sua icona" in bare.inner_text(".closed")), "in un'altra scheda l'indirizzo da solo non basta, e la pagina dice come si apre")
        bare.close()
        page.click("#v-home .step [data-act=quick]")
        ok(until(lambda: page.is_visible("#ss-err [data-act=tell]")), "beside the error of the interrogation too")
        page.screenshot(path=str(OUT / "s4-errore-interrogazione.png"))
        page.click("#ss-err [data-act=tell]")
        ok(until(lambda: "Groq: offline" in out() and "Schermata: session" in out()), "the text says which AI did not answer and why")
        page.keyboard.press(" ")
        ok(page.input_value("#tl-said").endswith(" ") and not page.evaluate("document.body.classList.contains('listening')"), "the space bar writes, it does not start the microphone")
        page.keyboard.press("Escape")
        page.evaluate("setTimeout(() => { null.x; }, 0)"); page.wait_for_timeout(200)
        page.click("#ss-err [data-act=tell]")
        ok(until(lambda: "TypeError" in out()) and "Cannot read" not in out(), "an error of the page is there, without its message")
        page.keyboard.press("Escape")
        page.click(".brand")
        ok(not page.query_selector("#news"), "no notice of new versions with an interrogation open")
        errs.clear()

        print("== telefono e programma chiuso")
        page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(300)
        ok(page.evaluate("document.documentElement.scrollWidth") <= 390 and page.is_visible("#menu > summary"), "narrow screen: the menu fits")
        page.screenshot(path=str(OUT / "s5-stretto.png"))
        srv.terminate(); srv.wait(10)
        ui.menu(page, "tell")
        ok(until(lambda: "non risponde: si è chiuso" in out()) and "ULTIMI ERRORI" in out() and KEY not in out(), "the program has closed: the report still works, and still hides the key")
        page.screenshot(path=str(OUT / "s6-programma-chiuso.png"))
        b.close()
finally:
    srv.terminate()
ok(not errs, f"no errors in the page {errs[:3] or ''}")
print("\nTUTTO OK" if not fails else f"\n{len(fails)} FALLITI")
sys.exit(1 if fails else 0)
