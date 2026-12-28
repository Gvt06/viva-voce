"""Il sito come lo usa uno studente, con un'AI finta: carica un PDF e lo vede leggere, chiude la pagina a metà lettura e a metà analisi, perde la
rete, poi si fa interrogare con un grafico, riceve il verbale, lo ritrova nello storico, esporta la materia e la reimporta. Aggiunge anche le
domande degli esami passati da un file e da un link Google (finto).
Uso: python tests/sito_uso.py [chromium|webkit|firefox] [lettura|analisi|esame|domande]"""
import http.server
import json
import re
import tempfile
import threading
import time
from pathlib import Path

from sito_base import ROOT, attempt, big_pdf, browser, call, end, ok, site, sys, until, watch

import fake_openai

WHICH = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
PARTS = [a for a in sys.argv[1:] if a in ("lettura", "analisi", "esame", "domande")]
KEY = "sk-or-v1-finta-abcdef0123456789"
SEES = {"architecture": {"input_modalities": ["text", "image"]}}
obase, orr = fake_openai.start(KEY, ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free"])
orr["meta"] = {"google/gemma-4-31b-it:free": SEES}


class Google(http.server.BaseHTTPRequestHandler):
    """Google come lo vede una pagina: un documento condiviso passa da un altro indirizzo e arriva; uno privato porta alla pagina d'accesso, che alla pagina è vietata."""

    def log_message(self, *a):
        pass

    def do_GET(self):
        p = self.path.split("?")[0]
        to = "https://accounts.google.com/ServiceLogin" if "/PRIVATO" in p else p.replace("/document/", "/altrove/") if "/document/" in p else ""
        body = "Cos'è la pressione oncotica?\nDescriva la pompa sodio-potassio\n".encode()
        self.send_response(307 if to else 200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Location", to) if to else self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        if to:
            return
        try:
            for _ in range(60 if "/LENTO" in p else 0):
                self.wfile.write(b"\n" * 65536)
                time.sleep(0.5)
            self.wfile.write(body)
        except OSError:
            LEFT.append(p)  # la pagina ha chiuso: annullato davvero


LEFT: list[str] = []
goo = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Google)
threading.Thread(target=goo.serve_forever, daemon=True).start()
ENV = {"VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_OPENROUTER_SITE": obase.removesuffix("/v1"), "VIVAVOCE_GOOGLE_BASE": f"http://127.0.0.1:{goo.server_address[1]}"}
TMP = Path(tempfile.mkdtemp(prefix="vv-uso-"))
state = lambda page: call(page, "GET", "/api/state")[1]
parts_asked = lambda: re.findall(r"Qui sotto c'è la parte (\d+) di (\d+)", "\n".join(c["text"] for c in orr["calls"]))


def fresh(page, url):
    page.goto(url)
    page.wait_for_selector("#v-home .band.wine")
    for s in state(page)["subjects"]:
        for m in [m for m in state(page)["materials"] if m["subjectId"] == s["id"]]:
            call(page, "DELETE", f"/api/doc/materials/{m['id']}")
        call(page, "DELETE", f"/api/doc/subjects/{s['id']}")
    call(page, "PUT", "/api/settings", {"openrouterKey": KEY, "tts": False, "micChecked": True, "onboarded": True})
    page.goto(url)
    until(lambda: "OpenRouter" in page.inner_text("#ai-chip"), "un'AI è pronta")
    orr.update(calls=[], wait=0, mode="ok")


def add(page, name, data, subject):
    f = TMP / name
    f.write_bytes(data)
    page.set_input_files("#h-files", str(f))
    page.fill("#f-name", subject)
    page.click("#f-go")


def reading(ctx, page, url):
    fresh(page, url)
    data = big_pdf(180, sheets=True)
    add(page, "Dispensa.pdf", data, "Fisiologia")
    said = until(lambda: re.search(r"pagina \d+ di 180", page.inner_text("#f-msg")), "durante la lettura si vede a che pagina è")
    ok(True, f"durante la lettura si vede a che pagina è ({said[0]})")
    page.reload()
    band = until(lambda: page.query_selector("#read-band") and re.search(r"Riprendo la lettura di «Dispensa»", page.inner_text("#read-band")), "alla riapertura riprende da sola e lo dice")
    ok(bool(band), "chiusa a metà lettura: alla riapertura riprende da sola e lo dice")
    until(lambda: state(page)["materials"], "la lettura finisce", 60)
    m = state(page)["materials"][0]
    ok(m["pages"] == 180 and m["figures"] == 45 and len(m["lessons"]["list"]) == 15, f"letto tutto: {m['pages']} pagine, {m['figures']} grafici, {len(m['lessons']['list'])} lezioni")
    until(lambda: orr["calls"], "poi l'analisi parte da sola")
    ok(not page.query_selector("#read-band") and page.evaluate("DB.keys('arrivi')") == [], "finita la lettura il file non resta da parte")
    # un file che fa chiudere la pagina ogni volta non deve impedire di usarla
    page.evaluate("""async s => { await DB.put('arrivi', 'a1-1', {file: new File(['%PDF-1.7 rotto'], 'Enorme.pdf'), path: `/api/upload?subject=${s}&name=Enorme.pdf`}); await DB.put('arrivi', 'a1-1/volte', [3, 0]); }""", m["subjectId"])
    page.reload()
    until(lambda: "Enorme.pdf" in page.inner_text("#alert") + page.inner_text("#note"), "un file che non si riesce a leggere si lascia perdere")
    ok("troppo pesante" in page.inner_text("#alert") and page.evaluate("DB.keys('arrivi')") == [], "un file che blocca sempre la pagina si lascia perdere, e lo dice")


def analysis(ctx, page, url):
    fresh(page, url)
    orr["wait"] = 0.8
    add(page, "Corso.pdf", big_pdf(84, sheets=True), "Fisiologia")
    until(lambda: state(page)["topics"], "i primi argomenti")
    page.reload()
    until(lambda: page.query_selector("#v-home .card") and state(page)["job"], "chiusa a metà analisi: riprende da sola")
    ok(True, "chiusa a metà analisi: alla riapertura riprende da sola")
    until(lambda: len(parts_asked()) >= 4, "va avanti")
    orr["mode"] = "giù"  # non set_offline: in WebKit non vale per gli aiutanti della pagina
    until(lambda: state(page)["job"] is None, "senza rete si ferma", 40)
    n = len(state(page)["topics"])
    ok(n and state(page)["materials"][0]["analyzedAt"] is None, f"senza rete si ferma e tiene i {n} argomenti già pronti")
    orr["mode"] = "ok"
    until(lambda: state(page)["materials"][0]["analyzedAt"], "tornata la rete finisce da sola", 40)
    asked, titles = [int(a) for a, _ in parts_asked()], [t["title"] for t in state(page)["topics"]]
    ok(len(titles) == len(set(titles)) == 7, f"tutti gli argomenti, senza doppioni ({len(titles)})")
    ok(set(asked) == set(range(1, int(parts_asked()[0][1]) + 1)) and len(asked) <= len(set(asked)) + 3, f"si rifà solo la parte interrotta: {asked}")
    ok(all(c["images"] for c in orr["calls"] if "ELENCO DELLE FIGURE\n[F1]" in c["text"]), "e i grafici arrivano all'AI")


def exam(ctx, page, url):
    fresh(page, url)
    add(page, "Cuore.pdf", (ROOT / "tests" / "fixtures" / "prova_grafici.pdf").read_bytes(), "Cuore")
    until(lambda: state(page)["materials"] and state(page)["materials"][0]["analyzedAt"], "analisi")
    until(lambda: page.query_selector(".sh [data-act=custom]"), "la materia si apre")
    page.click(".sh [data-act=custom]")
    page.wait_for_selector("#su-tree .tree")
    page.click("#qt-tutte")
    page.click("#su-go")
    until(lambda: page.inner_text("#ss-state") == "Tocca a te", "prima domanda")
    seen = False
    for k in range(12):
        if page.is_visible("#ss-fig"):
            until(lambda: page.evaluate("document.querySelector('#ss-fig-img').naturalWidth > 50"), "il grafico si vede")
            seen = True
        n = page.evaluate("document.querySelectorAll('#ss-log li').length")
        page.fill("#ans", "Durante la contrazione isovolumetrica le valvole sono chiuse e la pressione sale.")
        page.click("#send")
        until(lambda: page.is_visible("#v-report") or page.is_visible("#ss-err") or (page.inner_text("#ss-state") == "Tocca a te" and page.evaluate("document.querySelectorAll('#ss-log li').length") > n), "avanti")
        if page.is_visible("#v-report") or page.is_visible("#ss-err"):
            break
    ok(seen, "il docente mostra i grafici del PDF")
    ok(page.is_visible("#v-report"), f"alla fine arriva il verbale {page.inner_text('#ss-err') if page.is_visible('#ss-err') else ''}")
    page.reload()
    page.click(".top [data-go=history]")
    until(lambda: "Cuore" in page.inner_text("#v-history"), "il verbale resta nello storico anche dopo aver chiuso la pagina", 15)
    ok(True, "il verbale resta nello storico anche dopo aver chiuso la pagina")
    page.click(".top [data-go=home]")
    page.click("#v-home .card [data-act=open]")
    page.click("#v-subject details.more summary")
    page.click("[data-act=exportPack]")
    page.check("#ex-figs")
    with page.expect_download() as d:
        page.click("[data-act=exportGo]")
    pack = TMP / d.value.suggested_filename
    d.value.save_as(pack)
    page.click(".top [data-go=home]")
    with page.expect_file_chooser() as fc:
        page.click("#v-home [data-act=importPack]")
    fc.value.set_files(str(pack))
    until(lambda: len(state(page)["subjects"]) == 2, "la materia si reimporta")
    st = state(page)
    ok(sum(f["subjectId"] == st["subjects"][1]["id"] for f in st["figures"]) > 0, f"la materia si esporta e si reimporta, con i grafici ({pack.name})")


def questions(ctx, page, url):
    fresh(page, url)
    call(page, "PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia"})
    page.reload()
    page.click("#v-home .card [data-act=open]")

    def read(doc):
        page.wait_for_selector("#v-subject")
        if not page.is_visible("#rq-url"):
            page.click("#v-subject [data-act=realOpen]")
        page.fill("#rq-url", f"https://docs.google.com/document/d/{doc}/edit?usp=sharing")
        page.press("#rq-url", "Enter")
    read("PUBBLICO-documento-finto-000")
    until(lambda: page.query_selector(".rq-prev li"), "l'anteprima")
    got = page.eval_on_selector_all(".rq-prev li", "x => x.map(l => l.querySelector('input:not([type=checkbox]),textarea')?.value || l.innerText)")
    ok(len(got) == 2 and "oncotica" in got[0], f"un documento Google condiviso si legge: {got}")
    page.click("#rp-add")
    until(lambda: len(state(page)["subjects"][0].get("real") or []) == 2, "le domande si aggiungono")
    read("PRIVATO-documento-finto-0000")
    until(lambda: "privato" in page.inner_text("#modal"), "il file privato")
    ok("Condividilo" in page.inner_text("#modal") and "Scaricalo" in page.inner_text("#modal"), "uno privato si spiega, con le due strade")
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    read("LENTO-documento-finto-000000")
    page.wait_for_selector("#rq-p2 [data-act=realStop]")
    page.wait_for_timeout(1500)
    page.click("#rq-p2 [data-act=realStop]")
    ok("annullata" in until(lambda: page.inner_text("#note"), "lo dice"), "«Annulla» ferma la lettura e lo dice")
    if WHICH != "firefox":  # Firefox, dopo un rinvio, non chiude il collegamento nemmeno quando la pagina ha smesso di leggere
        until(lambda: LEFT, "Google smette di mandare", 15)
    f = TMP / "elenco.txt"
    f.write_text("1. Mi parli del potenziale d'azione\n2. Che cos'è la compliance?\n", "utf-8")
    page.set_input_files("#rq-files", str(f))
    until(lambda: page.query_selector(".rq-prev li"), "l'anteprima del file")
    page.click("#rp-add")
    until(lambda: len(state(page)["subjects"][0]["real"]) == 4, "anche quelle del file si aggiungono")
    ok(True, "e da un file, come nel programma")
    if WHICH == "firefox":  # quello dei collaudi non dice agli aiutanti della pagina che la rete manca
        return
    ctx.set_offline(True)
    read("PUBBLICO-documento-finto-111")
    text = until(lambda: page.query_selector("#modal .errbox") and page.inner_text("#modal .errbox"), "l'errore")
    ok("connessione" in text and "privato" not in text, f"senza rete dice la rete, non che il file è privato: {text[:120]!r}")
    ctx.set_offline(False)


def one(name, fn, url):
    with browser(WHICH, accept_downloads=True) as ctx:
        ctx.add_init_script(f"window.VV_ENV = {json.dumps(ENV)};")
        ctx.set_default_timeout(20000)
        page = ctx.new_page()
        bad = watch(page)
        fn(ctx, page, url)
        if name == "domande":  # la pagina d'accesso di Google deve restare vietata: il browser lo scrive tra gli errori
            bad = [b for b in bad if not re.search(r"accounts\.google\.com|Blocked by Content Security Policy", b)]
        ok(not bad, f"nessun errore nella pagina {bad}")


# il lettore salva ogni mezzo secondo e non ogni quattro: su un computer veloce il PDF sarebbe finito prima di vedere una pagina
with site(swap={"lettore.js": lambda t: t.replace("await py.pyimport('lettore')", "await (py.runPython('import lettore; lettore.EVERY = 0.5'), py.pyimport('lettore'))")}) as (url, out):
    print(f"uso del sito, {WHICH}")
    assert "EVERY = 0.5" in (out / "app" / "lettore.js").read_text("utf-8")
    for name, fn in (("lettura", reading), ("analisi", analysis), ("esame", exam), ("domande", questions)):
        if not PARTS or name in PARTS:
            attempt(name, lambda: one(name, fn, url))  # noqa: B023 - si chiama subito
end()
