"""Collaudo della forma delle risposte e dei tempi massimi (Shape in vv/ai.py, vv/gratuite.py), con un OpenRouter finto che si comporta
come i modelli gratuiti veri: ragiona al posto di rispondere, resta muto, non ha fornitori che rispettano la privacy.
Allo studente non deve mai arrivare un ragionamento, e l'attesa deve sempre finire. Uso: python tests/test_formato.py"""
import isola  # noqa: F401  (per primo: niente programmi veri nei collaudi)
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import fake_openai  # noqa: E402

M = ["z-ai/glm-5.3:free", "deepseek/deepseek-v4:free", "prime-intellect/intellect-4:free", "particle-ai/particle-1:free", "google/gemma-4-31b-it:free",
     "recursive/flint-v1.1:free", "~z-ai/glm-latest:free", "liquid/lfm-3-1.7b:free", "google/gemma-4-26b-a4b-it:free", "nvidia/nemotron-3.5-super-vl:free"]
obase, orr = fake_openai.start("sk-or-finta-1234", M)
gbase, groq = fake_openai.start("gsk_finta_groq", ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"])
GLM, DS, INT, PAR, G31, _, _, _, G26, NEM = M
BY = {"glm": GLM, "ds": DS, "g31": G31, "g26": G26, "int": INT, "par": PAR, "nem": NEM}
FORCED, OFF = {"mandatory": True, "supported_efforts": ["max", "high", "low"]}, {"mandatory": False, "default_enabled": False}
orr["meta"] = {m: {"reasoning": r} for m, r in {GLM: FORCED, INT: FORCED, PAR: {"mandatory": False, "default_enabled": True}, G31: OFF, G26: OFF, NEM: {"mandatory": False},
                                                "recursive/flint-v1.1:free": {"mandatory": True}}.items()}
os.environ.update({"VIVAVOCE_HOME": tempfile.mkdtemp(prefix="vv-forma-"), "VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_GROQ_BASE": gbase, "VIVAVOCE_GEMINI_BASE": "http://127.0.0.1:9"})
sys.path.insert(0, str(ROOT))
from vv import ai as vai  # noqa: E402
from vv import attesa, gratuite, server  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = server.serve(app_dir(), 0)
app.router.claude.binary = lambda *a, **k: None  # come su un PC senza Claude Code
threading.Thread(target=httpd.serve_forever, daemon=True).start()
R, OR = app.router, app.router.openrouter
gratuite.FreeAI.SILENCE = {"quick": 1.5, "default": 2.5}  # i tempi veri, in piccolo
gratuite.FreeAI.TOTAL = {"quick": 4, "default": 6}
gratuite.FreeAI.SPEND = {"quick": 6, "default": 9}
FAILS = []
G = fake_openai.GREZZO


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def put(**st):
    app.store.update_settings(st)


SYS = "Sei il professore che conduce l'esame orale di Fisiologia.\n\nADESSO\nL'interrogazione comincia ora. PRIMA DOMANDA PRINCIPALE, numero 1 di 3: Domanda: «Le fasi del ciclo cardiaco?»."


def ask(system=SYS, text="Iniziamo.", **kw):
    """(evento finale, testi mostrati mentre arriva, cambi di AI, secondi)"""
    body = {"system": system, "messages": [{"role": "user", "content": text}], "tier": "quick", "turn": "json" not in kw, **kw}
    req = urllib.request.Request(f"http://127.0.0.1:{app.port}/api/ai", data=json.dumps(body).encode(), method="POST",
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=60) as r:
        evs = [json.loads(line[5:]) for line in r if line.startswith(b"data:")]
    return evs[-1], [e["text"] for e in evs if e["t"] == "text"], [e for e in evs if e["t"] == "switch"], time.time() - t


def fresh(**per):
    for p in (OR, R.groq):
        p._rest.clear()
        p._gone.clear()
    R._down.clear()
    for s in (orr, groq):
        s.update(mode="ok", calls=[], per={}, left=0, vieta=False, keys=0)
    orr["per"] = {BY[k]: v for k, v in {"nem": "privacy", **per}.items()}  # come quelli veri di Nvidia: usano i testi per addestrare


def http(method, path, body=None):
    """La rotta vera, come la chiama la pagina: (codice, risposta)"""
    req = urllib.request.Request(f"http://127.0.0.1:{app.port}{path}", data=None if body is None else json.dumps(body).encode(), method=method,
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def card():
    return next(p for p in http("GET", "/api/providers?refresh=1")[1]["providers"] if p["name"] == "openrouter")


def clean(ev, shown):
    return ev["t"] == "done" and ev["text"].startswith("DOCENTE: Domanda 1: Le fasi del ciclo cardiaco?") and not any("RAGIONAMENTO" in x for x in [*shown, ev["text"]])


try:
    put(openrouterKey="sk-or-finta-1234", provider="openrouter")
    print("== quali modelli")
    fresh()
    attesa.run(OR.models())
    names = OR.order("quick")
    ok(names == [G31, G26, DS, GLM, INT, PAR, NEM], f"battute: prima chi risponde subito; via chi ragiona per minuti, i doppioni «~» e i modelli piccolissimi ({names})")
    ok(OR.order("default")[:3] == [GLM, G31, G26], "analisi e voto: prima il più bravo")
    ev, shown, _, _ = ask()
    c = orr["calls"][-1]
    ok(clean(ev, shown) and c["reasoning"] == {"enabled": False, "exclude": True} and c["models"] == names[:3] and c["provider"] == {"data_collection": "deny"},
       "una battuta: tre modelli in una richiesta, senza ragionamento")
    ask(tier="default")
    c = orr["calls"][-1]
    ok(c["reasoning"] == {"effort": "low", "exclude": True} and c["models"] == [GLM, G31, G26], "analisi e voto: un ragionamento breve, mai nella risposta")
    fresh(g31="pieno", g26="pieno", ds="pieno")
    ev, shown, _, secs = ask()
    c = orr["calls"][-1]
    ok(clean(ev, shown) and len(orr["calls"]) == 2 and c["models"] == [GLM, INT] and c["reasoning"] == {"effort": "low", "exclude": True} and secs < 1,
       "server pieni: subito gli altri; chi ragiona per forza ragiona poco")

    print("== il ragionamento non arriva mai allo studente")
    for mode, n in (("ragiona", 1), ("solo chiusura", 1), ("premessa", 1), ("pensa", 1), ("grezzo", 2)):
        fresh()
        orr["mode"] = mode
        ev, shown, _, _ = ask()
        ok(clean(ev, shown) and len(orr["calls"]) == n, f"«{mode}»: solo la battuta del docente, in {n} richiest{'a' if n == 1 else 'e'}")
    ok("[Attenzione:" in orr["calls"][1]["text"] and "[Attenzione:" not in orr["calls"][0]["text"], "formato mancante: lo richiede una volta, con un richiamo")
    fresh(g31="sempre grezzo")
    ev, shown, sw, _ = ask()
    ok(clean(ev, shown) and OR.last == G26 and orr["calls"][2]["models"][0] == G26 and not sw,
       "sbaglia ancora: passa al modello dopo, senza saltare gli altri del gruppo")
    fresh()
    orr["mode"] = "sempre grezzo"
    ev, shown, _, _ = ask()
    ok(ev["t"] == "error" and ev["code"] == "invalid_json" and not shown, f"tutti sbagliano: un errore chiaro, mai il testo grezzo ({ev.get('message')})")

    print("== opzioni, privacy, limiti")
    fresh()
    orr["mode"] = "nojson"
    ev, shown, _, _ = ask()
    ok(clean(ev, shown) and orr["calls"][0]["reasoning"] and not orr["calls"][1]["reasoning"], "opzione del ragionamento rifiutata (400): riprova senza")
    fresh(g31="privacy", g26="privacy", ds="privacy")
    ev, shown, _, secs = ask()
    ok(clean(ev, shown) and len(orr["calls"]) == 2 and secs < 1, f"nessun fornitore rispetta la privacy (404): subito gli altri modelli ({secs:.1f} s)")
    orr["calls"].clear()
    ask()
    ok(len(orr["calls"]) == 1 and orr["calls"][0]["models"] == [GLM, INT], "e la domanda dopo non li riprova")
    fresh()
    orr["mode"] = "privacy"
    ev, _, _, _ = ask()
    ok("privacy" in ev["message"] and ev["offer"] == "more", f"se vale per tutti lo dice, e la pagina può proporre gli altri modelli ({ev['message']})")
    fresh()
    orr["mode"] = "pieno"
    ev, _, _, secs = ask()
    ok("sono pieni" in ev["message"] and secs < 4, f"tutti pieni: aspetta un attimo, riprova e poi lo dice ({ev['message']} {secs:.1f} s)")
    ok(ev["offer"] == "more", "  e la pagina può proporre gli altri modelli")
    fresh()
    orr["mode"] = "conto"
    ok(ask()[0]["offer"] == "", "finite le domande di oggi: altri modelli non servirebbero, e non si propongono")
    put(groqKey="gsk_finta_groq", provider="groq")
    fresh()
    groq["mode"], orr["mode"] = "giorno", "pieno"
    ev = ask()[0]
    ok("Groq" in ev["message"] and ev["offer"] == "more", f"con un'altra AI scelta, se anche OpenRouter è pieno si può proporre ({ev['message']})")
    put(groqKey=None, provider="openrouter")
    fresh(g31="vuota")
    ev, shown, _, _ = ask()
    ok(clean(ev, shown) and OR.last == G26, "risposta vuota: la rifà un altro modello")
    fresh()
    orr["mode"] = "al minuto"
    threading.Timer(1, lambda: orr.update(mode="ok")).start()
    ev, shown, _, secs = ask()
    ok(clean(ev, shown) and 1.5 < secs < 5 and len(orr["calls"]) == 2, f"venti richieste al minuto: aspetta quanto chiede OpenRouter e risponde ({secs:.1f} s)")
    ok(0 < OR.day_left() <= 86460 and (time.time() + OR.day_left() - 59) % 86400 < 2, "il giorno di OpenRouter ricomincia a mezzanotte UTC")

    print("== «Più modelli gratuiti»")
    full = {k: "pieno" for k in ("g31", "g26", "ds", "glm", "int", "par")}
    fresh(**full)
    ev, _, _, _ = ask()
    ok(ev["t"] == "error" and {c["provider"]["data_collection"] for c in orr["calls"]} == {"deny"} and NEM in OR._gone, "spento: chi usa i testi per addestrare non risponde mai, nemmeno se gli altri sono pieni")
    c = card()
    ok(c["more"] is False and c["blocked"] is False and orr["keys"] == 0, "spento: la scheda lo dice e non chiede niente sull'account")
    ok(http("PUT", "/api/settings", {"openrouterMore": "true"})[0] == 400 and "openrouterMore" not in app.store.data["settings"], "la rotta accetta solo acceso o spento")
    put(openrouterMore="true")
    ok(OR.extra([G31], "quick")["provider"] == {"data_collection": "deny"}, "un valore strano nel file dei dati vale spento")
    put(openrouterMore=None)
    fresh(**full)
    ask()  # rifiutato e messo da parte
    ok(NEM in OR._gone and http("PUT", "/api/settings", {"openrouterMore": True})[1]["settings"]["openrouterMore"] is True, "acceso dalla pagina")
    orr["calls"].clear()
    ev, shown, _, secs = ask()
    ok(clean(ev, shown) and OR.last == NEM and [c["provider"]["data_collection"] for c in orr["calls"]] == ["allow"] and secs < 1 and "offer" not in ev, f"acceso: il modello che prima era escluso risponde al primo giro ({OR.last}, {secs:.1f} s)")
    ev, shown, _, _ = ask(tier="default")
    ok(clean(ev, shown) and OR.last == NEM and len(orr["calls"]) == 2, "anche per analisi e voto")
    fresh()
    ask()
    ok(OR.last == G31 and orr["calls"][0]["models"] == [G31, G26, NEM], "se c'è posto risponde ancora il primo della fila; quello di Nvidia è già pronto nella stessa richiesta")
    OR._rest[NEM] = time.time() + 600
    ok(OR.group(OR.order("quick"), "quick") == [G31, G26, DS], "un modello di Nvidia appena rimasto muto cede il posto")
    c = card()
    ok(c["more"] is True and c["blocked"] is False and orr["keys"] >= 1, "acceso: la scheda guarda se l'account lo permette")
    fresh(**full)
    orr["vieta"] = True
    ok(card()["blocked"] is True, "l'account su OpenRouter lo vieta: la scheda lo sa subito")
    ev, _, _, _ = ask()
    ok(orr["calls"][0]["models"] == [G31, G26, DS], "e il posto nella prima richiesta torna a chi può rispondere")
    ok(ev["offer"] == "site", "la scelta è fatta ma manca il permesso sul sito: la pagina guida quel passo")
    ok(ev["t"] == "error" and "account OpenRouter" in OR.error(404, '{"error": {"message": "No endpoints found matching your data policy (Free model training)."}}').message, "e il motivo è l'account, non la scelta nell'app")
    orr["vieta"] = None
    ok(card()["blocked"] is False, "se OpenRouter non lo dice, nessun avviso")
    orr["vieta"] = False
    ok(card()["blocked"] is False and clean(*ask()[:2]) and OR.last == NEM, "permesso sul sito e «Ricontrolla»: ora risponde")
    http("PUT", "/api/settings", {"openrouterMore": False})
    orr["calls"].clear()
    ev, _, _, _ = ask()
    ok(ev["t"] == "error" and {c["provider"]["data_collection"] for c in orr["calls"]} == {"deny"}, "rispento: dalla domanda dopo tornano solo i fornitori che non si addestrano")
    http("PUT", "/api/settings", {"openrouterMore": True})
    orr["vieta"] = True
    was = card()["blocked"]
    orr["mode"] = "elenco rotto"
    http("PUT", "/api/settings", {"openrouterMore": False})
    ok(was is True and card()["blocked"] is False, "spento mentre l'elenco non si legge: niente più avviso sul sito")
    fresh()
    http("PUT", "/api/settings", {"openrouterMore": True})
    http("PUT", "/api/settings", {"openrouterKey": None})
    ok("openrouterMore" not in app.store.data["settings"] and card()["more"] is False, "«Scollega» rimette la scelta di partenza, anche per un altro account")
    http("PUT", "/api/settings", {"openrouterKey": "sk-or-finta-1234"})

    print("== mai attese infinite")
    for mode in ("commenti", "ragiona sempre"):
        fresh(g31=mode)
        ev, shown, _, secs = ask()
        ok(clean(ev, shown) and 1.4 < secs < 4 and OR.last == G26, f"«{mode}»: dopo il tempo massimo risponde un altro modello ({secs:.1f} s)")
        orr["calls"].clear()
        ask()
        ok(orr["calls"][0]["models"][0] == G26, "e la domanda dopo non ricomincia da quello lento")
    time.sleep(0.5)
    ok(orr["left"] >= 1, "il collegamento abbandonato si chiude")
    fresh()
    orr["mode"] = "commenti"
    ev, _, _, secs = ask()
    ok(ev["code"] == "timeout" and secs < 9, f"tutti muti: un errore chiaro in {secs:.1f} s ({ev['message']})")
    put(groqKey="gsk_finta_groq")
    fresh()
    orr["mode"] = "commenti"
    ev, shown, sw, secs = ask()
    ok(clean(ev, shown) and ev["provider"] == "groq" and [e["provider"] for e in sw] == ["groq"] and "OpenRouter non risponde in tempo" in sw[0]["why"], f"con Groq collegata si continua con lei, e si dice perché ({sw[0]['why'] if sw else ''} {secs:.1f} s)")
    orr["calls"].clear()
    ev, _, sw, secs = ask()
    ok(ev["provider"] == "groq" and not orr["calls"] and secs < 1.5, "e la domanda dopo non aspetta di nuovo OpenRouter")
    orr["mode"] = "ok"
    app.router.wake("openrouter")
    ok(ask()[0]["provider"] == "openrouter", "scelta a mano, si prova subito")
    fresh()
    orr["mode"] = "commenti"
    old = threading.Thread(target=ask)  # una domanda abbandonata, ancora in viaggio quando lo studente sceglie di nuovo OpenRouter
    old.start()
    time.sleep(0.5)
    http("PUT", "/api/settings", {"provider": "openrouter"})
    old.join()
    orr["mode"] = "ok"
    ok(ask()[0]["provider"] == "openrouter", "una domanda di prima, che scade dopo la scelta, non la annulla")
    stop = threading.Event()
    fresh()
    orr["mode"] = "commenti"
    threading.Timer(0.5, stop.set).start()
    t = time.time()
    try:
        attesa.run(OR.complete("s", [{"role": "user", "content": "x"}], tier="quick", cancel=stop))
        ok(False, "annullata")
    except vai.AIError as e:
        ok(e.code == "cancelled" and time.time() - t < 1.2, "«Annulla» vale subito, anche se l'AI è muta")

    print("== le altre richieste: raggruppamento, JSON")
    put(groqKey=None)
    grp = dict(system="Organizzi le schede di un corso di Medicina in argomenti. Rispondi solo con il JSON.", text="SCHEDE DA SISTEMARE:\n[S1] Shigella\n[S2] Candida", json=True)
    for mode in ("ok", "ragiona", "solo chiusura", "grezzo"):
        fresh()
        orr["mode"] = mode
        ev, _, _, _ = ask(**grp)
        ok(ev["t"] == "done" and len(vai.parse_json(ev["text"])["argomenti"]) == 2, f"raggruppamento, «{mode}»: JSON leggibile")

    print("== Claude con la chiave a consumo")
    put(groqKey="gsk_finta_groq")
    fresh()
    R.claude.binary, R.claude.status, R.claude.billing = lambda *a, **k: "claude", lambda *a, **k: {"ready": True, "name": "claude"}, lambda: "chiave"
    ok([p.name for p in R.chain(tier="quick")] == ["openrouter", "groq"], "non si passa da soli a Claude se si paga a consumo")
    R.claude.billing = lambda: "chiedi"
    ok([p.name for p in R.chain(tier="quick")] == ["openrouter", "groq"], "né se lo studente non ha ancora scelto tra piano e chiave: la domanda bloccherebbe tutto")
    put(provider="auto")
    ok(R.pick().name == "claude", "in automatico invece vale la scelta fatta per Claude")
    put(provider="openrouter")
    R.claude.billing = lambda: "piano"
    ok([p.name for p in R.chain(tier="quick")] == ["openrouter", "claude", "groq"], "con il piano sì")

    R.claude.billing = lambda: "piano"
    said, key = [], R.openrouter.key
    R.openrouter.key = lambda: ""
    R.claude.complete = lambda **k: "DOCENTE: Bene.\n<<<JSON>>>\n" + '{"valuta": null, "azione": "apertura"}'
    who = attesa.run(R.complete(on_switch=lambda p, e: said.append((p.name, e.message)), system="s", messages=[{"role": "user", "content": "x"}], tier="quick", shape=vai.TURN))[1]
    ok(who == "claude" and said == [("claude", "OpenRouter non è pronto.")], f"l'AI scelta non è più collegata: si passa a un'altra, ma lo si dice {said}")
    R.openrouter.key = key

    print("== la forma, da sola")
    T = vai.TURN
    good = 'DOCENTE: Bene.\n<<<JSON>>>\n{"valuta": null, "azione": "apertura"}'
    ok(T.final(good) == good and T.final("**DOCENTE:** Bene.\n<<<JSON>>>\n```json\n" + good.split("\n")[2] + "\n```") == good, "grassetto e riquadro ```json: ripuliti")
    ok(T.final('DOCENTE: Bene.\n```json\n{"valuta": null, "azione": "apertura"}\n```') == good, "manca solo <<<JSON>>>: va bene lo stesso")
    ok(T.final(f"{G}\n{good.replace('Bene', 'Bozza')}\nMeglio così:\n{good}") == good, "più bozze: vale l'ultima")
    ok(T.final(good + "\n" + good.replace("Bene", "Altro")) == good, "se comincia subito vale la prima, quella già letta ad alta voce")
    ok(not any(T.final(x) for x in ("", G, "DOCENTE: Bene.", 'DOCENTE: Bene.\n<<<JSON>>>\n{"valuta": ', 'DOCENTE:\n<<<JSON>>>\n{"azione": "apertura"}', "DOCENTE: Bene.\n<<<JSON>>>\n[1]")), "senza battuta o senza JSON intero non va")
    ok(T.live("  DOCENTE: Be") and not T.live(G) and not T.live("DOC") and not T.live(f"{G}\nDOCENTE: bozza"), "mentre arriva si mostra solo se comincia da DOCENTE")
    ok(gratuite.no_think("a</think>b") == "b" and gratuite.no_think("<think>a</think>b<think>c") == "b" and gratuite.no_think("<think>a") == "" and gratuite.no_think("x <think>a</think>y") == "x y", "ragionamenti tra <think>: tolti, anche a metà")
    t0 = time.time()
    for x in ("DOCENTE: a" + "\n" * 60000, "DOCENTE: a\n" * 6000, "DOCENTE: a" + " " * 60000):
        T.final(x), T.live(x)
    gratuite.no_think("<think>" * 9000), gratuite.no_think("</think>" * 9000)
    ok(time.time() - t0 < 2, f"un'AI che si incanta su un segno non blocca il programma ({time.time() - t0:.2f} s)")
finally:
    httpd.shutdown()
print("RESULT:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
