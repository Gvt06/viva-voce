"""Collaudo dell'interfaccia: server vero + finto Claude Code + voce e microfono simulati nel browser.
Uso: python3 tests/e2e.py <cartella-pdf-di-prova> <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import ui
from copia_finta import lost

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = Path(sys.argv[1])
OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
PORT = 8813
HOME = tempfile.mkdtemp(prefix="vv-e2e-")
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_HOME=HOME, PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"],
           FAKE_CLAUDE_LOG=HOME + "/claude.log", FAKE_CLAUDE_PY=sys.executable, FAKE_CLAUDE_DELAY_FILE=HOME + "/delay.txt", FAKE_VOTO_FILE=HOME + "/voto.txt")
env.pop("ANTHROPIC_API_KEY", None)
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try:
        urllib.request.urlopen(URL + "api/ping", timeout=1); break
    except Exception:
        time.sleep(0.2)

import re  # noqa: E402
_tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL), timeout=10).read().decode()).group(1)
_prov = json.loads(urllib.request.urlopen(urllib.request.Request(URL + "api/providers?refresh=1", headers={"X-VV-Token": _tok}), timeout=30).read())
if [p for p in _prov["providers"] if p["name"] == "claude"][0].get("version") != "0.0.0-finto":
    srv.terminate()
    sys.exit("Il comando claude trovato non è quello finto dei test: mi fermo per non consumare il tuo piano.")

MOCK = r"""
(() => {
  window.__spoken = []; window.__srStarts = 0;
  class U { constructor(t){ this.text=t; this.lang=''; this.voice=null; this.rate=1; } }
  window.SpeechSynthesisUtterance = U;
  const voices = [{name:'Microsoft Elsa - Italian (Italy)', lang:'it-IT'}, {name:'Microsoft Isabella Online (Natural) - Italian (Italy)', lang:'it-IT'}, {name:'Google US English', lang:'en-US'}];
  const synth = {getVoices: () => voices, cancel(){}, addEventListener(){}, speak(u){ window.__spoken.push({text: u.text, voice: u.voice && u.voice.name, lang: u.lang}); setTimeout(() => { u.onstart && u.onstart(); setTimeout(() => u.onend && u.onend(), 15); }, 5); }};
  Object.defineProperty(window, 'speechSynthesis', {value: synth, configurable: true});
  class SR { start(){ window.__srStarts++; setTimeout(() => { const r = [{transcript: 'nel diagramma di Wiggers la valvola aortica si apre a 0,16 secondi'}]; r.isFinal = true; this.onresult && this.onresult({resultIndex: 0, results: [r]}); }, 60); } stop(){ setTimeout(() => this.onend && this.onend(), 30); } }
  window.SpeechRecognition = SR; window.webkitSpeechRecognition = SR;
})();
"""

errors, fails = [], []
def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c: fails.append(m)

def state(page):
    return page.evaluate("fetch('/api/state', {headers: {'X-VV-Token': sessionStorage.getItem('vv-token')}}).then(r => r.json())")

def prepared(page, n, secs=60):
    """Aspetta che n file siano letti e le loro domande pronte."""
    for _ in range(secs * 2):
        done = [m for m in state(page)["materials"] if m.get("analyzedAt") and not m.get("partial")]
        if len(done) >= n and not page.locator("[role=progressbar]").count():
            return
        time.sleep(0.5)
    raise TimeoutError(f"non sono pronti {n} file")

def turn_ready(page, n, timeout=20000):
    page.wait_for_function(f"document.querySelector('#ss-line').textContent.includes('Domanda {n}') && document.querySelector('#ss-state').textContent === 'Tocca a te'", timeout=timeout)

try:
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception as e:
            if "Executable doesn't exist" not in str(e):
                raise
            print("Manca il browser dei test. Installalo una volta con:\n  uv run --with playwright==1.63.0 playwright install chromium")
            sys.exit(2)
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True)  # solo per gli strumenti del test: la pagina vera resta senza eval
        ctx.add_init_script(MOCK)
        page = ctx.new_page()
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.goto(isola.door(URL))
        page.wait_for_selector("#v-home .step h1")
        ui.chip(page, "Claude Code")
        print("1 home + AI detection")
        ok(page.inner_text("#v-home h1") == "Su cosa la interrogo?" and page.locator("#v-home .btn").count() == 1 and page.is_visible("#v-home label.btn.pri"), "empty state: one question and one big button")
        ok(not page.is_visible("#menu nav") and page.locator("#menu nav button:not([hidden])").count() == 5 and page.locator("header button:visible").count() == 1, "everything else waits in the Menu, closed")
        ok(page.text_content("#ai-chip") == "AI: Claude Code", "Claude Code detected automatically")
        page.screenshot(path=str(OUT / "01-home-empty.png"))
        page.keyboard.press("Tab"); page.keyboard.press("Tab"); page.keyboard.press("Enter")
        ok(page.is_visible("#menu nav"), "the Menu opens from the keyboard")
        page.keyboard.press("Escape")
        ok(not page.is_visible("#menu nav") and page.evaluate("document.activeElement.parentElement.id") == "menu", "Escape closes it and the cursor stays there")

        print("1b no files: a subject from the exam programme")
        page.click("#v-home [data-act=noFiles]")
        ok(page.locator("#m-body .item").count() == 4, "without files: write the topics, paste a text, a ready subject, an empty one")
        page.click("#m-body [data-act=startList]")
        page.fill("#f-name", "Programma")
        page.fill("#f-list2", "Regolazione della pressione arteriosa\nBarocettori")
        page.click("#f-gen")
        ui.ready(page, 20000)
        ok(page.inner_text("#v-home h1") == "Sono pronto. Cominciamo?" and "2 domande di prova, senza voto" in page.inner_text("#v-home .big"), "programme topics ready: the first two questions are one tap away")
        ui.later(page)
        ui.subject(page, "Programma")
        ok(page.locator("#sj-list .topics > li").count() >= 1 and page.is_enabled("#sj-top [data-act=quick]"), "«Più tardi» shows the subject, with «Interrogami»")
        ui.more(page, "delSubj"); page.click("#a-yes")
        page.wait_for_function("document.querySelector('#note').textContent.includes('eliminata') && document.querySelector('#h-files')")
        time.sleep(0.5)  # la home si ridisegna dopo l'eliminazione: aspetto che l'input dei file sia quello definitivo

        print("1c home drop: name guess, unreadable file, drop outside the zone")
        import shutil  # noqa: E402
        bad = OUT / "rotto.pdf"
        bad.write_bytes(b"%PDF-1.4 non sono un pdf vero")
        n_err = len(errors)
        page.set_input_files("#h-files", [str(bad)])
        page.wait_for_selector("#a-body .errbox", timeout=15000)
        if all("status of 400" in e for e in errors[n_err:]):  # il 400 del file rotto è atteso
            del errors[n_err:]
        said = page.inner_text("#a-body")
        ok("Non riesco a leggere il file" in said and "Non è andata" not in said and "Scegli un altro file" in said and not state(page)["subjects"], f"unreadable file: the reason, another try, no empty subject ({said[:90]!r})")
        page.click("#a-body [data-act=errClose]")
        prevented = page.evaluate("""() => { const dt = new DataTransfer(); dt.items.add(new File(['x'], 'a.pdf', {type: 'application/pdf'}));
            const ev = new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true}); document.querySelector('.top').dispatchEvent(ev); return ev.defaultPrevented; }""")
        ok(prevented, "a file dropped outside the zone does not navigate away")
        named = OUT / "Lezione 3 - Anatomia 2.pdf"
        shutil.copy(SAMPLES / "sbobina_cardio.pdf", named)
        page.wait_for_selector("#h-files", state="attached")
        page.set_input_files("#h-files", [str(named)])
        ui.ready(page)
        name = state(page)["subjects"][0]["name"]
        ok(name == "Anatomia 2", f"nothing to fill in: the name comes from the file and keeps its own number ({name!r})")
        prepared(page, 1)
        ui.later(page); ui.subject(page); ui.more(page, "delSubj"); page.click("#a-yes")
        page.wait_for_selector("#v-home #h-files", state="attached")
        time.sleep(0.5)

        print("2 slides and sbobina chosen on the home")
        with page.expect_file_chooser() as fc:  # con un clic vero: il cursore resta sul campo del file, e la pagina deve ridisegnarsi lo stesso
            page.click("#v-home .btn.pri")
        fc.value.set_files([str(SAMPLES / "sbobina_cardio.pdf"), str(SAMPLES / "slide_cardio.pdf")])
        ui.ready(page)
        ok(page.locator("#v-home .btn.pri").count() == 1 and page.locator("#alert:not([hidden]), #modal:not([hidden])").count() == 0, "from the file to «Cominciamo» without another window")
        page.screenshot(path=str(OUT / "01b-ready.png"))
        prepared(page, 2)
        ui.later(page); ui.subject(page, "Cardio")
        ui.more(page, "editSubj"); page.fill("#f-name", "Fisiologia"); page.click("#f-save")
        page.wait_for_selector("#v-subject h1:has-text('Fisiologia')")
        ok(page.locator("#v-subject .topics > li").count() >= 3, f"topics: {page.locator('#v-subject .topics > li').count()}")
        ui.pane(page, "files")
        mats = page.inner_text("#sj-mats")
        ok("5 grafici" in mats, "slides: 5 useful figures listed")
        ok("1 arricchito" in mats, "slides enriched topics from the sbobina")
        page.screenshot(path=str(OUT / "02-subject.png"), full_page=True)
        ui.back(page)
        page.click("#v-subject .th:has-text('Ciclo cardiaco')")
        pts = page.inner_text("#v-subject .pts")
        ok("pagina 2" in pts and "Le valvole si aprono" in pts and "da verificare" in pts, "each point shows its page and exact phrase, or «da verificare»")
        page.screenshot(path=str(OUT / "02b-fonti.png"), full_page=True)
        page.click("#v-subject .th:has-text('Ciclo cardiaco')")

        print("2b loose images (screenshots, exported graphs)")
        page.click("#sj-foot [data-act=addMat]")
        page.wait_for_selector("#f-files", state="attached")
        page.set_input_files("#f-files", [str(SAMPLES / "grafico_wiggers.png"), str(SAMPLES / "curva_frank-starling.jpg")])
        prepared(page, 3)
        ok("2 grafici" in page.inner_text("#note"), f"note: {page.inner_text('#note')}")
        ok(page.locator("#v-subject .topics > li").count() == 3, "images linked to existing topics, no duplicates")
        ui.pane(page, "files")
        ok(page.locator("#sj-mats .mat").count() == 3 and "2 immagini" in page.inner_text("#sj-mats"), "two loose images are one row of the files")

        print("3 figures modal + topic figures + explanation")
        page.click("#sj-mats .mat:has-text('slide') .more > summary"); page.click("#sj-mats .more[open] [data-act=figs]")
        page.wait_for_selector(".sheet .figs")
        ok(page.locator(".sheet .fig").count() == 6 and page.locator(".sheet .fig.off").count() == 1, "6 figures, 1 marked decorative")
        page.screenshot(path=str(OUT / "03-figures.png"))
        page.click(".sheet [data-act=close]")
        ui.pane(page, "find")
        page.click("[data-act=tf][data-k=figs]")
        page.click("#v-subject .th >> nth=0")
        ok(page.locator("#v-subject .tb .fig").count() >= 1, "topic shows its figures")
        page.click("#v-subject .tb [data-act=explain]")
        page.wait_for_function("document.querySelector('#ex-state') && document.querySelector('#ex-state').textContent.includes('pronta')", timeout=20000)
        ok(page.locator("#ex-body figure img").count() == 1, "explanation embeds the figure")
        ok(page.locator("#ex-body .q").count() == 2, "explanation ends with 2 check questions")
        page.screenshot(path=str(OUT / "04-explain.png"), full_page=True)
        log = [json.loads(l) for l in open(HOME + "/claude.log")]
        ok(log[-1]["images"] >= 1, f"explanation call sent the figure image ({log[-1]['images']})")

        print("4 training session with figure, mic and feedback")
        ui.menu(page, "home")
        page.click("#v-home .step [data-act=custom]")
        page.wait_for_selector("#v-setup h1")
        ok(page.get_attribute("#md-esame", "aria-pressed") == "true" and page.inner_text("#su-n") == "4" and page.is_enabled("#su-go") and page.locator("#v-setup details[open]").count() == 0,
           "setup: Exam, 4 questions, «Inizia» ready; topics and professor are closed rows with the current choice")
        ok([page.inner_text(f"#pv-{k}") for k in ("tops", "prof")] == ["Tutti", "Equilibrato"], "the two rows say what is chosen now")
        page.click("#md-allenamento")
        ui.picks(page, "tops")
        page.click("#qt-mie")
        page.check("#su-all"); page.uncheck("#su-all")
        ok(page.inner_text("#su-n") == "0" and page.locator("#su-go:disabled").count() == 1, "nothing ticked: cannot start")
        page.click("#fold-setup")  # i capitoli partono chiusi
        page.locator("[data-act=expT]").nth(0).click()
        page.locator("#su-tree .tq label:has-text('con grafico') input").nth(0).check()
        page.locator("[data-act=expT]").nth(1).click()
        page.locator("#su-tree .tr:has([data-act=expT]) + .tq").nth(1).locator("label:not(:has-text('con grafico')) input").nth(0).check()
        ok(page.inner_text("#su-n") == "2" and "1 di" in page.inner_text("#su-tree"), f"two questions chosen by hand ({page.inner_text('#su-n')})")
        page.screenshot(path=str(OUT / "05-setup.png"), full_page=True)
        page.click("[data-act=start]")
        page.wait_for_selector("#mc-try")
        ok("microfono" in page.inner_text("#m-title"), "first interrogation: optional microphone check offered")
        page.click("#mc-skip")
        turn_ready(page, 1)
        ok(page.is_visible("#ss-fig"), "professor shows the figure with the question")
        ok(page.evaluate("window.__spoken.length") >= 1 and "Isabella" in (page.evaluate("window.__spoken[0].voice") or ""), f"spoken with natural Italian voice: {page.evaluate('window.__spoken[0]')}")
        page.screenshot(path=str(OUT / "06-session-figure.png"))
        box = page.locator("#mic").bounding_box()
        ok(box["width"] >= 120 and page.locator("#ss-words").count() == 0 and page.inner_text("#mic-l") == "Tocca per rispondere",
           "voice first: big microphone, no word count")
        page.click("#ss-type")
        ok(page.evaluate("document.activeElement.id") == "ans" and page.locator("#ss-me.typing").count() == 1
           and page.inner_text("#ss-type") == "Usa il microfono", "«Scrivi invece» opens the keyboard box")
        page.click("#ss-type")
        page.click("#mic-l")  # anche la scritta sotto accende il microfono
        page.wait_for_function("document.querySelector('#ans').value.includes('Wiggers')", timeout=5000)
        page.click("#mic")
        turn_ready(page, 2)
        ok(page.locator("#ss-log .fb").count() == 1, "feedback card after the answer")
        ok(page.locator("#ss-log .fb details[open] img").count() == 1, "model answer shows the explaining figure")
        ok(not page.is_visible("#ss-fig"), "figure hidden on the next main question")
        page.screenshot(path=str(OUT / "07-feedback.png"), full_page=True)
        n_spoken, n_log = page.evaluate("window.__spoken.length"), page.locator("#ss-log > *").count()
        page.fill("#ans", "Scusi, può ripetere la domanda?")
        page.click("#send")
        time.sleep(0.3)
        ok(page.evaluate("window.__spoken.length") > n_spoken and page.locator("#ss-log > *").count() == n_log and page.input_value("#ans") == "",
           "«Può ripetere?» rereads the question without asking the AI")
        page.fill("#ans", "La contrazione isovolumetrica avviene a valvole chiuse")
        page.keyboard.press("Control+Enter")
        page.wait_for_selector("#v-report h1", timeout=30000)
        ok(page.inner_text("#v-report h1") == "Allenamento: fatto" and page.locator("#v-report .stamp").count() == 0
           and "superato" not in page.inner_text("#v-report"), "training: no grade and never «Esame superato»")
        ok(page.locator("#v-report .arg").count() == 2, "unknown topic code dropped")
        ok(page.locator("[data-act=repGaps]").count() == 1, "review-gaps button")
        ok("Prossimo ripasso" in page.inner_text("#v-report"), "report says when the next review is")
        ok(page.is_visible("#v-report .log .fb") and "%" in page.locator("#v-report .log .fb .sc").first.inner_text() and "/10" not in page.inner_text("#v-report"),
           "training: every answer is corrected in sight, on the same scale as the rest of the report")
        page.screenshot(path=str(OUT / "08-report.png"), full_page=True)

        print("5 mastery, history, resume after reload")
        ui.menu(page, "home")
        ok("Fisiologia?" in page.inner_text("#v-home .step h1") and page.locator("#v-home .btn.pri").count() == 1 and "3 argomenti" in page.inner_text("#v-home .items"),
           f"home: first the next thing to do, then the subjects ({page.inner_text('#v-home .step h1')})")
        ui.subject(page, "Fisiologia")
        pcs = page.locator("#v-subject .th .pc").all_inner_texts()
        ok("72%" in pcs or "85%" in pcs, f"mastery updated {[p for p in pcs if p != '—']}")
        ok(page.locator("#v-subject .btn.pri").count() == 1 and page.locator("#sj-top .btn, #sj-foot .btn").count() == 4 and not page.is_visible("#sj-foot .menu"),
           "subject: «Interrogami», «Scegli tu le domande», «Aggiungi lezioni» and «Altro», closed")
        page.click("#sj-foot .more > summary")
        ok(page.locator("#sj-foot .menu button").count() == 7, "«Altro» lists the less frequent actions")
        cut = []
        for w in range(320, 1001, 20):  # il menu aperto resta dentro la finestra, a ogni larghezza
            page.set_viewport_size({"width": w, "height": 900})
            box = page.locator("#sj-foot .menu").bounding_box()
            if box["x"] < 0 or box["y"] < 0 or box["x"] + box["width"] > w or page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                cut.append(w)
            if w == 380:
                page.screenshot(path=str(OUT / "05c-more-narrow.png"))
        page.set_viewport_size({"width": 1280, "height": 900})
        ok(not cut, f"«Altro» never leaves the window, whatever its width (cut at {cut})")
        page.screenshot(path=str(OUT / "05b-subject-more.png"))
        page.keyboard.press("Escape")
        ok(not page.is_visible("#sj-foot .menu"), "Escape closes «Altro»")
        import datetime  # noqa: E402
        exam = (datetime.date.today() + datetime.timedelta(days=3)).isoformat()
        ui.more(page, "editSubj")
        page.fill("#f-exam", exam)
        page.click("#f-save")
        ui.menu(page, "home")
        ok("Esame tra 3 giorni" in page.inner_text("#v-home .items") and "al giorno" in page.inner_text("#v-home .step"),
           f"home: days to the exam and topics per day ({page.inner_text('#v-home .step p')})")
        page.screenshot(path=str(OUT / "05c-home-exam.png"))
        ui.subject(page, "Fisiologia"); ui.pane(page, "real")
        page.click("#sj-real [data-act=realOpen]")
        page.fill("#rq-text", "\n".join(f"{k}) Domanda vera numero {k}" for k in range(1, 7)) + "\n- domanda vera numero 1\n-70 mV è il potenziale di cosa?")
        page.click("[data-act=realText]")
        page.wait_for_selector("#rp-add", timeout=20000)
        page.click("#rp-add")
        page.wait_for_selector("#sj-real [data-act=realCopy]", timeout=5000)
        page.click("#sj-real [data-act=realEdit]")
        ok("Copia le domande (7)" in page.inner_text("#m-body") and "7 domande d'esame" in page.inner_text("#sj-real") and "-70 mV" in page.input_value("#rq") and "1) " not in page.input_value("#rq"),
           f"real exam questions added from typed text: numbers removed, duplicates dropped, «-70 mV» kept ({page.input_value('#rq')!r})")
        page.click("#m-body [data-act=close]")
        page.screenshot(path=str(OUT / "05d-domande-vere.png"), full_page=True)
        ui.back(page)
        ok("Domande d'esame (7)" in page.text_content("#sj-foot .menu"), "their number is in «Altro»")
        page.click("#sj-top [data-act=custom]")
        page.wait_for_selector("#v-setup h1")
        ok(page.evaluate("document.querySelector('.top nav [aria-current=page]').textContent") == "Materie", "setup highlights «Materie»")
        page.click("#md-esame")
        ui.picks(page, "tops")
        page.check("#su-free")
        page.click("#qt-tutte")
        ok(page.inner_text("#pv-tops") == "A piacere, poi tutti", f"the closed row says it too ({page.inner_text('#pv-tops')})")
        ok(int(page.inner_text("#su-n")) >= 4, f"exam with every question ({page.inner_text('#su-n')})")
        page.click("[data-act=start]")
        turn_ready(page, 1)
        ok("a piacere" in page.inner_text("#ss-line") and not page.is_visible("#ss-fig"), "exam opens with a topic of the student's choice")
        sysp = [x["system"] for x in map(json.loads, Path(HOME, "claude.log").read_text("utf-8").splitlines()) if "conduce l'esame orale" in x.get("system", "")]
        ok("Domanda vera numero" not in sysp[-1], "real questions waiting for their lesson are not used in Exam")
        page.fill("#ans", "prima risposta")
        clock = page.evaluate("() => { const t = document.querySelector('#ss-timer'); t.textContent = '0:34'; document.querySelector('#send').click(); return t.textContent; }")
        ok(clock == "0:00", f"while the professor thinks, the clock does not show the time of the answer before ({clock})")
        turn_ready(page, 2)
        time.sleep(0.4)
        page.reload()
        page.wait_for_selector("[data-act=resume]", timeout=15000)
        page.click("[data-act=resume]")
        page.wait_for_selector("#v-session:not([hidden])")
        ok("Domanda 2" in page.inner_text("#ss-line"), "resumed at question 2")
        ok(not page.is_visible("#sess-chip"), "no «back to session» chip inside the session")
        ui.menu(page, "history")
        ok(page.is_visible("#sess-chip"), "«back to session» chip shown on other pages")
        page.click("#sess-chip")
        page.wait_for_selector("#v-session:not([hidden])")
        for k in range(3):  # Esame: la fascia di voto arriva con almeno 4 risposte
            n = page.locator("#ss-log > li").count()
            page.fill("#ans", f"risposta numero {k + 2} sul ciclo cardiaco")
            page.click("#send")
            page.wait_for_function(f"!document.querySelector('#v-report').hidden || (document.querySelectorAll('#ss-log > li').length > {n + 1} && document.querySelector('#ss-state').textContent === 'Tocca a te')", timeout=30000)
            if not page.is_visible("#v-session"):
                break
        if page.is_visible("#v-session"):
            page.click("#ss-end"); page.click("#a-yes")
        page.wait_for_selector("#v-report h1", timeout=30000)
        ok(page.locator("#v-report .stamp").count() and page.inner_text("#v-report .stamp b") == "24-27" and page.inner_text("#v-report h1") == "Esame superato",
           f"exam with 4 answers: grade as a band ({page.inner_text('#v-report .stamp b')})")
        page.screenshot(path=str(OUT / "08b-report-esame.png"), full_page=True)
        ok(page.locator("[data-act=repGaps]").count() == 1 and page.locator("[data-act=repAppeal]").count() == 1, "graded report: «Non sono d'accordo»")
        Path(HOME, "voto.txt").write_text("19")
        n_calls = len(Path(HOME, "claude.log").read_text("utf-8").splitlines())
        page.click("[data-act=repAppeal]"); page.click("#a-yes")
        page.wait_for_selector("#v-report .appeal", timeout=30000)
        appeal = page.inner_text("#v-report .appeal")
        ok("24-27" in appeal and "18-20" in appeal and page.locator("[data-act=repAppeal]").count() == 0,
           f"far-apart second correction: both bands shown, appeal only once ({appeal[:80]})")
        logs = [json.loads(x) for x in Path(HOME, "claude.log").read_text("utf-8").splitlines()]
        prompt = logs[-1]["text"] + logs[-1]["system"]
        first = next(x for x in reversed(logs[:-1]) if "Dai il voto come" in x.get("text", ""))
        ok(prompt.split("TRASCRIZIONE")[0] == (first["text"] + first["system"]).split("TRASCRIZIONE")[0],
           "the second correction gets the same instructions and topics as the first")
        ok(len(Path(HOME, "claude.log").read_text("utf-8").splitlines()) == n_calls + 1 and "24-27" not in prompt and "26/30" not in prompt and '\\"voto\\": 26' not in prompt
           and "ricorso" not in prompt and "accordo" not in prompt and "VALUTAZIONI PARZIALI" not in prompt,
           "the second correction is told nothing about the appeal, the first grade or the partial scores")
        Path(HOME, "voto.txt").unlink()
        page.screenshot(path=str(OUT / "08c-seconda-correzione.png"), full_page=True)
        ui.menu(page, "history")
        ok(page.locator("#v-history [data-act=openRep]").count() == 2, "two reports in history")
        rows = page.inner_text("#v-history .items")
        ok("Fisiologia, allenamento" in rows and "Fisiologia, esame 24-27" in rows, f"history: what it was, and the band only for the exam ({rows!r})")
        last_day = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
        dues = page.evaluate("fetch('/api/state', {headers: {'X-VV-Token': sessionStorage.getItem('vv-token')}}).then(r => r.json()).then(s => s.topics.map(t => t.due).filter(Boolean))")
        ok(dues and all(d <= last_day for d in dues), f"spaced review never after the day before the exam: {dues}")

        print("5b share a subject: export and import")
        ui.subject(page, "Fisiologia")
        ui.more(page, "exportPack")
        ok(not page.is_checked("#ex-figs") and "permesso" in page.inner_text("#m-body"), "slide figures are excluded unless chosen")
        with page.expect_download() as dl:
            page.click("[data-act=exportGo]")
        pack_path = OUT / "Fisiologia.vivavoce"
        dl.value.save_as(str(pack_path))
        import zipfile
        with zipfile.ZipFile(pack_path) as z:
            no_figs = not any(n.startswith("figure/") for n in z.namelist())
        ok(no_figs and dl.value.suggested_filename == "Fisiologia.vivavoce", f"exported {dl.value.suggested_filename} without figures")
        with page.expect_file_chooser() as fc:
            ui.menu(page, "importPack")
        fc.value.set_files(str(pack_path))
        page.wait_for_function("document.querySelector('#v-subject h1') && document.querySelector('#v-subject h1').textContent === 'Fisiologia (2)'", timeout=20000)
        ok(page.locator("#v-subject .topics > li").count() == 3, "imported subject has the 3 topics")
        ui.pane(page, "files")
        rows = page.inner_text("#sj-mats")
        ok("Materia pronta, 1 argomento" in rows and "Materia pronta, 2 argomenti" in rows and "0 argomenti" not in rows, f"imported material rows, no counters at zero ({rows!r})")
        page.screenshot(path=str(OUT / "09b-imported.png"), full_page=True)

        print("5c long material: questions while the analysis continues, stop and resume")
        Path(HOME, "delay.txt").write_text("1.0")
        ui.menu(page, "home")
        page.click("#v-home [data-act=newSubject]")
        ok(page.inner_text("#v-home h1") == "Su cosa la interrogo?" and page.is_visible("#v-home .back"), "a new subject starts from the same first screen, with a way back")
        page.click("#v-home [data-act=noFiles]"); page.click("#m-body [data-act=startText]")
        page.fill("#f-name", "Testo lungo")
        lungo = "\n\n".join(f"§SEZIONE-{k} " + "Frase di fisiologia sul cuore e sui suoi meccanismi. " * 40 for k in range(1, 7) for _ in range(12))
        page.fill("#f-mtext", lungo)
        page.click("#f-add")
        page.wait_for_selector("#v-subject .step[data-step=prep]", timeout=30000)
        ok(page.inner_text("#v-subject h1") == "Preparo le domande." and page.locator("#v-subject .btn.pri").count() == 0, "while it prepares there is nothing else to press")
        page.wait_for_selector("#sj-line [data-step=prep]", timeout=30000)
        ok(page.locator("#sj-list .topics > li").count() >= 1 and page.is_enabled("#sj-top [data-act=quick]"), "topics listed and «Interrogami» on before the end")
        ok("Parte " in page.inner_text("#sj-line") and page.locator("#sj-line [role=progressbar]").count() == 1, f"and a line says where it is ({page.inner_text('#sj-line')[:70]!r})")
        page.screenshot(path=str(OUT / "09c-analysing.png"), full_page=True)
        ui.pane(page, "files")
        ok("argomenti pronti" in page.inner_text("#sj-mats .mat") or "argomento pronto" in page.inner_text("#sj-mats .mat"), "material row: topics ready while analysing")
        page.evaluate("""() => { window.SEEN = []; new MutationObserver(() => { const b = document.querySelector('#v-subject .mat [data-act=analyzeResume]');
          if (b) SEEN.push(b.closest('.mat').querySelector('.small').textContent); }).observe(document.querySelector('#v-subject'), {childList: true, subtree: true}); }""")
        page.route("**/api/state", lambda r: (time.sleep(0.4), r.continue_()))  # i dati arrivano con calma: si vede che cosa mostra intanto
        page.click("#sj-mats .mat [data-act=cancelJob]")
        page.wait_for_selector("#sj-mats .mat [data-act=analyzeResume]", timeout=30000)
        page.unroute("**/api/state")
        page.wait_for_timeout(600)
        seen = page.evaluate("SEEN")
        ok(seen and all("interrotto" in t for t in seen), f"stopped: «Riprendi» never next to a wrong line {sorted(set(seen))}")
        ui.back(page)
        ok(page.locator("#sj-list .topics > li").count() >= 1 and "Mi sono fermato a metà" in page.inner_text("#sj-line"), f"topics kept, and the page proposes to go on ({page.inner_text('#sj-line')[:70]!r})")
        Path(HOME, "delay.txt").write_text("0")
        page.click("#sj-line [data-act=prepare]")
        page.wait_for_function("!document.querySelector('#sj-line .line') && !document.querySelector('[role=progressbar]')", timeout=60000)
        ui.pane(page, "find")
        ok(page.locator("#sj-list .topics > li").count() == 6, f"resumed to the end: {page.locator('#sj-list .topics > li').count()} topics")

        print("6 settings: AI cards, voices, provider switch")
        ui.settings(page)
        rows = page.locator("#m-body .item").all_inner_texts()
        ok(len(rows) == 5 and "Claude Code, collegata" in rows[0] and "voce del browser" in rows[1], f"settings: five rows, each with its state ({[r.replace(chr(10), ': ') for r in rows]})")
        page.click("#m-body [data-act=setPane][data-k=voce]")
        ok(page.locator("#st-voice option").count() == 3, "Italian voices listed (2 + automatic)")
        if page.locator("[data-act=kvPick][data-k=nicola]").count():
            was = page.get_attribute("[data-act=kvPick][aria-pressed=true]", "data-k")
            page.click("[data-act=kvPick][data-k=nicola]")
            ok(page.evaluate("document.activeElement.dataset.act") == "kvGet" and "Nicola" in page.inner_text("#m-body [role=status]"), "a voice still to be downloaded: the button to get it is right there")
            page.click(f"[data-act=kvPick][data-k={was}]")
        page.click("#m-body [data-act=setPane].back")
        ok(page.locator("#m-body .item").count() == 5 and page.evaluate("document.activeElement.dataset.k") == "voce", "«Impostazioni» goes back to the rows, on the one just seen")
        page.click("#m-body [data-act=setPane][data-k=ai]")
        page.wait_for_selector(".prov")
        ok("in uso" in page.inner_text(".prov[data-prov=claude]"), "Claude Code card marked in use")
        ok([page.locator(".prov[data-prov] >> nth=%d" % i).get_attribute("data-prov") for i in range(4)] == ["openrouter", "chatgpt", "claude", "groq"]
           and page.locator("#altre-ai").get_attribute("open") is None and page.locator("#altre-ai .prov").count() == 1, "the free one first, then the subscriptions (ChatGPT, Claude); Groq in «Altre AI», closed")
        ok(page.locator(".prov[data-prov]").count() == 4 and "Gemini" not in page.inner_text("#m-body"), "4 AIs: free Gemini is no longer proposed")
        ok("✓ Pronto" in page.inner_text(".prov[data-prov=claude]") and page.locator(".prov[data-prov=chatgpt] [data-act=gptLogin]").inner_text() == "Continue with ChatGPT",
           "Claude «Pronto», ChatGPT with the official «Continue with ChatGPT» button")
        page.click("#altre-ai > summary")
        free = page.locator(".prov[data-prov=groq]")
        free.locator("summary", has_text="privacy").click()
        ok("non usa i testi per addestrare" in free.inner_text(), "free AI: its privacy is one tap away")
        with page.expect_response("**/api/keypage/groq") as r:
            free.locator("button", has_text="Prendi la chiave gratis").click()
        ok(r.value.json() == {"private": True} and "finestra in incognito" in free.inner_text() and "Invalid session token" in free.inner_text() and free.locator("button", has_text="Usa OpenRouter").is_visible(),
           "Groq: the key page opens in a private window; «Non riesci a entrare? Usa OpenRouter»")
        page.screenshot(path=str(OUT / "09-settings.png"), full_page=True)
        ok(page.locator("#ai-pick").count() == 0, "with one AI ready there is nothing to choose: no picker")
        page.keyboard.press("Escape")

        print("7 layout: mobile and dark")
        for name in ("home", "history"):
            ui.menu(page, name); time.sleep(0.2)
            page.set_viewport_size({"width": 390, "height": 844}); time.sleep(0.2)
            sw = page.evaluate("document.documentElement.scrollWidth")
            ok(sw <= 390, f"{name} fits 390px ({sw})")
            page.screenshot(path=str(OUT / f"10-mobile-{name}.png"), full_page=True)
            page.set_viewport_size({"width": 1280, "height": 900})
        ui.subject(page, "Fisiologia")
        page.set_viewport_size({"width": 390, "height": 844}); time.sleep(0.2)
        ok(page.evaluate("document.documentElement.scrollWidth") <= 390, "subject fits 390px")
        page.set_viewport_size({"width": 1280, "height": 900})
        page.emulate_media(color_scheme="dark")
        ui.menu(page, "home"); time.sleep(0.2)
        page.screenshot(path=str(OUT / "11-dark-home.png"), full_page=True)
        b.close()
finally:
    srv.terminate()
    srv.wait(10)
    gone = lost(HOME)
    ok(not gone, f"una copia porta con sé tutto quello che c'è {gone}")
    out = srv.stdout.read().decode(errors="replace")
print("\nserver output:", out[-300:])
print("RESULT:", "ALL OK" if not fails and not errors else f"{len(fails)} failed, {len(errors)} console errors")
for e in errors[:10]:
    print(" - console:", e[:300])
sys.exit(1 if fails or errors else 0)
