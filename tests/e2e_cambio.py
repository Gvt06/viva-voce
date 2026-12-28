"""Collaudo nel browser del cambio di AI: un'interrogazione intera con ognuna (tutte finte), da Claude a OpenRouter a metà e mentre
il docente pensa, OpenRouter muto o pieno, gli argomenti divisi in capitoli. Allo studente non deve mai arrivare un
ragionamento, né scritto né letto ad alta voce, e nessuna attesa deve restare senza risposta. Uso: python tests/e2e_cambio.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente programmi veri nei collaudi)
import json
import os
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import fake_chatgpt  # noqa: E402
import fake_gemini  # noqa: E402
import fake_openai  # noqa: E402
import ui  # noqa: E402

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-cambio-"))
SLOW, LOG = TMP / "attesa.txt", TMP / "claude.log"
gsrv = ThreadingHTTPServer(("127.0.0.1", 0), fake_gemini.H)
threading.Thread(target=gsrv.serve_forever, daemon=True).start()
cbase, gpt = fake_chatgpt.start()
gbase, groq = fake_openai.start("gsk_finta_groq", ["openai/gpt-oss-120b"])
obase, orr = fake_openai.start("sk-or-finta-1234", ["z-ai/glm-5.3:free", "google/gemma-4-31b-it:free"])
orr["meta"] = {"z-ai/glm-5.3:free": {"reasoning": {"mandatory": True, "supported_efforts": ["high", "low"]}}}
os.environ.update({
    "VIVAVOCE_HOME": str(TMP / "dati"), "VIVAVOCE_VOCE_BASE": "http://127.0.0.1:9", "VIVAVOCE_GEMINI_BASE": f"http://127.0.0.1:{gsrv.server_address[1]}",
    "VIVAVOCE_GROQ_BASE": gbase, "VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_CHATGPT_AUTH": cbase, "VIVAVOCE_CHATGPT_API": cbase + "/v1",
    "PATH": str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"], "FAKE_CLAUDE_PY": sys.executable, "FAKE_CLAUDE_DELAY_FILE": str(SLOW), "FAKE_CLAUDE_LOG": str(LOG)})
os.environ.pop("ANTHROPIC_API_KEY", None)
from vv import ai as vai  # noqa: E402
from vv import gratuite, server  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = server.serve(app_dir(), 0)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
gratuite.FreeAI.SILENCE, gratuite.FreeAI.SPEND = {"quick": 2, "default": 2}, {"quick": 5, "default": 6}  # i tempi veri, in piccolo
vai.Router._limit = lambda self, tier, shape: 4 if SLOW.exists() else 60
URL = f"http://127.0.0.1:{app.port}/"
NAMES = {"claude": "Claude Code", "chatgpt": "ChatGPT", "gemini": "Gemini", "groq": "Groq", "openrouter": "OpenRouter"}
SPIA = r"""
(() => {
  window.__voce = []; window.__righe = [];
  window.SpeechSynthesisUtterance = class { constructor(t) { this.text = t; } };
  const synth = {getVoices: () => [{name: 'Microsoft Elsa - Italian (Italy)', lang: 'it-IT'}], cancel() {}, addEventListener() {},
    speak(u) { window.__voce.push(u.text); setTimeout(() => { u.onstart && u.onstart(); setTimeout(() => u.onend && u.onend(), 10); }, 5); }};
  Object.defineProperty(window, 'speechSynthesis', {value: synth, configurable: true});
  addEventListener('DOMContentLoaded', () => new MutationObserver(() => {
    for (const q of ['#ss-line', '#ss-log', '#note', '#ss-err span']) { const t = document.querySelector(q)?.textContent; if (t && window.__righe.at(-1) !== t) window.__righe.push(t); }
  }).observe(document.body, {subtree: true, childList: true, characterData: true}));
})();
"""
fails, errs = [], []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def req(method, path, body=None):
    r = urllib.request.Request(URL + path, method=method, headers={"X-VV-Token": app.token, "Content-Type": "application/json"}, data=None if body is None else json.dumps(body).encode())
    return json.loads(urllib.request.urlopen(r, timeout=60).read() or b"{}")


def topic(sid, k, title, points):
    req("PUT", f"api/doc/topics/{sid}{k}", {"id": f"{sid}{k}", "subjectId": sid, "materialId": None, "materials": [], "src": "programma", "title": title, "summary": "", "points": points,
        "questions": [f"Domanda pronta {k + 1}?"], "links": [], "figures": [], "mastery": 0, "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": k})


def subject(sid, titles, **more):
    req("PUT", f"api/doc/subjects/{sid}", {"id": sid, "name": f"Materia {sid}", "notes": "", "style": "equilibrato", "at": 1, **more})
    for k, t in enumerate(titles):
        topic(sid, k, t, ["Sistole e diastole", "Valvole"])


def mode(how="ok", **per):
    orr.update(mode=how, calls=[], per=per)
    app.router._down.clear()
    for p in (app.router.openrouter, app.router.groq, app.router.gemini):
        p._rest.clear(); p._gone.clear()


def claude_waits(secs):
    SLOW.write_text(str(secs), "utf-8") if secs else SLOW.unlink(missing_ok=True)


try:
    r = req("POST", "api/chatgpt/login")
    urllib.request.urlopen(r["url"], timeout=30).read()
    req("PUT", "api/settings", {"micChecked": True, "onboarded": True, "tts": True, "kVoice": "browser", "geminiKey": fake_gemini.KEY, "groqKey": "gsk_finta_groq", "openrouterKey": "sk-or-finta-1234"})
    app.store.update_settings({"chatgptSeen": True})
    subject("s", ["Ciclo cardiaco", "Gittata cardiaca", "Elettrocardiogramma", "Coronarie"])
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True)
        ctx.add_init_script(SPIA)
        page = ctx.new_page()
        page.set_default_timeout(15000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        # l'avviso «ci mette più del solito» dopo mezzo secondo, non dopo dodici
        page.route("**/app.js*", lambda r: r.fulfill(status=200, content_type="text/javascript", body=(ROOT / "web" / "app.js").read_text("utf-8").replace("const LONG_MS = 12000, LONG_REPORT_MS = 60000;", "const LONG_MS = 500, LONG_REPORT_MS = 1500;")))
        state, line, wait = (lambda q=q: page.inner_text(q) for q in ("#ss-state", "#ss-line", "#ss-wait"))
        chip = lambda: page.text_content("#ai-chip")  # noqa: E731  (nel Menu, chiuso)

        def until(fn, what, secs=15):
            t = time.time()
            while time.time() - t < secs:
                if fn():
                    return time.time() - t
                page.wait_for_timeout(50)
            raise AssertionError(f"non è successo in {secs} s: {what} (stato {state()!r}, attesa {wait()!r}, errore {page.inner_text('#ss-err')!r}, avviso {page.inner_text('#note')!r})")

        def silent():
            """Niente ragionamenti in quello che si è letto o sentito finora."""
            seen = page.evaluate("[...window.__righe, ...window.__voce]")
            return len(seen) > 2 and not any("RAGIONAMENTO" in x or "<<<" in x or "</think" in x for x in seen)

        def start(ai, sid="s"):
            req("PUT", "api/settings", {"provider": ai})
            page.goto(URL); ui.chip(page, "AI: ")
            page.wait_for_selector("#v-home [data-step=half], #v-home [data-step=first], #v-home .item")  # la home è disegnata: se c'è un'interrogazione a metà si vede
            if page.is_visible("[data-act=resumeDrop]"):
                page.click("[data-act=resumeDrop]"); page.click("#a-yes"); page.wait_for_selector("[data-act=resumeDrop]", state="detached")
            if page.is_visible("#v-home [data-act=later]"):
                ui.later(page)
            page.click(f"#v-home .item[data-act=open][data-id={sid}]"); page.click("#sj-top [data-act=custom]")
            ui.picks(page, "tops"); page.wait_for_selector("#su-tree .tree")
            page.click("#qt-tutte"); page.click("#su-go")

        def turn(n):
            until(lambda: state() == "Tocca a te" and line().startswith(f"Domanda {n}:"), f"domanda {n}")

        def answer():
            page.evaluate("document.querySelector('#ans').value = 'La sistole comincia con la contrazione isovolumetrica.'; document.querySelector('#send').click()")

        def switch(ai):
            """Come lo studente: Menu, Impostazioni, poi l'AI che vuole."""
            ui.settings(page, "ai"); page.click(f"[data-act=prov][data-k={ai}]")
            page.wait_for_selector(f"[data-act=prov][data-k={ai}][aria-pressed=true]")
            page.keyboard.press("Escape")

        def report(what):
            until(lambda: page.is_visible("#v-report"), "il verbale")
            d = max(req("GET", "api/state")["sessions"], key=lambda x: x["at"])
            asked = [i["text"] for i in d["items"] if i["who"] == "prof" and i["text"].startswith("Domanda ")]
            ok(len(asked) == 4 and len({x.split(": ")[1] for x in asked}) == 4 and [x[:9] for x in asked] == [f"Domanda {k}" for k in range(1, 5)] and len(d["evals"]) == 4 and d["report"]["voto"] == 26,
               f"{what}: quattro domande diverse, quattro giudizi e il verbale")
            ok(silent(), "nessun ragionamento, né scritto né letto")

        print("== un'interrogazione intera con ogni AI")
        for ai, name in NAMES.items():
            mode("ragiona")
            start(ai)
            for n in range(1, 5):
                turn(n)
                answer()
            ok(chip() == f"AI: {name}", f"interroga {name}")
            report(name)
            spoken = page.evaluate("window.__voce.join(' ')")
            ok(all(f"Domanda {n}" in spoken for n in range(1, 5)), "le domande si sentono anche")

        print("== da Claude a OpenRouter a metà")
        mode("solo chiusura")
        start("claude")
        turn(1); answer(); turn(2)
        switch("openrouter")
        ok(state() == "Tocca a te" and line().startswith("Domanda 2:") and not orr["calls"], "tocca allo studente: il cambio non ripete la domanda")
        answer(); turn(3)
        ok(len(orr["calls"]) == 1 and chip() == "AI: OpenRouter", "la domanda 3 la fa OpenRouter, senza ragionamento")
        mode("disordinata")
        answer(); turn(4)
        page.wait_for_timeout(300)
        ok(len([x for x in page.evaluate("window.__voce") if "Domanda 4" in x]) == 1, "JSON scritto male: la domanda si sente una volta sola")
        page.screenshot(path=str(OUT / "ca1-cambio.png"))
        mode("premessa")
        answer(); report("metà Claude e metà OpenRouter")

        print("== si cambia mentre il docente pensa")
        mode("ragiona"); claude_waits(30)
        start("claude")
        until(lambda: page.is_visible("#ss-wait") and "Ci mette più del solito" in wait(), "avviso di attesa lunga")
        ok("passo da solo a un'altra AI" in wait(), f"attesa lunga: dice che cosa succede ({wait()!r})")
        page.screenshot(path=str(OUT / "ca2-attesa.png"))
        switch("openrouter")
        secs = until(lambda: state() == "Tocca a te", "domanda di OpenRouter", 6)
        ok(line().startswith("Domanda 1:") and secs < 4, f"OpenRouter riprende subito dalla stessa domanda ({secs:.1f} s)")
        mode("senza segno")
        answer(); turn(2)
        ok(silent() and not any("valuta" in x for x in page.evaluate("[...window.__righe, ...window.__voce]")), "e niente ragionamenti, né il JSON se manca il segno")
        print("== si cambia mentre arriva il verbale")
        switch("claude"); page.click("#ss-end"); page.click("#a-yes")
        until(lambda: state() == "Verbale in preparazione…" and "passo da solo" in wait(), "verbale in preparazione, con l'avviso")
        tries, saving = lambda: {t["id"]: t["attempts"] for t in req("GET", "api/state")["topics"]}, []
        before = tries()
        page.route("**/api/doc/topics/**", lambda r: saving.append(r))
        switch("openrouter")
        until(lambda: saving, "il verbale si salva", 8)
        ok(any("Hai appena interrogato" in c["text"] for c in orr["calls"]), "il verbale lo scrive la nuova AI")
        n = len(groq["calls"]); switch("groq"); page.wait_for_timeout(400)
        page.unroute("**/api/doc/topics/**")
        for r in saving:
            r.continue_()
        until(lambda: page.is_visible("#v-report"), "il verbale di OpenRouter", 8)
        page.wait_for_timeout(300)
        ok(len(groq["calls"]) == n and {v - before[k] for k, v in tries().items()} == {0, 1}, "si cambia ancora mentre si salva: i voti contano una volta sola")

        print("== OpenRouter non risponde: si continua con la prossima, dalla stessa domanda")
        claude_waits(0)
        for how, why in (("commenti", "OpenRouter non risponde in tempo"), ("ragiona sempre", "OpenRouter non risponde in tempo"), ("sempre grezzo", "OpenRouter"), ("pieno", "I server gratuiti di OpenRouter sono pieni"), ("vuota", "OpenRouter")):
            mode()
            start("openrouter"); turn(1)
            mode(how)
            answer(); turn(2)
            seen = [x for x in page.evaluate("window.__righe") if "Continuo con" in x]
            ok(chip() == "AI: Claude Code" and seen and seen[-1].startswith(why) and seen[-1].endswith("Continuo con Claude Code.") and "riprova" not in seen[-1] and silent(), f"«{how}»: {seen[-1] if seen else 'nessun avviso'}")
        page.screenshot(path=str(OUT / "ca3-continua.png"))
        n = len(orr["calls"])
        answer(); turn(3)
        ok(len(orr["calls"]) == n and chip() == "AI: Claude Code", "la domanda dopo non aspetta di nuovo OpenRouter")
        mode("ragiona"); switch("openrouter"); answer(); turn(4)
        ok(chip() == "AI: OpenRouter", "scelto a mano, risponde di nuovo lui")

        print("== un'altra AI ferma: si passa alla prossima anche da Claude")
        mode(); claude_waits(30)
        start("claude"); turn(1)
        ok(chip() == "AI: ChatGPT" and any(x == "Claude Code non risponde in tempo. Continuo con ChatGPT." for x in page.evaluate("window.__righe")), "Claude muto: dopo il tempo massimo continua ChatGPT")
        claude_waits(0)

        print("== solo OpenRouter: se non va lo dice, e «Riprova» riprende dallo stesso punto")
        app.router.claude.binary = lambda *a, **k: None
        app.router.claude._status = None
        req("POST", "api/chatgpt/logout")
        req("PUT", "api/settings", {"geminiKey": None, "groqKey": None})
        mode()
        start("openrouter"); turn(1); answer(); turn(2)
        again = lambda: page.click("#ss-retry") if page.is_visible("#ss-err") else (page.click("#ss-full [data-act=fullWait]"), page.click("#ss-full [data-act=fullNow]"))  # noqa: E731
        for how, box, words in (("commenti", "#ss-full", "non rispondono"), ("sempre grezzo", "#ss-err", "OpenRouter"), ("pieno", "#ss-full", "pieni")):
            mode(how)
            answer() if how == "commenti" else again()
            if how == "commenti":
                until(lambda: "te lo dico tra poco" in wait(), "avviso di attesa lunga")
            secs = until(lambda: page.is_visible(box), "errore visibile", 12)
            ok(words in page.inner_text(box) and page.is_visible("#ss-err") != page.is_visible("#ss-full") and silent(), f"«{how}»: {page.inner_text(box)[:90]!r} dopo {secs:.0f} s")
        page.screenshot(path=str(OUT / "ca4-errore.png"))
        mode("ragiona"); again(); turn(3)
        ok(not page.is_visible("#ss-err") and not page.is_visible("#ss-full"), "«Riprova»: arriva la domanda 3, l'errore sparisce")

        print("== gli argomenti si dividono in capitoli con OpenRouter")
        titles = ["Shigella", "Salmonella", "Candida", "Aspergillosi", "Malaria", "Toxoplasma"]
        mode("ragiona")
        subject("r", titles)
        page.goto(URL); ui.chip(page, "AI: "); page.click("#v-home .item[data-id=r]")
        until(lambda: page.locator("#sj-list .sec").count() == 3, "tre capitoli")
        page.click("#sj-top [data-act=custom]"); ui.picks(page, "tops")
        ok(page.locator("#su-tree .tg").count() == 3 and page.is_visible("#qt-gruppo") and page.inner_text("#su-n") == "4", "gli argomenti si dividono in capitoli da soli, nella materia e quando si scelgono le domande")
        mode("commenti")
        subject("q", titles)
        page.goto(URL); ui.chip(page, "AI: "); page.click("#v-home .item[data-id=q]")
        until(lambda: "Divido gli argomenti in capitoli" in page.inner_text("#sj-list"), "avviso mentre lavora")
        page.click("#sj-top [data-act=custom]"); ui.picks(page, "tops")
        ok(page.inner_text("#su-n") == "4" and page.is_enabled("#su-go"), "intanto le domande ci sono già e si può cominciare")
        until(lambda: "OpenRouter non risponde in tempo" in page.inner_text("#su-tree"), "avviso se non riesce", 14)
        page.screenshot(path=str(OUT / "ca5-raggruppamento.png"), full_page=True)
        mode("solo chiusura"); page.click("[data-act=grpRetry]")
        until(lambda: page.locator("#su-tree .tg").count() == 3 and not page.locator("#su-tree .gn").count(), "tre capitoli dopo «Riprova»")
        ok(True, "non riesce: lo dice, e «Riprova» lo rifà")
        ok(not errs, f"nessun errore nella pagina: {errs}")
        b.close()
except Exception as e:  # un'attesa scaduta: gli altri esiti restano leggibili
    ok(False, f"interrotto: {type(e).__name__}: {str(e)[:600]}")
finally:
    httpd.shutdown()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
