"""Collaudo delle AI nel sito (Groq e OpenRouter finti, con le stesse regole dei veri per le chiamate da una pagina): collegamento con un clic
nella stessa scheda, chiavi che restano nel browser, ripiego da un'AI all'altra, tutto pieno, rete che cade, pagina chiusa a metà interrogazione.
Uso: python tests/sito_ai.py [chromium|webkit|firefox] [chiavi|ripiego|rete]"""
import json
import time

from sito_base import attempt, browser, call, end, ok, servi, site, sys, until, watch

import fake_openai

WHICH = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
PARTS = [a for a in sys.argv[1:] if a in ("chiavi", "ripiego", "rete")]
part = lambda n: not PARTS or n in PARTS
GROQ_KEY, OR_KEY = "gsk_finta_groq_1234567890", "sk-or-v1-finta-abcdef0123456789"
gbase, groq = fake_openai.start(GROQ_KEY, ["openai/gpt-oss-120b", "whisper-large-v3-turbo"])
obase, orr = fake_openai.start(OR_KEY, ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free"])
ENV = {"VIVAVOCE_GROQ_BASE": gbase, "VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_OPENROUTER_SITE": obase.removesuffix("/v1")}
SITE_LOG: list[str] = []  # tutto quello che la pagina chiede al sito
servi.Handler.log_request = lambda self, *a: SITE_LOG.append(f"{self.path} {dict(self.headers)}")
KEYS_IN = """async () => {  // dove può essere finita una chiave, oltre all'archivio delle impostazioni
  const out = {indirizzo: location.href, pagina: document.documentElement.outerHTML, memoria: JSON.stringify({...localStorage}) + JSON.stringify({...sessionStorage}), biscotti: document.cookie};
  for (const s of ['dati', 'arrivi', 'meta']) for (const k of await DB.keys(s)) if (k !== 'settings') out[s + '/' + k] = JSON.stringify(await DB.get(s, k));
  for (const c of await caches.keys()) for (const r of await (await caches.open(c)).keys()) out['copia ' + r.url] = r.url;
  return out; }"""


def ready(page):
    page.wait_for_selector("#v-home .band.wine", timeout=60000)  # la prima volta Python si prepara: su un computer carico ci mette
    until(lambda: page.evaluate("!document.querySelector('#ai-chip').hidden"), "le AI sono controllate")


def topics(page, n=3):
    call(page, "PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    for k in range(n):
        call(page, "PUT", f"/api/doc/topics/t{k}", {"id": f"t{k}", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": f"Ciclo cardiaco {k}", "summary": "",
             "points": ["Sistole e diastole", "Valvole"], "questions": [f"Domanda pronta {k + 1}?"], "links": [], "figures": [], "mastery": 0, "attempts": 0, "last": None, "lastAt": None,
             "due": None, "interval": 0, "gaps": [], "hist": [], "at": k})


def link(page):
    """«Collega OpenRouter»: si va sul suo sito nella stessa scheda e si torna."""
    went = lambda: sum(p.startswith("/auth?") for p in orr["paths"])
    n = went()
    page.evaluate("window.prima = 1")
    page.click("#v-home [data-act=connectOr]")
    until(lambda: went() > n, "si va sul sito di OpenRouter")
    until(lambda: page.evaluate("document.readyState === 'complete' && !window.prima && !location.search"), "si torna all'app, con l'indirizzo pulito")
    ready(page)


def keys(page, url, bad):
    page.goto(url)
    ready(page)
    home = page.inner_text("#v-home")
    ok("Collega OpenRouter" in home and "Groq" in home and page.query_selector("#v-home [data-act=connectClaude], #v-home [data-act=connectGpt]") is None, "senza AI la pagina propone OpenRouter e Groq, non gli accessi a Claude e ChatGPT")
    ok("programma per computer" in home, "e dice in una frase che Claude e ChatGPT in abbonamento si usano nel programma")

    orr["mode"] = "rifiuta"
    link(page)
    ok("AI non collegata" in page.inner_text("#ai-chip"), "se lo studente rifiuta resta scollegata")
    ok("annullato" in page.inner_text("#alert").lower() + page.inner_text("#note").lower(), f"e lo dice: {page.inner_text('#alert')[:90]!r}")
    page.keyboard.press("Escape")
    orr["mode"] = "?code="  # se il sito di OpenRouter aggiungesse il codice con un secondo «?»
    link(page)
    orr["mode"] = "ok"
    until(lambda: "OpenRouter" in page.inner_text("#ai-chip"), "OpenRouter collegato")
    ok(page.url == url, f"collegato con un clic, e l'indirizzo è pulito: {page.url}")
    page.go_back(); page.goto(url); ready(page)
    ok("OpenRouter" in page.inner_text("#ai-chip"), "tornando indietro e riaprendo resta collegato")

    page.click(".top [data-act=settings]")
    page.wait_for_selector("#key-groq", state="attached")
    page.evaluate("document.querySelectorAll('#m-body details').forEach(d => { d.open = true; })")
    page.fill("#key-groq", "gsk_sbagliata_0000000000")
    page.click("[data-act=keySave][data-k=groq]")
    until(lambda: "non è valida" in page.inner_text("[data-prov=groq]") or "non valida" in page.inner_text("[data-prov=groq]"), "la chiave sbagliata si riconosce")
    page.evaluate("document.querySelectorAll('#m-body details').forEach(d => { d.open = true; })")
    page.fill("#key-groq", GROQ_KEY)
    page.click("[data-act=keySave][data-k=groq]")
    until(lambda: "✓ Pronto" in page.inner_text("[data-prov=groq] .prov-h"), "Groq collegato con la chiave")
    ok(page.query_selector("[data-prov=claude], [data-prov=chatgpt], [data-prov=gemini]") is None, "nelle Impostazioni ci sono solo le AI che si usano nel sito")

    where = page.evaluate(KEYS_IN)
    for name, k in (("Groq", GROQ_KEY), ("OpenRouter", OR_KEY)):
        found = [w for w, x in where.items() if k in x or k[8:] in x]
        ok(not found, f"la chiave di {name} sta solo nell'archivio delle impostazioni {found}")
        ok(k in json.dumps(page.evaluate("DB.get('dati', 'settings')")), f"  e lì c'è ({name})")
        ok(not any(k in r for r in SITE_LOG), f"  mai mandata al sito ({name}, {len(SITE_LOG)} richieste)")
    ok(not any(GROQ_KEY in p or "codice-" in p for p in groq["paths"]) and not any(OR_KEY in p for p in orr["paths"]), "mai negli indirizzi")
    ok(not any("codice-" in r for r in SITE_LOG if "ritorno=" not in r), "il codice di OpenRouter non finisce in altre richieste")
    said = call(page, "POST", "/api/segnala", {"text": f"non va, la mia chiave è {GROQ_KEY}", "view": "home", "browser": "x", "errors": [f"errore {OR_KEY}"]})[1]["text"]
    ok(GROQ_KEY not in said and OR_KEY not in said and "gsk_" not in said and "sk-or" not in said, "mai nelle segnalazioni, neanche se la scrive lo studente")
    st = json.dumps(call(page, "GET", "/api/state")) + json.dumps(call(page, "GET", "/api/providers"))
    ok(GROQ_KEY not in st and OR_KEY not in st, "alla pagina arriva solo l'inizio e la fine della chiave")
    heads = {h.strip().lower() for a in groq["asks"] + orr["asks"] for h in a.split(",") if h.strip()}
    ok(heads <= {"authorization", "content-type"}, f"alle AI si chiede il permesso solo per le intestazioni che servono: {sorted(heads)}")
    ok(not bad, f"nessun errore nella pagina {bad}")


def exam(page):
    page.click("#v-home .card [data-act=quick]")


def said(page, n, who=""):
    until(lambda: page.inner_text("#ss-state") == "Tocca a te" and page.inner_text("#ss-line").startswith(f"Domanda {n}:"), f"domanda {n} {who}", 40)


def answer(page, text="La sistole comincia con la contrazione isovolumetrica."):
    page.fill("#ans", text)
    page.click("#send")


def both(page, url):
    page.goto(url)
    ready(page)
    topics(page)
    call(page, "DELETE", "/api/current")  # l'interrogazione lasciata a metà dalla prova di prima
    call(page, "PUT", "/api/settings", {"groqKey": GROQ_KEY, "openrouterKey": OR_KEY, "tts": False, "micChecked": True, "onboarded": True})
    page.goto(url)
    until(lambda: "AI:" in page.inner_text("#ai-chip"), "un'AI è pronta")
    for s in (groq, orr):
        s.update(mode="ok", per={}, calls=[])


def fallback(page, url, bad):
    both(page, url)
    exam(page); said(page, 1, "da Groq")
    ok(len(groq["calls"]) == 1 and not orr["calls"], "le domande le fa Groq, il più rapido")
    groq["mode"] = "giorno"
    answer(page); said(page, 2, "da OpenRouter")
    ok(orr["calls"] and "Continuo con OpenRouter" in page.inner_text("#note"), f"Groq pieno: continua OpenRouter e lo dice ({page.inner_text('#note')!r})")
    ok(all(c["provider"] == {"data_collection": "deny"} for c in orr["calls"]), "a OpenRouter si chiede sempre la privacy")
    orr["mode"] = "conto"
    answer(page, "La mia seconda risposta.")
    until(lambda: page.is_visible("#ss-err"), "tutte piene: lo dice", 40)
    ok("Riprova" in page.inner_text("#ss-err") and "La mia seconda risposta." in page.inner_text("#ss-log"), f"tutte piene: lo dice, e la risposta resta ({page.inner_text('#ss-err span')!r})")
    page.reload(); ready(page)
    ok("interrotta" in page.inner_text("#v-home"), "chiusa e riaperta la pagina, l'interrogazione è ancora lì")
    orr["mode"] = groq["mode"] = "ok"
    page.click("[data-act=resume]")
    said(page, 3, "dopo la ripresa")
    ok("La mia seconda risposta." in page.inner_text("#ss-log") and page.inner_text("#ss-log").count("La mia seconda risposta.") == 1, "riparte dallo stesso punto, senza rifare la risposta")
    both(page, url)
    exam(page); said(page, 1)
    groq["mode"] = "giù"
    t = time.time()
    answer(page); said(page, 2, "da OpenRouter")
    ok(time.time() - t < 10, f"un servizio che non risponde per niente: passa subito all'altra AI ({time.time() - t:.0f} s)")
    ok(not bad, f"nessun errore nella pagina {bad}")


def network(ctx, page, url, bad):
    both(page, url)
    exam(page); said(page, 1)
    ctx.set_offline(True)
    groq["mode"] = orr["mode"] = "giù"  # in WebKit set_offline non vale per gli aiutanti della pagina
    answer(page, "Risposta data senza rete.")
    until(lambda: page.is_visible("#ss-err"), "senza rete lo dice", 40)
    ok("connessione" in page.inner_text("#ss-err span"), f"senza rete lo dice in parole semplici: {page.inner_text('#ss-err span')!r}")
    groq["mode"] = orr["mode"] = "ok"
    ctx.set_offline(False)
    said(page, 2, "appena torna la rete, da sola")
    ok("Risposta data senza rete." in page.inner_text("#ss-log"), "tornata la rete continua da sola, con la risposta già data")
    groq["mode"] = "a metà"
    answer(page); said(page, 3, "dopo una risposta spezzata")
    ok("RAGIONAMENTO" not in page.inner_text("#v-session"), "una risposta spezzata a metà si rifà da capo")
    ok(not bad, f"nessun errore nella pagina {bad}")


def one(fn):
    with browser(WHICH) as ctx:
        ctx.add_init_script(f"window.VV_ENV = {json.dumps(ENV)};")
        ctx.set_default_timeout(20000)
        page = ctx.new_page()
        fn(ctx, page, watch(page))


with site() as (url, out):
    print(f"AI del sito, {WHICH}")
    for name, fn in (("chiavi", lambda c, p, b: keys(p, url, b)), ("ripiego", lambda c, p, b: fallback(p, url, b)), ("rete", lambda c, p, b: network(c, p, url, b))):
        if part(name):
            attempt(name, lambda: one(fn))  # noqa: B023 - si chiama subito
end()
