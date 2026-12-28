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


TOK = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(URL).read().decode()).group(1)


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
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def reopen(sid="s"):
            page.goto(URL)
            page.wait_for_selector("#ai-chip:not([hidden]):not(.off)", timeout=30000)
            if sid:
                page.click(f"#v-home .card [data-act=open][data-id={sid}]")

        def paste(title, text):
            page.click("#v-subject .head [data-act=addMat]")
            page.fill("#f-mtitle", title)
            page.fill("#f-mtext", text)
            page.click("#f-add")

        def answer(n):
            for _ in range(n):
                page.wait_for_selector("#send:not([disabled])", timeout=15000)
                page.evaluate("document.querySelector('#ans').value = 'Una risposta di prova'; document.querySelector('#send').click()")
            page.wait_for_selector("#send:not([disabled])", timeout=15000)

        print("== prima le domande, poi le lezioni")
        new_subject("s", "Microbiologia", real=["Shigella", "Salmonella", "Candida", "Malaria", "Sindrome emolitico uremica"])
        reopen()
        ok("5 in attesa della loro lezione" in page.inner_text("#v-subject .real"), "senza lezioni: le domande aspettano, non c'è niente da fare a mano")
        paste("Lezione 1", L1)
        until(lambda: linked()["Shigella"] and linked()["Salmonella"], "le domande della lezione 1 collegate")
        ok(not linked()["Malaria"], "quelle delle lezioni future restano in attesa")
        page.click("#v-subject .topics [data-act=toggle] >> nth=0")
        paste("Lezione 2", L2)
        page.click(".top nav [data-go=home]")  # non resto a guardare
        until(lambda: linked()["Candida"], "la domanda della lezione 2 collegata stando in Home")
        ok(True, "la lezione 2 si collega anche se intanto si guarda un'altra pagina")

        print("== «Non c'entra», e poi arriva la lezione giusta")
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
        page.wait_for_selector(f"[data-act=toggle][data-id={sh['id']}] small:has-text('1 punto nuovo da studiare')", timeout=10000)
        ok(True, "e la pagina dice perché")
        page.screenshot(path=str(OUT / "s1-materia.png"), full_page=True)

        print("== Rianalizza ed Elimina")
        m1 = next(m["id"] for m in state()["materials"] if m["name"] == "Lezione 1")
        page.click(f".mat [data-act=analyze][data-id={m1}]")
        page.click("#a-yes")
        page.wait_for_selector(".mat .busybar", state="attached", timeout=10000)
        page.wait_for_selector(".mat .busybar", state="detached", timeout=30000)
        ok(any("sindrome emolitico" in p for t in tops() if t["id"] == sh["id"] for p in t["points"]), "Rianalizza la lezione 1: restano i punti della lezione 3")
        page.click(f".mat [data-act=delMat][data-id={m1}]")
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
        page.wait_for_selector(".mat .busybar", state="attached", timeout=10000)
        paste("Seconda", L2)
        page.wait_for_selector(".mat:has-text('in coda')", timeout=10000)
        ok("in coda" in page.inner_text("#note"), f"la seconda si mette in coda e lo dice ({page.inner_text('#note')!r})")
        page.screenshot(path=str(OUT / "s2-coda.png"), full_page=True)
        reopen("q")  # ricarico: l'analisi continua sul server
        page.wait_for_selector(".mat .busybar", state="attached", timeout=15000)
        ok(True, "ricaricata la pagina, si segue ancora l'analisi in corso")
        DELAY.write_text("0")
        until(lambda: len(tops("q")) == 3, "analizzate tutte e due", 60)
        page.wait_for_selector(".mat .busybar", state="detached", timeout=20000)
        until(lambda: page.locator("#v-subject .topics [data-act=toggle]").count() == 3, "gli argomenti di entrambe sullo schermo")
        ok(True, "alla fine gli argomenti di entrambe sono sullo schermo")
        paste("Prima", L1)
        page.wait_for_selector("#f-msg:has-text('già in questa materia')", timeout=10000)
        page.click("#m-body [data-act=drop]")
        ok(len([m for m in state()["materials"] if m["subjectId"] == "q"]) == 2, "la stessa lezione non si carica due volte")

        print("== un'interrogazione lasciata a metà")
        page.click("#v-subject .btn[data-act=quick] >> nth=0")
        answer(2)
        page.click(".top nav [data-go=home]")
        page.click("#v-home .card [data-act=quick][data-id=q]")
        ok("2 risposte date" in page.inner_text("#m-body"), "prima di iniziarne un'altra chiede cosa fare di quella")
        page.screenshot(path=str(OUT / "s3-a-meta.png"))
        page.keyboard.press("Escape")
        ok(page.is_visible("#sess-chip"), "Esc non cambia niente")
        page.click("#v-home .card [data-act=quick][data-id=q]")
        page.click("#o-old")
        ok(page.is_visible("#v-session") and page.locator("#ss-log .ls").count() == 2, "«Torna a quella»: le risposte ci sono")
        reopen(None)
        page.click("#v-home .card [data-act=quick][data-id=q]")
        page.click("#o-new")
        page.wait_for_selector("#send:not([disabled])", timeout=15000)
        ok(page.locator("#ss-log .ls").count() == 0, "«Inizia una nuova»: si riparte da zero")

        print("== modifiche non salvate")
        reopen("s")
        page.click("[data-act=realEdit]")
        n0 = len(subject()["real"])
        page.fill("#rq", "Shigella")
        page.keyboard.press("Escape")
        ok("modifiche non salvate" in page.inner_text("#m-body"), "chiudere l'elenco modificato chiede prima")
        page.screenshot(path=str(OUT / "s4-non-salvate.png"))
        page.click(".errbox [data-then=drop]")
        page.click("#rq-head")
        page.fill("#rq-text", "Aspergillus\nNeisseria")
        page.click("[data-act=realText]")
        page.wait_for_selector("#rp-add", timeout=20000)
        page.keyboard.press("Escape")
        ok("2 domande trovate si perdono" in page.inner_text("#m-body"), "anche l'anteprima delle domande trovate")
        page.click(".errbox [data-then=realAdd]")
        until(lambda: len(subject()["real"]) == n0 + 2, "aggiunte alle altre")
        ok(True, "le modifiche scartate non tornano: restano le domande di prima più le due nuove")

        print("== due finestre insieme")
        p2 = ctx.new_page()
        p2.goto(URL)
        p2.click("#v-home .card [data-act=open][data-id=s]")
        page.click("[data-act=realEdit]")
        page.fill("#rq", page.input_value("#rq") + "\nTubercolosi")
        page.click("[data-act=realSave]")
        until(lambda: "Tubercolosi" in subject()["real"], "salvata dalla prima finestra")
        p2.click(".more summary")
        p2.click("[data-act=editSubj]")
        p2.fill("#f-name", "Microbiologia clinica")
        p2.click("#f-save")
        until(lambda: subject()["name"] == "Microbiologia clinica", "nome cambiato dalla seconda")
        ok("Tubercolosi" in subject()["real"], "la seconda finestra non cancella quello che ha salvato la prima")
        p2.close()

        print("== la data dell'esame")
        day = lambda n: (dt.date.today() + dt.timedelta(n)).isoformat()
        new_subject("e", "Anatomia", exam=day(-2))
        topic("e1", "Cuore", ["Valvole"], "e", attempts=1, mastery=90, interval=20, lastAt=int(time.time() * 1000), due=day(-1))
        reopen(None)
        card = page.inner_text("#v-home .card:has-text('Anatomia')")
        ok("i ripassi sono in pausa" in card and "Cambia la data" in card, "passato l'esame, i ripassi vanno in pausa")
        page.click("[data-act=examAgain][data-id=e]")
        page.fill("#f-name", "Anatomia umana")
        page.click("#f-save")
        until(lambda: subject("e")["name"] == "Anatomia umana", "si può cambiare il nome lasciando la data passata")
        due = lambda: next(t for t in tops("e") if t["id"] == "e1")["due"]
        for n, want, why in ((3, day(2), "esame vicino: ripasso entro il giorno prima"), (60, day(20), "esame spostato più in là: il ripasso torna quando serve")):
            page.click(".card:has-text('Anatomia') [data-act=open]") if page.is_visible("#v-home") else None
            page.click(".more summary")
            page.click("[data-act=editSubj]")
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
