"""Collaudo nel browser delle sequenze di un semestre: le domande d'esame arrivano prima delle lezioni, le lezioni una alla volta,
intanto si va in un'altra pagina, si ricarica, si interrompe, si cambia idea. AI finta: ogni lezione è un testo con righe
«§T titolo :: punto; punto» (vedi fake_brain.py).
Uso: python tests/e2e_sequenze.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
import datetime as dt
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
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-sequenze-"))
PORT, LOG, DELAY = 8827, TMP / "claude.log", TMP / "ritardo.txt"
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
    r = urllib.request.Request(URL + path, method=method, headers={"X-VV-Token": TOK, "Content-Type": "application/json"},
                               data=None if body is None else json.dumps(body).encode())
    return json.loads(urllib.request.urlopen(r).read() or b"{}")


def until(fn, what, secs=30):
    """Aspetta una condizione vera, senza pause fisse."""
    end = time.time() + secs
    while time.time() < end:
        x = fn()
        if x:
            return x
        time.sleep(0.15)
    raise AssertionError(f"non è successo in {secs} s: {what}")


state = lambda: req("GET", "api/state")
subject = lambda sid="s": next(x for x in state()["subjects"] if x["id"] == sid)
tops = lambda sid="s": [t for t in state()["topics"] if t["subjectId"] == sid]
lesson = lambda *rows: "Testo della lezione del corso. " * 10 + "\n\n" + "\n".join("§T " + r for r in rows)
key = lambda q: " ".join(re.sub(r"[^\w<>=+−%]+", " ", q.lower()).split())


def linked(sid="s"):
    names, L = {t["id"]: t["title"] for t in tops(sid)}, subject(sid).get("realLinks") or {}
    return {q: [names[i] for i in (L.get(key(q)) or {}).get("t", []) if i in names] for q in subject(sid).get("real") or []}


def new_subject(sid, name, **more):
    req("PUT", f"api/doc/subjects/{sid}", {"id": sid, "name": name, "notes": "", "style": "equilibrato", "at": int(time.time() * 1000), **more})


def topic(tid, title, points, sid, **more):
    req("PUT", f"api/doc/topics/{tid}", {"id": tid, "subjectId": sid, "materialId": None, "materials": [], "src": "programma", "title": title, "summary": "", "points": points,
                                         "questions": [], "links": [], "figures": [], "mastery": 0, "attempts": 0, "gaps": [], "hist": [], "interval": 0, "at": 1, **more})


L1 = lesson("Shigella e dissenteria :: La Shigella causa dissenteria bacillare; Trasmissione oro-fecale della Shigella", "Salmonella e febbre tifoide :: Portatori cronici della Salmonella")
L2 = lesson("Candida e micosi opportunistiche :: Mughetto da Candida albicans")
L3 = lesson("Malaria e plasmodi :: Ciclo dei plasmodi della malaria", "Shigella e dissenteria :: Tossina Shiga e sindrome emolitico uremica")
try:
    req("PUT", "api/settings", {"micChecked": True, "tts": False, "onboarded": True})
    req("PUT", "api/doc/sessions/prima", {"id": "prima", "at": 1, "subjectId": "vecchia", "subjectName": "Istologia", "mode": "esame", "report": {"voto": 27}})  # non è la prima volta: la materia mostra i suoi argomenti
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def reopen(sid="s"):
            page.goto(isola.door(URL))
            ui.chip(page, "AI:", 30000)
            if sid:
                page.click(f"#v-home .item[data-act=open][data-id={sid}]")

        def paste(title, text):
            ui.pane(page, "files")
            page.click("#sj-mats [data-act=addMat]")
            page.click("#m-body [data-act=startText]")
            page.fill("#f-mtitle", title)
            page.fill("#f-mtext", text)
            page.click("#f-add")

        def file(name, act):  # una voce di «Altro» accanto a un file
            ui.pane(page, "files")
            page.click(f".mat:has-text('{name}') details.more > summary")
            page.click(f".mat:has-text('{name}') details.more [data-act={act}]")

        def answer(n):
            for _ in range(n):
                page.wait_for_selector("#send:not([disabled])", timeout=15000)
                page.evaluate("document.querySelector('#ans').value = 'Una risposta di prova'; document.querySelector('#send').click()")
            page.wait_for_selector("#send:not([disabled])", timeout=15000)

        print("== prima le domande, poi le lezioni")
        new_subject("s", "Microbiologia", real=["Shigella", "Salmonella", "Candida", "Malaria", "Sindrome emolitico uremica"])
        reopen()
        ui.pane(page, "real")
        ok("5 domande d'esame: aspettano la loro lezione" in page.inner_text("#v-subject .real"), "senza lezioni: le domande aspettano, non c'è niente da fare a mano")
        paste("Lezione 1", L1)
        until(lambda: linked()["Shigella"] and linked()["Salmonella"], "le domande della lezione 1 collegate")
        ok(not linked()["Malaria"], "quelle delle lezioni future restano in attesa")
        ui.back(page)
        page.click("#v-subject .topics [data-act=toggle] >> nth=0")
        paste("Lezione 2", L2)
        ui.menu(page, "home")  # non resto a guardare
        until(lambda: linked()["Candida"], "la domanda della lezione 2 collegata stando in Home")
        ok(True, "la lezione 2 si collega anche se intanto si guarda un'altra pagina")

        print("== «Togli da qui», e poi arriva la lezione giusta")
        sh = next(t for t in tops() if "Shigella" in t["title"])
        L = subject()["realLinks"]
        req("PUT", "api/doc/subjects/s?patch=1", {"realLinks": {key("Malaria"): {**L[key("Malaria")], "t": [sh["id"]], "p": {sh["id"]: []}}}})  # un collegamento sbagliato
        req("PUT", f"api/doc/topics/{sh['id']}?patch=1", {"attempts": 2, "mastery": 95, "interval": 20, "lastAt": int(time.time() * 1000), "due": (dt.date.today() + dt.timedelta(20)).isoformat()})
        reopen()
        page.click(f"[data-act=toggle][data-id={sh['id']}]")
        page.click(f"[data-act=realUnlink][data-k='malaria'][data-id={sh['id']}]")
        until(lambda: not linked()["Malaria"], "tolta dall'argomento sbagliato")
        paste("Lezione 3", L3)
        until(lambda: linked()["Malaria"] and linked()["Sindrome emolitico uremica"], "collegate alla lezione 3")
        ok(linked()["Malaria"] == ["Malaria e plasmodi"], f"si collega a quella giusta, non a quella esclusa ({linked()['Malaria']})")

        print("== un argomento già studiato, arricchito da una lezione nuova")
        s2 = next(t for t in tops() if t["id"] == sh["id"])
        ok(len(s2["points"]) == 3 and s2["mastery"] == 95 and s2["due"] == dt.date.today().isoformat(), "torna da ripassare oggi, senza perdere la padronanza")
        ui.back(page)
        page.wait_for_selector(f"[data-act=toggle][data-id={sh['id']}] small:has-text('1 punto nuovo da studiare')", timeout=10000)
        ok(True, "e la pagina dice perché")
        page.screenshot(path=str(OUT / "s1-materia.png"), full_page=True)

        print("== Rianalizza ed Elimina")
        m1 = next(m["id"] for m in state()["materials"] if m["name"] == "Lezione 1")
        file("Lezione 1", "analyze")
        page.click("#a-yes")
        page.wait_for_selector(".mat .busybar", state="attached", timeout=10000)
        page.wait_for_selector(".mat .busybar", state="detached", timeout=30000)
        ok(any("sindrome emolitico" in p for t in tops() if t["id"] == sh["id"] for p in t["points"]), "Rianalizza la lezione 1: restano i punti della lezione 3")
        file("Lezione 1", "delMat")
        txt = page.inner_text("#m-body")
        ok("Va via 1 argomento" in txt and "«Shigella e dissenteria» resta" in txt, f"Elimina dice cosa va via e cosa resta ({txt[:170]!r})")
        page.click("#a-yes")
        until(lambda: len(state()["materials"]) == 2, "lezione 1 eliminata")
        ok({t["title"] for t in tops()} == {"Shigella e dissenteria", "Candida e micosi opportunistiche", "Malaria e plasmodi"} and linked()["Shigella"], "l'argomento condiviso resta, con le sue domande")

        print("== due lezioni di fila, e la pagina ricaricata a metà")
        new_subject("q", "Coda")
        reopen("q")
        DELAY.write_text("6")
        paste("Prima", L1)
        page.wait_for_selector("[data-step=prep] .busybar", state="attached", timeout=10000)
        ok(page.locator("#v-subject .btn.pri").count() == 0, "mentre prepara le prime domande la pagina dice solo a che punto è")
        paste("Seconda", L2)
        until(lambda: len([m for m in state()["materials"] if m["subjectId"] == "q" and m.get("queued")]) == 1, "la seconda in coda")
        ui.pane(page, "files")
        ok("in coda: parte da solo" in page.inner_text(".mat:has-text('Seconda')"), "la seconda si mette in coda e lo dice accanto al file")
        page.screenshot(path=str(OUT / "s2-coda.png"), full_page=True)
        page.goto(isola.door(URL))  # ricarico: l'analisi continua sul server
        page.click("#v-home .item[data-act=open][data-id=q]"); ui.pane(page, "files")
        page.wait_for_selector(".mat .busybar", state="attached", timeout=15000)
        ok(True, "ricaricata la pagina, si segue ancora l'analisi in corso")
        DELAY.write_text("0")
        until(lambda: len(tops("q")) == 3, "analizzate tutte e due", 60)
        page.wait_for_selector(".mat .busybar", state="detached", timeout=20000)
        ui.back(page)
        until(lambda: page.locator("#v-subject .topics [data-act=toggle]").count() == 3, "gli argomenti di entrambe sullo schermo")
        ok(True, "alla fine gli argomenti di entrambe sono sullo schermo")
        paste("Prima", L1)
        page.wait_for_selector("#note:has-text('già in questa materia')", timeout=10000)
        ok(page.is_hidden("#alert") and page.is_hidden("#modal"), "un file che c'è già non è un errore: basta una riga")
        ok(len([m for m in state()["materials"] if m["subjectId"] == "q"]) == 2, "la stessa lezione non si carica due volte")

        print("== un'interrogazione lasciata a metà")

        def again():  # con una a metà la home propone quella: un'altra si comincia dalla sua materia
            ui.subject(page, "Coda"); page.click("#sj-top [data-act=quick]")
        ui.back(page)
        page.click("#sj-top [data-act=quick]")
        answer(2)
        ui.menu(page, "home")
        again()
        ok("2 risposte date" in page.inner_text("#m-body"), "prima di iniziarne un'altra chiede cosa fare di quella")
        page.screenshot(path=str(OUT / "s3-a-meta.png"))
        page.keyboard.press("Escape")
        ok(page.is_visible("#sess-chip"), "Esc non cambia niente")
        again()
        page.click("#o-old")
        ok(page.is_visible("#v-session") and page.locator("#ss-log .ls").count() == 2, "«Torna a quella»: le risposte ci sono")
        reopen(None)
        again()
        page.click("#o-new")
        page.wait_for_selector("#send:not([disabled])", timeout=15000)
        ok(page.locator("#ss-log .ls").count() == 0, "«Inizia una nuova»: si riparte da zero")
        answer(1)
        ui.menu(page, "home"); ui.subject(page, "Coda"); page.click("#sj-top [data-act=custom]")
        ok(page.is_visible("#v-setup .modes") and page.is_visible("#sess-chip"), "«Scegli tu le domande» apre la scelta anche con un'interrogazione a metà, che resta lì da riprendere")
        page.click("[data-act=start]")
        ok("1 risposta data" in page.inner_text("#m-body"), "solo quando si inizia chiede che cosa fare di quella")
        page.click("#o-old")
        ok(page.is_visible("#v-session") and page.locator("#ss-log .ls").count() == 1, "e ci si torna, con la risposta già data")

        print("== il tempo passato fuori dall'interrogazione non conta")
        clock = lambda: sum(int(x) * k for x, k in zip(page.inner_text("#ss-timer").split(":"), (60, 1)))  # noqa: E731
        was = clock()
        ui.menu(page, "home"); page.wait_for_timeout(4000); page.click("#v-home [data-act=back]")
        ok(clock() <= was + 2, f"tornando, l'orologio riprende da dov'era ({was} s, poi {clock()} s)")
        ui.menu(page, "home")
        cur = state()["current"]; start = cur["startedAt"] - 86_400_000
        req("PUT", "api/current", {**cur, "startedAt": start, "at": start + 120_000})  # lasciata ieri dopo due minuti
        page.goto(isola.door(URL))
        page.click("#v-home [data-act=resumeEnd]")
        page.wait_for_selector("#v-report .small:has-text('minut')", timeout=20000)
        said = page.inner_text("#v-report .small >> nth=0")
        ok(re.search(r" [23] minuti", said), f"ripresa il giorno dopo: nel verbale i minuti veri ({said!r})")
        ui.menu(page, "home")

        print("== «Interrogami» mentre cerco ancora l'AI")
        held = []
        page.route("**/api/providers*", lambda r: held.append(r))
        page.goto(isola.door(URL))
        ui.subject(page, "Microbiologia"); page.click("#sj-top [data-act=quick]")
        said = page.inner_text("#m-body")
        ok("Un attimo" in said and "Collega" not in said and "Manca" not in said, f"non propone di collegare un'AI che forse c'è già ({said!r})")
        for r in held:
            r.continue_()
        page.unroute("**/api/providers*")
        page.wait_for_selector("#send:not([disabled])", timeout=15000)
        ok(page.is_visible("#v-session") and page.is_hidden("#modal"), "trovata, l'interrogazione comincia da sola")

        print("== la domanda arriva mentre guardo altro")
        DELAY.write_text("3")
        for what, look, box in (("il Menu", lambda: page.click("#menu > summary"), "#menu[open]"), ("una finestra", lambda: ui.menu(page, "settings"), "#modal")):
            page.evaluate("document.querySelector('#ans').value = 'Una risposta di prova'; document.querySelector('#send').click()")
            look()
            waited = page.is_disabled("#send")
            page.wait_for_selector("#send:not([disabled])", timeout=15000)
            page.wait_for_timeout(300)
            ok(waited and page.evaluate("q => !!document.activeElement.closest(q)", box), f"{what} resta com'è, con il cursore dentro")
            page.keyboard.press("Escape")
        page.evaluate("""() => { const b = document.querySelector('#ss-type'); if (document.querySelector('#ss-me.typing')) b.click();
            document.activeElement.blur(); document.querySelector('#menu').open = true; b.click(); }""")  # come in Safari, dove il pulsante premuto non prende il cursore
        ok(page.evaluate("document.activeElement.id") == "ans", "«Scrivi invece» porta nella casella anche con il Menu aperto")
        DELAY.write_text("0")

        print("== modifiche non salvate")
        reopen("s"); ui.pane(page, "real")
        page.click("[data-act=realEdit]")
        n0 = len(subject()["real"])
        page.fill("#rq", "Shigella")
        page.keyboard.press("Escape")
        ok("modifiche non salvate" in page.inner_text("#m-body"), "chiudere l'elenco modificato chiede prima")
        page.screenshot(path=str(OUT / "s4-non-salvate.png"))
        page.click(".errbox [data-then=drop]")
        page.click("[data-act=realOpen]")
        page.set_input_files("#rq-files", [{"name": "appello.txt", "mimeType": "text/plain", "buffer": b"1) Mi parli di Aspergillus\n2) Che cosa sa di Neisseria?\n"}])
        page.wait_for_selector("#rp-add", timeout=20000)
        page.keyboard.press("Escape")
        ok("2 domande trovate si perdono" in page.inner_text("#m-body"), "anche l'anteprima delle domande trovate")
        page.click(".errbox [data-then=realAdd]")
        until(lambda: len(subject()["real"]) == n0 + 2, "aggiunte alle altre")
        ok(True, "le modifiche scartate non tornano: restano le domande di prima più le due nuove")

        print("== due finestre insieme")
        p2 = ctx.new_page()
        p2.goto(isola.door(URL))
        p2.click("#v-home .item[data-act=open][data-id=s]")
        page.click("[data-act=realEdit]")
        page.fill("#rq", page.input_value("#rq") + "\nTubercolosi")
        page.click("[data-act=realSave]")
        until(lambda: "Tubercolosi" in subject()["real"], "salvata dalla prima finestra")
        ui.more(p2, "editSubj")
        p2.fill("#f-name", "Microbiologia clinica")
        p2.click("#f-save")
        until(lambda: subject()["name"] == "Microbiologia clinica", "nome cambiato dalla seconda")
        ok("Tubercolosi" in subject()["real"], "la seconda finestra non cancella quello che ha salvato la prima")
        p2.close()

        print("== la data dell'esame")
        day = lambda n: (dt.date.today() + dt.timedelta(n)).isoformat()
        new_subject("e", "Anatomia", exam=day(-2))
        topic("e1", "Cuore", ["Valvole"], "e", attempts=1, mastery=90, interval=20, lastAt=int(time.time() * 1000), due=day(-1))
        reopen("e")
        card = page.inner_text("#sj-top")
        ok("i ripassi sono in pausa" in card and "Nuova data" in card and "da ripassare" not in card, "passato l'esame, i ripassi vanno in pausa")
        page.click("[data-act=examAgain][data-id=e]")
        page.fill("#f-name", "Anatomia umana")
        page.click("#f-save")
        until(lambda: subject("e")["name"] == "Anatomia umana", "si può cambiare il nome lasciando la data passata")
        due = lambda: next(t for t in tops("e") if t["id"] == "e1")["due"]
        for n, want, why in ((3, day(2), "esame vicino: ripasso entro il giorno prima"), (60, day(20), "esame spostato più in là: il ripasso torna quando serve")):
            ui.more(page, "editSubj")
            page.fill("#f-exam", day(n))
            page.click("#f-save")
            until(lambda: due() == want, why)
            ok(True, why)
        ok(not errors, f"nessun errore nella pagina: {errors}")
        b.close()
except Exception as e:
    ok(False, f"interrotto: {type(e).__name__}: {str(e)[:500]}")
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
