"""La voce del docente nel sito: un pacchetto che si scarica solo se lo studente vuole. Qui il motore è finto e il pacchetto pesa poco.

    uv run --with "pymupdf<2" --with python-docx --with playwright==1.63.0 python tests/sito_voce.py [chromium|webkit|firefox] [scarico|subito|guasti|dispositivo]

Quella vera si prova con tests/voce_vera.py.
"""
from __future__ import annotations

import sys

from sito_base import DOWN, LOST, PATHS, attempt, browser, call, end, helped, loaded, ok, site, until, watch

import ui

NAME = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
PART = next((a for a in sys.argv[1:] if a in ("scarico", "subito", "guasti", "dispositivo")), "")
PACKS = {"voce": {"dati.json": b"{}", "vocoder.onnx": bytes(range(256)) * 60000}}  # 15 MB: quattro parti

# un motore finto: legge una parte del pacchetto, poi dà un suono di mezzo secondo per frase. secondi/lento/muore si comandano dal testo e da slow
FAKE = """
const wav = secs => { const n = Math.floor(8000 * secs), b = new ArrayBuffer(44 + 2 * n), v = new DataView(b), tag = (at, s) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
  tag(0, 'RIFF'); v.setUint32(4, 36 + 2 * n, true); tag(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 8000, true); v.setUint32(28, 16000, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true); tag(36, 'data'); v.setUint32(40, 2 * n, true); return b; };
let was = Promise.resolve();
onmessage = ({data: m}) => { if (m.op === 'basta') return; was = was.then(async () => {
  if (m.op === 'apri') { const r = await fetch('voce/00.bin'); if (!r.ok) { postMessage({n: m.n, bad: 'manca una parte'}); return; } postMessage({n: m.n}); return; }
  if (SLOW) await new Promise(r => setTimeout(r, SLOW));
  if (/MUORI/.test(m.text)) throw new Error('memoria finita');
  const wave = wav(0.4); postMessage({n: m.n, out: {wave, secs: 0.4}}, [wave]); }).catch(e => setTimeout(() => { throw e; })); };
"""
SPEECH = """(() => {  // la voce del dispositivo, finta: dice quello che le si chiede di leggere
  window.LETTO = []; let queue = [];
  window.MUTA = false;
  class U { constructor(t) { this.text = t; } addEventListener(k, f) { this['x' + k] = f; } }
  const synth = {getVoices: () => VOICES, addEventListener() {}, cancel() { queue = []; }, get speaking() { return false; }, get pending() { return false; },
    speak(u) { queue.push(u); if (window.MUTA) return; setTimeout(() => { if (!queue.includes(u)) return; window.LETTO.push([u.voice?.name || '', u.text]); u.onstart?.(); setTimeout(() => { if (queue.includes(u)) u.onend?.(); }, 60); }, 20 * queue.length); }};
  Object.defineProperty(window, 'speechSynthesis', {value: synth, configurable: true}); window.SpeechSynthesisUtterance = U;
})();"""


TIP = "#v-home .tip[data-avviso=voce]"


def speech(*names: str) -> str:
    return SPEECH.replace("VOICES", "[" + ", ".join(f"{{name: '{n}', lang: 'it-IT', voiceURI: '{n}'}}" for n in names) + "]")


def ready(page) -> None:
    loaded(page)
    helped(page)


def seed(page) -> None:
    """Una materia con un argomento, e un'interrogazione finita: la voce si propone solo dopo la prima."""
    call(page, "PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia"})
    call(page, "PUT", "/api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "title": "Ciclo cardiaco", "points": ["sistole", "diastole"], "questions": ["Mi parli del ciclo cardiaco."]})
    page.reload()
    ready(page)
    ok(not page.locator("#v-home .tip").count(), "prima della prima interrogazione non si propone niente")
    call(page, "PUT", "/api/doc/sessions/prima", {"id": "prima", "at": 1, "subjectId": "s1", "subjectName": "Fisiologia", "mode": "esame", "report": {"voto": 27}})
    page.reload()
    ready(page)


def voice(page) -> dict:
    return call(page, "GET", "/api/voce")[1]


def listen(page) -> None:
    ui.settings(page, "voce")
    page.click("#st-vc button")


def download() -> None:
    print("Scaricare la voce, usarla senza rete, toglierla")
    with site(PACKS, {"voce-lavoro.mjs": FAKE.replace("SLOW", "0")}) as (url, _), browser(NAME) as ctx:
        page = ctx.new_page()
        bad = watch(page)
        page.add_init_script(speech("Alice"))
        page.goto(url)
        ready(page)
        ok(voice(page) == {**voice(page), "supported": True, "ready": False}, "la voce si può scaricare, e non è scaricata")
        seed(page)
        page.wait_for_selector(TIP)
        text = page.inner_text(TIP)
        ok(page.locator("#v-home .tip").count() == 1 and page.evaluate("t => document.querySelector(t).getBoundingClientRect().top > document.querySelector('#v-home .items').getBoundingClientRect().bottom", TIP), "dopo sì: una proposta sola, sotto le materie")
        ok(page.get_attribute(f"{TIP} a", "href") == "../licenze/#voce", "prima di scaricarla si vedono i limiti d'uso della sua licenza")
        ok("voce più naturale" in text and "15 MB" in text and not [p for p in PATHS if "/voce/" in p or "/ort/" in p], f"si propone, dice quanto pesa e non scarica niente da sola: {text!r}")
        DOWN.set()  # la rete cade subito dopo il sì
        page.click(f"{TIP} [data-si]")
        page.wait_for_timeout(1200)
        half = voice(page)
        DOWN.clear()
        until(lambda: voice(page)["ready"], "la voce scaricata")
        got = [p.split("?")[0] for p in PATHS if "/voce/" in p or "/ort/" in p]
        ok(half["job"] == "voce" and len(got) == len(set(got)) == 7, f"caduta la rete aspetta e riprende, ogni parte una volta sola ({len(got)} file)")
        until(lambda: page.evaluate("VV_SITE.app.kv.ready"), "la pagina lo sa")
        DOWN.set()
        listen(page)
        until(lambda: page.evaluate("document.body.dataset.voce") == "on", "il docente parla")
        until(lambda: page.evaluate("document.body.dataset.voce") == "off", "il docente ha finito")
        ok(not page.evaluate("LETTO.filter(x => x[1].trim())"), "senza rete parla la voce scaricata, non quella del dispositivo")
        DOWN.clear()
        ok("Giulia" in page.inner_text("#modal") and page.get_attribute("[data-k=sara]", "aria-pressed") == "true", "nelle Impostazioni è scelta da sola")
        page.click("[data-act=kvDrop]")
        until(lambda: not page.evaluate("VV_SITE.app.kv.ready"), "la voce tolta")
        until(lambda: page.evaluate("caches.open('vivavoce').then(c => c.keys()).then(k => !k.some(r => r.url.includes('/voce/')))"), "«Togli» libera lo spazio")
        listen_again = page.locator("#st-vc button").first
        listen_again.click()
        until(lambda: page.evaluate("LETTO.some(x => x[1].includes('Buongiorno'))"), "parla il dispositivo")
        ok(True, "«Togli» libera lo spazio, e torna la voce del dispositivo")
        ok(page.locator("#modal .prov a[href='../licenze/#voce']").count() == 1, "i limiti d'uso anche accanto a «Scarica» nelle Impostazioni")
        bad = [b for b in bad if "Failed to load" not in b and "ort.wasm" not in b]  # la rete l'ha tolta il collaudo
        ok(not bad, f"nessun errore nella pagina: {bad[:3]}")


def early() -> None:
    print("Scaricarla appena arrivati, con un file del sito che si perde")
    with site(PACKS, {"voce-lavoro.mjs": FAKE.replace("SLOW", "0")}) as (url, _), browser(NAME) as ctx:
        page = ctx.new_page()
        LOST["icona-piena.png"] = 1  # l'aiutante che tiene la voce nel dispositivo si installa al secondo tentativo
        page.goto(url)
        loaded(page)
        until(lambda: not LOST["icona-piena.png"], "l'aiutante comincia a installarsi")
        call(page, "POST", "/api/voce/install")
        got = until(lambda: "pronta" if (s := voice(page))["ready"] else s["err"], "la voce, o perché no")
        ok(got == "pronta", f"chi la scarica appena arrivato non si sente dire che è in incognito: {got}")


def faults() -> None:
    print("Dispositivo lento, motore che muore, pagina che era caduta")
    with site(PACKS, {"voce-lavoro.mjs": FAKE.replace("SLOW", "700")}) as (url, _), browser(NAME) as ctx:
        page = ctx.new_page()
        page.add_init_script(speech("Alice"))
        page.goto(url)
        ready(page)
        seed(page)
        page.evaluate("VV_SITE.app.ACT.kvGet()")
        until(lambda: voice(page)["ready"], "la voce scaricata")
        until(lambda: page.evaluate("VV_SITE.app.kv.ready"), "la pagina lo sa")
        ui.settings(page, "voce")
        page.wait_for_selector("#st-vc")
        ok(voice(page)["rtf"] > 1.1 and page.get_attribute("[data-k=browser]", "aria-pressed") == "true" and "lento" in page.inner_text("#kv-line"),
           f"dove è lenta non parte da sola, e lo dice (rapporto {voice(page)['rtf']})")
        page.click("[data-k=sara]")
        until(lambda: page.evaluate("document.body.dataset.voce") == "on", "scelta a mano parla lo stesso")
        page.click("#st-vc [data-act=vStop]")
        r = page.evaluate("""async () => { const r = await VV_NET('/api/voce/parla', {method: 'POST', body: JSON.stringify({text: 'MUORI', voice: 'sara'})}); return [r.status, (await r.json()).code]; }""")
        ok(r == [503, "voce_errore"], f"se il motore muore lo dice subito: {r}")
        page.evaluate("LETTO = []")
        page.click("#st-vc button")
        until(lambda: page.evaluate("LETTO.some(x => x[1].includes('Buongiorno'))"), "parla il dispositivo")
        ok(True, "e la frase dopo la legge il dispositivo")
        page.evaluate("DB.put('meta', 'voce', {ok: true, speed: 0.5, falls: 2})")
        page.reload()
        ready(page)
        st = voice(page)
        ok(not st["ready"] and "ha fermato la pagina" in st["err"], f"se ha fatto cadere la pagina due volte resta spenta: {st['err']!r}")


def device() -> None:
    print("La voce del dispositivo: naturale in Edge, bloccata, che non parte")
    natural = "Microsoft Isabella Online (Natural) - Italian (Italy)"
    with site(PACKS, {"voce-lavoro.mjs": FAKE.replace("SLOW", "0")}) as (url, _), browser(NAME) as ctx:
        page = ctx.new_page()
        page.add_init_script(speech("Eddy (Italiano (Italia))", "Microsoft Elsa - Italian", natural))
        page.goto(url)
        ready(page)
        seed(page)
        page.wait_for_timeout(3500)
        ok(not page.locator("#v-home .tip").count(), "con le voci naturali di Edge non si propone di scaricare")
        listen(page)
        until(lambda: page.evaluate("LETTO.some(x => x[1].includes('Buongiorno'))"), "legge")
        ok(page.evaluate("LETTO.find(x => x[1].includes('Buongiorno'))[0]") == natural and "voci naturali di Microsoft" in page.inner_text("#modal"), "legge Isabella, e le Impostazioni lo spiegano")
        page.close()
        page = ctx.new_page()
        page.add_init_script(speech("Eddy (Italiano (Italia))", "Alice"))
        page.goto(url)
        ready(page)
        listen(page)
        until(lambda: page.evaluate("LETTO.some(x => x[1].includes('Buongiorno'))"), "legge")
        ok(page.evaluate("LETTO.find(x => x[1].includes('Buongiorno'))[0]") == "Alice", "altrove una voce normale, non quelle robotiche di Apple")
        until(lambda: page.evaluate("document.body.dataset.voce") == "off", "ha finito")
        page.evaluate("MUTA = true")
        page.click("#st-vc button")
        until(lambda: "non è partito" in page.inner_text("#note"), "l'avviso", 15)
        ok(page.evaluate("document.body.dataset.voce") == "off", "se l'audio non parte lo dice e non resta in attesa")


if __name__ == "__main__":
    for name, run in (("scarico", download), ("subito", early), ("guasti", faults), ("dispositivo", device)):
        if PART in ("", name):
            attempt(name, run)
    end()
