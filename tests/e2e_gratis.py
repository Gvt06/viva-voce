"""Collaudo nel browser delle AI gratuite, con finti locali: OpenRouter con un clic, chiave di Groq incollata dagli appunti,
«Prova tutte», Gemini pieno durante l'interrogazione, verbale lungo con Groq. Uso: python tests/e2e_gratis.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente programmi veri nei collaudi)
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import fake_gemini  # noqa: E402
import fake_openai  # noqa: E402

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-gratis-"))
gsrv = ThreadingHTTPServer(("127.0.0.1", 0), fake_gemini.H)
threading.Thread(target=gsrv.serve_forever, daemon=True).start()
G = fake_gemini.STATE
gbase, groq = fake_openai.start("gsk_finta_groq_1234567890", ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"])
obase, orr = fake_openai.start("sk-or-finta-1234", ["z-ai/glm-5.3:free", "deepseek/deepseek-v4:free"])
PORT = 8836
clean = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if d and not any((Path(d) / n).exists() for n in ("claude", "claude.exe", "claude.cmd")))
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_HOME=str(TMP), PATH=clean, VIVAVOCE_GEMINI_BASE=f"http://127.0.0.1:{gsrv.server_address[1]}",
           VIVAVOCE_GROQ_BASE=gbase, VIVAVOCE_OPENROUTER_BASE=obase, VIVAVOCE_OPENROUTER_SITE=obase.removesuffix("/v1"))
env.pop("ANTHROPIC_API_KEY", None)
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
fails, errs = [], []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def until(fn, secs=20):
    t = time.time()
    while time.time() - t < secs:
        try:
            if fn():
                return True
        except Exception:  # la finestra si sta ridisegnando
            pass
        time.sleep(0.1)
    return False


def up():
    return urllib.request.urlopen(URL + "api/ping", timeout=1).status == 200


try:
    until(up)
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(URL).read().decode()).group(1)

    def put(path, doc):
        urllib.request.urlopen(urllib.request.Request(URL + path, data=json.dumps(doc).encode(), method="PUT",
                                                      headers={"X-VV-Token": tok, "Content-Type": "application/json"}))
    put("api/settings", {"micChecked": True, "onboarded": True, "tts": False})
    put("api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    for k in range(4):
        put(f"api/doc/topics/t{k}", {"id": f"t{k}", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": f"Argomento {k}: ciclo cardiaco",
                                     "summary": "", "points": ["Sistole e diastole"], "questions": [f"Domanda pronta {k}?", f"Seconda domanda {k}?"], "links": [], "figures": [], "mastery": 0,
                                     "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": k})
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True)
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=URL.rstrip("/"))
        page = ctx.new_page()
        page.on("pageerror", lambda e: errs.append(str(e)))
        card = lambda k: page.inner_text(f".prov[data-prov={k}]")  # noqa: E731

        print("== primo avvio senza abbonamenti: OpenRouter con un clic")
        page.goto(URL)
        page.wait_for_selector("[data-act=connectOr]")
        ok("Gemini" not in page.inner_text("body"), "free Gemini is not proposed")
        page.evaluate("document.querySelector('.setupai').scrollIntoView({block: 'center'})")  # in un colpo solo: la pagina può ridisegnarsi
        page.screenshot(path=str(OUT / "g0-primo-avvio.png"))
        page.click("[data-act=connectOr]")
        page.wait_for_selector("#or-reopen", timeout=15000)
        ok("Nella pagina che si è aperta accedi" in card("openrouter"), "one click: OpenRouter's page opens and Viva voce waits")
        page.screenshot(path=str(OUT / "g1-attesa.png"))
        other = ctx.new_page()
        other.goto(page.get_attribute("#or-reopen", "href"))
        ok(other.url.endswith("/openrouter/fatto") and "Fatto: OpenRouter è collegato" in other.inner_text("body"), "authorised: «torna su Viva voce»")
        other.screenshot(path=str(OUT / "g2-ritorno.png"))
        other.close()
        ok(until(lambda: "Pronto" in card("openrouter")), "the card turns green by itself")
        ok(page.inner_text("#ai-chip") == "AI: OpenRouter", "and the student can be examined")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "g3-collegato.png"))

        print("== OpenRouter: «Più modelli gratuiti»")
        sent = lambda: orr["calls"][-1]["provider"]["data_collection"]  # noqa: E731
        ok(not page.is_checked("#or-more") and "alcuni fornitori possono conservare i testi o usarli per addestrare l'AI" in page.inner_text("#or-more-d"), "the switch starts off, with a clear line")
        quiet = lambda: "chiede solo fornitori che non usano i testi per addestrare l'AI" in card("openrouter")  # noqa: E731
        warn = lambda: "possono conservare i testi o usarli per addestrare l'AI: non incollare dati di pazienti" in card("openrouter")  # noqa: E731
        ok(quiet() and "fino a 55 giorni" in card("openrouter") and not warn() and not page.is_visible("#or-more-site"), "privacy first, and who keeps the texts for a while is named")
        orr["vieta"], held = True, []
        page.route("**/api/providers*", lambda r: held.append(r))  # ricontrollare le AI è lento
        page.focus("#or-more"); page.keyboard.press("Space")
        ok(until(lambda: warn() and held) and not quiet() and not page.is_visible("#or-more-site"), "the privacy line changes at once, without waiting for the AIs to be checked again")
        for r in held:
            r.continue_()
        page.unroute("**/api/providers*")
        ok(until(lambda: page.is_visible("#or-more-site")) and page.get_attribute("#or-more-site a", "href") == "https://openrouter.ai/settings/privacy", "the account forbids those models: one sentence and the link to the right page")
        ok(page.is_checked("#or-more") and page.evaluate("document.activeElement.id") == "or-more" and warn(), "on from the keyboard, which stays there")
        page.evaluate("document.querySelector('.prov[data-prov=openrouter]').scrollIntoView({block: 'center'})")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "g3b-piu-modelli.png"))
        orr["vieta"] = False
        page.click("#or-more-site [data-act=provRefresh]")
        ok(until(lambda: not page.is_visible("#or-more-site")) and page.is_checked("#or-more"), "changed on the site and «Ricontrolla»: the sentence goes away")
        page.click("[data-act=provTest][data-k=openrouter]")
        ok(until(lambda: "✓ Funziona" in card("openrouter")) and sent() == "allow", "a question now reaches the other providers too")
        page.goto(URL); page.click("#ai-chip"); page.wait_for_selector("#or-more")
        ok(page.is_checked("#or-more"), "the choice is remembered")
        page.route("**/api/settings", lambda r: r.abort())
        page.click("#or-more")
        ok(until(lambda: "Scelta non salvata" in page.inner_text("#m-body .errbox")) and page.is_checked("#or-more") and warn(), "if it cannot be saved: a message, and the page shows the choice still in force")
        page.unroute("**/api/settings")
        with page.expect_response("**/api/providers*"):
            page.click("[data-act=provRefresh]")
        page.wait_for_timeout(300)
        ok(page.is_visible("#m-body .errbox") and not page.get_attribute("#m-body .errbox", "role"), "the message stays until the student closes it, even if the page redraws, and is read aloud only once")
        page.click("#m-body .errbox [data-act=errClose]")
        page.click("#or-more")
        ok(until(quiet) and not warn() and not page.is_checked("#or-more"), "off again")
        page.click("[data-act=provTest][data-k=openrouter]")
        ok(until(lambda: "✓ Funziona" in card("openrouter")) and sent() == "deny", "and only the providers that do not train on the texts are asked")
        with page.expect_response("**/api/providers*"):
            page.click("#or-more")
        until(lambda: page.is_checked("#or-more") and warn())
        page.click("[data-act=keyDel][data-k=openrouter]")
        ok(until(lambda: page.is_visible("[data-act=orLogin]")) and quiet() and not page.is_visible("#or-more"), "«Scollega»: the privacy choice goes back to the start")
        put("api/settings", {"openrouterKey": "sk-or-finta-1234"}); page.click("[data-act=provRefresh]")
        ok(until(lambda: page.is_visible("#or-more")) and not page.is_checked("#or-more"), "connected again: the switch is off")

        print("== Groq: chiave dagli appunti")
        page.evaluate("navigator.clipboard.writeText('una frase qualsiasi')")
        page.click("[data-act=keySave][data-k=groq]")
        ok(until(lambda: "non è una chiave: copiala dalla pagina di Groq" in card("groq")), "something else in the clipboard: explained")
        page.evaluate("navigator.clipboard.writeText('gsk_finta_groq_1234567890')")
        page.click("[data-act=keySave][data-k=groq]")
        ok(until(lambda: "✓ Funziona. Ha risposto in" in card("groq")), f"«Incolla e prova»: a real question is answered: {card('groq')[:160]!r}")

        def by_hand(key):
            if not page.is_visible("#key-groq"):
                page.click("[data-prov=groq] summary")
            page.fill("#key-groq", key); page.click("[data-act=keySave][data-k=groq]")
        by_hand("gsk_sbagliata_1234567890")
        ok(until(lambda: "non è valida" in card("groq")), "wrong key typed by hand: explained")
        by_hand("gsk_finta_groq_1234567890")
        until(lambda: "✓ Funziona" in card("groq"))
        put("api/settings", {"geminiKey": fake_gemini.KEY})
        G["mode"] = "429"
        page.click("[data-act=provRefresh]")
        ok(until(lambda: "Pronto" in card("gemini")) and "Non la consigliamo più" in card("gemini") and "gratis" not in card("gemini").lower(), "who already had Gemini keeps it, with one sentence on Google's rule")
        ok(page.locator("#altre-ai .prov").last.get_attribute("data-prov") == "gemini", "last of the list")
        page.click("[data-act=provTestAll]")
        ok(until(lambda: "finite: tornano domani" in card("gemini") and "✓ Funziona" in card("groq") and "✓ Funziona" in card("openrouter")), "«Prova tutte»: who answers and who is full")
        page.evaluate("document.querySelector('.prov[data-prov=groq]').scrollIntoView({block: 'center'})")  # in un colpo solo: la pagina può ridisegnarsi
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "g4-prova-tutte.png"))
        page.click("#m-body [data-act=close]")

        print("== Gemini scelto a mano e pieno: si continua con un'altra")
        put("api/settings", {"provider": "gemini"}); put("api/settings", {"geminiKey": None})
        ok(json.loads((TMP / "dati.json").read_text("utf-8"))["settings"]["provider"] == "auto", "«Scollega» on the AI in use: back to «Automatica»")
        put("api/settings", {"geminiKey": fake_gemini.KEY})
        put("api/settings", {"provider": "gemini"})
        page.goto(URL); page.wait_for_selector("#v-home .card")
        until(lambda: page.inner_text("#ai-chip") == "AI: Gemini")
        page.click("#v-home .card [data-act=open]"); page.click(".sh [data-act=custom]"); page.click("#qt-tutte"); page.click("#su-go")
        ok(until(lambda: "Continuo con Groq" in page.inner_text("#note")) and "Per oggi le domande gratuite di Gemini sono finite" in page.inner_text("#note"), f"one line says why: {page.inner_text('#note')!r}")
        page.screenshot(path=str(OUT / "g5-continua-con.png"))
        ok(until(lambda: page.inner_text("#ss-state") == "Tocca a te") and groq["calls"] and page.inner_text("#ai-chip") == "AI: Groq" and not page.is_visible("#ss-err"), "and the interrogation goes on by itself")

        print("== interrogazione lunga e verbale con Groq")
        for p in ("geminiKey", "openrouterKey"):
            put("api/settings", {p: None})
        long = "La gittata sistolica dipende dal precarico, dal postcarico e dalla contrattilità. " * 22  # circa 1800 caratteri
        n = 0
        while n < 40:
            until(lambda: page.inner_text("#ss-state") == "Tocca a te" or page.is_visible("#v-report"), 30)
            if page.is_visible("#v-report"):
                break
            page.fill("#ans", long); page.click("#send"); n += 1
            page.wait_for_timeout(120)
        ok(until(lambda: page.is_visible("#v-report"), 40), f"after {n} long answers the report arrives")
        rep = [c for c in groq["calls"] if "Hai appena interrogato lo studente" in c["text"]]
        turns = [c["chars"] for c in groq["calls"] if "conduce" in c["text"] or c not in rep]
        ok(rep and rep[-1]["chars"] <= 21000 and max(turns) <= 21000, f"report in the short version ({rep[-1]['chars'] if rep else 0} characters), longest turn {max(turns)}")

        print("== un corso grande con Groq soltanto")
        groq["calls"].clear()
        words = ["Shigella", "Salmonella", "Klebsiella", "Pseudomonas", "Neisseria", "Haemophilus", "Bordetella", "Legionella", "Brucella", "Francisella", "Yersinia", "Vibrio"]
        real = [f"Mi parli di {w}: domanda {k}" for w in words for k in range(5)]
        put("api/doc/subjects/s2", {"id": "s2", "name": "Microbiologia", "notes": "", "style": "equilibrato", "at": 2, "real": real})
        fig = {"id": "fg1", "subjectId": "s2", "materialId": None, "page": 1, "file": "x.png", "useful": True, "title": "Curva", "desc": "Asse delle ascisse con il tempo. " * 75, "questions": ["Mi descriva la curva"], "at": 1}
        for k in range(4):
            put(f"api/doc/figures/fg{k}", {**fig, "id": f"fg{k}"})
        for k, w in enumerate(words * 6):
            put(f"api/doc/topics/m{k}", {"id": f"m{k}", "subjectId": "s2", "materialId": None, "materials": [], "src": "programma", "title": f"{w}, scheda {k}", "summary": "",
                "points": [f"{w} punto numero {j} con una spiegazione abbastanza lunga da occupare spazio nella richiesta" for j in range(12)], "questions": [], "links": [],
                "figures": ["fg0", "fg1", "fg2", "fg3"] if k == 0 else [], "mastery": 0, "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": 10 + k})
        page.goto(URL); page.wait_for_selector("#v-home .card")

        def subj():
            r = urllib.request.Request(URL + "api/state", headers={"X-VV-Token": tok})
            return next(x for x in json.loads(urllib.request.urlopen(r).read())["subjects"] if x["id"] == "s2")
        ok(until(lambda: len(subj().get("realSeen") or {}) == 72, 60), "72 sheets and 60 past questions: all compared")
        links = subj()["realLinks"]
        ok(len(links) == 60 and all(l["t"] for l in links.values()), "every question found its sheets")
        big = max(c["chars"] for c in groq["calls"])
        ok(big <= 21000, f"in small pieces ({len(groq['calls'])} requests, the longest {big} characters)")
        page.click("#v-home .card [data-act=open][data-id=s2]"); page.click(".sh [data-act=custom]"); page.click("#qt-tutte"); page.uncheck("#su-all")
        page.fill("#su-find", "scheda 0"); page.click("#v-setup .tr [type=checkbox] >> nth=0")
        page.click("#su-go")
        ok(until(lambda: page.inner_text("#ss-state") == "Tocca a te"), "a sheet with four long figures: the interrogation starts")
        ok(max(c["chars"] for c in groq["calls"]) <= 21000, "and stays within the limit")
        put("api/settings", {"geminiKey": fake_gemini.KEY})
        G["mode"], n = "ok", len(groq["calls"])
        page.goto(URL); page.click("[data-act=resume]")
        until(lambda: page.inner_text("#ss-state") == "Tocca a te")
        G["calls"].clear()
        for k in (3, 5, 7):
            page.fill("#ans", long); page.click("#send")
            until(lambda: page.inner_text("#ss-state") == "Tocca a te" and page.locator("#ss-log > li").count() >= k)
        ok(len(groq["calls"]) == n + 3 and not G["calls"],
           f"with Gemini too: a shorter text and Groq goes on, without using Gemini's few questions ({len(G['calls'])})")
        ok(not errs, f"no errors in the page: {errs}")
        b.close()
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
