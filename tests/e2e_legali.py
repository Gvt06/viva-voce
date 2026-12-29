"""Nel programma: Privacy, Condizioni e Licenze si aprono dal computer, senza chiedere niente a internet; gli avvisi su che cosa si carica e sull'età;
la versione nuova delle pagine, detta una volta sola; a chi mandare una segnalazione. Uso: python tests/e2e_legali.py <cartella-screenshot>"""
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
sys.path.insert(0, str(ROOT))
from vv import nome  # noqa: E402
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-legali-"))
PORT, MAIL = 8851, "prova@example.org"
URL = f"http://127.0.0.1:{PORT}/"
clean = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if d and not any((Path(d) / n).exists() for n in ("claude", "claude.exe", "claude.cmd")))
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_HOME=str(TMP / "dati"), PATH=clean)
# il programma vero, con un indirizzo finto al posto di quello che in vv/nome.py può mancare
code = f"import runpy, sys; sys.path.insert(0, '.'); from vv import nome; nome.CONTATTO = '{MAIL}'; nome.DATA_LEGALE = '1 gennaio 2030'; sys.argv = ['vivavoce.py', '--no-browser', '--port', '{PORT}']; runpy.run_path('vivavoce.py', run_name='__main__')"
srv = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
YOURS, AGE = "Carica solo materiale che puoi usare per studiare. Mai dati di pazienti.", "Da 14 anni in su. Sotto i 14 serve un genitore."
NEW = "Abbiamo aggiornato"
fails, errs, asked = [], [], []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def put(path, body):
    r = urllib.request.Request(URL + path, method="PUT", headers={"X-VV-Token": TOK, "Content-Type": "application/json"}, data=json.dumps(body).encode())
    urllib.request.urlopen(r).read()


def pages(ctx, page, pane):
    """Le tre pagine, aperte dai pulsanti di questo riquadro."""
    for name, title in (("privacy", "Privacy"), ("condizioni", "Condizioni d'uso"), ("licenze", "Codice e licenze")):
        with ctx.expect_page() as new:
            page.click(f"#m-body a[href='../{name}/']")
        p = new.value
        p.wait_for_load_state()
        text = p.inner_text("body")
        ok(p.url == f"{URL}{name}/" and p.inner_text("h1") == title and "__VV" not in text and nome.TITOLARE in text, f"{pane}: «{title}» si apre dal programma")
        ok(p.evaluate("getComputedStyle(document.querySelector('h1')).fontFamily").startswith("Bricolage") and p.evaluate("document.images[0].naturalWidth") > 0, "con il suo stile e il logo")
        ok(p.locator("a[href='../']").count() == 0 and "Pagina iniziale" not in text, "senza il collegamento alla pagina iniziale del sito, che qui non c'è")
        ok(p.evaluate("document.documentElement.scrollWidth <= innerWidth"), "non scorre di lato")
        bad = [h for h in p.eval_on_selector_all("a[href]", "a => a.map(x => x.href)") if h.startswith(URL) and p.request.get(h).status != 200]
        ok(not bad, f"ogni collegamento interno porta a un file che c'è {bad}")
        p.screenshot(path=str(OUT / f"le-{name}.png"))
        p.close()


try:
    for _ in range(100):
        try:
            urllib.request.urlopen(URL + "api/ping"); break
        except OSError:
            time.sleep(0.1)
    TOK = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 375, "height": 812}, locale="it-IT", permissions=["clipboard-read", "clipboard-write"])
        ctx.on("request", lambda r: asked.append(r.url))
        page = ctx.new_page(); page.set_default_timeout(8000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(isola.door(URL))
        page.wait_for_selector("#v-home h1")
        ok(YOURS in page.inner_text("#v-home") and NEW not in page.inner_text("body"), "prima apertura: che cosa si può caricare; niente è «nuovo» per chi comincia adesso")
        page.screenshot(path=str(OUT / "le-inizio.png"))
        put("api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
        put("api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "title": "Ciclo cardiaco", "points": ["Sistole"], "questions": ["Che cos'è?"], "mastery": 0, "attempts": 0})
        page.reload(); page.wait_for_selector("#v-home h1")
        ok(NEW not in page.inner_text("body"), "nemmeno dopo aver aggiunto una materia")
        put("api/settings", {"legalSeen": nome.VERSIONE_LEGALE - 1})
        page.reload(); page.wait_for_selector("#v-home h1")
        ok(page.locator("#legal").count() == 1 and page.locator("#legal a").count() == 2 and NEW in page.inner_text("#legal") and "Valgono dal 1 gennaio 2030." in page.inner_text("#legal"), "pagine legali cambiate: una riga con i collegamenti e da quando valgono")
        page.screenshot(path=str(OUT / "le-nuova-versione.png"))
        page.reload(); page.wait_for_selector("#v-home h1")
        ok(page.locator("#legal").count() == 0, "una volta sola")

        ui.home(page); ui.subject(page, "Fisiologia"); page.click("#sj-foot [data-act=addMat]")
        ok(YOURS in page.inner_text("#m-body"), "«Aggiungi lezioni»: che cosa si può caricare")
        page.screenshot(path=str(OUT / "le-carica.png"))
        page.click("#m-body [data-act=startText]")
        ok(YOURS in page.inner_text("#m-body"), "anche dove si incolla un testo")
        page.click("#m-body [data-act=close]")
        ui.pane(page, "real")
        page.click("#v-subject [data-act=realOpen]")
        ok(YOURS in page.inner_text("#m-body"), "e dove si aggiungono le domande d'esame")
        page.click("#m-body [data-act=close]")

        ui.menu(page, "home")
        page.click("#v-home [data-act=quick]")
        page.wait_for_selector("#m-body [data-act=connectOr]")
        ok(AGE in page.inner_text("#m-body"), "dove si collega l'AI c'è l'età")
        page.screenshot(path=str(OUT / "le-collega.png"))
        page.click("#m-body [data-act=close]")
        ui.settings(page, "ai")
        ok(AGE in page.inner_text("#m-body"), "anche nelle Impostazioni")
        for pane in ("dati", "aiuto"):
            page.click("#m-body [data-act=setPane]")
            page.click(f"#m-body [data-k={pane}]")
            page.screenshot(path=str(OUT / f"le-{pane}.png"))
            pages(ctx, page, pane)

        page.click("#m-body [data-act=tell]")
        ok(f"Mandalo a {MAIL}" in page.inner_text("#tl-body"), "«Segnala un problema»: a chi mandarlo")
        page.click("[data-act=tellMail]")
        page.wait_for_selector("#tl-msg:has-text('Indirizzo copiato')")
        ok(page.evaluate("navigator.clipboard.readText()") == MAIL, "e un pulsante copia l'indirizzo")
        page.screenshot(path=str(OUT / "le-segnala.png"))
        out = [u for u in asked if not u.startswith((URL, "data:", "blob:"))]
        ok(not out, f"nessuna richiesta fuori da questo computer {out}")
        ok(not errs, f"nessun errore nella pagina {errs}")
        b.close()
finally:
    srv.terminate()
print("\n" + ("TUTTO OK" if not fails else f"{len(fails)} FALLITI"))
sys.exit(1 if fails else 0)
