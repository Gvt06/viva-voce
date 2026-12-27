"""Il giro completo di una copia: dal programma sul computer al sito e ritorno, con tutto uguale e mai una chiave. E che cosa succede se il file è
rovinato o se lo spazio finisce a metà.
Uso: python tests/sito_copia.py [chromium|webkit|firefox] [giro|guasti]"""
from sito_base import browser, call, end, ok, site, until, watch  # per primo: importa isola
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import fake_openai
from copia_finta import DAY, KEYS, T0, app, dump, fill, load, same, save

WHICH = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
PARTS = [a for a in sys.argv[1:] if a in ("giro", "guasti")]
TMP = Path(tempfile.mkdtemp(prefix="vv-copie-"))
KEY = "sk-or-v1-SOLO-QUI-0123456789"
state = lambda page: call(page, "GET", "/api/state")[1]


def many(a, n, size):
    """Altri grafici, grossi: una copia vera ne ha tanti."""
    for k in range(n):
        name = f"m1-p{k + 10}.png"
        (a.root / "figure" / name).write_bytes(b"\x89PNG\r\n\x1a\n" + os.urandom(size))
        a.store.put("figures", {**a.store.get("figures", "f1"), "id": f"g{k}", "file": name, "page": k + 10})
    return a


def choose(page, f, where="#v-home [data-act=importPack]"):
    with page.expect_file_chooser() as fc:
        page.click(where)
    fc.value.set_files(str(f))


def start(ctx, url):
    page = ctx.new_page()
    page.goto(url)
    page.wait_for_selector("#v-home .band.wine")
    return page


def trip(ctx, url, out):
    page = start(ctx, url)
    bad = watch(page)
    pc = many(fill(app()), 45, 300_000)
    f = TMP / "dal-pc.vivavoce"
    f.write_bytes(save(pc))
    choose(page, f)
    page.wait_for_selector("#m-body [data-act=copyGo]")
    text = page.inner_text("#m-body")
    ok("2 materie, 2 argomenti, 1 verbale" in text and "Fisiologia" in text and "non toglie niente" in text, "prima spiega che cosa c'è e che cosa succede")
    t = time.time()
    page.click("[data-act=copyGo]")
    until(lambda: "Anatomia" in page.inner_text("#v-home"), "le materie arrivano", 40)
    ok("Fisiologia" in page.inner_text("#v-home") and "Interrogazione interrotta" in page.inner_text("#v-home"), f"le materie arrivano, con l'interrogazione a metà ({f.stat().st_size / 1e6:.0f} MB in {time.time() - t:.1f} s)")
    page.reload()
    until(lambda: "Anatomia" in page.inner_text("#v-home"), "restano")
    call(page, "PUT", "/api/settings", {"openrouterKey": KEY})
    t2 = {**next(t for t in state(page)["topics"] if t["id"] == "t2"), "mastery": 55, "attempts": 1, "lastAt": T0 + 30 * DAY}
    call(page, "PUT", "/api/doc/topics/t2", t2)
    page.reload()
    until(lambda: "Anatomia" in page.inner_text("#v-home"), "restano")
    page.click(".top [data-act=settings]")
    page.wait_for_selector("#m-body [data-act=copySave]")
    with page.expect_download() as d:
        page.click("#m-body [data-act=copySave]")
    back = TMP / "dal-sito.vivavoce"
    d.value.save_as(back)
    raw = back.read_bytes()
    import io, zipfile
    z = zipfile.ZipFile(io.BytesIO(raw))
    ok(z.testzip() is None and not any(k.encode() in z.read(n) for n in z.namelist() for k in (KEY, *KEYS.values())), f"la copia dal sito è intera e senza chiavi ({len(raw) / 1e6:.0f} MB)")
    want = dump(pc)
    want["topics"]["t2"] = t2
    new = app()
    load(new, raw)
    diff = same(want, dump(new))
    ok(not diff, f"dal computer al sito e poi su un altro computer: tutto uguale {diff}")
    load(pc, raw)
    ok(not same(want, dump(pc)), "sul computer di partenza arriva il progresso fatto nel sito")
    ok(not bad, f"nessun errore nella pagina {bad[:3]}")


def faults(ctx, url, out):
    db = out / "app" / "db.js"
    db.write_text(db.read_text("utf-8") + """
{ const put = IDBObjectStore.prototype.put; let left = 1e9;
  new BroadcastChannel('prova').onmessage = e => { left = e.data; };
  IDBObjectStore.prototype.put = function (v, k) { const t = this.transaction, q = put.call(this, v, k);
    if (this.name === 'figure' && --left < 0 || this.name === 'dati' && left < 0) q.onsuccess = () => { t.why = new DOMException('pieno', 'QuotaExceededError'); t.abort(); };
    return q; }; }
""", "utf-8")
    page = start(ctx, url)
    data = save(many(fill(app()), 45, 20_000))
    cut = TMP / "rovinata.vivavoce"
    cut.write_bytes(data[:len(data) * 2 // 3])
    choose(page, cut)
    until(lambda: "rovinata" in page.inner_text("#note") + page.inner_text("#alert"), "una copia rovinata lo dice")
    ok(not state(page)["subjects"] and page.is_hidden("#modal"), "una copia rovinata lo dice e non cambia niente")
    page.reload()
    page.wait_for_selector("#v-home .band.wine")
    good = TMP / "buona.vivavoce"
    good.write_bytes(data)
    call(page, "PUT", "/api/doc/subjects/mia", {"id": "mia", "name": "Mia", "notes": "", "style": "equilibrato", "at": 1})
    page.reload()
    until(lambda: "Mia" in page.inner_text("#v-home"), "la mia materia")
    page.evaluate("new BroadcastChannel('prova').postMessage(25)")  # lo spazio finisce dopo 25 grafici
    time.sleep(0.3)
    choose(page, good)
    page.wait_for_selector("#m-body [data-act=copyGo]")
    page.click("[data-act=copyGo]")
    until(lambda: "spazio" in (page.inner_text("#note") + page.inner_text("#alert")).lower(), "lo spazio finisce a metà: lo dice")
    ok([s["id"] for s in state(page)["subjects"]] == ["mia"], "lo spazio finisce a metà: lo dice, e resta tutto com'era")
    page.evaluate("new BroadcastChannel('prova').postMessage(1e9)")
    time.sleep(0.3)
    page.reload()
    until(lambda: "Mia" in page.inner_text("#v-home"), "la mia materia")
    ok([s["id"] for s in state(page)["subjects"]] == ["mia"] and page.evaluate("DB.keys('figure')") == [], "i grafici già scritti non restano a occupare spazio")
    choose(page, good)
    page.click("#m-body [data-act=copyGo]")
    until(lambda: len(state(page)["subjects"]) == 3, "con lo spazio la copia entra")
    ok(len(page.evaluate("DB.keys('figure')")) == 47, "con lo spazio la stessa copia entra tutta")


obase, _ = fake_openai.start("un'altra chiave", [])  # nessuna AI pronta: da sola collegherebbe le domande d'esame agli argomenti, e i dati cambierebbero
with site() as (URL, OUT):
    print(f"copie nel sito, {WHICH}")
    for name, fn in (("giro", trip), ("guasti", faults)):
        if not PARTS or name in PARTS:
            with browser(WHICH, accept_downloads=True) as ctx:
                ctx.set_default_timeout(35000)
                ctx.add_init_script(f"window.VV_ENV = {json.dumps({'VIVAVOCE_OPENROUTER_BASE': obase})}")
                fn(ctx, URL, OUT)
end()
