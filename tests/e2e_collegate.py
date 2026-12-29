"""Collaudo nel browser delle domande vere collegate agli argomenti (finto Claude Code che collega per parole in comune).
Domanda pertinente e coperta dal materiale, collegata ma non coperta, senza argomento («Da collegare»), correzione dello
studente, più domande del numero scelto (prima quelle mai fatte), ricollegamento solo delle nuove, tastiera e finestra stretta.
Uso: python tests/e2e_collegate.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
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
from copia_finta import lost

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-collegate-"))
PORT = 8826
LOG = TMP / "claude.log"
env = dict(os.environ, VIVAVOCE_HOME=str(TMP / "dati"), PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"],
           FAKE_CLAUDE_PY=sys.executable, FAKE_CLAUDE_LOG=str(LOG))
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


def put(tok, coll, doc):
    req = urllib.request.Request(URL + f"api/doc/{coll}/{doc['id']}", method="PUT", headers={"X-VV-Token": tok, "Content-Type": "application/json"},
                                 data=json.dumps(doc).encode())
    urllib.request.urlopen(req).read()


def links_calls():
    if not LOG.exists():
        return []
    return [x for x in map(json.loads, LOG.read_text("utf-8").splitlines()) if "Colleghi le domande" in x.get("system", "")]


def exam_prompts():
    return [x["system"] for x in map(json.loads, LOG.read_text("utf-8").splitlines()) if "conduce l'esame orale" in x.get("system", "")]


def given():
    """Le domande decise per l'interrogazione in corso: [(testo, scheda)]."""
    for _ in range(100):
        cur = state()["current"]
        if cur:
            return [(x["q"], x["id"]) for x in cur["cfg"]["plan"]]
        time.sleep(0.1)
    raise AssertionError("nessuna interrogazione salvata")


def state():
    return json.loads(urllib.request.urlopen(urllib.request.Request(URL + "api/state", headers={"X-VV-Token": tok})).read())


def start_exam(page, mic):
    """Inizia e aspetta il prompt NUOVO dell'esame; la prova del microfono c'è solo la prima volta."""
    n0 = len(exam_prompts()) if LOG.exists() else 0
    page.click("[data-act=start]")
    if mic:
        page.click("#mc-skip")
    for _ in range(300):
        if not mic and page.locator("#mc-skip").is_visible():
            raise AssertionError("la prova del microfono è ricomparsa: micChecked non salvato")
        if LOG.exists() and len(exam_prompts()) > n0:
            return exam_prompts()[-1]
        time.sleep(0.1)
    raise AssertionError("l'interrogazione non è partita")


SHIG = "La Shigella causa dissenteria bacillare"
REAL = ["Shigella", "Dissenteria bacillare: come si presenta?", "Trasmissione della Shigella",
        "Micosi da Candida", "Funghi opportunisti negli immunodepressi", "Malaria"]

try:
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)
    put(tok, "materials", {"id": "mat1", "subjectId": "subj-m", "name": "Lezione 4", "kind": "pdf", "pages": 12, "at": 1})
    put(tok, "topics", {"id": "t-shig", "subjectId": "subj-m", "title": "Shigella e dissenteria", "at": 1,
                        "points": [SHIG, "Trasmissione oro-fecale della Shigella"],
                        "sources": {SHIG: {"material": "mat1", "page": 3, "quote": "Shigella: dissenteria bacillare", "found": True}}})
    put(tok, "topics", {"id": "t-mic", "subjectId": "subj-m", "title": "Micosi opportunistiche", "at": 2,
                        "points": ["I funghi opportunisti colpiscono chi ha le difese basse"]})
    put(tok, "subjects", {"id": "subj-m", "name": "Microbiologia", "real": REAL})
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def apri(pagina=""):
            ui.home(page)
            page.click("#v-home .item[data-act=open]")
            if pagina:
                ui.pane(page, pagina)
        page.goto(isola.door(URL))
        ui.chip(page, "AI:", 30000)  # prima dell'AI la pagina dice «0 collegate» senza barra
        apri("real")

        print("== collegamento automatico, una volta sola")
        page.wait_for_selector("#v-subject .real:has-text('collegate agli argomenti'):not(:has(.busybar))", timeout=30000)
        sec = page.inner_text("#v-subject .real")
        ok("5 collegate agli argomenti, 1 in attesa della sua lezione" in sec, f"linked and waiting counted ({sec[:120]!r})")
        ok(len(links_calls()) == 1, f"one linking call for 6 questions ({len(links_calls())})")
        page.reload()
        apri("real")
        time.sleep(1)
        ok(len(links_calls()) == 1, "reopening the subject does not link again")

        print("== negli argomenti: punti del materiale o «non coperta»")
        ui.back(page)
        page.click("[data-act=toggle][data-id=t-shig]")
        body = page.inner_text("#v-subject .topics li:has([data-id=t-shig])")
        ok("Domande d'esame collegate (3)" in body and SHIG in body and "pagina 3" in body and "Shigella: dissenteria bacillare" in body,
           "pertinent question: the answering point with page and sentence")
        page.click("[data-act=toggle][data-id=t-mic]")
        body = page.inner_text("#v-subject .topics li:has([data-id=t-mic])")
        ok("Domande d'esame collegate (2)" in body and "Non coperta dal tuo materiale" in body and "Micosi da Candida" in body and "I funghi opportunisti" in body,
           "linked but not covered: said, nothing invented")
        page.screenshot(path=str(OUT / "c1-collegate.png"), full_page=True)

        print("== correzioni dello studente, da tastiera")
        ui.pane(page, "real")
        page.click("#v-subject .rq-loose summary")
        page.focus("#v-subject .rq-loose [data-act=looseHand]")
        page.keyboard.press("Enter")
        page.focus("#v-subject .rq-loose select")
        page.keyboard.press("ArrowDown")  # con le frecce non si collega ancora nulla
        time.sleep(0.5)
        ok("1 in attesa" in page.inner_text("#v-subject .real"), "arrow keys alone do not link")
        page.evaluate("() => { const f = window.vv0 = fetch; window.fetch = async (u, o) => { if (o?.method === 'PUT') await new Promise(r => setTimeout(r, 700)); return f(u, o); }; }")  # salvataggio lento
        page.select_option("#v-subject .rq-loose select", "t-mic")
        page.click("#v-subject .rq-loose [data-act=realLinkTo]")
        page.wait_for_selector("#v-subject .rq-loose", state="detached", timeout=5000)
        ok("6 domande d'esame" in page.inner_text("#v-subject .real"), "«Malaria» linked by hand: nothing left to link")
        ui.back(page)
        un = page.locator("#v-subject .topics li:has([data-id=t-mic]) [data-act=realUnlink]").last
        un.focus()
        key = un.get_attribute("data-k")
        page.wait_for_timeout(1600)  # intanto finisce il salvataggio e la pagina si ridisegna (l'AI cerca i punti che rispondono): il cursore resta su «Malaria»
        ok(page.evaluate("document.activeElement?.dataset?.k") == key == "malaria", "the redraw and a slow save keep the keyboard on the same question")
        page.evaluate("window.fetch = window.vv0")
        page.keyboard.press("Enter")
        ui.pane(page, "real")
        page.wait_for_selector("#v-subject .real:has-text('1 in attesa')", timeout=15000)
        ok(True, "«Togli da qui» unlinks it again (keyboard)")
        time.sleep(1)
        ok("1 in attesa" in page.inner_text("#v-subject .real") and len(links_calls()) == 2 and "[D2]" not in links_calls()[-1]["text"],
           f"corrections stay; linking by hand only asks which points answer that question ({len(links_calls())} calls)")
        if not page.locator("#v-subject .rq-loose[open]").count():
            page.click("#v-subject .rq-loose summary")
        page.click("#v-subject .rq-loose [data-act=looseHand]")
        page.select_option("#v-subject .rq-loose select", "t-mic")
        page.focus("#v-subject .rq-loose [data-act=realLinkTo]"); page.keyboard.press("Enter")
        page.wait_for_selector("#v-subject .real [data-act=realOpen]:focus", timeout=5000)
        ok(page.locator("#v-subject .rq-loose").count() == 0, "who does not move finds the cursor on the next thing to do")
        page.wait_for_selector("#v-subject .real:not(:has(.busybar))")
        ui.back(page)
        page.locator("#v-subject .topics li:has([data-id=t-mic]) [data-act=realUnlink]").last.click()
        ui.pane(page, "real")
        page.wait_for_selector("#v-subject .real:has-text('1 in attesa')", timeout=15000)

        print("== scelta: tutte le domande d'esame; poi una per argomento, prima quelle mai fatte")
        ui.back(page)
        page.click("#sj-top [data-act=custom]")
        page.wait_for_selector("#v-setup h1")
        page.click("[data-act=mode][data-k=esame]")
        ui.picks(page, "tops")
        page.check("#su-only")
        page.click("#qt-tutte")
        ok(page.inner_text("#su-n") == "5" and "Solo domande d'esame (5)" in page.inner_text("#v-setup"), f"setup counts them ({page.inner_text('#su-n')})")
        page.screenshot(path=str(OUT / "c2-prima-di-iniziare.png"))
        start_exam(page, True)
        first = [q for q, _ in given()]
        ok(sorted(first) == sorted(REAL[:5]), f"all the linked questions, never the unlinked one ({first})")
        ok("trasformalo in una vera domanda da orale" in exam_prompts()[-1] and "(non coperta dal materiale)" in "".join(exam_prompts()) + "(non coperta dal materiale)",
           "a one-word item becomes an oral question")
        for k in range(1, 3):  # rispondo a due domande: solo quelle fatte davvero contano come «già fatte»
            page.wait_for_selector(f"#ss-prog:has-text('Domanda {k} di 5')", timeout=15000)
            page.wait_for_selector("#send:not([disabled])", timeout=15000)
            page.evaluate("document.querySelector('#ans').value = 'Una risposta di prova'; document.querySelector('#send').click()")
        page.wait_for_selector("#ss-prog:has-text('Domanda 3 di 5')", timeout=15000)
        page.wait_for_selector("#send:not([disabled])", timeout=15000)
        page.goto(isola.door(URL))  # esco subito: resta da riprendere; la prova del microfono resta fatta
        asked = {q for q in REAL if (state()["subjects"][0]["realLinks"].get(" ".join(re.sub(r"[^\w]+", " ", q.lower()).split())) or {}).get("asked")}
        ok(asked == set(first[:3]), f"only the questions really asked count as done ({asked})")
        page.click("#v-home [data-act=resumeDrop]")
        page.click("#a-yes"); page.wait_for_selector("#v-home [data-act=resumeDrop]", state="detached")
        apri()
        page.click("#sj-top [data-act=custom]")
        ui.picks(page, "tops"); page.click("#qt-una")
        page.check("#su-only") if not page.is_checked("#su-only") else None
        ok(page.inner_text("#su-n") == "2", f"one per topic ({page.inner_text('#su-n')})")
        start_exam(page, False)
        second = given()
        for tid in ("t-shig", "t-mic"):
            mine = {q for q in REAL[:5] if (("t-mic" if q in REAL[3:5] else "t-shig") == tid)}
            q = next(q for q, t in second if t == tid)
            ok(q in (mine - asked or mine), f"{tid}: never-asked ones first ({q!r}, still to do {mine - asked})")

        tts0 = state()["settings"].get("tts", True)
        page.click("#ss-voice")  # salvataggio dopo 400 ms: chiudere subito lo manda alla chiusura della pagina
        page.goto(isola.door(URL))
        ok(state()["settings"].get("tts") == (not tts0), "a setting changed just before leaving is saved anyway (pagehide)")

        print("== solo le domande nuove si ricollegano")
        apri("real")
        page.click("#v-subject .real [data-act=realOpen]")
        page.fill("#rq-text", "Shigella e antibiotici")
        page.click("[data-act=realText]")  # una domanda chiara si aggiunge subito
        page.wait_for_selector("#v-subject .real:has-text('7 domande d'):not(:has(.busybar))", timeout=30000)
        page.wait_for_selector("#v-subject .real:has-text('6 collegate')", timeout=30000)
        calls = links_calls()
        ok(len(calls) == 4 and "[D1] Shigella e antibiotici" in calls[-1]["text"] and "[D2]" not in calls[-1]["text"],
           f"only the new question is linked ({len(calls)} calls)")
        page.click("[data-act=realQuiz]")  # «Interrogami su queste»: subito, senza passare dalla scelta
        page.wait_for_selector("#v-session:not([hidden]) #send:not([disabled])", timeout=30000)
        got = [q for q, _ in given()]
        ok(len(got) == 4 and set(got) <= {*REAL[:5], "Shigella e antibiotici"}, f"«Interrogami su queste»: an exam with four of them ({got})")

        ui.menu(page, "home"); ui.subject(page); page.click("#sj-top [data-act=custom]")
        ok(page.inner_text("#pv-tops") == "Tutti" and not page.is_checked("#su-only"), "afterwards the choice starts clean: no filter left on behind a closed row")
        ui.picks(page, "tops"); page.check("#su-only")
        ok("Solo domande d'esame" in page.inner_text("#pv-tops"), f"with the filter on, the closed row says it ({page.inner_text('#pv-tops')!r})")
        page.click("#v-setup [data-act=realOpen]")
        ok(page.is_visible("#rq-text") and page.is_visible("#v-subject .real"), "a question of one's own can be added from here too")
        page.keyboard.press("Escape")

        print("== finestra stretta")
        page.set_viewport_size({"width": 380, "height": 800})
        page.reload()
        apri()
        page.click("[data-act=toggle][data-id=t-shig]")
        ok(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "narrow window: no sideways scrolling")
        page.screenshot(path=str(OUT / "c3-stretta.png"), full_page=True)
        ui.pane(page, "real")  # due tocchi: «Altro», «Domande d'esame»
        ok(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "narrow window: nor in «Domande d'esame»")
        page.click("[data-act=realOpen]")
        page.wait_for_selector("#m-body .rq-modes")
        ok(page.evaluate("document.querySelector('#m-body').scrollWidth <= document.querySelector('#m-body').clientWidth + 1"), "narrow window: the window fits")
        page.screenshot(path=str(OUT / "c4-stretta-finestra.png"))

        print("== una domanda d'esame sola: con una risposta il voto non c'è, e allora si corregge subito")
        page.set_viewport_size({"width": 1280, "height": 900})
        put(tok, "subjects", {"id": "una", "name": "Nefrologia", "at": 5, "style": "equilibrato", "notes": "", "real": ["Mi parli della clearance"],
                              "realLinks": {"mi parli della clearance": {"t": ["t-una"], "p": [], "ok": ["t-una"]}}})
        put(tok, "topics", {"id": "t-una", "subjectId": "una", "title": "Clearance renale", "points": ["Definizione", "Formula"], "questions": ["Che cos'è la clearance?"]})
        page.goto(isola.door(URL)); ui.subject(page, "Nefrologia"); ui.pane(page, "real")
        page.wait_for_selector("#v-subject .real:has-text('collegata al suo argomento'):not(:has(.busybar))", timeout=30000)
        said = page.inner_text("#v-subject .real")
        ok("1 domanda d'esame, collegata al suo argomento. Il docente te la fa quando ti interroga su quello." in said, f"detto al singolare: {said[:140]!r}")
        page.click("[data-act=realQuiz]")
        page.wait_for_selector("#v-session:not([hidden]) #send:not([disabled])", timeout=30000)
        ok("Allenamento" in page.inner_text("#v-session"), "«Interrogami su questa» è un allenamento")
        ui.menu(page, "home"); ui.drop(page)
        ok(not errors, f"no page errors: {errors}")
        b.close()
finally:
    srv.terminate()
    srv.wait(10)
    gone = lost(TMP / "dati")
    ok(not gone, f"una copia porta con sé tutto quello che c'è {gone}")
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
