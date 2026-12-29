"""Collaudo delle AI gratuite quando i server sono pieni (vv/gratuite.py), con finti locali: nessuna quota consumata.
Passaggio da un modello all'altro con la stessa chiave, pause brevi e giornaliere, testo troppo lungo, risposta interrotta,
collegamento di OpenRouter con un clic, «Prova» con una domanda vera. Uso: python tests/test_rotazione.py"""
import isola  # noqa: F401  (per primo: niente programmi veri nei collaudi)
import base64
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import fake_gemini  # noqa: E402
import fake_openai  # noqa: E402

fake_gemini.MODELS[:] = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.6-flash-001", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest",
                         "gemini-3.8-flash-image", "gemini-4-hydrogen", "gemini-3-flash-preview", "gemini-3.5-flash-lite-preview-09-2026"]
gsrv = ThreadingHTTPServer(("127.0.0.1", 0), fake_gemini.H)
threading.Thread(target=gsrv.serve_forever, daemon=True).start()
G = fake_gemini.STATE
GROQ = ["whisper-large-v3", "openai/gpt-oss-safeguard-20b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b", "openai/gpt-oss-120b", "groq/compound"]
OR = ["openai/gpt-5", "nvidia/nemotron-3-ultra:free", "z-ai/glm-5.3:free", "acme/reranker-1:free", "prime-intellect/intellect-4:free", "qwen/qwen3.8:free",
      "recursive/flint-v1.1:free", "deepseek/deepseek-v4:free"]
gbase, groq = fake_openai.start("gsk_finta_groq", GROQ)
obase, orr = fake_openai.start("sk-or-finta-1234", OR)
os.environ.update({"VIVAVOCE_HOME": tempfile.mkdtemp(prefix="vv-rot-"), "VIVAVOCE_GEMINI_BASE": f"http://127.0.0.1:{gsrv.server_address[1]}",
                   "VIVAVOCE_GROQ_BASE": gbase, "VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_OPENROUTER_SITE": obase.removesuffix("/v1"),
                   "FAKE_CLAUDE_PY": sys.executable})
sys.path.insert(0, str(ROOT))
from vv import attesa, gratuite, server  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = server.serve(app_dir(), 0)
app.router.claude.binary = lambda *a, **k: None  # come su un PC senza Claude Code
threading.Thread(target=httpd.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{app.port}"
R = app.router
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def call(method, path, body=None, raw=None):
    req = urllib.request.Request(B + path, data=raw or (json.dumps(body).encode() if body is not None else None), method=method,
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def ai(tier="quick", text="Iniziamo.", system="Sei il professore che conduce l'esame orale di Fisiologia."):
    """(evento finale, secondi, cambi di AI)"""
    req = urllib.request.Request(B + "/api/ai", data=json.dumps({"system": system, "messages": [{"role": "user", "content": text}], "tier": tier}).encode(),
                                 method="POST", headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=90) as r:
        evs = [json.loads(line[5:]) for line in r if line.startswith(b"data:")]
    return evs[-1], time.time() - t, [e["provider"] for e in evs if e["t"] == "switch"]


def fresh(**st):
    for p in (R.gemini, R.groq, R.openrouter):
        p._rest.clear()
        p._gone.clear()
    R._down.clear()
    G.update(mode="ok", per={}, calls=[])
    for s in (groq, orr):
        s.update(mode="ok", per={}, calls=[])
    call("PUT", "/api/settings", {"geminiKey": None, "groqKey": None, "openrouterKey": None, "provider": "auto", **st})


KEYS = {"geminiKey": fake_gemini.KEY, "groqKey": "gsk_finta_groq", "openrouterKey": "sk-or-finta-1234"}
try:
    print("== ordine dei modelli")
    fresh(**KEYS)
    [attesa.run(p.models()) for p in (R.gemini, R.groq, R.openrouter)]
    q, d = R.gemini.order("quick"), R.gemini.order("default")
    ok(q == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite-preview-09-2026", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3-flash-preview", "gemini-4-hydrogen"],
       f"Gemini, domande: prima i Flash-Lite recenti, un solo nome per modello, niente immagini ({q})")
    ok(d[:3] == ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3-flash-preview"] and "gemini-3.5-flash-lite" in d, f"Gemini, analisi: prima i Flash ({d})")
    ok(R.groq.order("quick") == ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"], f"Groq: {R.groq.order('quick')}")
    o = R.openrouter.order("quick")
    ok(o[:3] == ["z-ai/glm-5.3:free", "deepseek/deepseek-v4:free", "qwen/qwen3.8:free"] and "gpt-5" not in " ".join(o) and "rerank" not in " ".join(o),
       f"OpenRouter: solo modelli gratuiti e adatti ({o})")
    call("PUT", "/api/settings", {"geminiQuickModel": "gemini-3.6-flash"})
    ok(R.gemini.order("quick")[0] == "gemini-3.6-flash", "un modello scelto a mano resta il primo")
    call("PUT", "/api/settings", {"geminiQuickModel": None})

    print("== Gemini pieno: cambia modello, non si ferma")
    fresh(geminiKey=fake_gemini.KEY)
    G["per"] = {"gemini-3.5-flash-lite": "503", "gemini-3.1-flash-lite": "503", "gemini-3.5-flash-lite-preview-09-2026": "404"}
    ev, secs, sw = ai()
    ok(ev["t"] == "done" and ev["provider"] == "gemini" and [c["model"] for c in G["calls"]] == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite-preview-09-2026", "gemini-3.8-flash"],
       f"due modelli sovraccarichi e uno ritirato, risponde il quarto in {secs:.1f} s")
    G["calls"] = []
    ev, _, _ = ai()
    ok([c["model"] for c in G["calls"]] == ["gemini-3.8-flash"], "la domanda dopo parte subito dal modello che ha risposto")
    R.gemini._rest.clear()
    G["per"] = {}; G["calls"] = []
    ai()
    ok(G["calls"][0]["model"] == "gemini-3.5-flash-lite", "passata la pausa torna il preferito")
    fresh(geminiKey=fake_gemini.KEY)
    G["per"] = {"gemini-3.5-flash-lite": "404"}
    ev, _, _ = ai()
    ok(ev["t"] == "done" and "gemini-3.5-flash-lite" not in R.gemini.order("quick"), "un modello ritirato esce dalla fila")
    attesa.run(R.gemini.models(refresh=True))
    ok("gemini-3.5-flash-lite" in R.gemini.order("quick"), "e ci torna quando si rilegge l'elenco")
    fresh(geminiKey=fake_gemini.KEY)
    G["mode"] = "503"
    ev, secs, _ = ai()
    ok(ev["t"] == "error" and "sono pieni (provati 6 modelli)" in ev["message"] and len(G["calls"]) == 12, f"tutti pieni: due giri e spiegazione chiara dopo {secs:.0f} s: {ev['message']} ({len(G['calls'])} richieste)")
    fresh(geminiKey=fake_gemini.KEY)
    G["mode"] = "429"
    ev, secs, _ = ai()
    ok("finite: tornano domani" in ev["message"] and secs < 2 and len(G["calls"]) == 6, f"limite del giorno su tutti: non aspetta ({ev['message']})")
    fresh(geminiKey=fake_gemini.KEY)
    G["mode"] = "minuto"
    threading.Timer(1.5, lambda: G.update(mode="ok")).start()
    ev, secs, _ = ai()
    ok(ev["t"] == "done" and 2 < secs < 6, f"limite al minuto: aspetta la pausa chiesta da Google e risponde ({secs:.1f} s)")

    fresh(geminiKey=fake_gemini.KEY, provider="gemini")
    G["mode"], spend = "minuto", gratuite.Gemini.SPEND
    gratuite.Gemini.SPEND = {"quick": 1, "default": 1}
    ev, secs, _ = ai()
    gratuite.Gemini.SPEND = spend
    ok(ev["t"] == "error" and secs < 1.5, f"se dopo la pausa non c'è più tempo per riprovare, non fa aspettare per niente ({secs:.1f} s)")

    print("== Groq")
    fresh(**KEYS)
    groq["mode"], R.groq._models = "elenco rotto", None
    s, r = call("GET", "/api/providers?refresh=1")
    ok(s == 200 and [p["ready"] for p in r["providers"] if p["name"] in ("groq", "gemini")] == [True, False], f"l'elenco dei modelli di Groq non si legge: le altre AI restano visibili ({s})")
    ev, _, _ = ai()
    ok(ev["t"] == "done" and ev["provider"] == "gemini", f"e la domanda la fa un'altra ({ev.get('message') or ev.get('provider')})")
    fresh(groqKey=KEYS["groqKey"])
    ev, _, _ = ai()
    ok(groq["calls"][-1]["effort"] == "low", "domande: ragionamento breve, risposta veloce")
    groq["per"] = {"openai/gpt-oss-120b": "giorno"}
    ev, _, _ = ai()
    left = R.groq._rest["openai/gpt-oss-120b"] - time.time()
    ok(ev["t"] == "done" and groq["calls"][-1]["model"] == "qwen/qwen3.8-27b" and groq["calls"][-1]["effort"] == "none" and 800 < left < 870,
       f"finiti i token del giorno di un modello: passa a Qwen, il primo torna tra {left / 60:.0f} minuti")
    fresh(groqKey=KEYS["groqKey"])
    groq["mode"] = "giorno"
    ev, _, _ = ai()
    ok("riprova tra 14 minuti" in ev["message"], f"tutti finiti: quando riprovare ({ev['message']})")
    fresh(groqKey=KEYS["groqKey"])
    groq["mode"] = "minuto"
    threading.Timer(1.5, lambda: groq.update(mode="ok")).start()
    ev, secs, _ = ai()
    ok(ev["t"] == "done" and secs < 6, f"troppi token in un minuto: pausa breve e risponde ({secs:.1f} s)")
    fresh(groqKey=KEYS["groqKey"])
    groq["per"] = {"openai/gpt-oss-120b": "nojson"}
    ev, _, _ = ai()
    ok(ev["t"] == "done" and len(groq["calls"]) == 2 and groq["calls"][1]["effort"] is None, "un'opzione non accettata: riprova senza")
    fresh(groqKey=KEYS["groqKey"])
    groq["per"] = {"openai/gpt-oss-120b": "a metà"}
    ev, _, _ = ai()
    ok(ev["t"] == "done" and ev["text"].count("DOCENTE:") == 1 and groq["calls"][-1]["model"] == "qwen/qwen3.8-27b", "risposta interrotta a metà: la rifà un altro modello, da capo")
    fresh(groqKey=KEYS["groqKey"])
    groq["per"] = {"openai/gpt-oss-120b": "pensa"}
    ev, _, _ = ai()
    ok(ev["text"].startswith("DOCENTE:"), "il ragionamento non finisce nella risposta")
    ev, _, _ = ai(text="x" * 22000)
    ok(ev["code"] == "too_large" and groq["calls"][-1]["chars"] < 22000, "testo troppo lungo: lo dice subito, senza chiamare Groq")

    print("== più AI collegate")
    fresh(**KEYS)
    ev, _, sw = ai()
    ok(ev["provider"] == "groq" and not sw, "domande: risponde Groq, il più veloce")
    ev, _, sw = ai("default")
    ok(ev["provider"] == "gemini" and not sw, "analisi e voto: Gemini, che legge testi lunghi e immagini")
    G["mode"] = "503"; G["calls"] = []
    ev, secs, sw = ai("default")
    ok(ev["provider"] == "groq" and sw == ["groq"] and secs < 2 and len(G["calls"]) == 6, f"Gemini pieno: un giro solo e passa a Groq ({secs:.1f} s)")
    G["calls"] = []
    ev, _, sw = ai("default")
    ok(ev["provider"] == "groq" and not sw and not G["calls"], "la volta dopo non perde tempo con Gemini")
    fresh(**KEYS)
    groq["mode"], orr["mode"], G["mode"] = "minuto", "503", "429"
    threading.Timer(1, lambda: groq.update(mode="ok")).start()
    ev, secs, _ = ai()
    ok(ev["t"] == "done" and ev["provider"] == "groq" and secs < 8, f"nessuna libera: aspetta quella che si libera prima ({secs:.1f} s)")
    fresh(**KEYS)
    orr["mode"] = "conto"; groq["mode"] = "giorno"; G["mode"] = "429"
    ev, secs, _ = ai()
    ok(ev["t"] == "error" and "Gemini sono finite" in ev["message"] and len(orr["calls"]) == 1 and secs < 3, f"tutte finite per oggi: una riga chiara ({ev['message']})")
    fresh(**KEYS, provider="gemini")
    G["mode"] = "503"
    ev, _, sw = ai()
    ok(ev["t"] == "done" and ev["provider"] == "groq" and sw == ["groq"], "Gemini scelto a mano ma pieno: continua Groq, e lo dice")
    G["mode"] = "ok"; R._down.clear()
    ev, _, sw = ai()
    ok(ev["provider"] == "gemini" and not sw, "appena Gemini si libera torna lui")
    fresh(**KEYS, provider="gemini")
    G["mode"] = groq["mode"] = "429"; orr["mode"] = "conto"
    ev, _, sw = ai()
    ok(ev["t"] == "error" and "Gemini" in ev["message"] and sw == ["groq", "openrouter"], f"nessuna risponde: il motivo è quello dell'AI scelta ({ev['message']})")

    print("== OpenRouter")
    fresh(openrouterKey=KEYS["openrouterKey"])
    orr["per"] = {"z-ai/glm-5.3:free": "429"}
    ev, _, _ = ai()
    c = orr["calls"][-1]
    ok(ev["t"] == "done" and len(orr["calls"]) == 1 and c["models"][0] == "z-ai/glm-5.3:free" and c["provider"]["data_collection"] == "deny" and R.openrouter.last == "deepseek/deepseek-v4:free",
       f"tre modelli in una richiesta sola: risponde {R.openrouter.last}")
    fresh()
    s, r = call("POST", "/api/openrouter/login")
    u = urllib.parse.urlparse(r["url"]); qs = dict(urllib.parse.parse_qsl(u.query))
    ok(qs["callback_url"] == f"http://localhost:{app.port}/openrouter/ritorno/{qs['state']}" and qs["code_challenge_method"] == "S256", "un clic: pagina di OpenRouter con PKCE")
    st = next(p for p in call("GET", "/api/providers?refresh=1")[1]["providers"] if p["name"] == "openrouter")
    ok(st["login"] == "waiting" and not st["ready"], "in attesa dell'accesso")
    ok(urllib.request.urlopen(r["url"]).url.endswith("/openrouter/fatto"), "lo studente autorizza: torna su una pagina senza il codice")
    st = next(p for p in call("GET", "/api/providers?refresh=1")[1]["providers"] if p["name"] == "openrouter")
    ok(st["ready"] and st["login"] == "", f"collegato: {st['detail']}")
    ok("sk-or-finta" not in json.dumps(call("GET", "/api/state")[1]), "la chiave non torna alla pagina")
    ok(ai()[0]["provider"] == "openrouter", "e risponde")

    def back(path):
        """Dove porta un ritorno (fatto o no) e che cosa legge lo studente in quella pagina."""
        with urllib.request.urlopen(B + "/openrouter/ritorno/" + path) as r:
            return r.url.rsplit("/", 1)[1], r.read().decode()

    def card():
        return next(p for p in call("GET", "/api/providers")[1]["providers"] if p["name"] == "openrouter")

    def begin():
        """Un tentativo nuovo: il suo «state» e un codice che OpenRouter accetterebbe."""
        call("PUT", "/api/settings", {"openrouterKey": None})
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(call("POST", "/api/openrouter/login")[1]["url"]).query))
        orr["logins"]["buono"] = q
        return q["state"]
    ok(back(f"{qs['state']}?code=altro")[0] == "no", "lo stesso ritorno non vale due volte")
    ok(back("a" * 32 + "?code=x")[0] == "no" and app.store.settings["openrouterKey"] == "sk-or-finta-1234", "un ritorno inventato non cambia la chiave")
    for path, what in (("{0}?code=buono", "«state» nel percorso"), ("?code=buono&state={0}", "«state» tra i parametri"), ("{0}?state={0}&code=buono", "tutti e due")):
        ok(back(path.format(begin()))[0] == "fatto" and card()["ready"], f"ritorno con {what}: collegato")
    state = begin()
    page = back(f"{state}?code=falso")
    ok(page[0] == "no" and "OpenRouter non ha accettato" in page[1], "codice falso: la pagina dice perché")
    st = card()
    ok(not st["ready"] and "non ha accettato" in st["loginError"] and st["loginCode"] == "refused" and "openrouterKey" not in app.store.settings, f"e lo dice anche l'app: {st['loginError']}")
    ok(st["loginDetail"] == "127.0.0.1, HTTP 403: Invalid code or code_verifier", f"con i dettagli tecnici: {st['loginDetail']}")
    state = begin()
    for path in ("b" * 32 + "?code=buono", "?code=buono", "?error=access_denied"):  # qui lo «state» sta nell'indirizzo: torna sempre
        ok(back(path)[0] == "no" and card()["login"] == "waiting", f"un ritorno che non è di questo tentativo non lo tocca ({path[-24:]})")
    try:
        hidden = urllib.request.urlopen(urllib.request.Request(B + "/openrouter/ritorno/?code=buono", headers={"Sec-Fetch-Dest": "image"})).status
    except urllib.error.HTTPError as e:
        hidden = e.code
    ok(hidden == 403 and card()["login"] == "waiting", "un'altra pagina non può fare il ritorno di nascosto, per esempio con un'immagine")
    half, app.router.openrouter._try = app.router.openrouter._try, None  # mentre il codice si scambia con la chiave il tentativo è già usato
    ok(card()["login"] == "waiting", "chi guarda proprio mentre arriva la chiave vede ancora l'attesa")
    app.router.openrouter._try = half
    ok(back(f"{state}?error=access_denied")[0] == "no" and card()["loginCode"] == "denied", f"permesso negato (OpenRouter lo dice senza ripetere lo «state»): {card()['loginError']}")
    state = begin()
    orr["mode"] = "giù"
    ok(back(f"{state}?code=buono")[0] == "no" and card()["loginCode"] == "offline", f"rete caduta durante lo scambio: {card()['loginError']}")
    orr["mode"] = "ok"
    ok(call("POST", "/api/openrouter/back", {"again": True})[1] == {"ready": True} and card()["ready"], "tornata la rete, «Riprova» riusa lo stesso permesso")
    state = begin()
    no, yes = call("POST", "/api/openrouter/back", {"code": "falso"}), call("POST", "/api/openrouter/back", {"state": state, "code": "buono"})
    ok(no[1].get("ready") is not True and yes[1] == {"ready": True}, f"nel sito un codice senza «state», rifiutato, non consuma il tentativo: il ritorno vero si collega ({no[0]}, {yes})")
    state = begin()
    app.router.openrouter._try["at"] -= 700
    ok(back(f"{state}?code=buono")[0] == "no" and "10 minuti" in card()["loginError"], f"troppo tardi: {card()['loginError']}")
    state = begin()
    back(f"?code=segreto-1234567890&state={state}&%3Cb%3E=1&code_challenge=1")
    from vv import segnala
    told = " ".join(segnala._last)
    ok("ritorno da OpenRouter: code, state" in told and "HTTP 403" in told and "segreto" not in told and "<b>" not in told and state not in told, f"nella segnalazione solo nomi, stato e messaggio: {segnala._last[-1]}")
    call("PUT", "/api/settings", {"openrouterKey": None})

    print("== i grafici: OpenRouter li guarda con chi li legge, gli altri lo sanno")
    SEES = {"architecture": {"input_modalities": ["text", "image"]}}
    orr["meta"] = {"google/gemma-4-31b-it:free": SEES, "google/gemma-4-26b-a4b-it:free": SEES}
    OR.extend(orr["meta"])
    fresh(openrouterKey=KEYS["openrouterKey"], groqKey=KEYS["groqKey"])
    call("POST", "/api/providers/test/openrouter")  # si rilegge l'elenco dei modelli
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
    (app.root / "figure" / "m-x-0.png").write_bytes(png)
    call("PUT", "/api/doc/figures/fig1", {"id": "fig1", "file": "m-x-0.png", "materialId": "m-x", "subjectId": "s", "page": 1})

    def look(tier="default", system="Spieghi il grafico."):
        req = urllib.request.Request(B + "/api/ai", data=json.dumps({"system": system, "messages": [{"role": "user", "content": "Che cosa mostra?"}], "tier": tier, "figures": ["fig1"]}).encode(),
                                     method="POST", headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=90) as r:
            return [json.loads(line[5:]) for line in r if line.startswith(b"data:")][-1]
    ev, c = look(), orr["calls"]
    ok(ev["t"] == "done" and len(c) == 1 and c[0]["images"] == 1 and all("gemma" in m for m in c[0]["models"]), f"con un grafico si chiede solo a chi lo vede, e il grafico parte: {c[0]['models']} {ev.get('message', '')}")
    ok("non puoi vederl" not in c[0]["text"] and not groq["calls"], "e Groq, che non vede, viene dopo")
    fresh(openrouterKey=KEYS["openrouterKey"])
    orr["per"] = {"google/gemma-4-31b-it:free": "pieno", "google/gemma-4-26b-a4b-it:free": "pieno"}
    ev, c = look(), orr["calls"]
    ok(ev["t"] == "done" and c[-1]["images"] == 0 and "non puoi vederl" in c[-1]["text"], f"chi vede è pieno: risponde un altro, che sa di non avere il grafico ({len(c)} richieste)")
    ok(not R.openrouter._gone, "nessun modello viene escluso per questo")
    fresh(groqKey=KEYS["groqKey"])
    ev, c = look(), groq["calls"]
    ok(ev["t"] == "done" and c[0]["images"] == 0 and "non puoi vederl" in c[0]["text"], "Groq da solo: lavora sul testo e sa di non vedere")
    photo = lambda: call("POST", "/api/real/file?subject=s1&name=foto.png", None, raw=png)
    call("PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Microbiologia", "notes": "", "style": "equilibrato", "at": 1})
    s, r = photo()
    ok(s == 400 and "OpenRouter" in r["error"] and not c[1:], f"una foto di domande con il solo Groq: lo spiega, senza inventare ({r.get('error')})")
    fresh(openrouterKey=KEYS["openrouterKey"], groqKey=KEYS["groqKey"])
    s, r = photo()
    ok(s == 200 and r["via"] == "immagine" and orr["calls"][0]["images"] == 1, f"con OpenRouter si legge davvero ({r.get('error', 'letta')})")
    fresh(openrouterKey=KEYS["openrouterKey"], groqKey=KEYS["groqKey"])
    orr["per"] = {"google/gemma-4-31b-it:free": "pieno", "google/gemma-4-26b-a4b-it:free": "pieno"}
    s, r = photo()
    ok(s != 200 and all(c["images"] for c in orr["calls"]) and not groq["calls"], f"se chi vede è pieno non risponde chi non vede: {r.get('error')}")
    orr["meta"] = {}
    del OR[-2:]

    print("== «Prova»: una domanda vera")
    fresh(**KEYS)
    r = call("POST", "/api/providers/ask/groq")[1]
    ok(r["answered"] and "Ha risposto in" in r["detail"] and "gpt-oss-120b" in r["detail"], f"Groq: {r['detail']}")
    G["mode"] = "503"
    gratuite.Gemini.PATIENCE = {"quick": 0, "default": 0}
    r = call("POST", "/api/providers/ask/gemini")[1]
    ok(r["ready"] and not r["answered"] and "pieni" in r["detail"], f"Gemini: chiave valida ma server pieni ({r['detail']})")
    ok(call("POST", "/api/providers/ask/altro")[0] == 404, "un'AI inventata no")
    r = call("POST", "/api/providers/ask/chatgpt")[1]
    ok(not r["ready"], "ChatGPT non collegato: lo dice")

    print("== il telefono (o il computer) si addormenta a metà risposta")
    fresh(openrouterKey=KEYS["openrouterKey"])
    get, naps, attesa.ASLEEP = attesa.Lines._get, [2], 0.3

    async def dozing(self):
        if naps[0]:
            naps[0] -= 1
            time.sleep(0.5)  # l'orologio salta avanti e la rete non dà più niente
            raise OSError("collegamento perso")
        return await get(self)
    attesa.Lines._get = dozing
    ev, _, sw = ai()
    attesa.Lines._get, attesa.ASLEEP = get, 20
    asked = [c["models"] for c in orr["calls"]]
    ok(ev["t"] == "done" and len(asked) == 3 and asked[0] == asked[1] == asked[2] and not sw, f"la stessa domanda, da capo, agli stessi modelli ({len(asked)} richieste, {ev.get('message') or 'risposta arrivata'})")
    ok(not R.openrouter._rest and not R._down, "nessuna AI perde il posto: non è colpa sua")

    print("== analisi con Groq soltanto")
    fresh(groqKey=KEYS["groqKey"])
    call("PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Microbiologia", "notes": "", "style": "equilibrato", "at": 1})
    for k in range(120):
        call("PUT", f"/api/doc/topics/t{k}", {"id": f"t{k}", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": f"Argomento già presente numero {k} sulla fisiologia renale",
             "summary": "", "points": ["x"], "questions": [], "links": [], "figures": [], "gaps": [], "hist": [], "at": k})
    text = "\n\n".join(f"§T Batterio numero {i} :: struttura {i}; tossina {i}; clinica {i}\n" + f"Il batterio {i} si trasmette per via aerea. " * 30 for i in range(40))
    s, r = call("POST", "/api/paste", {"subject": "s1", "name": "Dispensa lunga", "text": text})
    j = call("POST", f"/api/materials/{r['material']['id']}/analyze")[1]["job"]
    for _ in range(200):
        time.sleep(0.2)
        jj = call("GET", f"/api/jobs/{j}")[1]
        if jj["status"] != "running":
            break
    titles = {t["title"] for t in app.store.all("topics")}
    ok(jj["status"] == "done" and all(f"Batterio numero {i}" in titles for i in range(40)), f"una dispensa di {len(text)} caratteri: {jj['status']} {jj.get('error') or ''}, 40 argomenti su 40")
    ok(max(c["chars"] for c in groq["calls"]) <= gratuite.Groq.MAX_CHARS, f"ogni richiesta sta nel limite gratuito ({max(c['chars'] for c in groq['calls'])} caratteri, {len(groq['calls'])} richieste)")
finally:
    httpd.shutdown()
print("RESULT:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
