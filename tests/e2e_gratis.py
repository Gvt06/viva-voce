"""Collaudo nel browser delle AI gratuite, con finti locali: OpenRouter con un clic, chiave di Groq incollata dagli appunti,
«Prova tutte», Gemini pieno durante l'interrogazione, verbale lungo con Groq. Uso: python tests/e2e_gratis.py <cartella-screenshot>"""
import isola  # per primo: niente programmi veri nei collaudi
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

import ui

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
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)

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
        page.goto(isola.door(URL)); ui.ready(page)
        ok("collega" not in page.inner_text("body").lower(), "the questions are ready: nothing about the AI until it is needed")
        page.click("#v-home [data-act=first]")
        page.wait_for_selector("#m-body [data-need]")
        said = page.inner_text("#m-body")
        ok("Ci siamo quasi" in said and "Collega l'AI gratuita" in said and "Gemini" not in said and page.locator("#m-body .btn.pri").count() == 1 and "Collega gratis" in page.inner_text("#m-body .btn.pri"),
           "«Cominciamo» without an AI: one step is missing, with one big button; free Gemini is not proposed")
        page.screenshot(path=str(OUT / "g0-primo-avvio.png"))
        page.click("#m-body [data-act=connectOr]")
        page.wait_for_selector("#or-reopen", timeout=15000)
        ok("premi la G di Google, poi «Authorize»" in page.inner_text("#m-body") and page.is_visible("#m-body [data-act=orKey]"), "one click: OpenRouter's page opens and Viva voce waits, with another way out")
        page.screenshot(path=str(OUT / "g1-attesa.png"))
        orr["mode"] = "codice scaduto"
        other = ctx.new_page()
        other.goto(page.get_attribute("#or-reopen", "href"))
        ok(other.url.endswith("/openrouter/no") and "scaduto" in other.inner_text("body") and "Riprova" in other.inner_text("body"), "not connected: the page says why, and what to do")
        other.close()
        orr["mode"] = "ok"
        page.wait_for_selector("#m-body .errbox", timeout=15000)
        box = page.inner_text("#m-body .errbox")
        ok("10 minuti" in box and "Non è andata" not in box and "HTTP" not in box and "Incolla una chiave" in box, f"and Viva voce too, in plain words: {box!r}")
        page.click("#m-body .errbox button:has-text('Riprova')")
        page.wait_for_selector("#or-reopen", timeout=15000)
        other = ctx.new_page()
        other.goto(page.get_attribute("#or-reopen", "href"))
        ok(other.url.endswith("/openrouter/fatto") and "Fatto: OpenRouter è collegato" in other.inner_text("body"), "authorised: «torna su Viva voce»")
        other.screenshot(path=str(OUT / "g2-ritorno.png"))
        other.close()
        ok(until(lambda: "Collegata. Cominciamo?" in page.inner_text("#m-body")) and "Fisiologia, allenamento" in page.inner_text("#m-body") and page.is_visible("#r-go"), "back by itself to what the student wanted: the first two questions")
        ui.chip(page, "AI: OpenRouter")
        page.click("#m-body [data-act=close]"); ui.settings(page, "ai")
        ok(until(lambda: "Pronto" in card("openrouter")), "and in the settings the card is green")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "g3-collegato.png"))

        print("== OpenRouter: «Più modelli gratuiti»")
        sent = lambda: orr["calls"][-1]["provider"]["data_collection"]  # noqa: E731
        ok(not page.is_checked("#or-more") and "possono usare i tuoi testi per addestrarsi" in card("openrouter") and "dati di pazienti" in page.inner_text("#or-more-d"), "the switch starts off, with a clear line")
        priv = lambda: page.text_content(".prov[data-prov=openrouter]")  # noqa: E731  (a un tocco: «Quanto dura e privacy»)
        quiet = lambda: "chiede solo fornitori che non usano i testi per addestrare l'AI" in priv()  # noqa: E731
        warn = lambda: "possono conservare i testi o usarli per addestrare l'AI: non incollare dati di pazienti" in priv()  # noqa: E731
        page.click(".prov[data-prov=openrouter] summary:has-text('privacy')")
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
        page.goto(isola.door(URL)); ui.ready(page); ui.settings(page, "ai"); page.wait_for_selector("#or-more")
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

        print("== collegata mentre si scrive in una finestra")
        page.click("[data-act=orLogin]")
        page.wait_for_selector("#or-reopen", timeout=15000); link = page.get_attribute("#or-reopen", "href")
        page.goto(isola.door(URL)); ui.ready(page); ui.later(page); ui.subject(page); ui.pane(page, "real"); page.click("#v-subject [data-act=realOpen]")
        page.fill("#rq-text", "Mi parli dello shock settico")
        other = ctx.new_page(); other.goto(link); other.close()
        ui.chip(page, "AI: OpenRouter")
        ok(page.is_visible("#rq-text") and page.input_value("#rq-text") == "Mi parli dello shock settico", "the window stays open, with what was being written")
        page.fill("#rq-text", ""); page.click("#m-body [data-act=close]"); ui.settings(page, "ai"); page.wait_for_selector("#or-more")

        put("api/settings", {"openrouterKey": "sk-or-finta-1234"}); page.click("[data-act=provRefresh]")
        ok(until(lambda: page.is_visible("#or-more")) and not page.is_checked("#or-more"), "connected again: the switch is off")

        print("== server gratuiti pieni: si sceglie lì, senza perdere niente")
        MORE, WAIT = "Usa anche i modelli che possono usare i tuoi testi per addestrarsi", "Aspetta e riprova"
        ONLY_MORE = {"deepseek/deepseek-v4:free": "privacy"}  # usa i testi: risponde solo a chi lo permette
        full = lambda: orr.update(calls=[], per={"z-ai/glm-5.3:free": "pieno", **ONLY_MORE})  # noqa: E731
        chosen = lambda: json.loads((TMP / "dati.json").read_text("utf-8"))["settings"].get("openrouterMore")  # noqa: E731
        turn = lambda: until(lambda: page.inner_text("#ss-state") == "Tocca a te")  # noqa: E731
        full()
        page.goto(isola.door(URL)); ui.ready(page); ui.chip(page, "AI: OpenRouter")
        page.click("#v-home [data-act=quick]")
        ok(until(lambda: page.is_visible("#ss-full")) and not page.is_visible("#ss-err"), "the interrogation: the choice is where the question should be")
        box = page.inner_text("#ss-full")
        ok(WAIT in box and MORE in box and "dati di pazienti" in box and "pieni" in box and not chosen(), f"two ways out, one line on patients, nothing switched on by itself: {box!r}")
        ok("Qualcosa si è fermato" not in page.inner_text("#ss-stage") and "typing" not in page.get_attribute("#ss-line", "class"), "no alarm: it only takes a moment")
        page.screenshot(path=str(OUT / "g3c-pieni.png"))
        page.click(f"#ss-full button:has-text('{WAIT}')")
        ok(until(lambda: "da solo" in page.inner_text("#ss-full")) and WAIT not in page.inner_text("#ss-full"), "«Aspetta e riprova»: it says it will try again by itself")
        orr["per"] = dict(ONLY_MORE)
        page.click("#ss-full [data-act=fullNow]")
        ok(turn() and not page.is_visible("#ss-full") and orr["calls"][-1]["provider"]["data_collection"] == "deny", "«Riprova adesso»: a place is free and the question arrives, privacy untouched")
        full(); orr["vieta"] = True
        page.fill("#ans", "La sistole dura circa 0,3 secondi."); page.click("#send")
        until(lambda: page.is_visible("#ss-full"))
        page.click(f"#ss-full button:has-text('{MORE}')")
        ok(until(lambda: "Manca un passo" in page.inner_text("#ss-full")) and chosen() is True, "«Usa anche…», but the account forbids it: the step is explained there")
        ok(page.get_attribute("#ss-full a", "href") == "https://openrouter.ai/settings/privacy" and "free" in page.inner_text("#ss-full") and "train" in page.inner_text("#ss-full"), "with the right page and the words to look for")
        page.screenshot(path=str(OUT / "g3d-passo-sul-sito.png"))
        orr["vieta"] = False
        page.evaluate("dispatchEvent(new Event('focus'))")  # si torna alla finestra del programma
        ok(turn() and orr["calls"][-1]["provider"]["data_collection"] == "allow", "back from the site: it goes on by itself")
        ok(page.inner_text("#ss-log").count("La sistole dura circa") == 1, "with the answer already given, once")
        full(); orr["vieta"] = True
        page.fill("#ans", "Poi viene la diastole."); page.click("#send")
        until(lambda: "Manca un passo" in page.inner_text("#ss-full"))
        page.click("#ss-full [data-act=fullLess]")
        ok(until(lambda: MORE in page.inner_text("#ss-full")) and chosen() is False, "«Lascia stare»: privacy first again, and the choice is still there")
        orr["vieta"] = False; orr["per"] = dict(ONLY_MORE)
        page.click("#ss-full [data-act=fullWait]"); page.click("#ss-full [data-act=fullNow]"); turn()
        page.goto("about:blank")  # aperta, la prima finestra può salvare ancora la sua interrogazione
        urllib.request.urlopen(urllib.request.Request(URL + "api/current", method="DELETE", headers={"X-VV-Token": tok})).read()

        full()
        slow = ctx.new_page(); slow.clock.install(); slow.goto(isola.door(URL)); ui.ready(slow); ui.later(slow)
        ui.subject(slow); slow.click("#sj-list .th"); slow.click("#sj-list [data-act=explain]")
        ok(until(lambda: slow.is_visible("#alert .errbox")) and WAIT in slow.inner_text("#alert") and MORE in slow.inner_text("#alert") and "Non è andata" not in slow.inner_text("#alert"),
           "an explanation: the same choice, in the usual window")
        slow.click(f"#alert button:has-text('{WAIT}')")
        n = len(orr["calls"]); slow.clock.fast_forward(20000); slow.wait_for_timeout(300)
        waiting = len(orr["calls"]) == n and slow.is_visible("#alert .errbox")
        slow.clock.fast_forward(40000)
        ok(waiting and until(lambda: len(orr["calls"]) > n) and until(lambda: "ancora pieni" in slow.inner_text("#alert")), "after the pause it tries by itself; still full: it says so")
        orr["per"] = dict(ONLY_MORE)
        slow.click(f"#alert button:has-text('{WAIT}')"); slow.clock.fast_forward(60000)
        ok(until(lambda: "Spiegazione pronta" in slow.inner_text("#ex-state")) and not slow.is_visible("#alert"), "a place is free: the explanation arrives by itself")
        full()
        slow.click("#ex-regen"); until(lambda: slow.is_visible("#alert .errbox"))
        n = len(orr["calls"])
        slow.click(f"#alert button:has-text('{WAIT}')"); slow.click("#alert [data-act=errClose]"); slow.clock.fast_forward(90000); slow.wait_for_timeout(300)
        ok(len(orr["calls"]) == n and not slow.is_visible("#alert") and slow.is_enabled("#ex-regen"), "«Annulla»: it stops waiting, and the page can still be used")
        slow.close()

        def done(m):
            r = urllib.request.Request(URL + "api/state", headers={"X-VV-Token": tok})
            return next(x for x in json.loads(urllib.request.urlopen(r).read())["materials"] if x["id"] == m).get("analyzedAt")
        up_ = urllib.request.Request(URL + "api/upload?subject=s1&name=Rene.txt", data=("§L Rene :: il glomerulo filtra; il tubulo riassorbe\n" + "Il rene filtra il sangue. " * 30).encode(), method="POST", headers={"X-VV-Token": tok})
        mid = json.loads(urllib.request.urlopen(up_).read())["material"]["id"]
        full()
        page.goto(isola.door(URL)); ui.ready(page); ui.later(page); ui.subject(page); page.click("#sj-line [data-act=prepare]")
        ok(until(lambda: page.is_visible("#v-subject [data-full=job]")) and MORE in page.inner_text("#v-subject [data-full=job]") and not page.is_visible("#alert"), "the analysis: the choice is in the page, not an alarm")
        page.screenshot(path=str(OUT / "g3e-analisi-pieni.png"))
        page.click(".brand")
        ok(until(lambda: page.is_visible("#v-home [data-full=job]")), "and on the first page too")
        page.click(f"#v-home button:has-text('{MORE}')")
        ok(until(lambda: done(mid)) and until(lambda: not page.is_visible("#v-home [data-full=job]")) and chosen() is True, "«Usa anche…»: the analysis starts again by itself")
        put("api/settings", {"openrouterMore": False}); full()
        up_.full_url = URL + "api/upload?subject=s1&name=Polmone.txt"; up_.data = b"Il polmone scambia ossigeno e anidride carbonica con il sangue. " * 30
        mid = json.loads(urllib.request.urlopen(up_).read())["material"]["id"]
        page.goto(isola.door(URL)); ui.ready(page); ui.later(page); ui.subject(page); page.click("#sj-line [data-act=prepare]")
        until(lambda: page.is_visible("#v-subject [data-full=job]"))
        orr["per"] = dict(ONLY_MORE)
        page.goto(isola.door(URL))
        ok(until(lambda: done(mid)), "closed while waiting: opened again, the analysis starts by itself")
        page.goto(isola.door(URL)); ui.ready(page); ui.settings(page, "ai"); page.wait_for_selector("#or-more")

        print("== Groq: chiave dagli appunti")
        ok(page.locator("#altre-ai").get_attribute("open") is None and "Non riesci a entrare?" in page.locator("#altre-ai").inner_html(), "Groq is optional: closed in «Altre AI»")
        page.click("#altre-ai > summary")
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

        print("== con più AI pronte si sceglie quale usare")
        opt = lambda k: page.inner_text(f"#ai-pick [data-k={k}]")
        ok(page.get_attribute("#ai-pick [data-k=auto]", "aria-pressed") == "true" and "✓ Pronto" in opt("groq") and "✓ Pronto" in opt("openrouter") and "Da collegare" in opt("chatgpt"), "the picker shows each AI's state, and which one is in use")
        now = page.text_content("#ai-chip")
        page.click("#ai-pick [data-k=chatgpt]")
        page.wait_for_selector("#ai-pick-msg:has-text('Prima collega ChatGPT')")
        ok(page.evaluate("document.activeElement.closest('.prov')?.dataset.prov") == "chatgpt" and page.text_content("#ai-chip") == now and page.get_attribute("#ai-pick [data-k=auto]", "aria-pressed") == "true",
           "an AI to connect is not chosen: focus and message on its steps")
        page.click("#ai-pick [data-k=openrouter]")
        page.wait_for_selector("#ai-pick [data-k=openrouter][aria-pressed=true]")
        ui.chip(page, "AI: OpenRouter")
        ok("Prima collega" not in page.inner_text("#ai-pick-msg"), "one click switches to a ready one")
        page.click("#ai-pick [data-k=auto]"); page.wait_for_selector("#ai-pick [data-k=auto][aria-pressed=true]")
        page.click("#m-body [data-act=close]")

        print("== Gemini scelto a mano e pieno: si continua con un'altra")
        put("api/settings", {"provider": "gemini"}); put("api/settings", {"geminiKey": None})
        ok(json.loads((TMP / "dati.json").read_text("utf-8"))["settings"]["provider"] == "auto", "«Scollega» on the AI in use: back to «Automatica»")
        put("api/settings", {"geminiKey": fake_gemini.KEY})
        put("api/settings", {"provider": "gemini"})
        page.goto(isola.door(URL)); ui.ready(page); ui.chip(page, "AI: Gemini"); ui.later(page)
        ui.subject(page); page.click("#sj-top [data-act=custom]"); ui.picks(page, "tops"); page.click("#qt-tutte"); page.click("#su-go")
        ok(until(lambda: "Continuo con Groq" in page.inner_text("#note")) and "Per oggi le domande gratuite di Gemini sono finite" in page.inner_text("#note"), f"one line says why: {page.inner_text('#note')!r}")
        page.screenshot(path=str(OUT / "g5-continua-con.png"))
        ok(until(lambda: page.inner_text("#ss-state") == "Tocca a te") and groq["calls"] and page.text_content("#ai-chip") == "AI: Groq" and not page.is_visible("#ss-err"), "and the interrogation goes on by itself")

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
        page.goto(isola.door(URL)); page.wait_for_selector("#v-home .item[data-id=s2]")

        def subj():
            r = urllib.request.Request(URL + "api/state", headers={"X-VV-Token": tok})
            return next(x for x in json.loads(urllib.request.urlopen(r).read())["subjects"] if x["id"] == "s2")
        ok(until(lambda: len(subj().get("realSeen") or {}) == 72, 60), "72 sheets and 60 past questions: all compared")
        links = subj()["realLinks"]
        ok(len(links) == 60 and all(l["t"] for l in links.values()), "every question found its sheets")
        big = max(c["chars"] for c in groq["calls"])
        ok(big <= 21000, f"in small pieces ({len(groq['calls'])} requests, the longest {big} characters)")
        page.click("#v-home .item[data-id=s2]"); page.click("#sj-top [data-act=custom]"); ui.picks(page, "tops"); page.click("#qt-tutte"); page.uncheck("#su-all")
        page.fill("#su-find", "scheda 0"); page.click("#v-setup .tr [type=checkbox] >> nth=0")
        page.click("#su-go")
        ok(until(lambda: page.inner_text("#ss-state") == "Tocca a te"), "a sheet with four long figures: the interrogation starts")
        ok(max(c["chars"] for c in groq["calls"]) <= 21000, "and stays within the limit")
        put("api/settings", {"geminiKey": fake_gemini.KEY})
        G["mode"], n = "ok", len(groq["calls"])
        page.goto(isola.door(URL)); page.click("[data-act=resume]")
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
