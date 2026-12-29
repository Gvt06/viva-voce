"""Collaudo nel browser delle materie con tanti file: venti lezioni caricate in disordine, l'elenco «Materiale» raccolto, le correzioni in
«Controlla» che restano anche dopo «Rianalizza», un Word, una materia nata con la 1.6.1, «Dal programma», il pacchetto, il ritorno dalla
spiegazione. Progressi, domande d'esame collegate e argomenti spostati a mano non si perdono mai. AI finta (righe «§L», vedi fake_brain.py).
Uso: python tests/e2e_tanti_file.py <cartella-screenshot>"""
import isola  # per primo: niente AI vere nei collaudi
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

import docx
import pymupdf
from playwright.sync_api import sync_playwright

import ui

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-file-"))
PORT, DELAY = 8833, TMP / "ritardo.txt"
env = dict(os.environ, VIVAVOCE_HOME=str(TMP / "dati"), PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"],
           FAKE_CLAUDE_PY=sys.executable, FAKE_CLAUDE_DELAY_FILE=str(DELAY))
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
        time.sleep(0.1)
    raise AssertionError(f"non è successo in {secs} s: {what}")


state = lambda: req("GET", "api/state")
scheda = lambda titolo, *punti: f"§L {titolo} :: " + "; ".join(punti or (f"{titolo}, idea principale", f"{titolo}, esempio clinico"))
testo = lambda k: [f"Riga {k}.{i}: il docente spiega con calma e fa molti esempi presi dalla vita di tutti i giorni." for i in range(20)]


def pdf(pages) -> bytes:
    doc = pymupdf.open()
    for lines in pages:
        p = doc.new_page(width=595, height=842)
        for i, x in enumerate(lines):
            p.insert_text((40, 40 + 16 * i), x, fontsize=6 if x.startswith("§") else 11)
    return doc.tobytes()


def word() -> bytes:
    d = docx.Document()
    for k in (1, 2, 3):
        d.add_heading(f"Lezione {k}: Virus {'ABC'[k - 1]}", 1)
        for x in testo(k) * 3:
            d.add_paragraph(x)
        d.add_paragraph(scheda(f"Virus {'ABC'[k - 1]}, struttura"))
        d.add_paragraph(scheda(f"Virus {'ABC'[k - 1]}, terapia"))
    out = io.BytesIO(); d.save(out)
    return out.getvalue()


def salva(nome: str, data: bytes) -> str:
    (TMP / nome).write_bytes(data)
    return str(TMP / nome)


def analizza(mid):
    job = req("POST", f"api/materials/{mid}/analyze", {})["job"]
    until(lambda: req("GET", f"api/jobs/{job}")["status"] != "running", "analisi", 30)


mats = lambda sid: [m for m in state()["materials"] if m["subjectId"] == sid]
schede = lambda sid: [t for t in state()["topics"] if t["subjectId"] == sid]


def dove(sid) -> dict:
    """Titolo della scheda → nome della sua sezione principale."""
    st = state()
    name = {x["key"]: x["name"] for x in st["sections"][sid]}
    return {t["title"]: name[st["places"][t["id"]][0]] for t in st["topics"] if t["subjectId"] == sid}


try:
    req("PUT", "api/settings", {"micChecked": True, "tts": False, "onboarded": True})
    req("PUT", "api/doc/sessions/prima", {"id": "prima", "at": 1, "subjectId": "vecchia", "subjectName": "Istologia", "mode": "esame", "report": {"voto": 27}})  # non è la prima volta: la materia mostra i suoi argomenti
    for sid, name in (("v", "Anatomia"), ("w", "Virologia")):
        req("PUT", f"api/doc/subjects/{sid}", {"id": sid, "name": name, "notes": "", "style": "equilibrato", "at": 1})
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        names = lambda sel="#v-subject .gt b": [x.split("\n")[0] for x in page.locator(sel).all_inner_texts()]
        shot = lambda name, **k: page.screenshot(path=str(OUT / f"tf-{name}.png"), **k)
        files = lambda: [x.split("\n")[0] for x in page.locator("#sj-mats .mat b").all_inner_texts()]

        sez = lambda sid: [x["name"] for x in state()["sections"][sid]]

        def apri(sid, pagina=""):  # pagina: files, real o find, da «Altro»
            page.goto(isola.door(URL))
            ui.chip(page, "AI:", 30000)
            page.click(f"#v-home .item[data-act=open][data-id={sid}]")
            page.wait_for_selector("#v-subject h1")
            if pagina:
                ui.pane(page, pagina)

        def carica(*paths, auto=True):
            n = len(state()["materials"])
            ui.pane(page, "files")
            page.click("#sj-mats [data-act=addMat]")
            if not auto:
                page.uncheck("#f-auto")
            page.set_input_files("#f-files", list(paths))  # scelti i file si comincia subito
            until(lambda: len(state()["materials"]) == n + len(paths), "file letti", 60)
            page.wait_for_selector("[data-step=read]", state="detached", timeout=30000)

        def lezioni(mid):
            ui.pane(page, "files")
            page.click(f".mat:has([data-id='{mid}']) details.more > summary")
            page.click(f".mat [data-act=lessons][data-id='{mid}']")

        print("== venti file, caricati in disordine")
        organi = ["Cute", "Ossa", "Muscoli", "Cuore", "Vasi", "Polmone", "Bocca", "Esofago", "Stomaco", "Intestino", "Fegato", "Pancreas", "Milza", "Rene",
                  "Vescica", "Encefalo", "Midollo", "Nervi", "Occhio", "Orecchio"]
        venti = {k: salva(f"Lezione {k} - {o}.pdf", pdf([[f"Anatomia: {o}", *[scheda(f"{o}: {x}") for x in ("struttura", "rapporti", "clinica")], *testo(k)]] * 1)) for k, o in enumerate(organi, 1)}
        apri("v")
        carica(*(venti[k] for k in sorted(venti, key=str)), auto=False)  # 1, 10, 11… 2, 20, 3: come li dà la finestra dei file
        ok("Ho trovato" not in page.inner_text("#note"), f"one lesson each: nothing to check ({page.inner_text('#note')!r})")
        ok("Preparo le domande?" in page.inner_text("#v-subject [data-step=go]"), "nothing starts by itself if the student said so: the page proposes it")
        ui.pane(page, "files")
        ok("20 file" in page.inner_text(".msum") and "20 da preparare" in page.inner_text(".msum") and page.locator("#sj-mats .mat").count() == 2, f"the list is folded ({page.inner_text('.msum')!r})")
        shot("01-venti-raccolti")
        page.click("[data-act=matsAll]")
        ok(files() == [f"Lezione {k} - {o}" for k, o in enumerate(organi, 1)], f"unfolded: natural order ({files()[:3]}…)")
        shot("02-venti-aperti", full_page=True)
        page.click("[data-act=matsAll]")
        ok(page.locator("#sj-mats .mat").count() == 2 and page.evaluate("document.activeElement.dataset.act") == "matsAll", "folded again, the keyboard stays there")
        order = sorted(mats("v"), key=lambda m: int(re.search(r"\d+", m["name"])[0]))
        for m in order[:17]:
            analizza(m["id"])
        apri("v", "files")
        ok("17 pronti, 3 da preparare" in page.inner_text(".msum"), f"{page.inner_text('.msum')!r}")
        DELAY.write_text("ferma", "utf-8")
        page.click("#sj-mats [data-act=prepare]")
        page.wait_for_selector(".msum:has-text('1 in lavorazione, 2 in coda')", timeout=10000)
        ok(files() == ["Lezione 18 - Nervi"] and page.locator("#sj-mats .busybar").count() == 1, f"one click for all: only the one at work is shown ({files()})")
        shot("03-in-coda")
        DELAY.write_text("0", "utf-8")
        page.wait_for_selector(".msum:has-text('tutti pronti')", timeout=40000)
        ok(page.locator("#sj-mats .mat").count() == 0, "all done: one line")
        apri("v")
        ok(names() == [f"Lezione {k} - {o}" for k, o in enumerate(organi[:5], 1)] and page.inner_text("#v-subject [data-act=secsAll]") == "Vedi tutte (20)", f"every day: the first five, and all of them in one tap ({len(names())})")
        apri("v", "find")
        ok(names() == [f"Lezione {k} - {o}" for k, o in enumerate(organi, 1)] and page.locator("#v-subject .topics").count() == 0 and not page.locator("#v-subject .gf").count(),
           f"twenty sections in natural order, closed, no file name repeated ({names()[:2]}…)")
        shot("04-venti-sezioni", full_page=True)
        page.focus("#v-subject [data-act=fold]"); page.keyboard.press("Enter")
        ok(page.locator("#v-subject .topics > li").count() == 60 and page.evaluate("document.activeElement.textContent") == "Chiudi tutte", "«Apri tutte» from the keyboard: the cursor stays on the same button")
        page.keyboard.press("Enter")
        ok(page.locator("#v-subject .topics > li").count() == 0, "so pressing it again closes them")
        ui.back(page); page.click("#sj-top [data-act=custom]"); ui.picks(page, "tops"); page.click("#qt-gruppo"); page.wait_for_selector("#su-tree .tree")
        page.focus("#su-tree [data-act=fold]"); page.keyboard.press("Enter")
        ok(page.locator("#su-tree [data-top]").count() == 60 and page.evaluate("document.activeElement.textContent") == "Chiudi tutte", "the same while choosing the questions")
        ok(page.inner_text("#su-n") == "20" and page.inner_text("#qt-gruppo") == "Una per lezione", f"one question per lesson: {page.inner_text('#su-n')}")

        print("== dal programma, e il ritorno dalla spiegazione")
        req("PUT", "api/doc/topics/prog", {"id": "prog", "subjectId": "v", "materialId": None, "materials": [], "src": "programma", "title": "Embriologia generale", "summary": "", "points": ["Gastrulazione"],
                                           "questions": [], "links": [], "figures": [], "mastery": 0, "attempts": 0, "gaps": [], "hist": [], "interval": 0, "at": 1})
        apri("v", "find")
        page.click("#v-subject .sec:last-child [data-act=sec]")
        ok(names()[-1] == "Dal programma" and page.inner_text("#v-subject .sec:last-child [data-act=quickSec]") == "Interrogami su questi", "a section of its own, at the end")
        k = "#v-subject .sec:nth-child(17)"
        page.click(f"{k} [data-act=sec]")
        page.click(f"{k} .topics > li:nth-child(2) .th")
        alto = lambda: page.evaluate("s => document.querySelector(s).getBoundingClientRect().top", f"{k} .tb")  # in un colpo solo: intanto la pagina può ridisegnarsi
        page.emulate_media(reduced_motion="reduce")  # l'animazione d'ingresso parte 8 punti più in basso: qui conta la posizione vera
        DELAY.write_text("ferma", "utf-8")
        page.click(f"{k} [data-act=explain]")
        page.click("#v-explain [data-act=open]")
        page.wait_for_selector(f"{k} .tb", timeout=5000)
        y0 = alto()
        ok(0 < y0 < 900 and page.inner_text(f"{k} [data-act=explain]") == "Spiegamelo", f"back before the explanation is ready: on the same sheet, not at the top ({y0:.0f})")
        DELAY.write_text("0", "utf-8")
        page.wait_for_selector(f"{k} .tb >> text=Rivedi la spiegazione", timeout=20000)
        ok(abs(alto() - y0) < 2, f"then it is ready: the button changes, the page does not move ({alto():.0f})")
        page.click(f"{k} [data-act=explain]")
        page.wait_for_selector("#v-explain .ex-body p", timeout=20000)
        page.click("#v-explain [data-act=open]")
        page.wait_for_selector(f"{k} .tb", timeout=5000)
        ok(abs(alto() - y0) < 2, f"back again after reading it: still there ({alto():.0f})")
        page.emulate_media(reduced_motion="no-preference")
        ui.menu(page, "home"); page.click("#v-home .item[data-act=open][data-id=v]"); page.wait_for_selector("#v-subject .sec")
        ok(page.evaluate("scrollY") == 0, "from the home instead it starts from the top")

        print("== correggere le lezioni")
        tre = [[f"Lezione {k}", f"Tema {k}", *([scheda(f"Tema {k}: parte {j}")] if j < 2 else []), *testo(k * 10 + j)] if not j else [*([scheda(f"Tema {k}: parte {j}")] if j < 2 else []), *testo(k * 10 + j)] for k in (1, 2, 3) for j in range(4)]
        req("PUT", "api/doc/topics/w0", {"id": "w0", "subjectId": "w", "materialId": None, "materials": [], "src": "programma", "title": "Storia della virologia", "summary": "", "points": ["Il mosaico del tabacco"],
                                         "questions": [], "links": [], "figures": [], "mastery": 0, "attempts": 0, "gaps": [], "hist": [], "interval": 0, "at": 1})
        apri("w")
        carica(salva("Corso di virologia.pdf", pdf(tre)), salva("Appunti.docx", word()))
        page.wait_for_selector("#note:has-text('Ho trovato 6 lezioni in 2 file')", timeout=10000)
        page.click("#note [data-act=lessonsNew]")
        ok(page.locator("#ls-body .les").count() == 2 and page.locator("#ls-body input[type=text]").count() == 6 and page.locator("#ls-body [data-cut]").count() == 1, "both files in one window; only the PDF can be cut at a page")
        shot("05-controlla-due-file")
        page.click("#modal [data-act=close]")
        until(lambda: all(m["analyzedAt"] and not m.get("queued") for m in mats("w")) and not state()["job"], "analisi", 40)
        page.wait_for_selector("#v-subject .busybar", state="detached", timeout=20000)
        req("DELETE", "api/doc/topics/w0")
        where = dove("w")
        ok(where["Tema 2: parte 1"] == "Lezione 2: Tema 2" and where["Virus C, terapia"] == "Lezione 3: Virus C", f"PDF and Word: each sheet in its lesson ({where['Tema 2: parte 1']}, {where['Virus C, terapia']})")
        t1 = next(t for t in schede("w") if t["title"] == "Tema 3: parte 0")
        req("PUT", f"api/doc/topics/{t1['id']}?patch=1", {"attempts": 3, "mastery": 77, "last": 80, "gaps": ["Un dettaglio"], "due": "2099-01-01"})
        real = {"tema tre": {"t": [t1["id"]], "p": {t1["id"]: []}, "ok": 1}}
        req("PUT", "api/doc/subjects/w?patch=1", {"real": ["Tema tre"], "realLinks": real, "groups": {t1["id"]: "Spostato da me"}})
        pid = next(m["id"] for m in mats("w") if m["kind"] == "pdf")
        apri("w")
        lezioni(pid)
        named = re.findall("«(.+?)»", page.inner_text("#modal p.small"))
        ok(named and all(page.locator(f".mat .menu button:text-is('{n}')").count() for n in named), f"the window names buttons that are really in the file's menu ({named})")
        inp = lambda i: page.locator("#ls-body input[type=text]").nth(i)
        inp(0).fill("Le basi"); inp(0).press("Tab")
        until(lambda: "Le basi" in sez("w"), "nome nuovo salvato")
        ok(True, "renamed: saved leaving the field")
        inp(1).fill("Il mezzo"); page.keyboard.press("Escape")
        page.wait_for_selector("#modal", state="hidden")
        ui.pane(page, "find")
        until(lambda: "Il mezzo" in names() and "Le basi" in names(), "nome salvato chiudendo")
        ok(True, "a name typed just before Esc is not lost, and the page follows")
        lezioni(pid)
        page.click("#ls-body [data-act=lsMerge] >> nth=1")
        until(lambda: page.locator("#ls-body input[type=text]").count() == 2, "unite")
        ok("pagine 5-12" in page.inner_text("#ls-body li:nth-child(2)") and page.evaluate("document.activeElement.value") == "Il mezzo", "third lesson joined to the second")
        page.fill("#ls-body [data-cut]", "99"); page.click("#ls-body [data-act=lsSplit]")
        until(lambda: "da 2 a 12" in page.inner_text("#f-msg"), "pagina sbagliata")
        ok(True, f"a page that does not exist: {page.inner_text('#f-msg')!r}")
        page.fill("#ls-body [data-cut]", "11"); page.press("#ls-body [data-cut]", "Enter")
        until(lambda: page.locator("#ls-body input[type=text]").count() == 3, "divisa")
        ok("pagine 11-12" in page.inner_text("#ls-body li:nth-child(3)") and page.evaluate("document.activeElement === document.querySelectorAll('#ls-body input[type=text]')[2]"), "cut at page 11, ready to write its name")
        page.keyboard.type("La fine"); page.keyboard.press("Enter")
        until(lambda: "La fine" in [x["name"] for x in next(m for m in mats("w") if m["id"] == pid)["lessons"]["list"]], "nome della nuova")
        shot("06-corrette")
        page.click("#modal [data-act=close]")
        mine = ["Le basi", "Il mezzo", "La fine"]
        analizza(pid)
        now = next(m for m in mats("w") if m["id"] == pid)["lessons"]
        ok([x["name"] for x in now["list"]] == mine and now["hand"], f"still there after a new analysis ({[x['name'] for x in now['list']]})")
        t = next(x for x in schede("w") if x["title"] == "Tema 3: parte 0")
        s = next(x for x in state()["subjects"] if x["id"] == "w")
        ok(t["id"] == t1["id"] and (t["mastery"], t["gaps"]) == (77, ["Un dettaglio"]) and s["realLinks"]["tema tre"]["t"] == [t["id"]] and s["groups"][t["id"]] == "Spostato da me",
           "progress, gaps, linked exam question and the topic chosen by hand are untouched")
        apri("w")
        lezioni(pid)
        page.click("#ls-body [data-act=lsReset][data-k=whole]")
        ok("si perdono" in page.inner_text("#m-body"), "«Non dividere» after corrections asks first")
        page.click("#a-no")
        ok(page.locator("#ls-body input[type=text]").count() == 3, "no: back to the window, nothing changed")
        page.click("#ls-body [data-act=lsReset][data-k=whole]"); page.click("#a-yes")
        page.wait_for_selector("#ls-body:has-text('Il file è una lezione sola')")
        ok(page.locator("#ls-body input[type=text]").count() == 0 and page.locator("#ls-body [data-cut]").count() == 1, "whole file: it can still be cut by hand")
        shot("07-non-dividere")
        until(lambda: "Corso di virologia" in sez("w"), "sezione unica")
        page.click("#ls-body [data-act=lsReset][data-k=auto]")
        until(lambda: page.locator("#ls-body input[type=text]").count() == 3, "ritrovate")
        ok(page.input_value("#ls-body input >> nth=0") == "Lezione 1: Tema 1" and not page.locator("#ls-body [data-k=auto]").count(), "«Cerca le lezioni da capo» finds them again")
        page.evaluate("() => { const f = window.vv0 = fetch; window.fetch = async (u, o) => { if (String(u).endsWith('/lessons')) await new Promise(r => setTimeout(r, 700)); return f(u, o); }; }")
        page.click("#ls-body [data-act=lsMerge] >> nth=1")
        inp(0).click(); page.keyboard.press("End"); page.keyboard.type(" bis")
        until(lambda: page.locator("#ls-body input[type=text]").count() == 2, "unite piano")
        page.wait_for_timeout(300)
        ok(inp(0).input_value() == "Lezione 1: Tema 1 bis" and inp(1).input_value() == "Lezione 2: Tema 2" and page.evaluate("document.activeElement === document.querySelector('#ls-body input')"),
           f"slow save: a name typed meanwhile is not lost and the cursor does not jump ({inp(0).input_value()!r}, {inp(1).input_value()!r})")
        page.evaluate("window.fetch = window.vv0")
        page.click("#ls-body [data-act=lsReset][data-k=auto]"); page.click("#a-yes")
        until(lambda: page.locator("#ls-body input[type=text]").count() == 3 and page.input_value("#ls-body input >> nth=0") == "Lezione 1: Tema 1", "di nuovo come le aveva trovate")
        page.click("#modal [data-act=close]")

        print("== una materia nata con la 1.6.1")
        before = dove("w")
        for m in mats("w"):
            req("PUT", f"api/doc/materials/{m['id']}?patch=1", {"lessons": None})
        n = len(schede("w"))
        apri("w", "find")
        ok(dove("w") == before and len(schede("w")) == n and "Lezione 1: Tema 1" in names(), "divided at the first opening, without analysing again")
        t = next(x for x in schede("w") if x["id"] == t1["id"])
        ok(t["mastery"] == 77 and t["gaps"] == ["Un dettaglio"], "and the progress is there")

        print("== il pacchetto per gli amici")
        got = req("POST", "api/import", req("GET", "api/export/w"))
        nuova = got["subject"]
        ok(dove(nuova) == before, f"imported: same sheets in the same lessons ({len(before)})")
        page.goto(isola.door(URL))
        ui.chip(page, "AI:", 30000)
        page.click(f"#v-home .item[data-act=open][data-id='{nuova}']")
        ui.pane(page, "files")
        ok("3 lezioni" in page.inner_text("#sj-mats") and not page.locator("#sj-mats [data-act=lessons]").count(), "its files are there, already divided")
        ui.pane(page, "find")
        ok(sorted(names()) == sorted(set(before.values())), f"and on the page ({names()})")
        shot("08-importata", full_page=True)
        page.fill("#sj-find", "virus")
        for n in (5, 4):  # si scende sotto le undici schede con una ricerca in corso
            page.click("#v-subject .topics > li >> nth=0 >> .th"); page.click("#v-subject .tb details.more > summary"); page.click("#v-subject .tb [data-act=delTop]"); page.click("#a-yes")
            until(lambda: page.locator("#v-subject .topics > li").count() == n, "scheda eliminata")
        ok(page.input_value("#sj-find") == "virus" and "10" in page.inner_text("#sj-tf [data-k=all]"), "ten sheets left: the search box stays, so the search can be taken away")
        page.fill("#sj-find", "")
        ok(page.locator("#v-subject .topics > li").count() == 10, "and all ten are back")
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme); page.set_viewport_size({"width": 380, "height": 800})
            ui.menu(page, "home"); page.click("#v-home .item[data-act=open][data-id=v]"); page.wait_for_selector("#v-subject .sec")
            ok(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), f"{scheme}: narrow window, no sideways scrolling")
            shot(f"09-stretta-{scheme}", full_page=True)

        print("== si legge una scheda lunga mentre arriva un'altra lezione")
        lunga = next(t for t in schede("v") if t["title"] == "Stomaco: struttura")
        req("PUT", f"api/doc/topics/{lunga['id']}?patch=1", {"summary": "Una riga lunga da leggere con calma. " * 200})
        apri("v")
        DELAY.write_text("ferma", "utf-8")
        carica(salva("Lezione 0 - Introduzione.pdf", pdf([["Anatomia: introduzione", scheda("Introduzione: storia"), *testo(0)]])))
        ui.pane(page, "find")
        page.click("#v-subject .sec:nth-child(9) [data-act=sec]"); page.click(f"#v-subject .th[data-id={lunga['id']}]")
        y0 = page.evaluate("""() => { const p = document.querySelector('.tb p'); scrollBy(0, p.getBoundingClientRect().top + 900);
          return [...document.querySelectorAll('#v-subject [data-act]')].some(x => { const y = x.getBoundingClientRect().top; return x.getClientRects().length && y > 0 && y < innerHeight; }) ? null : p.getBoundingClientRect().top; }""")
        ok(y0 is not None and not names()[0].startswith("Lezione 0"), "in the middle of the text: no button on the screen, the new lesson is not there yet")
        DELAY.write_text("0", "utf-8")
        until(lambda: names()[0].startswith("Lezione 0"), "la lezione nuova in cima", 40)
        page.wait_for_timeout(500)
        y1 = page.evaluate("document.querySelector('.tb p').getBoundingClientRect().top")
        ok(y0 is not None and abs(y1 - y0) < 2, f"a new lesson arrives above: the line being read does not move ({y0} → {y1})")
        ok(not errors, f"no page errors: {errors}")
        b.close()
except Exception as e:
    ok(False, f"interrotto: {type(e).__name__}: {str(e)[:500]}")
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
