"""Collaudo nel browser degli argomenti divisi per lezione, con un PDF da 600 pagine, 25 lezioni e 400 schede: avviso «Controlla»,
sezioni chiuse, ricerca, il punto che non si perde, la scelta ricordata, «Interrogami su questa lezione», «Una per lezione», finestra stretta,
tempi. AI finta (righe «§L», vedi fake_brain.py). Tanti file, correzioni e pacchetti sono in e2e_tanti_file.py.
Uso: python tests/e2e_lezioni.py <cartella-screenshot>"""
import isola  # per primo: niente AI vere nei collaudi
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pymupdf
from playwright.sync_api import sync_playwright

import ui
from copia_finta import lost

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-lezioni-"))
PORT, LOG, DELAY = 8831, TMP / "claude.log", TMP / "ritardo.txt"
env = dict(os.environ, VIVAVOCE_HOME=str(TMP / "dati"), PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"],
           FAKE_CLAUDE_PY=sys.executable, FAKE_CLAUDE_LOG=str(LOG), FAKE_CLAUDE_DELAY_FILE=str(DELAY))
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


TOK = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)


def req(method, path, body=None):
    raw = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(URL + path, method=method, headers={"X-VV-Token": TOK, "Content-Type": "application/json"}, data=raw)
    got = urllib.request.urlopen(r).read()
    return got if path.startswith("api/export") else json.loads(got or b"{}")


def until(fn, what, secs=30):
    end = time.time() + secs
    while time.time() < end:
        x = fn()
        if x:
            return x
        time.sleep(0.15)
    raise AssertionError(f"non è successo in {secs} s: {what}")


state = lambda: req("GET", "api/state")
NOMI = ["Introduzione alla fisiologia", "La membrana cellulare", "Il potenziale d'azione", "La sinapsi", "Il muscolo scheletrico", "Il muscolo liscio",
        "Il cuore come pompa", "Il ciclo cardiaco", "L'elettrocardiogramma", "La pressione arteriosa", "Il microcircolo", "La ventilazione polmonare",
        "Gli scambi gassosi", "Il trasporto di ossigeno", "Il controllo del respiro", "La filtrazione glomerulare", "Il tubulo renale",
        "L'equilibrio acido-base", "La digestione", "L'assorbimento intestinale", "L'ipofisi", "La tiroide", "Il surrene", "Il pancreas endocrino",
        "La termoregolazione"]
PARTI = ["definizione", "basi anatomiche", "meccanismo", "fasi", "regolazione nervosa", "regolazione ormonale", "curve e grafici", "valori normali", "misura",
         "adattamento all'esercizio", "invecchiamento", "alterazioni", "esempi clinici", "farmaci", "confronto", "errori frequenti"]
scheda = lambda titolo, *punti: f"§L {titolo} :: " + "; ".join(punti or (f"{titolo}, idea principale", f"{titolo}, esempio clinico"))
testo = lambda k: [f"Riga {k}.{i}: il docente spiega con calma e fa molti esempi presi dalla vita di tutti i giorni." for i in range(8)]


def pdf(pages) -> bytes:
    doc = pymupdf.open()
    for lines in pages:
        p = doc.new_page(width=595, height=842)
        for i, x in enumerate(lines):
            p.insert_text((40, 40 + 16 * i), x, fontsize=6 if x.startswith("§") else 11)
    return doc.tobytes()


def grosso() -> bytes:  # 600 pagine, 25 lezioni, 16 schede ciascuna; una scheda trattata in due lezioni, una senza fonte
    pages = []
    for k, nome in enumerate(NOMI, 1):
        for j in range(24):
            head = [f"Lezione {k}", nome] if not j else [f"Fisiologia umana, pagina {len(pages) + 1}"]
            own = [scheda(f"{nome}: {PARTI[j]}")] if j < 16 else []
            if (k, j) == (5, 20):
                own = [scheda("La sinapsi: fasi", "Nel muscolo la sinapsi si chiama placca motrice")]
            if (k, j) == (9, 20):
                own = ["§T Curiosità di fine lezione :: Un punto detto senza dire dove"]
            pages.append([*head, *own, *testo(len(pages))])
    return pdf(pages)


def salva(nome: str, data: bytes) -> str:
    (TMP / nome).write_bytes(data)
    return str(TMP / nome)


def materia(sid, name):
    req("PUT", f"api/doc/subjects/{sid}", {"id": sid, "name": name, "notes": "", "style": "equilibrato", "at": 1})


schede = lambda sid: [t for t in state()["topics"] if t["subjectId"] == sid]
pronte = lambda sid: all(m["analyzedAt"] and not m.get("queued") for m in state()["materials"] if m["subjectId"] == sid) and not state()["job"]
SCROLL = "document.documentElement.scrollWidth <= window.innerWidth + 1"

try:
    req("PUT", "api/settings", {"micChecked": True, "tts": False, "onboarded": True})
    materia("f", "Fisiologia")
    req("PUT", "api/doc/sessions/prima", {"id": "prima", "at": 1, "subjectId": "vecchia", "subjectName": "Istologia", "mode": "esame",
                                         "report": {"voto": 27, "args": [], "forza": [], "ripasso": [], "espo": [], "domande": []}})  # non è la prima volta: la materia mostra i suoi argomenti
    req("PUT", "api/doc/topics/f0", {"id": "f0", "subjectId": "f", "materialId": None, "materials": [], "src": "programma", "title": "Storia della fisiologia", "summary": "", "points": ["Galeno"],
                                     "questions": [], "links": [], "figures": [], "mastery": 0, "attempts": 0, "gaps": [], "hist": [], "interval": 0, "at": 1})
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        names = lambda sel="#v-subject .gt b": [x.split("\n")[0] for x in page.locator(sel).all_inner_texts()]
        shot = lambda name, **k: page.screenshot(path=str(OUT / f"lz-{name}.png"), **k)
        y = lambda sel: page.evaluate("s => document.querySelector(s).getBoundingClientRect().top", sel)

        def apri(sid, pagina=""):  # pagina: files, real o find, da «Altro»
            page.goto(isola.door(URL))
            ui.chip(page, "AI:", 30000)
            page.click(f"#v-home .item[data-act=open][data-id={sid}]")
            page.wait_for_selector("#v-subject h1")
            if pagina:
                ui.pane(page, pagina)

        print("== un PDF da 600 pagine")
        apri("f")
        DELAY.write_text("ferma la parte 2 di", "utf-8")  # prima si guarda con calma la pagina con una lezione sola
        page.click("#sj-foot [data-act=addMat]")
        page.set_input_files("#f-files", salva("Sbobine complete.pdf", grosso()))  # scelto il file si comincia subito
        page.wait_for_selector("#sj-line [data-step=read]", timeout=10000)
        ok("Leggo" in page.inner_text("#sj-line") or "leggendo" in page.inner_text("#sj-line"), f"the page says it is reading, and can still be used: {page.inner_text('#sj-line')[:120]!r}")
        page.wait_for_selector("#note:has-text('Ho trovato 25 lezioni')", timeout=60000)
        ok(page.is_visible("#note [data-act=lessonsNew]") and not page.is_visible("#modal") and not page.is_visible("#alert"), f"one line, nothing blocked: {page.inner_text('#note')!r}")
        shot("01-trovate")
        page.click("#note [data-act=lessonsNew]")
        rows = page.locator("#ls-body li")
        ok(rows.count() == 25 and page.input_value("#ls-body input >> nth=7") == "Lezione 8: Il ciclo cardiaco" and "pagine 169-192" in rows.nth(7).inner_text(), f"«Controlla» lists them with their pages ({rows.count()}, {rows.nth(7).inner_text()!r})")
        shot("02-controlla")
        page.click("#modal [data-act=close]")
        req("DELETE", "api/doc/topics/f0")
        until(lambda: len(schede("f")) == 8, "la prima lezione", 30)
        apri("f", "find")
        page.wait_for_selector("#v-subject .sec", timeout=30000)

        print("== mentre l'analisi continua il punto non si perde")
        ok(names() == ["Lezione 1: Introduzione alla fisiologia"] and page.locator("#v-subject .topics > li").count() == 8, f"few sheets: the first lesson is already open ({names()})")
        row = "#v-subject .topics > li:nth-child(5) .th"
        page.click(row)
        page.evaluate("window.scrollBy(0, 300)")
        y0, n0 = y(row), page.locator("#v-subject .sec").count()
        DELAY.write_text("0.2", "utf-8")
        page.wait_for_function("n => document.querySelectorAll('#v-subject .sec').length > n + 3", arg=n0, timeout=60000)
        ok(abs(y(row) - y0) < 2, f"numbers and filters more above, lessons more below: the row stays where it was ({y0:.0f} → {y(row):.0f})")
        ok(page.locator("#v-subject .sec:nth-child(1) .tb").count() == 1 and page.locator("#v-subject .sec:nth-child(4) .topics").count() == 0, "the lesson being read stays open, the new ones start closed")
        ok(page.evaluate("document.activeElement.dataset.act") == "toggle", "the keyboard stays on the same row")
        shot("03-durante-analisi")
        DELAY.write_text("0", "utf-8")
        until(lambda: pronte("f"), "analisi finita", 90)
        ok(len(schede("f")) == 401, f"four hundred sheets ({len(schede('f'))})")
        t0 = time.time(); state(); t0 = time.time() - t0
        ok(t0 < 1.5, f"the server puts them all in their lesson in {t0 * 1000:.0f} ms")

        print("== quattrocento schede, sezioni chiuse")
        apri("f")
        ok(len(names()) == 5 and page.inner_text("#v-subject [data-act=secsAll]") == "Vedi tutte (26)" and page.locator("#v-subject .topics").count() == 0, f"every day: five closed lessons and «Vedi tutte» ({names()})")
        shot("04-ogni-giorno", full_page=True)
        apri("f", "find")
        secs = names()
        ok(secs == [f"Lezione {k}: {n}" for k, n in enumerate(NOMI, 1)] + ["Lezione non riconosciuta"], f"one section each, in natural order, the unknown one last ({len(secs)})")
        ok(page.locator("#v-subject .topics").count() == 0 and page.get_attribute("[data-act=view][data-k=lezione]", "aria-pressed") == "true", "they start closed, «Per lezione» by default")
        head = page.inner_text("#v-subject .sec:nth-child(4) .gt")
        ok("Sbobine complete" in head and re.search(r"16 (sotto)?argomenti", head), f"file name and number of sheets ({head!r})")
        shot("04-quattrocento", full_page=True)
        ms = lambda sel: page.evaluate("s => { const t = performance.now(); document.querySelector(s).click(); document.body.offsetHeight; return Math.round(performance.now() - t); }", sel)
        sec = "[data-act=sec][data-k$=':l12']"
        page.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", sec)
        y0 = y(sec)
        t1 = ms(sec)
        ok(page.locator("#v-subject .topics > li").count() == 16 and abs(y(sec) - y0) < 2, f"lesson 12 opens where it is ({y0:.0f} → {y(sec):.0f}, {t1} ms)")
        shot("05-aperta")
        t2 = ms("[data-act=fold]")
        ok(page.locator("#v-subject .topics > li").count() == 0 and page.inner_text("[data-act=fold]") == "Apri tutte", f"«Chiudi tutte» ({t2} ms)")
        t3 = ms("[data-act=fold]")
        ok(page.locator("#v-subject .topics > li").count() == 401 and page.inner_text("[data-act=fold]") == "Chiudi tutte", f"«Apri tutte»: 401 rows ({t3} ms)")
        t4 = ms("#v-subject .sec:nth-child(20) .th")
        ok(max(t1, t2, t3, t4) < 700, f"fast enough: {t1}, {t2}, {t3}, {t4} ms")
        page.click("[data-act=fold]")

        print("== ricerca, filtri, «anche nella lezione 5»")
        page.fill("#sj-find", "placca motrice")
        ok(names() == ["Lezione 4: La sinapsi"] and page.locator("#v-subject .topics > li").count() == 1 and page.evaluate("document.activeElement.id") == "sj-find", f"a point finds its sheet, the cursor stays ({names()})")
        row = page.inner_text("#v-subject .topics > li")
        ok("anche nella lezione 5" in row and re.search(r"1 di 16 (sotto)?argomenti", page.inner_text("#v-subject .gt")), f"the other lesson is written small ({row!r})")
        shot("06-ricerca")
        t = page.evaluate("() => { const i = document.querySelector('#sj-find'), t = performance.now(); i.value = 'a'; i.dispatchEvent(new Event('input', {bubbles: true})); document.body.offsetHeight; return Math.round(performance.now() - t); }")
        ok(t < 700, f"one letter that matches everything: {t} ms")
        page.fill("#sj-find", "attivita xyz")
        ok("Nessun argomento con queste parole" in page.inner_text("#sj-list"), "nothing found: it says so")
        page.fill("#sj-find", "")
        for i, t in enumerate(x for x in schede("f") if x["title"].startswith("Il ciclo cardiaco")):
            if i < 5:
                req("PUT", f"api/doc/topics/{t['id']}?patch=1", {"attempts": 2, "mastery": 80 if i < 2 else 40, "last": 60, "due": "2020-01-01" if i < 3 else "2099-01-01", "gaps": ["Punto Q"] if i == 4 else []})
        apri("f", "find")
        head = page.inner_text("#v-subject .sec:nth-child(8) .gt")
        ok("3 da ripassare" in head and "18%" in head, f"mastery and what to review on the closed lesson ({head!r})")  # (80+80+40+40+40)/16
        page.click("[data-act=tf][data-k=due]")
        ok(names() == ["Lezione 8: Il ciclo cardiaco"] and page.locator("#v-subject .topics > li").count() == 3, "filter: few sheets left, already open")
        page.click("[data-act=tf][data-k=all]")

        print("== per argomento, e la scelta resta")
        page.click("#v-subject .sec:nth-child(4) [data-act=sec]"); page.click("#v-subject .sec:nth-child(4) .th >> nth=1")
        letta = page.get_attribute("#v-subject .th[aria-expanded=true]", "data-id")
        page.click("#v-subject [data-act=view][data-k=argomento]")
        until(lambda: "Parte generale" in names() or page.locator("#v-subject .sec").count() >= 2, "argomenti")
        ok(page.locator("#v-subject .topics").count() == 1 and page.get_attribute("#v-subject .th[aria-expanded=true]", "data-id") == letta, "the sheet being read is open there too, the other sections are closed")
        page.click("#v-subject .th[aria-expanded=true]")
        ok(page.locator("#v-subject .topics").count() == 1 and page.locator("#v-subject .tb").count() == 0, "closing the sheet does not close its section")
        page.click("#v-subject [data-act=sec][aria-expanded=true]")
        ok("Lezione 1: Introduzione alla fisiologia" not in names(), f"the groups of before ({names()})")
        shot("07-per-argomento")
        k = f"#v-subject .sec:nth-child({names().index('Cuore') + 1})"
        page.click(f"{k} [data-act=sec]"); page.click(f"{k} .topics > li:nth-child(3) .th")
        page.click(f"{k} [data-act=grpName]"); page.fill("#gr-name", "Cardio")
        y0 = y(f"{k} .topics > li:nth-child(3) .th")
        page.keyboard.press("Enter")
        until(lambda: "Cardio" in names(), "argomento rinominato")
        page.wait_for_timeout(300)
        ok(page.is_hidden("#modal") and page.locator(f"{k} .tb").count() == 1 and abs(y(f"{k} .topics > li:nth-child(3) .th") - y0) < 2, "renamed with Enter: the window closes, what was being read stays open and where it was")
        ok(page.evaluate("document.activeElement.dataset.act") == "grpName", "and the keyboard is back on «Rinomina»")
        apri("f", "find")
        ok(page.get_attribute("[data-act=view][data-k=argomento]", "aria-pressed") == "true", "chosen once, still there after reopening")
        page.click("#v-subject [data-act=view][data-k=lezione]")
        ok(len(names()) == 26, "back to the lessons")

        print("== interrogami su questa lezione")
        l3 = {t["id"] for t in schede("f") if t["title"].startswith("Il potenziale d'azione")}
        page.click("#v-subject .sec:nth-child(3) [data-act=sec]"); page.click("#v-subject .sec:nth-child(3) [data-act=quickSec]")
        page.wait_for_selector("#v-session:not([hidden])")
        page.wait_for_selector("#send:not([disabled])", timeout=30000)
        plan = until(lambda: ((state().get("current") or {}).get("cfg") or {}).get("plan"), "interrogazione salvata")
        ok(len(plan) == 4 and {x["id"] for x in plan} <= l3, f"four questions, all from lesson 3 ({len(plan)})")
        shot("08-interrogazione")

        print("== scegli le domande, per lezione")
        page.goto(isola.door(URL))
        ui.chip(page, "AI:", 30000)
        ui.drop(page)
        page.click("#v-home .item[data-act=open][data-id=f]"); page.click("#sj-top [data-act=custom]")
        num = lambda: int(page.inner_text("#su-n"))
        ok(num() == 4 and page.is_visible("#su-go") and not page.is_visible("#su-tree"), "four questions to start with, and the four hundred sheets out of the way")
        ui.picks(page, "tops"); page.click("#qt-gruppo")
        page.wait_for_selector("#su-tree .tree")
        ok(page.inner_text("#qt-gruppo") == "Una per lezione" and num() == 26 and "Una domanda a caso per ogni lezione" in page.inner_text("#su-why"), f"«Una per lezione»: {num()} ({page.inner_text('#su-why')!r})")
        ok(page.locator("#su-tree .tg").count() == 26 and page.locator("#su-tree [data-top]").count() == 0 and page.is_checked("#su-all"), "the same closed sections, all ticked")
        shot("09-scegli", full_page=True)
        page.click("#su-tree .tg:nth-child(2) [data-act=expG]"); page.click("#su-tree .tg:nth-child(2) [data-act=soloG]"); page.click("#su-tree .tg:nth-child(2) [data-act=expG]")
        ok(num() == 1 and "16 di 401 argomenti" in page.inner_text("#su-tree .all"), f"«Solo questo» on a lesson ({page.inner_text('#su-tree .all')!r})")
        page.click("#qt-una")
        ok(num() == 401, "one per sheet: all of them again")
        page.click("#su-all")
        ok(num() == 0, "«Tutti» takes everything away")
        page.fill("#su-find", "lezione 12")
        ok(page.locator("#su-tree .tg").count() == 1 and page.locator("#su-tree [data-top]").count() == 16, "search by lesson")
        page.check("#su-all")
        ok(num() == 16 and "Tutti quelli trovati" in page.inner_text("#su-tree .all"), f"and tick what was found ({num()})")
        page.fill("#su-find", "")
        k = "#su-tree .tg:nth-child(14) [data-act=expG]"
        page.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", k)
        y0 = y(k); t5 = ms(k)
        ok(abs(y(k) - y0) < 2 and page.locator("#su-tree [data-top]").count() == 16, f"a lesson opens where it is ({t5} ms)")
        box = "#su-tree .tg:nth-child(14) [data-top]"
        y0 = y(box); t6 = ms(box)
        ok(num() == 17 and abs(y(box) - y0) < 2 and max(t5, t6) < 700, f"and a tick does not move the page ({t6} ms)")
        page.click("#v-setup [data-act=view][data-k=argomento]")
        ok(page.inner_text("#qt-gruppo") == "Una per capitolo" and num() == 17 and "spuntat" in page.inner_text("#su-tree .tree"), f"per topic: same sheets still ticked ({num()})")
        shot("10-scegli-per-argomento")
        page.click("#v-setup [data-act=view][data-k=lezione]")

        print("== finestra stretta, chiaro e scuro")
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme); page.set_viewport_size({"width": 380, "height": 800})
            ok(page.evaluate(SCROLL), f"{scheme}: no sideways scrolling while choosing")
            shot(f"11-scegli-stretta-{scheme}")
            ui.menu(page, "home"); page.click("#v-home .item[data-act=open][data-id=f]"); page.wait_for_selector("#v-subject .sec")
            page.click("#v-subject .sec:nth-child(2) [data-act=sec]")
            ok(page.evaluate(SCROLL), f"{scheme}: nor in the subject")
            shot(f"12-materia-stretta-{scheme}", full_page=True)
            page.click("#v-subject .sec:nth-child(2) [data-act=sec]")
            ui.pane(page, "files"); page.click(".mat details.more > summary"); page.click(".mat [data-act=lessons]")
            ok(page.evaluate("(() => { const m = document.querySelector('#m-body'); return m.scrollWidth <= m.clientWidth + 1; })()"), f"{scheme}: nor in «Controlla»")
            shot(f"13-controlla-stretta-{scheme}")
            page.click("#modal [data-act=close]")
            page.set_viewport_size({"width": 1280, "height": 900})
            ui.back(page); shot(f"14-materia-{scheme}")
            page.click("#sj-top [data-act=custom]"); ui.picks(page, "tops"); page.wait_for_selector("#su-tree .tree")
        ok(not errors, f"no page errors: {errors}")
        b.close()
except Exception as e:
    ok(False, f"interrotto: {type(e).__name__}: {str(e)[:500]}")
finally:
    srv.terminate()
    srv.wait(10)
    gone = lost(TMP / "dati")
    ok(not gone, f"una copia porta con sé tutto quello che c'è {gone}")
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
