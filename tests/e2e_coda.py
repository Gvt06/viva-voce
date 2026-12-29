"""Collaudo nel browser di quello che aspetta il suo turno: file letti uno dopo l'altro, elenchi scritti a mano che si fermano o non riescono,
un file rovinato da cambiare, finestre chiuse mentre qualcosa deve ancora ripartire. AI finta (fake_brain.py): la riga «§rotto» dà una risposta vuota.
Uso: python tests/e2e_coda.py <cartella-screenshot>"""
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

from playwright.sync_api import sync_playwright

import ui

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-coda-"))
PORT, DELAY = 8848, TMP / "ritardo.txt"
env = dict(os.environ, VIVAVOCE_HOME=str(TMP / "dati"), VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"],
           FAKE_CLAUDE_PY=sys.executable, FAKE_CLAUDE_LOG=str(TMP / "claude.log"), FAKE_CLAUDE_DELAY_FILE=str(DELAY))
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL, STEP = f"http://127.0.0.1:{PORT}/", "#v-subject .step"
fails, errs = [], []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def req(method, path, body=None):
    r = urllib.request.Request(URL + path, method=method, headers={"X-VV-Token": TOK, "Content-Type": "application/json"}, data=None if body is None else json.dumps(body).encode())
    return json.loads(urllib.request.urlopen(r).read() or b"{}")


def until(fn, what, secs=30):
    end = time.time() + secs
    while time.time() < end:
        x = fn()
        if x:
            return x
        time.sleep(0.15)
    raise AssertionError(f"non è successo in {secs} s: {what}")


def save(name, data):
    f = TMP / name
    f.write_bytes(data)
    return str(f)


state = lambda: req("GET", "api/state")
called = lambda name: next((s for s in state()["subjects"] if s["name"] == name), {})
mats = lambda name: [m["name"] for m in state()["materials"] if m["subjectId"] == called(name).get("id")]
tops = lambda name: [t["title"] for t in state()["topics"] if t["subjectId"] == called(name).get("id")]
good = lambda n: f"Lezione {n} del corso. ".encode() * 20 + f"\n\n§T Tema {n} :: Primo punto della lezione {n}\n".encode()


def empty(page, name):
    """Una materia vuota, dalla home."""
    ui.menu(page, "home")
    page.click("[data-act=newSubject]"); page.click("#v-home [data-act=noFiles]"); page.click("#m-body [data-act=emptySubj]")
    page.fill("#f-name", name); page.click("#f-save")
    page.wait_for_selector(f"{STEP}[data-step=empty]")


def typed(page, *lines):
    """Gli argomenti scritti a mano, dalla materia aperta."""
    if page.is_visible(f"{STEP} [data-act=noFiles]"):
        page.click(f"{STEP} [data-act=noFiles]"); page.click("#m-body [data-act=startList]")
    else:
        ui.more(page, "addTop")
    page.fill("#f-list2", "\n".join(lines)); page.click("#f-gen")


def files(page):
    print("== un file rovinato: quello nuovo va nella stessa materia")
    empty(page, "Istologia")
    page.set_input_files(f"{STEP} #h-files", save("rotto.pdf", b"%PDF-1.4 niente di buono"))
    page.wait_for_selector("#alert .errbox")
    with page.expect_file_chooser() as fc:
        page.click("#alert [data-act=errGo]")
    fc.value.set_files(save("Epiteli.txt", good(1)))
    until(lambda: tops("Istologia"), "il file buono è letto")
    ok(mats("Istologia") == ["Epiteli"] and len(state()["subjects"]) == 2, f"«Scegli un altro file» resta in questa materia: {[s['name'] for s in state()['subjects']]}")

    print("== «Aggiungi lezioni»: tastiera, e il testo in una finestra sua")
    ui.subject(page, "Istologia")
    page.click("#sj-foot [data-act=addMat]")
    ok(page.evaluate("document.activeElement.id") == "f-files", f"il cursore entra nella finestra, sui file ({page.evaluate('document.activeElement.id')})")
    page.click("#m-body [data-act=startText]")
    ok(page.evaluate("document.activeElement.id") == "f-mtext", "«Incolla un testo»: si può incollare subito")
    page.fill("#f-mtitle", "Lezione 2, connettivi"); page.fill("#f-mtext", good(2).decode()); page.click("#f-add")
    until(lambda: "Tema 2" in tops("Istologia"), "il testo incollato è letto")
    ok("Lezione 2, connettivi" in mats("Istologia"), f"con il suo titolo: {mats('Istologia')}")

    print("== due materie insieme: la seconda dice che aspetta, e non si perde")
    empty(page, "Biologia")
    hold = []
    page.route("**/api/upload?*", lambda r: hold.append(r))
    ui.subject(page, "Istologia")
    page.click("#sj-foot [data-act=addMat]"); page.set_input_files("#f-files", save("Muscoli.txt", good(3)))
    page.wait_for_selector("#sj-line [data-step=read]")
    ui.subject(page, "Biologia")
    page.set_input_files(f"{STEP} #h-files", save("Cellula.txt", good(4)))
    page.wait_for_selector(f"{STEP}[data-step=turn]")
    ok("Finisco di leggere «Istologia»" in page.inner_text(STEP), f"la seconda aspetta il suo turno: {page.inner_text(STEP + ' .st')!r}")
    for r in hold:
        r.continue_()
    page.unroute("**/api/upload?*")
    until(lambda: "Tema 3" in tops("Istologia") and "Tema 4" in tops("Biologia"), "lette tutte e due")
    ok(True, "lette una dopo l'altra, ognuna nella sua materia")


def lists(page):
    print("== un elenco che l'AI non sa leggere non si perde e non ferma le altre materie")
    empty(page, "Patologia")
    typed(page, "§rotto", "Necrosi")
    page.wait_for_selector(f"{STEP}[data-step=stop]")
    ok(called("Patologia")["todo"] == ["§rotto", "Necrosi"], f"risposta vuota: gli argomenti scritti restano ({called('Patologia')['todo']})")
    empty(page, "Fisiologia")
    typed(page, "Barocettori")
    until(lambda: tops("Fisiologia"), "l'altra materia va avanti")
    ok(not called("Fisiologia")["todo"] and called("Patologia")["todo"] == ["§rotto", "Necrosi"], "l'altra materia è pronta, il primo elenco aspetta ancora")
    ok(called("Patologia")["hold"] is True, "e da solo non ci riprova: rifarebbe lo stesso errore")

    print("== testo troppo lungo per un'AI, ma un'altra è solo piena: «Aspetta e riprova» fa ripartire l'elenco")
    no = {"t": "error", "code": "too_large", "message": "Il testo è troppo lungo.", "offer": "wait"}
    page.route("**/api/ai", lambda r: r.fulfill(content_type="text/event-stream", body=f"data: {json.dumps(no)}\n\n"))
    empty(page, "Chirurgia")
    typed(page, "Ernia inguinale")
    page.wait_for_selector(f"{STEP}[data-step=full]")
    page.unroute("**/api/ai")
    ok(not called("Chirurgia").get("hold"), "l'elenco resta in coda")
    page.evaluate("document.querySelector('#v-subject [data-act=fullWait]').click()")
    until(lambda: tops("Chirurgia"), "riparte da solo", 70)
    ok(True, "e riparte da solo")

    print("== «Ferma»: domani non riparte da solo, e l'elenco si può togliere")
    DELAY.write_text("4")
    empty(page, "Farmacologia")
    typed(page, "Beta bloccanti", "Diuretici")
    page.click(f"{STEP}[data-step=prep] [data-act=cancelJob]")
    page.wait_for_selector(f"{STEP}[data-step=go]")
    ok("2 argomenti" in page.inner_text(STEP) and called("Farmacologia")["todo"] == ["Beta bloccanti", "Diuretici"], f"fermato: niente si perde ({page.inner_text(STEP + ' .st')!r})")
    DELAY.write_text("0")
    page.goto(isola.door(URL))
    ui.subject(page, "Farmacologia")
    page.wait_for_timeout(1500)
    ok(page.is_visible(f"{STEP}[data-step=go]") and not tops("Farmacologia"), "riaprendo resta fermo")
    page.click(f"{STEP} [data-act=listDrop]"); page.click("#a-yes")
    page.wait_for_selector(f"{STEP}[data-step=empty]")
    ok(called("Farmacologia")["todo"] == [], "tolti: si riparte dai file")
    typed(page, "Diuretici")
    until(lambda: tops("Farmacologia"), "scritto di nuovo, parte")
    ok(True, "scritto di nuovo, parte subito")

    print("== una materia eliminata mentre si prepara il suo elenco")
    DELAY.write_text("3")
    empty(page, "Radiologia")
    typed(page, "Ecografia")
    page.wait_for_selector(f"{STEP}[data-step=prep]")
    page.click(f"{STEP} .more > summary"); page.click(f"{STEP} .more [data-act=delSubj]"); page.click("#a-yes")
    page.wait_for_selector("#v-home .items")
    page.wait_for_timeout(4000)
    ids = {s["id"] for s in state()["subjects"]}
    ok(not called("Radiologia") and all(t["subjectId"] in ids for t in state()["topics"]), "non resta nessun argomento senza materia")
    DELAY.write_text("0")


def late(page):
    print("== la pagina rilegge i dati mentre si salva: quello che si scrive resta")
    held = []
    hold = lambda r: r.continue_() if held else held.append((r, r.fetch()))  # noqa: E731  (letti adesso, consegnati dopo)
    empty(page, "Embriologia")
    page.set_input_files(f"{STEP} #h-files", save("Foglietti.txt", good(9)))
    page.wait_for_selector(f"{STEP}[data-step=prep]")
    page.route("**/api/state", hold)
    for _ in range(150):
        if held:
            break
        page.wait_for_timeout(100)
    empty(page, "Endocrinologia")
    typed(page, "Barocettori")
    ui.settings(page, "mic"); page.uncheck("#st-auto"); page.keyboard.press("Escape"); page.keyboard.press("Escape")
    held[0][0].fulfill(response=held[0][1])
    page.wait_for_timeout(500)
    ok("Endocrinologia" in page.inner_text("#v-subject"), "la materia nuova resta sullo schermo")
    ui.settings(page, "mic")
    ok(not page.is_checked("#st-auto"), "e anche l'impostazione appena cambiata")
    page.keyboard.press("Escape"); page.keyboard.press("Escape")
    page.unroute("**/api/state")
    until(lambda: tops("Endocrinologia"), "l'elenco parte da solo", 15)
    ok(True, "e l'elenco scritto intanto parte da solo")


def writing(page):
    print("== la copia è pronta mentre si scrive: quello che si scrive resta")
    hold = []
    page.route("**/api/copia", lambda r: hold.append(r))
    ui.menu(page, "copySave")
    ui.subject(page, "Istologia")
    page.click("#sj-foot [data-act=addMat]"); page.click("#m-body [data-act=startText]")
    page.fill("#f-mtext", "Appunti presi a lezione che non ho ancora aggiunto a niente.")
    with page.expect_download():
        hold[0].continue_()
    page.wait_for_selector("#note:has-text('La copia è pronta')")
    ok(page.is_visible("#f-mtext") and page.input_value("#f-mtext").startswith("Appunti presi"), "la finestra resta com'è, un avviso dice che la copia è pronta")
    page.unroute("**/api/copia")
    page.fill("#f-mtext", ""); page.click("#m-body [data-act=close]")
    page.wait_for_selector("#m-title:has-text('La copia è nella cartella Download')")
    ok(True, "chiusa quella, dice come si usa la copia")
    page.click("#m-body [data-act=close]")


def reader(page):
    print("== con il lettore di schermo: la fine della preparazione si sente")
    for s in state()["subjects"]:
        req("DELETE", f"api/doc/subjects/{s['id']}")
    req("DELETE", "api/doc/sessions/prima")
    page.goto(isola.door(URL))
    page.set_input_files("#v-home #h-files", save("Cuore.txt", good(5)))
    page.wait_for_selector(f"{ui.STEP}[data-step=first]")
    said = page.locator("#step-sr")
    ok(said.get_attribute("role") == "status" and "Cominciamo?" in said.text_content(), f"lo dice da sola: {said.text_content()!r}")


try:
    for _ in range(50):
        try:
            urllib.request.urlopen(URL + "api/ping", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    TOK = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)
    req("PUT", "api/settings", {"micChecked": True, "tts": False})
    req("PUT", "api/doc/subjects/a", {"id": "a", "name": "Anatomia", "at": 1, "style": "equilibrato", "notes": ""})
    req("PUT", "api/doc/sessions/prima", {"id": "prima", "at": 1, "subjectId": "a", "subjectName": "Anatomia", "mode": "esame", "report": {"voto": 27}})  # non è la prima volta: la home mostra le materie
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}).new_page()
        page.set_default_timeout(15000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(isola.door(URL))
        ui.chip(page, "AI:", 30000)
        for part in (files, lists, late, writing, reader):
            try:
                part(page)
            except Exception as e:  # noqa: BLE001  (un punto fermo non nasconde gli altri)
                ok(False, f"{part.__name__}: {str(e)[:300]}")
                page.screenshot(path=str(OUT / f"q-{part.__name__}.png"))
                page.goto(isola.door(URL))
        ok(not errs, f"nessun errore nella pagina: {errs}")
        b.close()
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
