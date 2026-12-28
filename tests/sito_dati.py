"""I dati nel sito: restano anche se la pagina si chiude di colpo; i file letti nel browser danno le stesse cose del programma per computer;
una lettura interrotta riprende; con lo spazio finito non si perde e non si rovina niente; due schede non si pestano i piedi.
Uso: python tests/sito_dati.py [chromium|webkit|firefox] [chiusure|lettura|ripresa|spazio|fermo|pulizia|pieno]"""
from sito_base import OFTEN, ROOT, big_pdf, browser, call, end, helped, ok, site, until, upload, watch  # per primo: importa isola
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import pymupdf

from vv import ingest, lezioni

WHICH, *PARTS = [*sys.argv[1:], "chromium"][:max(1, len(sys.argv) - 1)]
KEY = "sk-or-v1-0123456789abcdefFINTA"
BASE = {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1}


def on_pc(name: str, data: bytes) -> dict:
    fig = Path(tempfile.mkdtemp(prefix="vv-pc-"))
    ex = ingest.read_any(name, data, fig, "x")
    return {"text": ex.text, "pages": ex.pages, "figs": [hashlib.sha256((fig / f.file).read_bytes()).hexdigest() for f in ex.figures],
            "caps": [[f.page, f.kind, f.width, f.height, f.caption, f.context] for f in ex.figures], "warnings": ex.warnings,
            "lessons": lezioni.find(ex.pages, ex.marks, ex.kind == "pdf", name.rsplit(".", 1)[0])}


FIGS = """async names => Promise.all(names.map(async n => { const b = await DB.get('figure', n);
  return b && [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].map(x => x.toString(16).padStart(2, '0')).join(''); }))"""


def in_site(page, got: dict) -> dict:
    """Le stesse cose, prese dall'archivio del browser."""
    m, figs = got["material"], got["figures"]
    pages = page.evaluate("k => DB.get('dati', k)", f"file/materiali/{m['id']}.pagine.json")
    return {"text": call(page, "GET", f"/api/text/{m['id']}")[1]["text"], "pages": json.loads(pages), "figs": page.evaluate(FIGS, [f["file"] for f in figs]),
            "caps": [[f["page"], f["kind"], f["w"], f["h"], f["caption"], f["context"]] for f in figs], "warnings": m["warnings"], "lessons": m["lessons"]["list"]}


def same(a: dict, b: dict) -> str:
    return ", ".join(k for k in a if a[k] != b[k])


def data_page(ctx, url):
    """La pagina del sito ferma sui dati: niente app.js, che farebbe richieste sue."""
    page = ctx.new_page()
    page.add_init_script("delete Navigator.prototype.serviceWorker")  # dopo una ricarica app.js arriverebbe da lì, e riprenderebbe da solo le letture
    page.route("**/app.js", lambda r: r.fulfill(body="", content_type="text/javascript"))
    page.goto(url)
    return page


def restarts(page):
    """Ogni scrittura, poi la pagina si chiude di colpo: quello che è stato confermato c'è ancora, uguale."""
    state = lambda: call(page, "GET", "/api/state")[1]
    steps = [("materia", "PUT", "/api/doc/subjects/s1", BASE),
             ("un campo solo", "PUT", "/api/doc/subjects/s1?patch=1", {"notes": "Domanda sui grafici: perché l'onda P è più bassa? «Àèìòù» 🫀"}),
             ("argomento", "PUT", "/api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "title": "Ciclo cardiaco", "points": ["a", "b"], "mastery": 40}),
             ("testo incollato", "POST", "/api/paste", {"subject": "s1", "name": "Appunti", "text": "Il ciclo cardiaco ha fasi diverse. " * 30}),
             ("impostazioni e chiave", "PUT", "/api/settings", {"openrouterKey": KEY, "rate": 1.2, "tts": False}),
             ("interrogazione in corso", "PUT", "/api/current", {"id": "x1", "turns": [{"role": "prof", "text": "Mi parli del cuore."}]}),
             ("verbale", "PUT", "/api/doc/sessions/x1", {"id": "x1", "subjectId": "s1", "at": 5, "turns": [], "report": {"voto": 27}}),
             ("fine dell'interrogazione", "DELETE", "/api/current", None),
             ("verbale eliminato", "DELETE", "/api/doc/sessions/x1", None),
             ("argomento eliminato", "DELETE", "/api/doc/topics/t1", None)]
    for name, method, path, body in steps:
        st, _ = call(page, method, path, body)
        before = state()
        page.reload()
        after = state()
        ok(st == 200 and before == after, f"dopo una chiusura di colpo resta: {name} ({st})")
    s = state()
    text = call(page, "GET", f"/api/text/{s['materials'][0]['id']}")[1]["text"]
    ok(text.startswith("Il ciclo cardiaco") and s["settings"]["rate"] == 1.2 and not s["topics"] and not s["sessions"], "testo, impostazioni ed eliminazioni al loro posto")
    ok(s["settings"]["openrouterKeySet"] and KEY not in json.dumps(s), "la chiave c'è, ma alla pagina non si mostra")


def reading(page, url, folder):
    """Gli stessi file letti sul computer e nel browser."""
    import docx
    d = docx.Document()
    d.add_heading("Lezione 1 - Il cuore", 1)
    d.add_paragraph("Il cuore è una pompa. " * 40)
    d.add_table(2, 2).cell(0, 0).text = "gittata"
    d.save(folder / "appunti.docx")
    (folder / "slide.pdf").write_bytes((ROOT / "tests" / "fixtures" / "prova_grafici.pdf").read_bytes())
    for name in ("slide.pdf", "appunti.docx"):
        data = (folder / name).read_bytes()
        st, got = upload(page, url + name, name, f"/api/upload?subject=s1&name={name}")
        diff = same(on_pc(name, data), in_site(page, got)) if st == 200 else got
        ok(st == 200 and not diff, f"{name}: testo, {len(got.get('figures', []))} grafici, lezioni e avvisi uguali al programma per computer {diff}")
    st, got = upload(page, url + "slide.pdf", "slide copia.pdf", "/api/upload?subject=s1&name=slide%20copia.pdf")
    ok(st == 400 and "c'è già" in got["error"], f"lo stesso file non entra due volte: {got.get('error')}")
    (folder / "rotto.pdf").write_bytes(b"%PDF-1.4 niente di buono")
    st, got = upload(page, url + "rotto.pdf", "rotto.pdf", "/api/upload?subject=s1&name=rotto.pdf")
    ok(st == 400 and "danneggiato o protetto" in got["error"], f"un file rovinato si spiega: {got.get('error')}")
    ok(page.evaluate("DB.keys('arrivi')") == [], "nessun file resta da parte dopo la lettura")
    if WHICH == "chromium":  # un file cambiato sul disco dopo averlo scelto: il browser non lo lascia più leggere
        page.evaluate("document.body.insertAdjacentHTML('beforeend', '<input type=file id=scelto>')")
        page.set_input_files("#scelto", str(folder / "slide.pdf"))
        (folder / "slide.pdf").write_bytes(b"%PDF-1.4 un altro file")
        t = time.time()
        st, got = page.evaluate("""async () => { const r = await Promise.race([VV_NET('/api/upload?subject=s1&name=cambiato.pdf', {method: 'POST', body: document.querySelector('#scelto').files[0]}),
          new Promise(ok => setTimeout(ok, 25000))]); return r ? [r.status, await r.json()] : [0, {error: 'nessuna risposta'}]; }""")
        ok(st == 400 and time.time() - t < 20, f"un file che non si riesce più a leggere si spiega subito: {got.get('error')}")


def resume(page, url, folder):
    """Un PDF grosso, e la pagina che si chiude a metà: si riprende dalle pagine già lette, e il risultato è lo stesso del computer."""
    data = big_pdf(260)
    (folder / "grosso.pdf").write_bytes(data)
    page.evaluate("""async url => { const b = await (await fetch(url)).blob(); window.seen = [];
      addEventListener('vv', ({detail: m}) => { if (m.pagina) seen.push(m.pagina); });
      const path = '/api/upload?subject=s1&name=grosso.pdf', key = await VV_SITE.keep(new File([b], 'grosso.pdf'), path);
      VV_NET(path, {method: 'POST', key}).catch(() => {}); }""", url + "grosso.pdf")
    until(lambda: page.evaluate("seen.at(-1) > 5"), "le prime pagine lette")
    page.reload()  # come se il telefono avesse chiuso la pagina
    left = page.evaluate("VV_SITE.left")
    done = page.evaluate("async k => (await DB.get('arrivi', k + '/pagina'))[0]", left[0]["key"])
    ok(len(left) == 1 and done > 5, f"alla riapertura c'è una lettura da riprendere, da pagina {done}")
    got = page.evaluate("""async ({key, path}) => { const r = await VV_NET(path, {method: 'POST', key}); return [r.status, await r.json()]; }""", left[0])
    diff = same(on_pc("grosso.pdf", data), in_site(page, got[1])) if got[0] == 200 else got[1]
    ok(got[0] == 200 and not diff, f"260 pagine lette in due volte: uguali al computer {diff}")
    ok(page.evaluate("DB.keys('arrivi')") == [], "finita la lettura il file messo da parte si toglie")


def full(page, url, out):
    """Lo spazio finisce mentre si scrive: prima ci sta ancora qualcosa di piccolo, poi niente."""
    db = out / "db.js"
    good = db.read_text("utf-8")
    db.write_text(good + """
{ const put = IDBObjectStore.prototype.put, line = new BroadcastChannel('prova'), size = v => v?.file?.size ?? v?.byteLength ?? v?.length ?? 0;
  let most = +(self.document && sessionStorage.most || Infinity);  // quello che ci sta ancora; un aiutante nato dopo lo chiede alla pagina
  line.onmessage = e => { if (e.data !== 'come va?') { most = e.data; if (self.document) sessionStorage.most = most; } else if (self.document) line.postMessage(most); };
  if (!self.document) line.postMessage('come va?');
  IDBObjectStore.prototype.put = function (v, k) { const t = this.transaction, q = put.call(this, v, k);
    if (size(v) > most) q.onsuccess = () => { t.why = new DOMException('pieno', 'QuotaExceededError'); t.abort(); };
    return q; }; }
""", "utf-8")
    page.reload()
    for k, name in (("s2", "Prima"), ("s6", "Da eliminare")):
        call(page, "PUT", f"/api/doc/subjects/{k}", {**BASE, "id": k, "name": name})
    for name, data in (("piena.pdf", (ROOT / "tests" / "fixtures" / "prova_grafici.pdf").read_bytes()), ("lunga.pdf", big_pdf(200))):
        (out / name).write_bytes(data)
    keep = "async ([url, path]) => VV_SITE.keep(new File([await (await fetch(url)).blob()], 'x.pdf'), path)"
    path = "/api/upload?subject=s2&name=piena.pdf"
    key = page.evaluate(keep, [url + "piena.pdf", path])
    left = lambda n: (page.evaluate(f"new BroadcastChannel('prova').postMessage({n})"), time.sleep(0.3))  # sotto zero non ci sta più niente
    left(3000)
    told = lambda st, got: st == 507 and got["code"] == "full" and "Salva una copia" in got["error"]
    for name in ("piena.pdf", "lunga.pdf"):  # finisce salvando i grafici alla fine, oppure le prime pagine lette
        st, got = upload(page, url + name, name, f"/api/upload?subject=s2&name={name}")
        ok(told(st, got), f"{name}, spazio finito mentre si legge: si dice quello, non che il file è rovinato o pesante ({st}, {got.get('error', '')[:60]!r})")
    left(-1)
    st, got = call(page, "PUT", "/api/doc/subjects/s2?patch=1", {"name": "Durante"})
    ok(told(st, got), f"spazio finito: si dice ({st}, {got.get('code')})")
    st, got = call(page, "GET", "/api/state")
    ok(next(s["name"] for s in got["subjects"] if s["id"] == "s2") == "Durante", "quello che si vede resta in memoria")
    ok(json.loads(page.evaluate("DB.get('dati', 'doc/subjects/s2')"))["name"] == "Prima", "in archivio c'è ancora la versione di prima, intera")
    st, got = page.evaluate("""([path, key]) => Promise.race([VV_NET(path, {method: 'POST', key}).then(async r => [r.status, await r.json()]),
      new Promise(ok => setTimeout(ok, 40000, [0, {error: 'nessuna risposta'}]))])""", [path, key])
    ok(told(st, got), f"anche un file messo da parte prima ha la sua risposta ({st}, {got.get('error', '')[:60]!r})")
    ok(page.evaluate("DB.keys('arrivi')") == [], "e non resta lì a occupare altro spazio")
    call(page, "DELETE", "/api/doc/subjects/s6")
    ok(page.evaluate("DB.get('dati', 'doc/subjects/s6')") is None, "eliminare una materia libera davvero spazio, anche se quello di prima non è ancora salvato")
    left("Infinity")
    st, _ = call(page, "PUT", "/api/doc/subjects/s3", {**BASE, "id": "s3", "name": "Dopo"})
    page.reload()
    names = {s["id"]: s["name"] for s in call(page, "GET", "/api/state")[1]["subjects"]}
    ok(st == 200 and names["s2"] == "Durante" and names["s3"] == "Dopo" and "s6" not in names, "tornato lo spazio si salva anche quello rimasto indietro")
    left(-1)
    page.evaluate("DB.del('meta', 'penna')")  # come la prima volta: neanche il segno di chi sta scrivendo
    page.reload()
    names = [s["name"] for s in call(page, "GET", "/api/state")[1]["subjects"]]
    st, got = call(page, "PUT", "/api/doc/subjects/s3?patch=1", {"name": "Ancora"})
    ok("Dopo" in names and told(st, got), f"con lo spazio finito il sito si riapre lo stesso, e continua a dirlo ({len(names)} materie, {st} {got.get('code')})")
    left("Infinity")
    db.write_text(good, "utf-8")


def broken(page):
    """Python si ferma del tutto, per esempio per la memoria: chi aspettava ha una risposta, e tutto riparte da solo."""
    call(page, "PUT", "/api/doc/subjects/s7", {**BASE, "id": "s7", "name": "C'era già"})
    core = next(w for w in page.workers if "nucleo.js" in w.url)
    core.evaluate("() => { nucleo = {request: () => Promise.reject(new Error('Pyodide already fatally failed and can no longer be used.'))}; }")
    said = page.evaluate("""() => Promise.race([VV_NET('/api/state').then(() => 'risposta', e => 'errore: ' + e.message), new Promise(ok => setTimeout(ok, 15000, 'nessuna risposta'))])""")
    names = [s["name"] for s in call(page, "GET", "/api/state")[1]["subjects"]]
    ok(said == "errore: riavvio" and "C'era già" in names, f"Python si ferma: lo si sa subito, poi riparte con tutti i dati ({said!r}, {names})")


def cleaning():
    """Safari può buttare gli oggetti di Python dimenticati proprio mentre un file si legge dal disco: il lettore non deve fermarsi."""
    import docx
    mess = """for (let n = 0; n < 30; n++) { for (let i = 0; i < 400; i++) py.runPython('lambda: [0] * 50'); py.runPython("open('/in/file', 'rb').read()"); }\n    """
    def hard(t):
        assert "KEEP = 24" in t and "postMessage({acceso: true});" in t
        return t.replace("KEEP = 24", "KEEP = 0").replace("postMessage({acceso: true});", mess + "postMessage({acceso: true});")
    with site(swap={"lettore.js": hard}) as (url, out), browser(WHICH) as ctx:
        page = data_page(ctx, url)
        call(page, "PUT", "/api/doc/subjects/s1", BASE)
        d = docx.Document()
        d.add_paragraph("Il cuore è una pompa. " * 40)
        d.save(out / "app" / "appunti.docx")
        st, got = upload(page, url + "appunti.docx", "appunti.docx", "/api/upload?subject=s1&name=appunti.docx")
        ok(st == 200, f"la pulizia della memoria a metà lettura non ferma niente ({st} {got.get('error', '')})")


# riempie l'archivio del browser fino all'ultimo byte, in un angolo che il sito non guarda
FILL = """async () => {
  const d = await new Promise((ok, no) => { const o = indexedDB.open('zavorra', 1); o.onupgradeneeded = () => o.result.createObjectStore('z'); o.onsuccess = () => ok(o.result); o.onerror = () => no(o.error); });
  const add = size => new Promise(ok => { const t = d.transaction('z', 'readwrite'), b = new Uint8Array(size); for (let i = 0; i < size; i += 65536) crypto.getRandomValues(b.subarray(i, i + 65536));
    t.objectStore('z').add(b, Math.random()); t.oncomplete = () => ok(true); t.onabort = () => ok(false); });
  let n = 0;
  for (let size = 1 << 22; size >= 1; size >>= 2) for (let k = 0; k < 400 && n < 2e8 && await add(size); k++) n += size;
  d.close(); return n; }"""


def really_full():
    """Lo spazio finisce davvero: il limite è quello del browser, non un errore finto. Solo in Chromium si può abbassare."""
    soon = lambda method, path, body=None: page.evaluate("""([path, method, body]) => Promise.race([VV_NET(path, {method, body}).then(async r => [r.status, await r.json()]),
      new Promise(ok => setTimeout(ok, 40000, [0, {error: 'nessuna risposta'}]))])""", [path, method, body and json.dumps(body)])
    with site() as (url, out), browser() as ctx:
        (out / "app" / "prova.pdf").write_bytes((ROOT / "tests" / "fixtures" / "prova_grafici.pdf").read_bytes())
        page = ctx.new_page()
        ctx.new_cdp_session(page).send("Storage.overrideQuotaForOrigin", {"origin": url.split("/app")[0], "quotaSize": 40_000_000})
        page.goto(url)
        helped(page)
        for k in ("s1", "s2"):
            call(page, "PUT", f"/api/doc/subjects/{k}", {**BASE, "id": k, "name": f"Materia {k}"})
        page.reload()
        page.wait_for_selector("#v-home .item[data-act=open]")
        n = page.evaluate(FILL)
        paste = {"subject": "s1", "name": "Appunti", "text": "Il ciclo cardiaco ha fasi diverse. " * 60000}
        st, got = soon("POST", "/api/paste", paste)
        ok(n < 2e8 and st == 507 and "Salva una copia" in got["error"], f"spazio finito davvero ({n / 1e6:.0f} MB): si dice subito ({st}, {got.get('error', '')[:60]!r})")
        page.reload()
        until(lambda: page.query_selector("#v-home .item[data-act=open]") or page.is_visible("#altrove"), "il sito si riapre")
        ok("Materia s1" in page.inner_text("#v-home") and page.is_hidden("#altrove"), "il sito si riapre lo stesso, con le materie")
        size = page.evaluate("Promise.race([VV_NET('/api/copia').then(r => r.ok ? r.blob() : 0).then(b => b.size), new Promise(ok => setTimeout(ok, 30000, 0))])")
        ok(size, f"e si può salvare una copia ({size} byte)")
        st, got = upload(page, url + "prova.pdf", "prova.pdf", "/api/upload?subject=s1&name=prova.pdf")
        ok(st == 507 and "Salva una copia" in got["error"], f"un PDF nuovo non entra, e si dice perché ({st}, {got.get('error', '')[:60]!r})")
        soon("DELETE", "/api/doc/subjects/s2")
        ok(page.evaluate("DB.get('dati', 'doc/subjects/s2')") is None, "si può eliminare una materia per fare spazio")
        page.evaluate("new Promise(ok => { const o = indexedDB.deleteDatabase('zavorra'); o.onsuccess = o.onerror = ok; })")
        st, _ = soon("POST", "/api/paste", paste)
        ok(st == 200, f"tornato lo spazio si salva di nuovo ({st})")


def two_tabs(ctx, page, url):
    """Dove il browser non sa tenere una scheda per volta (senza Web Locks: con, vedi sito_pagina.py)."""
    page.add_init_script("delete Navigator.prototype.locks")
    page.reload()
    call(page, "GET", "/api/state")
    ctx.add_init_script("delete Navigator.prototype.locks")
    other = data_page(ctx, url)
    st, _ = call(other, "PUT", "/api/doc/subjects/s4", {**BASE, "id": "s4", "name": "Dalla seconda"})
    st1, got = call(page, "PUT", "/api/doc/subjects/s5", {**BASE, "id": "s5", "name": "Dalla prima"})
    ok(st == 200 and st1 == 409 and got["code"] == "elsewhere", f"due schede: scrive solo l'ultima aperta, l'altra lo dice ({st}, {st1} {got.get('code')})")
    other.reload()
    ids = {s["id"] for s in call(other, "GET", "/api/state")[1]["subjects"]}
    ok("s4" in ids and "s5" not in ids, "niente dati mescolati")
    other.close()


with site(swap=OFTEN) as (url, out), browser(WHICH) as ctx:
    print(f"dati del sito, {WHICH}")
    page = data_page(ctx, url)
    bad = watch(page)
    part = lambda n: not PARTS or n in PARTS
    if part("chiusure"):
        restarts(page)
    if part("lettura"):
        call(page, "PUT", "/api/doc/subjects/s1", BASE)
        reading(page, url, out / "app")
    if part("ripresa"):
        call(page, "PUT", "/api/doc/subjects/s1", BASE)
        resume(page, url, out / "app")
    if part("fermo"):
        broken(page)
    if part("spazio"):  # per ultimo: alla fine scrive un'altra scheda, e questa non può più
        full(page, url, out / "app")
        two_tabs(ctx, page, url)
    ok(not bad, f"nessun errore nella pagina {bad[:3]}")
if not PARTS or "pulizia" in PARTS:
    cleaning()
if WHICH == "chromium" and (not PARTS or "pieno" in PARTS):
    really_full()
end()
