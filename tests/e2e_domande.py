"""Collaudo nel browser delle domande vere da file e da link Google (finto Claude Code, Google finto).
Più file scelti insieme, file trascinato, anteprima con caselle e testo modificabile, «Aggiungi N domande»,
limite di 200 detto prima, link Google privato spiegato.
Uso: python tests/e2e_domande.py <cartella-screenshot>"""
import isola  # per primo: niente AI vere nei collaudi
import base64
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import ui
from copia_finta import lost

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-domande-"))


SENT = []


class FakeGoogle(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if "/PRIVATO" in self.path:
            self.send_response(302)
            self.send_header("Location", "https://accounts.google.com/ServiceLogin")
            self.end_headers()
            return
        body = "Cos'è la pressione oncotica?\nDescriva la pompa sodio-potassio\n".encode()
        slow = "/LENTO" in self.path
        if slow:  # Google lento: 10 pezzi da 64 kB, uno ogni 0,4 s (o 1,5 s se è quello da annullare)
            body = body.ljust(10 * 65536, b"\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not slow:
            self.wfile.write(body)
            return
        pause = 1.5 if "ANNULLA" in self.path else 0.4
        try:
            for k in range(0, len(body), 65536):
                self.wfile.write(body[k:k + 65536])
                self.wfile.flush()
                time.sleep(pause)
            SENT.append(self.path)
        except OSError:
            pass  # Viva voce ha chiuso: annullato davvero


g = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeGoogle)
threading.Thread(target=g.serve_forever, daemon=True).start()
PORT = 8824
env = dict(os.environ, VIVAVOCE_HOME=str(TMP / "dati"), VIVAVOCE_GOOGLE_BASE=f"http://127.0.0.1:{g.server_address[1]}",
           PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"], FAKE_CLAUDE_PY=sys.executable,
           FAKE_CLAUDE_LOG=str(TMP / "claude.log"))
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


def open_q(page):
    page.click("#v-subject .real [data-act=realOpen]")
    page.wait_for_selector("#m-body .rq-modes")


def put_subject(tok, real):
    req = urllib.request.Request(URL + "api/doc/subjects/subj-e", method="PUT", headers={"X-VV-Token": tok, "Content-Type": "application/json"},
                                 data=json.dumps({"id": "subj-e", "name": "Fisiologia", "real": real}).encode())
    urllib.request.urlopen(req).read()


LIST = "1) Cos'è la gittata cardiaca?\n2) Mi parli della legge di Frank-Starling\n".encode()
PROSE = ("Appunti dell'appello. Mario Rossi: Cos'è il riflesso barocettivo? Poi siamo passati al rene. "
         "Come si regola la filtrazione glomerulare? (prof. Verdi)").encode()

try:
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)
    put_subject(tok, ["Mi parli della legge di Frank-Starling"])
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(isola.door(URL))
        page.click("#v-home .item[data-act=open]"); ui.pane(page, "real")
        open_q(page)

        print("== più file insieme")
        page.set_input_files("#rq-files", [{"name": "elenco.txt", "mimeType": "text/plain", "buffer": LIST},
                                           {"name": "appunti.txt", "mimeType": "text/plain", "buffer": PROSE}])
        page.wait_for_selector("#m-title:has-text('trovate')", timeout=30000)
        vals = [page.locator(".rq-prev .rp-t >> nth=%d" % i).input_value() for i in range(page.locator(".rq-prev .rp-t").count())]
        ok(vals == ["Cos'è la gittata cardiaca?", "Cos'è il riflesso barocettivo?", "Come si regola la filtrazione glomerulare?"],
           f"preview: list read, AI questions kept, names and invented question gone, saved one not repeated: {vals}")
        page.click(".rp-gone summary")
        body = page.inner_text("#m-body")
        ok("Lette 5, tenute 3, scartate 2" in body and "è già tra le tue domande" in body and "non è nel file" in body,
           f"preview: read, kept, discarded, and why ({body[:120]!r})")
        page.click("[data-act=realRecover] >> nth=1")  # la domanda inventata dall'AI: la recupero e poi la tolgo
        ok(page.locator(".rq-prev .rp-t").count() == 4 and page.inner_text("#rp-add") == "Aggiungi 4 domande", "«Recupera» puts it back in the list")
        page.uncheck("#rp-c3")
        ok(page.inner_text("#rp-add") == "Aggiungi 3 domande", "button counts the questions")
        page.screenshot(path=str(OUT / "q1-anteprima.png"))
        page.uncheck("#rp-c0")
        page.fill("#rp-t1", "Cos'è il riflesso barocettivo e a cosa serve?")
        ok(page.inner_text("#rp-add") == "Aggiungi 2 domande", "unchecking updates the count")
        page.click("#rp-add")
        page.wait_for_selector("#modal", state="hidden")
        page.click("#v-subject .real [data-act=realEdit]")
        saved = page.input_value("#rq").split("\n")
        page.click("#m-body [data-act=close]")
        ok(saved == ["Mi parli della legge di Frank-Starling", "Cos'è il riflesso barocettivo e a cosa serve?", "Come si regola la filtrazione glomerulare?"],
           f"added to the existing ones, with the edit, without the unchecked one: {saved}")
        st = json.loads(urllib.request.urlopen(urllib.request.Request(URL + "api/state", headers={"X-VV-Token": tok})).read())
        ok(not st.get("materials") and not st.get("topics"), "no study material and no topics created")

        print("== scritte a mano: subito, e chiudere non le perde")
        real = lambda: json.loads(urllib.request.urlopen(urllib.request.Request(URL + "api/state", headers={"X-VV-Token": tok})).read())["subjects"][0]["real"]
        open_q(page)
        page.click("#m-body [data-act=realText]")
        ok("Scrivi prima una domanda" in page.inner_text("#note") and page.evaluate("document.activeElement.id") == "rq-text", "«Aggiungi» with nothing written says what to do")
        page.fill("#rq-text", "Come si misura la gittata?")
        page.keyboard.press("Escape")
        ok("Non le hai ancora aggiunte" in page.inner_text("#m-body .errbox") and page.input_value("#rq-text") == "Come si misura la gittata?", "closing with something written asks first")
        page.click("#m-body .errbox [data-then=realText]")
        page.wait_for_selector("#modal", state="hidden")
        ok(real()[-1] == "Come si misura la gittata?" and "1 domanda aggiunta" in page.inner_text("#note"), f"a clear question is added at once, no preview ({page.inner_text('#note')!r})")
        open_q(page)
        page.fill("#rq-text", "Che cos'è il postcarico?")
        page.set_input_files("#rq-files", [{"name": "elenco.txt", "mimeType": "text/plain", "buffer": LIST}])
        page.wait_for_selector("#rp-add", timeout=30000)
        vals = page.eval_on_selector_all(".rq-prev .rp-t", "x => x.map(i => i.value)")
        ok("Che cos'è il postcarico?" in vals and "Cos'è la gittata cardiaca?" in vals, f"written and then a file chosen: both are in the preview ({vals})")
        page.click("#m-body [data-act=drop]")

        print("== file trascinato e immagine")
        open_q(page)
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC")
        dt = page.evaluate_handle("""(b64) => { const dt = new DataTransfer(); const bin = atob(b64);
            const u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
            dt.items.add(new File([u], 'lavagna.png', {type: 'image/png'})); return dt; }""", base64.b64encode(png).decode())
        page.dispatch_event("#rq-drop", "dragover", {"dataTransfer": dt})
        page.dispatch_event("#rq-drop", "drop", {"dataTransfer": dt})
        page.wait_for_selector("#m-title:has-text('trovata')", timeout=30000)
        ok(page.locator(".rq-prev .pill.warn").count() == 1 and "vanno ricontrollate" in page.inner_text("#m-body"),
           "dropped image: question marked «da ricontrollare»")
        page.screenshot(path=str(OUT / "q2-immagine.png"))
        page.click("#m-body [data-act=drop]")

        print("== limite di 200")
        put_subject(tok, [f"Domanda salvata numero {k}?" for k in range(199)])
        page.reload()
        page.click("#v-home .item[data-act=open]"); ui.pane(page, "real")
        open_q(page)
        page.set_input_files("#rq-files", [{"name": "elenco.txt", "mimeType": "text/plain", "buffer": LIST}])
        page.wait_for_selector("#rp-add", timeout=30000)
        ok(page.is_disabled("#rp-add") and "ne entrano ancora 1" in page.inner_text("#rp-room"), "over the limit: said before adding")
        page.uncheck("#rp-c1")
        ok(not page.is_disabled("#rp-add"), "within the limit again")
        page.click("#m-body [data-act=drop]")

        print("== link Google privato, con la pagina in fondo")
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.click("#v-subject .real [data-act=realOpen]")
        page.wait_for_selector("#m-body .rq-modes")
        priv = "https://docs.google.com/document/d/PRIVATO" + "x" * 25 + "/edit"
        page.fill("#rq-text", priv)  # la stessa casella delle domande scritte a mano: un link si riconosce da solo
        page.click("#m-body [data-act=realText]")
        page.wait_for_selector("#m-body .errbox[role=alert]", timeout=20000)
        box, vh = page.locator("#m-body .errbox").bounding_box(), page.viewport_size["height"]
        txt = page.inner_text("#m-body .errbox")
        ok(box["y"] >= 0 and box["y"] + 60 <= vh and "Questo file è privato" in txt and "Chiunque abbia il link" in txt
           and "File > Scarica > Microsoft Word" in txt and "chiunque riceva il link potrà aprire" in txt,
           f"private file: the notice is on screen, inside the window already open, with the two ways ({box}, {txt[:200]!r})")
        ok(page.locator("#alert").is_hidden() and page.locator(".modal:not([hidden])").count() == 1, "never two windows on top of each other")
        ok(page.evaluate("document.activeElement.textContent") == "Riprova", "focus on «Riprova»")
        page.screenshot(path=str(OUT / "q3-google-privato.png"))
        page.click("#m-body .errbox [data-then=realText]")  # rilegge lo stesso link
        page.wait_for_selector("#m-body .errbox[role=alert]", timeout=20000)
        ok(page.input_value("#rq-text") == priv, "«Riprova» rereads the same link, which stays in the field")
        page.keyboard.press("Escape")
        ok(page.locator("#m-body .errbox").count() == 0 and page.is_visible("#m-body .rq-modes"), "Esc closes the notice only")

        print("== errore fuori da una finestra, con la pagina in fondo")
        page.keyboard.press("Escape")
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject(new Error('negato')); }")  # copia non riuscita
        page.wait_for_selector("#modal", state="hidden")
        page.wait_for_timeout(300)  # la pagina si ridisegna dopo la chiusura della finestra
        page.evaluate("document.querySelector('#v-subject .real [data-act=realCopy]').focus({preventScroll: true})")
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.keyboard.press("Enter")  # da tastiera
        page.wait_for_selector("#alert:not([hidden])", timeout=3000)
        ab = page.locator("#a-body").bounding_box()
        ok(ab["y"] >= 0 and ab["y"] + ab["height"] <= vh and page.evaluate("document.activeElement.textContent") == "Vedi e modifica"
           and "copiare" in page.inner_text("#a-body"), "error outside windows, page at the bottom: centred window on screen, focus on its button")
        page.screenshot(path=str(OUT / "q8-errore-in-fondo.png"))
        page.keyboard.press("Escape")
        ok(page.is_hidden("#alert") and page.evaluate("document.activeElement.dataset.act") == "realCopy", "Esc closes it and focus goes back where it was")
        page.evaluate("() => { navigator.clipboard.writeText = () => Promise.resolve(); }")
        page.keyboard.press("Enter")
        page.wait_for_selector("#note:not([hidden])", timeout=3000)
        nb = page.locator("#note").bounding_box()
        ok(page.get_attribute("#note", "role") == "status" and "copiate" in page.inner_text("#note") and nb["y"] + nb["height"] <= vh,
           "confirmation: short message fixed at the bottom, on screen")
        page.screenshot(path=str(OUT / "q9-conferma.png"))
        open_q(page)
        print("== Google lento, poi annullato")
        page.fill("#rq-text", "https://docs.google.com/document/d/LENTO" + "x" * 25 + "/edit")
        page.click("#m-body [data-act=realText]")
        page.wait_for_selector("#rq-p .prog", timeout=3000)
        ok(page.is_disabled("#m-body [data-act=realText]") and "Link Google" in page.inner_text("#rq-p"), "progress appears right where clicked, button disabled")
        page.wait_for_selector("#rq-p .pbar[aria-valuenow]", timeout=10000)
        ok("Scarico il documento da Google" in page.inner_text("#rq-p"), f"real step and true percentage: {page.inner_text('#rq-p')!r}")
        page.screenshot(path=str(OUT / "q7-google-lento.png"))
        page.wait_for_selector("#m-title:has-text('trovate')", timeout=20000)
        ok(page.locator(".rq-prev .rp-t").count() == 2, "slow Google file read in the end, preview opens")
        page.click("#m-body [data-act=drop]")
        open_q(page)
        link = "https://docs.google.com/document/d/LENTOANNULLA" + "x" * 25 + "/edit"
        page.fill("#rq-text", link)
        page.click("#m-body [data-act=realText]")
        page.wait_for_selector("#rq-p [data-act=realStop]", timeout=3000)
        page.wait_for_timeout(1000)
        t0 = time.time()
        page.click("#rq-p [data-act=realStop]")
        page.wait_for_selector("#rq-p .prog", state="detached", timeout=6000)
        ok(time.time() - t0 < 5 and page.input_value("#rq-text") == link and not page.is_disabled("#m-body [data-act=realText]")
           and page.locator(".rq-prev").count() == 0, "«Annulla» stops the reading and keeps the link in the field")
        time.sleep(2)
        ok(not any("ANNULLA" in x for x in SENT), "the download really stopped (Google fake did not finish sending)")
        page.fill("#rq-text", "docs.google.com/document/d/PUBBLICO" + "x" * 25 + "/edit?usp=sharing")
        page.click("#m-body [data-act=realText]")
        page.wait_for_selector("#m-title:has-text('trovate')", timeout=20000)
        ok(page.locator(".rq-prev .rp-t").count() == 2, "shared Google Doc read, even pasted without «https»")
        page.click("#m-body [data-act=drop]")
        page.click("#v-subject [data-act=realOpen]")
        page.fill("#rq-text", "https://docs.google.com/document/d/PUBBLICO" + "x" * 25 + "/edit")
        page.set_input_files("#rq-files", [{"name": "altre.txt", "mimeType": "text/plain", "buffer": "Mi parli della sindrome nefrosica.\nChe cos'è la clearance?\n".encode()}])
        page.wait_for_selector("#m-title:has-text('trovate')", timeout=20000)
        ok(page.locator(".rq-prev .rp-t").count() == 4, f"a link still in the box is read together with the chosen file ({page.locator('.rq-prev .rp-t').count()})")
        page.click("#m-body [data-act=drop]")
        page.screenshot(path=str(OUT / "q4-riquadro.png"), full_page=True)

        print("== materia con 60 argomenti")
        for k in range(60):
            req = urllib.request.Request(URL + f"api/doc/topics/t{k}", method="PUT", headers={"X-VV-Token": tok, "Content-Type": "application/json"},
                                         data=json.dumps({"id": f"t{k}", "subjectId": "subj-e", "title": f"Argomento {k}", "points": ["Punto"]}).encode())
            urllib.request.urlopen(req).read()
        page.set_viewport_size({"width": 1280, "height": 720})
        page.goto(isola.door(URL)); ui.home(page)
        page.click("#v-home .item[data-act=open]")
        page.wait_for_selector("#sj-list .sec")
        page.click("#sj-foot .more > summary")
        box = page.locator("#sj-foot .more [data-k=real]").bounding_box()
        ok(page.inner_text("#sj-foot .more [data-k=real]") == "Domande d'esame (199)" and box["y"] >= 0, f"with sixty topics too: «Altro», and there they are with their number ({box})")
        page.screenshot(path=str(OUT / "q5-materia-60-argomenti.png"))
        page.keyboard.press("Escape")
        page.click("#v-subject [data-act=addMat] >> nth=0")
        ok("Le domande degli esami passati vanno in" in page.inner_text("#m-body"), "material window says where exam questions go")
        page.click("#m-body .linkbtn[data-act=realOpen]")
        page.wait_for_selector("#m-body .rq-modes")
        ok(True, "the link opens the exam questions window")
        page.screenshot(path=str(OUT / "q6-tre-modi.png"))
        page.keyboard.press("Escape")
        ok(not errors, f"no page errors: {errors}")
        b.close()
finally:
    srv.terminate()
    srv.wait(10)
    gone = lost(TMP / "dati")
    ok(not gone, f"una copia porta con sé tutto quello che c'è {gone}")
    g.shutdown()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
