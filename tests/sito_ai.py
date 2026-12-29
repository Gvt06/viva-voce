"""Collaudo delle AI nel sito (Groq e OpenRouter finti, con le stesse regole dei veri per le chiamate da una pagina): collegamento con un clic
nella stessa scheda, chiavi che restano nel browser, ripiego da un'AI all'altra, tutto pieno, rete che cade, pagina chiusa a metà interrogazione.
Uso: python tests/sito_ai.py [chromium|webkit|firefox] [chiavi|ritorno|motivi|ripiego|pieni|rete]"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from sito_base import attempt, browser, call, end, loaded, ok, servi, site, sys, until, watch

import fake_openai
import ui

WHICH = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
PARTS = [a for a in sys.argv[1:] if a in ("chiavi", "ritorno", "motivi", "ripiego", "pieni", "rete")]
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
    loaded(page)
    until(lambda: page.evaluate("!!window.VV_SITE?.app?.S.prov"), "le AI sono controllate")


used = lambda page: page.text_content("#ai-chip") if page.get_attribute("#ai-chip", "hidden") is None else ""  # l'AI in uso, scritta nel Menu: niente se non ce n'è


def topics(page, n=3):
    call(page, "PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    for k in range(n):
        call(page, "PUT", f"/api/doc/topics/t{k}", {"id": f"t{k}", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": f"Ciclo cardiaco {k}", "summary": "",
             "points": ["Sistole e diastole", "Valvole"], "questions": [f"Domanda pronta {k + 1}?"], "links": [], "figures": [], "mastery": 0, "attempts": 0, "last": None, "lastAt": None,
             "due": None, "interval": 0, "gaps": [], "hist": [], "at": k})


went = lambda: sum(p.startswith("/auth?") for p in orr["paths"])  # quante volte si è passati dal sito di OpenRouter


def link(page):
    """«Cominciamo», senza AI: «Collega gratis», si va sul sito di OpenRouter nella stessa scheda e si torna."""
    n = went()
    page.evaluate("window.prima = 1")
    page.click("#v-home [data-act=first]")
    page.click("#modal [data-act=connectOr]")
    until(lambda: went() > n, "si va sul sito di OpenRouter")
    until(lambda: page.evaluate("document.readyState === 'complete' && !window.prima && !!window.VV_SITE && !location.search"), "si torna all'app, con l'indirizzo pulito")
    ready(page)


def keys(page, url, bad):
    page.goto(url)
    ready(page)
    home = page.inner_text("#v-home")
    ok("Su cosa la interrogo?" in home and home.count("AI") == home.count("Un'AI ti interroga a voce.") == 1 and not any(w in home for w in ("OpenRouter", "Groq", "ChatGPT", "Claude")), f"la prima schermata dice che interroga un'AI, ma non ne fa collegare una: si comincia dalle slide ({home[:90]!r})")
    topics(page)
    page.reload(); ready(page)
    page.click("#v-home [data-act=first]")
    need = page.inner_text("#modal")
    ok("Collega l'AI gratuita" in need and "Collega gratis" in need and "Altre AI" in need and "Più tardi" in need and "Groq" not in need and page.query_selector("#modal [data-act=connectClaude], #modal [data-act=connectGpt]") is None,
       f"l'AI si chiede quando serve: gratis, con «Altre AI» e «Più tardi»; non Groq, e non gli accessi a Claude e ChatGPT ({need!r})")
    page.keyboard.press("Escape")

    link(page)
    on(page, "OpenRouter collegato")
    ok(page.url == url, f"collegato con un clic, e l'indirizzo è pulito: {page.url}")
    until(lambda: page.is_visible("#modal #r-go"), "si riparte")
    ok("Collegata. Cominciamo?" in page.inner_text("#modal"), "e si riparte da quello che si voleva fare, senza cercarlo")
    page.go_back(); page.goto(url); ready(page)
    ok("OpenRouter" in used(page), "tornando indietro e riaprendo resta collegato")

    ui.settings(page, "ai")
    page.wait_for_selector("#key-groq", state="attached")
    ok("programma per computer" in page.inner_text("#m-body"), "le Impostazioni dicono in una frase che Claude e ChatGPT in abbonamento si usano nel programma")
    ok(page.get_attribute("#altre-ai", "open") is None and page.query_selector("#altre-ai [data-prov=groq]") and not page.query_selector("#altre-ai [data-prov=openrouter]"), "Groq sta in «Altre AI», chiusa")
    ok(page.query_selector("#ai-pick [data-k=groq]") is None, "e chi non la usa non la vede tra le AI da scegliere")
    page.evaluate("document.querySelectorAll('#m-body details').forEach(d => { d.open = true; })")
    card = page.inner_text("[data-prov=groq]")
    ok("facoltativa" in card.lower() and "Non riesci a entrare?" in card and "signup_blocked" in card and "OpenRouter" in card, f"è facoltativa, e dice che cosa fare se il suo sito non fa entrare: {card[-260:]!r}")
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
    ok(not any("codice-" in r for r in SITE_LOG if not r.startswith("/app/?")), "il codice di OpenRouter non finisce in altre richieste")
    said = call(page, "POST", "/api/segnala", {"text": f"non va, la mia chiave è {GROQ_KEY}", "view": "home", "browser": "x", "errors": [f"errore {OR_KEY}"]})[1]["text"]
    ok(GROQ_KEY not in said and OR_KEY not in said and "gsk_" not in said and "sk-or" not in said, "mai nelle segnalazioni, neanche se la scrive lo studente")
    st = json.dumps(call(page, "GET", "/api/state")) + json.dumps(call(page, "GET", "/api/providers"))
    ok(GROQ_KEY not in st and OR_KEY not in st, "alla pagina arriva solo l'inizio e la fine della chiave")
    heads = {h.strip().lower() for a in groq["asks"] + orr["asks"] for h in a.split(",") if h.strip()}
    ok(heads <= {"authorization", "content-type"}, f"alle AI si chiede il permesso solo per le intestazioni che servono: {sorted(heads)}")
    ok(not bad, f"nessun errore nella pagina {bad}")


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def leads(page) -> str:
    """Un tentativo nuovo, senza lasciare la pagina: l'indirizzo a cui OpenRouter riporterebbe."""
    try:
        urllib.request.build_opener(Stay).open(call(page, "POST", "/api/openrouter/login")[1]["url"])
    except urllib.error.HTTPError as e:
        return e.headers["Location"]


def on(page, what):
    until(lambda: "OpenRouter" in used(page), what)


def off(page):
    """Di nuovo senza AI, sulla stessa pagina."""
    orr["mode"] = "ok"
    call(page, "PUT", "/api/settings", {"openrouterKey": None})
    page.evaluate("VV_SITE.app.ACT.provRefresh()")
    until(lambda: not used(page), "di nuovo senza AI")
    page.keyboard.press("Escape")  # «Collegata. Cominciamo?»
    until(lambda: page.is_visible("#v-home [data-act=first]") and page.is_hidden("#modal"), "si può ricollegare")


def why(page, url, *words, details=""):
    """Il riquadro che spiega: niente «Non è andata», i due modi per rimediare, i dettagli chiusi."""
    until(lambda: page.is_visible("#alert .errbox"), f"si legge perché non si è collegato ({words})")
    text = page.inner_text("#alert")
    ok(all(w in text for w in words) and "Non è andata" not in text, f"lo spiega: {text[:230]!r}")
    ok(page.is_visible("#alert button:has-text('Riprova')") and page.is_visible("#alert button:has-text('Incolla una chiave')"), "  con «Riprova» e «Incolla una chiave»")
    ok("HTTP" not in text and details in page.evaluate("document.querySelector('#alert details')?.textContent || ''"), f"  dettagli tecnici chiusi, con «{details}»")
    ok(page.url == url, f"  e l'indirizzo è pulito: {page.url}")


def back(page, url, bad):
    """Il ritorno da OpenRouter, qualunque cosa il suo sito faccia all'indirizzo: il codice non ci resta mai."""
    page.goto(url)
    ready(page)
    topics(page)
    page.reload(); ready(page)
    for mode, what in (("senza i miei", "toglie i nostri parametri: restano codice e «state»"), ("solo codice", "riporta solo il codice"),
                       ("?code=", "aggiunge il codice con un secondo «?»"), ("gemello", "riporta su localhost")):
        orr["mode"] = mode
        link(page)
        on(page, f"OpenRouter {what}")
        ok(page.url == url, f"OpenRouter {what}: collegato, e l'indirizzo è pulito")
        off(page)

    print("  un ritorno senza tentativo, o di un altro")
    page.goto(url + "?code=inventato&state=" + "a" * 32)
    ready(page)
    why(page, url, "browser")
    good = leads(page)
    page.goto(url + "?code=inventato&state=" + "a" * 32)
    ready(page)
    why(page, url, "browser")
    ok(not used(page), "uno «state» di altri non collega niente")
    page.goto(good)
    on(page, "il ritorno giusto")
    ok(page.url == url, "e non rovina il tentativo vero, che poi si collega")
    off(page)
    good, swaps = leads(page), lambda: sum("auth/keys" in p for p in orr["paths"])  # noqa: E731
    n = swaps()
    page.goto(url + "?code=inventato")
    ready(page)
    why(page, url, "browser")
    ok(swaps() == n and not used(page), "un codice da solo, in una scheda che non è andata da OpenRouter, non si prova nemmeno")
    page.goto(good)
    on(page, "il ritorno giusto")
    ok(page.url == url, "e anche qui il tentativo vero poi si collega")
    off(page)

    print("  lasciato a metà")
    leads(page)
    page.goto(url)
    ready(page)
    until(lambda: "non è finito" in page.inner_text("#note"), "il collegamento a metà si ricorda")
    ok(page.is_hidden("#alert") and "Riprova" in page.inner_text("#note"), f"chi torna senza aver finito lo legge in una riga, senza allarmi: {page.inner_text('#note')!r}")
    ok(not any("codice-" in r for r in SITE_LOG if not r.startswith("/app/?")), "e il codice non finisce in altre richieste")
    ok(not bad, f"nessun errore nella pagina {bad}")


def reasons(page, url, bad):
    """Un collegamento che non riesce: mai silenzio, si legge perché e si rimedia da lì."""
    page.goto(url)
    ready(page)
    topics(page)
    page.reload(); ready(page)
    for mode, words, details in (("rifiuta", "permesso", ""), ("guasto", "problema", "HTTP 500"), ("senza chiave", "chiave", ""), ("codice scaduto", "10 minuti", "Authorization code expired")):
        orr["mode"] = mode
        link(page)
        ok(not used(page), f"{mode}: resta scollegata")
        why(page, url, words, details=details)
        if mode != "codice scaduto":
            page.keyboard.press("Escape")
    n = went()
    orr["mode"] = "ok"
    page.click("#alert button:has-text('Riprova')")
    on(page, "con «Riprova»")
    ok(went() == n + 1, "permesso scaduto: «Riprova» torna da OpenRouter e si collega")
    off(page)

    orr["mode"] = "giù"
    link(page)
    why(page, url, "connessione")
    n = went()
    orr["mode"] = "ok"
    page.click("#alert button:has-text('Riprova')")
    on(page, "con la rete tornata")
    ok(went() == n, "rete caduta sul più bello: il permesso vale ancora, «Riprova» non ripassa da OpenRouter")
    off(page)

    orr["mode"] = "codice scaduto"
    link(page)
    until(lambda: page.is_visible("#alert .errbox"), "non collegato")
    orr["mode"] = "ok"
    page.click("#alert button:has-text('Incolla una chiave')")
    page.fill("#key-openrouter", OR_KEY)
    page.click("#modal [data-act=keySave]")
    on(page, "con la chiave incollata")
    ok(until(lambda: page.is_visible("#r-go"), "la proposta") and not page.locator("#key-openrouter").count(), "«Incolla una chiave» porta alla casella giusta, si collega, e si riparte da quello che si voleva fare")

    said = call(page, "POST", "/api/segnala", {"text": "", "view": "home", "browser": "x", "errors": []})[1]["text"]
    ok("code, state" in said and "HTTP 403" in said and "Authorization code expired" in said, "nella segnalazione ci sono i nomi dei parametri, lo stato e il messaggio")
    ok("codice-" not in said and not any(q[k] in said for q in orr["logins"].values() for k in ("state", "code_challenge")), "mai codici o «state»")
    bad[:] = [b for b in bad if not b.endswith(("status of 403 (Forbidden)", "status of 500 (Internal Server Error)"))]  # Safari scrive anche le risposte dell'OpenRouter finto
    ok(not bad, f"nessun errore nella pagina {bad}")


def exam(page):
    page.click("#v-home [data-act=quick]")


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
    until(lambda: "AI:" in used(page), "un'AI è pronta")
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
    ok("Riprendiamo da dove eravamo?" in page.inner_text("#v-home"), "chiusa e riaperta la pagina, l'interrogazione è ancora lì")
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


def crowded(page, url, bad):
    """I modelli che non usano i testi sono pieni: si sceglie lì, senza perdere niente."""
    more = "Usa anche i modelli che possono usare i tuoi testi per addestrarsi"
    trains = {"google/gemma-4-31b-it:free": "privacy"}  # usa i testi: risponde solo a chi lo permette
    full = lambda: orr.update(calls=[], per={"z-ai/glm-5.3:free": "pieno", **trains})
    chosen = lambda: json.loads(page.evaluate("DB.get('dati', 'settings')")).get("openrouterMore")
    box = lambda: page.inner_text("#ss-full")
    both(page, url)
    call(page, "PUT", "/api/settings", {"groqKey": None})
    page.goto(url); ready(page)
    full()
    exam(page)
    until(lambda: page.is_visible("#ss-full"), "la scelta è dove doveva esserci la domanda", 40)
    ok("Aspetta e riprova" in box() and more in box() and "dati di pazienti" in box() and not chosen() and page.is_hidden("#ss-err"), f"modelli pieni: due strade, e niente si accende da solo: {box()!r}")
    orr["vieta"] = True
    page.click(f"#ss-full button:has-text('{more}')")
    until(lambda: "Manca un passo" in box(), "l'account lo vieta: si spiega il passo sul sito")
    ok(chosen() is True and page.get_attribute("#ss-full a", "href") == "https://openrouter.ai/settings/privacy", "con la pagina giusta")
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(500)
    ok("Manca un passo" in box(), "tornati senza aver fatto niente: il passo resta scritto")
    orr["vieta"] = False
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    said(page, 1, "da sola, tornando dal sito di OpenRouter")
    ok(page.is_hidden("#ss-full") and orr["calls"][-1]["provider"] == {"data_collection": "allow"}, "tornati dal sito riparte da sola")
    call(page, "PUT", "/api/settings", {"openrouterMore": False})
    full()
    answer(page, "La mia risposta mentre è pieno.")
    until(lambda: page.is_visible("#ss-full"), "di nuovo pieno", 40)
    page.click("#ss-full button:has-text('Aspetta e riprova')")
    ok("da solo" in box(), "«Aspetta e riprova»: lo dice")
    page.reload(); ready(page)
    ok("Riprendiamo da dove eravamo?" in page.inner_text("#v-home"), "chiusa la pagina mentre aspetta, l'interrogazione è ancora lì")
    orr["per"] = dict(trains)
    page.click("[data-act=resume]")
    said(page, 2, "dopo la ripresa")
    ok(page.inner_text("#ss-log").count("La mia risposta mentre è pieno.") == 1 and orr["calls"][-1]["provider"] == {"data_collection": "deny"}, "riparte con la risposta già data, e con la privacy di partenza")
    full()
    answer(page)
    until(lambda: page.is_visible("#ss-full"), "pieno al momento di rispondere", 40)
    page.click("#ss-end"); page.click("#a-yes")
    until(lambda: page.inner_text("#ss-state") == "Verbale in preparazione…" or page.is_visible("#ss-full"), "il verbale comincia")
    until(lambda: page.is_visible("#ss-full"), "pieno anche per il verbale", 40)
    orr["per"] = dict(trains)
    page.click("#ss-full button:has-text('Aspetta e riprova')")
    page.click("#ss-full button:has-text('Riprova adesso')")
    until(lambda: page.is_visible("#v-report"), "il verbale", 40)
    ok(page.is_visible("#v-report"), "anche il verbale aspetta e riprova")
    bad[:] = [b for b in bad if not b.endswith("status of 404 (Not Found)")]  # Safari scrive anche le risposte dell'OpenRouter finto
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
    for name, fn in (("chiavi", lambda c, p, b: keys(p, url, b)), ("ritorno", lambda c, p, b: back(p, url, b)), ("motivi", lambda c, p, b: reasons(p, url, b)), ("ripiego", lambda c, p, b: fallback(p, url, b)), ("pieni", lambda c, p, b: crowded(p, url, b)), ("rete", lambda c, p, b: network(c, p, url, b))):
        if part(name):
            attempt(name, lambda: one(fn))  # noqa: B023 - si chiama subito
end()
