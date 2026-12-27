"""I dati nel sito: restano anche se la pagina si chiude di colpo; i file letti nel browser danno le stesse cose del programma per computer;
una lettura interrotta riprende; con lo spazio finito non si perde e non si rovina niente; due schede non si pestano i piedi.
Uso: python tests/sito_dati.py [chromium|webkit|firefox] [chiusure|lettura|ripresa|spazio]"""
from sito_base import ROOT, browser, call, end, ok, site, until, upload, watch  # per primo: importa isola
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


def big_pdf(n: int) -> bytes:
    """Tante pagine con testo, un grafico ogni quattro e una lezione ogni dodici."""
    doc = pymupdf.open()
    for i in range(n):
        p = doc.new_page(width=595, height=842)
        head = f"Lezione {i // 12 + 1} - Argomento numero {i // 12 + 1}" if i % 12 == 0 else f"Pagina {i + 1}"
        for k, line in enumerate([head, *(f"Riga {i}.{k}: il docente spiega con calma e porta molti esempi presi dalla vita." for k in range(24))]):
            p.insert_text((40, 40 + 14 * k), line, fontsize=16 if k == 0 and i % 12 == 0 else 10)
        if i % 4 == 0:
            sh = p.new_shape()
            for k in range(30):
                sh.draw_line((60 + 14 * k, 700 - (k * 37 + i * 11) % 180), (74 + 14 * k, 700 - ((k + 1) * 37 + i * 11) % 180))
            sh.draw_rect((55, 500, 520, 710))
            sh.finish(color=(0.1, 0.2, 0.7), width=2)
            sh.commit()
    return doc.tobytes(deflate=True)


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


def resume(page, url, folder):
    """Un PDF grosso, e la pagina che si chiude a metà: si riprende dalle pagine già lette, e il risultato è lo stesso del computer."""
    data = big_pdf(260)
    (folder / "grosso.pdf").write_bytes(data)
    page.evaluate("""async url => { const b = await (await fetch(url)).blob(); window.seen = [];
      VV_SITE.on = m => { if (m.pagina) seen.push(m.pagina); };
      VV_NET('/api/upload?subject=s1&name=grosso.pdf', {method: 'POST', body: new File([b], 'grosso.pdf')}).catch(() => {}); }""", url + "grosso.pdf")
    until(lambda: page.evaluate("seen.length"), "le prime pagine lette")
    page.reload()  # come se il telefono avesse chiuso la pagina
    left = page.evaluate("new Promise(ok => { const old = VV_SITE.on; VV_SITE.on = m => { if (m.pronto) ok(m.pronto); }; })")
    done = page.evaluate("async k => (await DB.get('arrivi', k + '/letto'))?.length || 0", left[0] if left else "")
    ok(len(left) == 1 and done > 1000, f"alla riapertura c'è una lettura da riprendere ({len(left)}, {done} byte già pronti)")
    got = page.evaluate("""async k => { window.seen = []; VV_SITE.on = m => { if (m.pagina) seen.push(m.pagina); };
      const r = await VV_NET((await DB.get('arrivi', k)).path, {method: 'POST', key: k}); return [r.status, await r.json(), seen]; }""", left[0])
    diff = same(on_pc("grosso.pdf", data), in_site(page, got[1])) if got[0] == 200 else got[1]
    ok(got[0] == 200 and not diff, f"260 pagine lette in due volte: uguali al computer {diff}")
    ok(page.evaluate("DB.keys('arrivi')") == [], "finita la lettura il file messo da parte si toglie")


def full(page, url, out):
    """Lo spazio finisce mentre si scrive."""
    db = out / "db.js"
    good = db.read_text("utf-8")
    db.write_text(good + """
{ const put = IDBObjectStore.prototype.put; let full = false;
  new BroadcastChannel('prova').onmessage = e => { full = e.data; };
  IDBObjectStore.prototype.put = function (v, k) { const t = this.transaction, q = put.call(this, v, k);
    if (full && this.name !== 'meta') q.onsuccess = () => { t.why = new DOMException('pieno', 'QuotaExceededError'); t.abort(); };
    return q; }; }
""", "utf-8")
    page.reload()
    call(page, "PUT", "/api/doc/subjects/s2", {**BASE, "id": "s2", "name": "Prima"})
    page.evaluate("new BroadcastChannel('prova').postMessage(true)")
    time.sleep(0.3)
    st, got = call(page, "PUT", "/api/doc/subjects/s2?patch=1", {"name": "Durante"})
    ok(st == 507 and got["code"] == "full" and "Salva una copia" in got["error"], f"spazio finito: si dice ({st}, {got.get('code')})")
    st, got = call(page, "GET", "/api/state")
    ok(next(s["name"] for s in got["subjects"] if s["id"] == "s2") == "Durante", "quello che si vede resta in memoria")
    ok(json.loads(page.evaluate("DB.get('dati', 'doc/subjects/s2')"))["name"] == "Prima", "in archivio c'è ancora la versione di prima, intera")
    page.evaluate("new BroadcastChannel('prova').postMessage(false)")
    time.sleep(0.3)
    st, _ = call(page, "PUT", "/api/doc/subjects/s3", {**BASE, "id": "s3", "name": "Dopo"})
    page.reload()
    names = {s["id"]: s["name"] for s in call(page, "GET", "/api/state")[1]["subjects"]}
    ok(st == 200 and names["s2"] == "Durante" and names["s3"] == "Dopo", "tornato lo spazio si salva anche quello rimasto indietro")
    db.write_text(good, "utf-8")


def two_tabs(ctx, page, url):
    call(page, "GET", "/api/state")
    other = data_page(ctx, url)
    st, _ = call(other, "PUT", "/api/doc/subjects/s4", {**BASE, "id": "s4", "name": "Dalla seconda"})
    st1, got = call(page, "PUT", "/api/doc/subjects/s5", {**BASE, "id": "s5", "name": "Dalla prima"})
    ok(st == 200 and st1 == 507 and got["code"] == "elsewhere", f"due schede: scrive solo l'ultima aperta, l'altra lo dice ({st}, {st1} {got.get('code')})")
    other.reload()
    ids = {s["id"] for s in call(other, "GET", "/api/state")[1]["subjects"]}
    ok("s4" in ids and "s5" not in ids, "niente dati mescolati")
    other.close()


with site() as (url, out), browser(WHICH) as ctx:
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
    if part("spazio"):
        full(page, url, out / "app")
        two_tabs(ctx, page, url)
    ok(not bad, f"nessun errore nella pagina {bad[:3]}")
end()
