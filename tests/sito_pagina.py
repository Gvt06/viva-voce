"""La pagina del sito: si apre anche senza rete, i grafici non passano dalla rete, una versione nuova si propone e non si mescola con la vecchia,
due schede non lavorano insieme, «Cancella tutto» non lascia niente, e gli avvisi per spazio finito, Instagram e iPhone.
Uso: python tests/sito_pagina.py [chromium|webkit|firefox] [rete|versione|schede|cancella|avvisi|muta]"""
from sito_base import DOWN, LOST, PATHS, ROOT, browser, call, costruisci, end, helped, loaded, ok, site, until, upload, watch  # per primo: importa isola
import json
import sys

import ui

WHICH = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
PARTS = [a for a in sys.argv[1:] if a in ("rete", "versione", "schede", "cancella", "avvisi", "muta")]
BASE = {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1}
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1"
INSTAGRAM = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Instagram 390.0.0.28.85"
TIKTOK = "Mozilla/5.0 (Linux; Android 15; Pixel 8; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/138.0.0.0 Mobile Safari/537.36 musical_ly_2024 BytedanceWebview/d8a21c6"
band = lambda page: page.inner_text("#avvisi") if page.query_selector("#avvisi") else ""
kept = lambda page: page.evaluate("(async () => (await (await caches.open('vivavoce')).keys()).map(r => new URL(r.url).pathname + new URL(r.url).search))()")
TIP = "#v-home .tip[data-avviso=nuova]"
tip = lambda page: page.inner_text(TIP) if page.query_selector(TIP) else ""
home = loaded


def offline(ctx, page, url, out):
    LOST.update({"pyodide.js": 1, "programma.zip": 1, "icona-piena.png": 1})  # due servono a partire, l'ultimo solo all'uso senza rete
    page.goto(url)
    home(page)
    ok(not any(LOST[f] for f in ("pyodide.js", "programma.zip")) and page.is_hidden("#altrove"), "la prima volta la rete perde due file: il sito riprova da solo e parte")
    until(lambda: not LOST["icona-piena.png"], "l'aiutante comincia a installarsi")
    helped(page, 25)
    ok(True, "se ne perde uno dopo, l'uso senza rete si prepara lo stesso")
    until(lambda: any("pyodide.asm.wasm" in k for k in kept(page)), "le librerie restano nel dispositivo")
    ok(not any(".whl" in k for k in kept(page)), "il lettore dei PDF non si scarica finché non serve")
    call(page, "PUT", "/api/doc/subjects/s1", BASE)
    (out / "app" / "prova.pdf").write_bytes((ROOT / "tests" / "fixtures" / "prova_grafici.pdf").read_bytes())
    st, got = upload(page, url + "prova.pdf", "prova.pdf", "/api/upload?subject=s1&name=prova.pdf")
    ok(st == 200 and got["figures"], f"un PDF si legge ({st}, {len(got.get('figures', []))} grafici)")
    PATHS.clear()
    DOWN.set()
    page.reload()
    until(lambda: page.query_selector("#v-home .step h1"), "senza rete il sito si apre lo stesso, con le materie")
    ui.home(page)
    ok("Fisiologia" in page.inner_text("#v-home"), "senza rete il sito si apre lo stesso, con le materie")
    page.evaluate("n => { const i = new Image(); i.id = 'prova'; i.src = 'figure/' + n; document.body.append(i); }", got["figures"][0]["file"])
    until(lambda: page.evaluate("document.querySelector('#prova').naturalWidth > 50"), "il grafico si vede")
    DOWN.clear()
    ok(not [p for p in PATHS if "figure" in p], "i grafici si vedono e non passano dalla rete")
    # chi non ha il service worker (Firefox in incognito) li vede lo stesso
    page.close()
    page = ctx.new_page()
    page.add_init_script("delete Navigator.prototype.serviceWorker")
    page.goto(url)
    page.evaluate("(async () => { const c = await caches.keys(); return c.length; })()")
    home(page)
    page.evaluate("n => { const i = new Image(); i.id = 'prova'; i.src = 'figure/' + n; document.body.append(i); }", got["figures"][0]["file"])
    until(lambda: page.evaluate("document.querySelector('#prova')?.naturalWidth > 50"), "anche senza service worker il grafico si vede")
    ok(True, "anche senza service worker il grafico si vede")


def version(ctx, page, url, out):
    app = out / "app"
    page.goto(url)
    home(page)
    until(lambda: any("pyodide.asm.wasm" in k for k in kept(page)), "tutto nel dispositivo")
    call(page, "PUT", "/api/doc/subjects/s1", BASE)
    call(page, "PUT", "/api/doc/sessions/prima", {"id": "prima", "at": 1, "subjectId": "s1", "subjectName": "Fisiologia", "mode": "esame", "report": {"voto": 27}})  # le proposte vengono dopo la prima interrogazione
    call(page, "PUT", "/api/settings", {"tts": False})  # senza, si propone prima la voce
    page.reload()
    home(page)
    ok(not band(page) and not page.query_selector("#v-home .tip"), f"nessun avviso quando è tutto a posto: {band(page)!r}")
    # sul sito c'è una versione nuova, ma con un file rovinato: non si installa e resta quella di prima
    js = (app / "app.js").read_text("utf-8")
    (app / "app.js").write_text(js + "\nwindow.VV_PROVA = 'nuova';\n", "utf-8")
    costruisci.worker(app)
    (app / "app.js").write_text(js + "\nwindow.VV_PROVA = 'rovinata';\n", "utf-8")
    page.reload()
    home(page)
    page.wait_for_timeout(2500)
    ok(page.evaluate("window.VV_PROVA") is None and not tip(page), "un file diverso da quello previsto non si usa mai")
    (app / "app.js").write_text(js + "\nwindow.VV_PROVA = 'nuova';\n", "utf-8")
    page.reload()
    until(lambda: "versione nuova" in tip(page), "la versione nuova si propone")
    ok(page.evaluate("window.VV_PROVA") is None, "finché non lo dici resta la versione di prima")
    page.click(f"{TIP} [data-si]")
    until(lambda: page.evaluate("window.VV_PROVA") == "nuova", "con «Aggiorna» la pagina riparte nuova")
    home(page)
    ok("Fisiologia" in page.inner_text("#v-home") and not tip(page), "con «Aggiorna» la pagina riparte nuova e le materie restano")
    old = [k for k in kept(page) if "app.js" in k]
    ok(len(old) == 1, f"i file vecchi si tolgono ({len(old)})")
    h = out / "_headers"
    h.write_text(h.read_text("utf-8").replace("/app/*\n", "/app/*\n  X-Prova: nuova\n"), "utf-8")
    costruisci.worker(app)
    page.reload()
    until(lambda: "versione nuova" in tip(page), "cambiano solo le intestazioni: è una versione nuova")
    page.click(f"{TIP} [data-si]")
    until(lambda: page.evaluate("fetch('./').then(r => r.headers.get('x-prova'), () => '')") == "nuova", "le intestazioni nuove")
    ok(True, "se cambiano solo le intestazioni di sicurezza, arrivano anche a chi ha già aperto il sito")


def tabs(ctx, page, url, out):
    page.goto(url)
    home(page)
    call(page, "PUT", "/api/doc/subjects/s1", BASE)
    other = ctx.new_page()
    other.goto(url)
    other.wait_for_selector("#altrove:not([hidden])")
    ok("in un'altra scheda" in other.inner_text("#altrove") and not other.query_selector("#v-home .step h1"), "la seconda scheda si ferma e lo dice")
    other.click("#altrove button")
    until(lambda: other.query_selector("#v-home .step h1"), "«Usa qui» la fa partire")
    ok("Fisiologia" in other.inner_text("#v-home") and other.is_hidden("#altrove"), "«Usa qui» la fa partire, con le materie")
    page.wait_for_selector("#altrove:not([hidden])")
    ok(True, "e la prima si ferma")
    other.close()
    until(lambda: page.is_hidden("#altrove") and page.query_selector("#v-home .step h1"), "chiusa l'altra scheda, questa riparte da sola")
    ok(True, "chiusa l'altra scheda, questa riparte da sola")


LEFT = """async () => { const db = await new Promise(ok => { const r = indexedDB.open('vivavoce'); r.onsuccess = () => ok(r.result); }), out = {};
  for (const s of ['dati', 'figure', 'arrivi']) out[s] = db.objectStoreNames.contains(s) ? await new Promise(ok => { const r = db.transaction(s).objectStore(s).count(); r.onsuccess = () => ok(r.result); }) : 0;
  db.close();
  return {...out, copie: (await caches.keys()).length, aiutanti: (await navigator.serviceWorker.getRegistrations()).length, scheda: sessionStorage.length, memoria: localStorage.length}; }"""


def wipe(ctx, page, url, out):
    """Un computer che non è il tuo: quando hai finito non deve restare niente."""
    page.goto(url)
    home(page)
    helped(page)
    call(page, "PUT", "/api/doc/subjects/s1", BASE)
    call(page, "PUT", "/api/settings", {"openrouterKey": "sk-or-v1-0123456789abcdefFINTA"})
    (out / "app" / "prova.pdf").write_bytes((ROOT / "tests" / "fixtures" / "prova_grafici.pdf").read_bytes())
    upload(page, url + "prova.pdf", "prova.pdf", "/api/upload?subject=s1&name=prova.pdf")
    page.reload()
    ui.home(page)
    had = page.evaluate(LEFT)
    ok(had["dati"] > 2 and had["figure"] and had["copie"] and had["aiutanti"], f"prima c'è tutto {had}")
    ui.settings(page, "dati")
    page.click("#m-body [data-act=wipe]")
    ok("chiavi" in page.inner_text("#m-body") and "Salva una copia" in page.inner_text("#m-body"), "dice che cosa sparisce, e di salvare prima una copia")
    page.click("#a-no")
    ok(page.evaluate(LEFT) == had, "chi ci ripensa non perde niente")
    ui.settings(page, "dati")
    page.click("#m-body [data-act=wipe]")
    page.click("#a-yes")
    until(lambda: page.evaluate("location.href") == url.removesuffix("app/"), "si esce, sulla pagina iniziale")
    now = page.evaluate(LEFT)
    ok(not any(now.values()), f"«Cancella tutto»: non resta niente {now}")
    page.goto(url)
    home(page)
    ok(not call(page, "GET", "/api/state")[1]["subjects"] and page.is_visible("#h-files, .step"), "e riaprendolo si comincia da capo")
    call(page, "PUT", "/api/doc/subjects/s1", BASE)
    page.reload()
    home(page)
    ctx.set_offline(True)
    ui.settings(page, "dati")
    page.click("#m-body [data-act=wipe]")
    page.click("#a-yes")
    until(lambda: "non resta niente" in page.inner_text("body"), "senza rete lo dice")
    now = page.evaluate(LEFT)
    ok(not any(now.values()) and "Fisiologia" not in page.content(), f"senza rete lo stesso, e lo dice ({page.inner_text('body')!r}, {now})")
    ctx.set_offline(False)


def notices(ctx, page, url, out):
    page.goto(url)
    home(page)
    page.evaluate("dispatchEvent(new CustomEvent('vv', {detail: {risposta: 507, method: 'PUT'}}))")
    ok("spazio" in band(page).lower() and "Salva una copia" in band(page), f"spazio finito: un avviso che resta, con «Salva una copia» ({band(page)[:60]!r}…)")
    page.evaluate("dispatchEvent(new CustomEvent('vv', {detail: {risposta: 200, method: 'GET'}}))")
    page.evaluate("dispatchEvent(new CustomEvent('vv', {detail: {risposta: 200, method: 'POST'}}))")
    ok("spazio" in band(page).lower(), "leggere non basta a toglierlo, e neanche una domanda all'AI")
    page.evaluate("dispatchEvent(new CustomEvent('vv', {detail: {risposta: 200, method: 'PUT'}}))")
    ok(not band(page), "appena si riesce a salvare sparisce")
    man = json.loads((out / "app" / "app.webmanifest").read_text("utf-8"))
    ok(all((out / "app" / i["src"]).exists() for i in man["icons"]) and man["display"] == "standalone" and man["name"], "manifesto e icone per la schermata Home")
    page.evaluate("dispatchEvent(new CustomEvent('vv', {detail: {guasto: 'InvalidStateError', why: 'x'}}))")
    ok("incognito" in page.inner_text("#altrove"), "se i dati non si possono salvare lo dice, con cosa fare")


def silent(ctx, page, url, out):
    LOST["nucleo.js"] = 4
    page.goto(url)
    page.wait_for_selector("#altrove:not([hidden])")
    ok("connessione" in page.inner_text("#altrove") and not LOST["nucleo.js"], f"se la rete manca proprio, dopo qualche tentativo lo dice ({page.inner_text('#al-p')!r})")
    page.click("#altrove button")
    home(page)
    ok(page.is_hidden("#altrove"), "tornata la rete, «Riprova» lo fa partire")


def phone(which, ua, look):
    """Lo stesso sito con il browser di un telefono."""
    with browser(which, user_agent=ua, viewport={"width": 390, "height": 780}) as ctx:
        page = ctx.new_page()
        page.goto(URL)
        home(page)
        look(page)


def iphone(page):
    line = page.locator("#v-home details.foot")
    ok("Su iPhone, prima mettila sulla Home" in line.inner_text() and "Condividi" not in line.inner_text() and not band(page), "su iPhone, prima di caricare, una riga piccola: non un avviso")
    line.locator("summary").click()
    ok("schermata Home" in line.inner_text() and "Condividi" in line.inner_text() and "7 giorni" in line.inner_text(), "toccata, spiega come si fa e perché")
    page.set_input_files("#h-files", {"name": "Appunti.txt", "mimeType": "text/plain", "buffer": ("Il ciclo cardiaco ha una sistole e una diastole. " * 20).encode()})
    page.wait_for_selector("#v-home [data-step=ai]")
    ok(not page.locator("#v-home details.foot").count(), "caricato il primo file sparisce da sola")


def inside(name):
    def look(page):
        text = until(lambda: band(page), "l'avviso")
        ok(("Safari" in text or "Chrome" in text) and page.query_selector("#avvisi [data-si], #avvisi a"), f"dentro {name}: dice di aprire il browser vero ({text[:70]!r}…)")
    return look


with site() as (URL, OUT):
    print(f"pagina del sito, {WHICH}")
    for name, fn in (("rete", offline), ("versione", version), ("schede", tabs), ("cancella", wipe), ("avvisi", notices), ("muta", silent)):
        if PARTS and name not in PARTS:
            continue
        with browser(WHICH) as ctx:
            ctx.set_default_timeout(30000)
            page = ctx.new_page()
            bad = watch(page)
            fn(ctx, page, URL, OUT)
            bad = [b for b in bad if name != "cancella" or "openrouter.ai" not in b]  # con una chiave la pagina cerca OpenRouter, che nei collaudi non si può chiamare
            ok(name == "versione" or not bad, f"nessun errore nella pagina {bad[:3]}")
        if name == "avvisi":
            phone(WHICH, IPHONE, iphone)
            phone(WHICH, INSTAGRAM, inside("Instagram"))
            phone(WHICH, TIKTOK, inside("TikTok"))
end()
