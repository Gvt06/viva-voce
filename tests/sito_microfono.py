"""Rispondere a voce nel sito: dettatura del browser, registrazione trascritta da Groq o nel computer, telefoni in cui la dettatura si blocca.

    uv run --with "pymupdf<2" --with python-docx --with playwright==1.63.0 python tests/sito_microfono.py [chromium|webkit|firefox] [computer|riserva|telefono]

Il microfono è quello finto del browser (un suono continuo); la dettatura è finta e riproduce i difetti veri. In Safari di prova il microfono non c'è:
lì si prova solo il telefono.
"""
from __future__ import annotations

import json
import math
import struct
import sys
import tempfile
import wave
from pathlib import Path

import fake_openai
from sito_base import PATHS, attempt, browser, call, end, helped, ok, seen, site, until, watch

NAME = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
PART = next((a for a in sys.argv[1:] if a in ("computer", "riserva", "telefono")), "")
GROQ, OR = "gsk_finta_groq_1234567890", "sk-or-v1-finta-abcdef0123456789"
gbase, groq = fake_openai.start(GROQ, ["openai/gpt-oss-120b", "whisper-large-v3-turbo"])  # qui trascrive soltanto: interroga OpenRouter
obase, orr = fake_openai.start(OR, ["google/gemma-4-31b-it:free"])
ENV = {"VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_OPENROUTER_SITE": obase.removesuffix("/v1"), "VIVAVOCE_GROQ_BASE": gbase}
PACKS = {"scritto": {"dati.json": b"{}", "ascolta.onnx": bytes(range(256)) * 20000}}
WRITER = """onmessage = ({data: m}) => { if (m.op !== 'basta') postMessage({n: m.n, out: m.op === 'apri' ? undefined : `scritto qui ${Math.round(m.sound.length / 1600) / 10} secondi`}); };"""
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.2 Mobile/15E148 Safari/604.1"
PIXEL = "Mozilla/5.0 (Linux; Android 16; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Mobile Safari/537.36"

SR = """(() => {
  window.EV = []; window.MODO = 'buona';  // la dettatura finta: ogni modo è un difetto vero
  class SR {
    start() {
      EV.push('dettatura'); this.on = true; const m = MODO, say = (parts, ms) => setTimeout(() => { if (this.on) this.onresult?.({resultIndex: 0, results: parts.map(([t, fin, conf]) => Object.assign([{transcript: t, confidence: conf}], {isFinal: fin}))}); }, ms);
      if (m === 'bloccata') return;  // iPhone dopo che ha parlato il docente: non succede niente
      setTimeout(() => { if (this.on) { this.onsoundstart?.(); this.onspeechstart?.(); } }, 50);
      if (m === 'muta') return;  // Edge in Italia: sente ma non scrive
      if (m === 'buona') say([['Il ciclo cardiaco', true, 0.9]], 300);
      if (m === 'iphone') { say([['la sistole', false, 0]], 200); say([['la sistole spinge il sangue', false, 0]], 500); }  // non conferma mai e non finisce mai
      if (m === 'android') { if (window.GIA) return; window.GIA = 1; say([['la', true, 0]], 100); say([['la diastole', true, 0]], 250); say([['la diastole riempie', true, 0.8]], 400); setTimeout(() => this.finish(), 600); }
    }
    finish() { if (this.on) { this.on = false; this.onend?.(); } }
    stop() { EV.push('stop'); if (MODO !== 'iphone' && MODO !== 'bloccata') setTimeout(() => this.finish(), 20); }
    abort() { setTimeout(() => this.finish(), 20); }
  }
  window.SpeechRecognition = window.webkitSpeechRecognition = SENZA ? undefined : SR;
  const md = navigator.mediaDevices, ask = md?.getUserMedia?.bind(md);
  if (ask) md.getUserMedia = o => { EV.push('microfono'); if (window.NEGATO) return Promise.reject(new DOMException('no', 'NotAllowedError')); return ask(o); };
  class U { constructor(t) { this.text = t; } addEventListener() {} }
  let now = null;
  Object.defineProperty(window, 'speechSynthesis', {configurable: true, value: {getVoices: () => [{name: 'Alice', lang: 'it-IT', voiceURI: 'x'}], addEventListener() {}, cancel() { if (now) EV.push('zitto'); now = null; },
    speak(u) { if (!u.text.trim()) return; now = u; EV.push('docente'); setTimeout(() => u.onstart?.(), 20); }}});
  window.SpeechSynthesisUtterance = U;
})();"""


def tone(quiet: bool = False) -> str:
    f = Path(tempfile.mkdtemp(prefix="vv-suono-")) / "suono.wav"
    with wave.open(str(f), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h", 0 if quiet else int(9000 * math.sin(2 * math.pi * 220 * i / 16000))) for i in range(16000 * 8)))
    return str(f)


def media(quiet: bool = False) -> dict:
    if NAME == "firefox":
        return {"firefox_user_prefs": {"media.navigator.streams.fake": True, "media.navigator.permission.disabled": True}}
    if NAME == "webkit":
        return {}
    return {"args": ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={tone(quiet)}"]}


def exam(ctx, url, senza=False, keys=True, tts=False, check=False):
    """La pagina con un'interrogazione cominciata: tocca allo studente. check: è la prima volta, e prima si prova il microfono."""
    page = ctx.new_page()
    page.add_init_script(SR.replace("SENZA", "true" if senza else "false"))
    page.goto(url)
    until(lambda: page.evaluate("!!window.VV_SITE?.app?.S.loaded"), "il sito pronto")
    call(page, "DELETE", "/api/current")
    call(page, "PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia"})
    call(page, "PUT", "/api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "title": "Ciclo cardiaco", "points": ["sistole", "diastole"], "questions": ["Mi parli del ciclo cardiaco."]})
    call(page, "PUT", "/api/settings", {"openrouterKey": OR, "groqKey": GROQ if keys else None, "provider": "openrouter", "tts": tts, "micChecked": True, "onboarded": True, "voiceTold": True, "homeTold": True, "autoSend": False})
    if check:
        call(page, "PUT", "/api/settings", {"micChecked": False})
    page.goto(url)
    until(lambda: "OpenRouter" in page.inner_text("#ai-chip"), "un'AI è pronta")
    page.wait_for_selector("#v-home .card [data-act=open]")
    page.click("#v-home .card [data-act=open]")
    page.click("#v-subject .th")
    page.click("#v-subject .tb [data-act=one]")
    if check:
        page.click("#mc-try")
        until(lambda: "Funziona" in page.inner_text("#mc-out"), "la prova del microfono", 20)
        CHECKED.append((page.inner_text("#mc-out"), events(page)))
        page.click("#mc-go")
    until(lambda: page.inner_text("#ss-state") == "Tocca a te", "la prima domanda")
    return page


CHECKED: list[tuple] = []
CLOCK = "async () => { const c = new AudioContext(); c.resume().catch(() => {}); await new Promise(ok => setTimeout(ok, 800)); const t = c.currentTime; c.close(); return t; }"  # senza scheda audio resta a zero
answer = lambda page: page.input_value("#ans")
events = lambda page: page.evaluate("EV.splice(0)")


def computer() -> None:
    print("Sul computer: la dettatura che va, quella muta, il microfono spento o negato")
    with site() as (url, _), browser(NAME, **media()) as ctx:
        ctx.add_init_script(f"window.VV_ENV = {json.dumps(ENV)}")
        page = exam(ctx, url)
        bad = watch(page)
        page.click("#mic")
        until(lambda: answer(page) == "Il ciclo cardiaco", "il testo compare mentre parli")
        page.click("#mic")
        until(lambda: page.inner_text("#ss-state") == "Tocca a te", "il microfono si spegne")
        ok(not groq["heard"], "se la dettatura del browser va, a Groq non arriva niente")
        if NAME == "chromium" or page.evaluate(CLOCK):  # Chromium il suono lo misura sempre: lì non si salta
            page.fill("#ans", "")
            page.evaluate("MODO = 'muta'")
            page.click("#mic")
            until(lambda: "registro la risposta" in page.inner_text("#note"), "la dettatura muta", 15)
            ok(page.inner_text("#ss-state") == "Ti ascolto…", "la dettatura non scrive: lo dice e continua ad ascoltare, senza fermare lo studente")
            page.wait_for_timeout(700)
            page.click("#mic")
            until(lambda: answer(page) == "Il ciclo cardiaco comincia con la sistole atriale.", "la trascrizione")
            h = groq["heard"][-1]
            ok(len(h["file"]) > 8000 and h["prompt"], f"quello che ha detto prima non si perde: la registrazione comincia dall'inizio ({len(h['file'])} byte)")
            ok(not [p for p in PATHS if GROQ in p or "trascrivi" in p], "la registrazione e la chiave non passano dal sito")
            page.fill("#ans", "")
            n = len(orr["calls"])
            page.click("#mic")
            until(lambda: events(page), "si accende")
            page.wait_for_timeout(900)
            got = len(groq["heard"])
            page.click("#idk")
            until(lambda: len(orr["calls"]) > n, "il docente risponde")
            ok("Non lo so" in orr["calls"][-1]["text"] and len(groq["heard"]) == got, "«Non lo so» mentre registra: la registrazione si butta, la risposta parte")
        else:
            print("  salto la dettatura muta: qui non c'è una scheda audio, e il livello della voce non si misura")
        page.close()

        page = exam(ctx, url)
        page.evaluate("NEGATO = true; MODO = 'muta'")
        page.evaluate("window.SpeechRecognition = undefined")
        page.click("#mic")
        page.wait_for_timeout(300)
        ok(page.is_visible("#ans") and not bad, f"nessun errore nella pagina: {bad[:3]}")


def spare() -> None:
    print("Senza dettatura (Firefox) o con la dettatura muta: registrazione con Groq, rete e limiti, trascrizione nel computer")
    with site(PACKS, {"scritto-lavoro.mjs": WRITER}) as (url, _), browser(NAME, **media()) as ctx:
        ctx.add_init_script(f"window.VV_ENV = {json.dumps(ENV)}")
        page = exam(ctx, url, senza=True)
        groq["mode"] = "giorno"
        page.click("#mic")
        until(lambda: "listening" in page.evaluate("document.body.className"), "registra")
        page.wait_for_timeout(1200)
        page.click("#mic")
        text = until(lambda: page.is_visible("#mic-help") and page.inner_text("#mic-help"), "l'errore")
        first = groq["heard"][-1]["file"]
        ok("Limite gratuito" in text and "Riprova" in text and "Scrivi" in text, f"Groq è pieno: lo dice e offre «Riprova» e «Scrivi» ({text!r})")
        groq["mode"] = "ok"
        page.click("#mic-help [data-act=micRewrite]")
        until(lambda: answer(page), "la trascrizione")
        ok(groq["heard"][-1]["file"] == first and not page.is_visible("#mic-help"), "«Riprova» trascrive la stessa registrazione: non si riparla")
        page.evaluate("NEGATO = true")
        page.click("#mic")
        text = until(lambda: "non consentito" in page.inner_text("#note") and page.inner_text("#note"), "il permesso negato")
        ok("typing" in page.get_attribute("#ss-me", "class"), f"microfono negato: lo dice e si scrive ({text[:60]!r})")
        page.close()

        page = exam(ctx, url, senza=True, check=True)
        ok("sistole atriale" in CHECKED[-1][0], f"la prova del microfono registra e fa vedere che cosa ha capito ({CHECKED[-1][0]!r})")
        page.close()

        page = exam(ctx, url, senza=True, keys=False)
        text = until(lambda: page.is_visible("#mic-help") and page.inner_text("#mic-help"), "la proposta")
        ok(not page.is_visible("#mic") and "non sa dettare" in text and "Scarica la trascrizione (5 MB)" in text and "Groq" not in page.inner_text("#v-session"), f"senza Groq si scrive, e per la voce c'è la trascrizione, lì ({text!r})")
        n = len(groq["heard"])
        page.fill("#ans", "Intanto scrivo")
        helped(page)
        page.click("#mic-help [data-act=trHere]")
        until(lambda: page.is_visible("#mic") and page.is_hidden("#mic-help"), "scaricata: il microfono compare da solo")
        ok(answer(page) == "Intanto scrivo" and "voce" in page.inner_text("#note"), f"quello che si scriveva resta, e lo dice ({page.inner_text('#note')!r})")
        page.click("#ai-chip")
        ok("Groq" not in page.inner_text("#m-body").split("Microfono")[1], "neanche le Impostazioni del microfono mandano da Groq")
        page.click("[data-act=trDrop]")
        until(lambda: page.query_selector("[data-act=trGet]"), "si può togliere")
        page.click("[data-act=trGet]")
        until(lambda: page.query_selector("[data-act=trDrop]"), "e riscaricare")
        page.keyboard.press("Escape")
        page.fill("#ans", "")
        page.click("#mic")
        until(lambda: "listening" in page.evaluate("document.body.className"), "registra")
        page.wait_for_timeout(1500)
        page.click("#mic")
        text = until(lambda: answer(page), "la trascrizione nel computer")
        ok(text.startswith("scritto qui") and float(text.split()[2]) >= 1 and len(groq["heard"]) == n, f"trascrive nel computer, senza mandare niente: {text!r}")
        page.close()

        page = exam(ctx, url, keys=False)
        if NAME != "chromium" and not page.evaluate(CLOCK):
            print("  salto la dettatura muta: qui non c'è una scheda audio, e il livello della voce non si misura")
            return
        call(page, "POST", "/api/scritto/togli")
        page.reload()
        until(lambda: page.is_visible("[data-act=resume]"), "la pagina riaperta")
        page.click("[data-act=resume]")
        until(lambda: page.inner_text("#ss-state") == "Tocca a te", "la domanda di prima")
        page.evaluate("MODO = 'muta'")
        page.click("#mic")
        text = until(lambda: page.is_visible("#mic-help") and page.inner_text("#mic-help"), "la dettatura muta", 15)
        ok(all(w in text for w in ("non scrive", "Scarica la trascrizione (5 MB)", "Riprova", "Scrivi")) and "Groq" not in text, f"dettatura bloccata senza Groq: propone la trascrizione, oppure di riprovare o scrivere ({text!r})")
        page.click("#mic-help [data-act=trHere]")
        until(lambda: page.is_hidden("#mic-help") and "voce" in page.inner_text("#note"), "scaricata")
        events(page)
        page.click("#mic")
        until(lambda: "listening" in page.evaluate("document.body.className"), "registra")
        page.wait_for_timeout(1500)
        page.click("#mic")
        ok(until(lambda: answer(page), "la trascrizione").startswith("scritto qui") and "dettatura" not in events(page), "poi si risponde a voce, senza più passare dalla dettatura che si blocca")


def phone() -> None:
    print("Sul telefono: iPhone che si blocca o non conferma, Android che ripete, il docente che parla")
    with site() as (url, _), browser(NAME, user_agent=IPHONE, viewport={"width": 390, "height": 844}, **media()) as ctx:
        ctx.add_init_script(f"window.VV_ENV = {json.dumps(ENV)}")
        page = exam(ctx, url, keys=False, tts=True)
        until(lambda: "docente" in page.evaluate("EV"), "il docente parla")
        events(page)
        page.evaluate("MODO = 'bloccata'")
        page.click("#mic")
        ev = events(page)
        ok(ev[:2] == ["zitto", "dettatura"] and "microfono" not in ev, f"prima tace il docente, poi si ascolta; e il microfono serve solo alla dettatura: {ev}")
        text = until(lambda: page.is_visible("#mic-help") and page.inner_text("#mic-help"), "l'aiuto", 20)
        ok(seen(page, "#mic-help") and seen(page, "#mic"), "l'aiuto si vede senza scorrere, sopra il microfono")
        ok("bloccata" in text and "microfono della tastiera" in text and "Riprova" in text and "Scrivi" in text and "Scarica" not in text and "Groq" not in text, f"la dettatura non parte: offre «Riprova» e «Scrivi» ({text!r})")
        page.evaluate("MODO = 'iphone'")
        page.click("#mic-help [data-act=micAgain]")
        until(lambda: page.inner_text("#partial") == "la sistole spinge il sangue", "adesso scrive")
        ok(not page.is_visible("#mic-help"), "«Riprova» riparte, e l'aiuto sparisce")
        page.click("#mic")
        until(lambda: answer(page) == "la sistole spinge il sangue", "le parole non confermate restano", 6)
        ok("listening" not in page.evaluate("document.body.className"), "anche se il telefono non dice mai «fine», il microfono si spegne e le parole restano")
        page.evaluate("MODO = 'bloccata'")
        page.click("#mic")
        until(lambda: page.is_visible("#mic-help"), "l'aiuto", 20)
        page.click("#mic-help [data-act=micType]")
        ok("typing" in page.get_attribute("#ss-me", "class") and page.evaluate("document.activeElement.id") == "ans" and "tastiera" not in page.inner_text("#mic-help"), "«Scrivi» porta alla casella")
        page.close()
        if NAME == "webkit":
            return
        page = exam(ctx, url, keys=True)  # con Groq, se la dettatura si blocca si passa alla registrazione
        page.evaluate("MODO = 'muta'")
        page.click("#mic")
        until(lambda: "Ricomincia a parlare" in page.inner_text("#note"), "il cambio", 15)
        ev = events(page)
        ok(ev[-1] == "microfono" and ev.count("microfono") == 1, f"il microfono passa alla registrazione solo quando la dettatura è chiusa: {ev}")
        page.wait_for_timeout(1200)
        page.click("#mic")
        until(lambda: answer(page), "la trascrizione")
        ok("sistole atriale" in answer(page), "e la risposta la scrive Groq")
    with site() as (url, _), browser(NAME, user_agent=PIXEL, viewport={"width": 412, "height": 915}, **media()) as ctx:
        ctx.add_init_script(f"window.VV_ENV = {json.dumps(ENV)}")
        page = exam(ctx, url, keys=False, check=True)
        ok("Il ciclo cardiaco" in CHECKED[-1][0] and "microfono" not in CHECKED[-1][1], f"sul telefono la prova del microfono usa solo la dettatura: {CHECKED[-1]}")
        page.evaluate("MODO = 'android'")
        page.click("#mic")
        until(lambda: page.evaluate("EV.filter(x => x === 'dettatura').length") >= 2, "riparte da sola dopo una pausa")
        page.click("#mic")
        until(lambda: "listening" not in page.evaluate("document.body.className"), "si spegne")
        ok(answer(page) == "la diastole riempie", f"Android: niente parole ripetute ({answer(page)!r})")


if __name__ == "__main__":
    for name, run in (("computer", computer), ("riserva", spare), ("telefono", phone)):
        if PART in ("", name) and (NAME != "webkit" or run is phone):
            attempt(name, run)
    end()
