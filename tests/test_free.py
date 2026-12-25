"""Collaudo delle AI della 1.4.0 con finti locali (nessuna quota consumata):
aggiornamento da un archivio della 1.3.0, chiavi gratuite (Gemini, Groq, OpenRouter), ripiego automatico. ChatGPT è in tests/test_chatgpt.py.
Uso: python tests/test_free.py <cartella con i file di tests/make_samples.py>"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "tests"))
import fake_gemini  # noqa: E402
import fake_openai  # noqa: E402

HOME = Path(tempfile.mkdtemp(prefix="vv-free-"))
# --- un archivio come lo lascia la 1.3.0: chiave Gemini, una materia con progressi, un verbale
(HOME / "sessioni").mkdir()
(HOME / "dati.json").write_text(json.dumps({
    "subjects": {"s1": {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1, "exam": "2027-02-10"}},
    "materials": {}, "figures": {},
    "topics": {"t1": {"id": "t1", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": "Ciclo cardiaco",
                      "summary": "", "points": ["Sistole e diastole"], "questions": [], "links": [], "figures": [], "mastery": 80,
                      "attempts": 2, "last": 85, "lastAt": 1, "due": "2026-12-30", "interval": 3, "gaps": ["Wiggers"], "hist": [], "at": 1}},
    "settings": {"geminiKey": "VECCHIA-CHIAVE-1234", "provider": "auto", "tts": True, "micChecked": True}}), encoding="utf-8")
(HOME / "sessioni" / "s-old.json").write_text(json.dumps({"id": "s-old", "at": 1, "subjectId": "s1", "report": {"voto": 27}}), encoding="utf-8")

gsrv = ThreadingHTTPServer(("127.0.0.1", 0), fake_gemini.H)
threading.Thread(target=gsrv.serve_forever, daemon=True).start()
GROQ_KEY, OR_KEY = "gsk_finta_groq", "sk-or-finta"
groq_base, groq = fake_openai.start(GROQ_KEY, ["whisper-large-v3", "llama-3.3-70b-versatile", "openai/gpt-oss-120b"])
or_base, orr = fake_openai.start(OR_KEY, ["openai/gpt-5", "meta-llama/llama-3.3-70b-instruct:free", "deepseek/deepseek-chat-v3:free"])
os.environ.update({"VIVAVOCE_HOME": str(HOME), "VIVAVOCE_GEMINI_BASE": f"http://127.0.0.1:{gsrv.server_address[1]}",
                   "VIVAVOCE_GROQ_BASE": groq_base, "VIVAVOCE_OPENROUTER_BASE": or_base,
                   "FAKE_CLAUDE_PY": sys.executable})
sys.path.insert(0, str(ROOT))
from vv import browser  # noqa: E402
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = serve(app_dir(), 8813)
app.router.claude.binary = lambda *a, **k: None  # come su un PC senza Claude Code
threading.Thread(target=httpd.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{app.port}"
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def call(method, path, body=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(B + path, data=data, method=method, headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def stream(body):
    req = urllib.request.Request(B + "/api/ai", data=json.dumps(body).encode(), method="POST",
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return [json.loads(line[5:]) for line in r if line.startswith(b"data:")]


EXAM = {"system": "Sei il professore che conduce l'esame orale di Fisiologia.", "messages": [{"role": "user", "content": "Iniziamo."}], "tier": "quick"}


def done(evs):
    return next((e for e in evs if e["t"] in ("done", "error")), {})


try:
    print("aggiornamento dalla 1.3.0")
    s, st = call("GET", "/api/state")
    t = st["topics"][0] if st["topics"] else {}
    ok(st["subjects"][0]["name"] == "Fisiologia" and t.get("mastery") == 80 and t.get("gaps") == ["Wiggers"], "materie e progressi intatti")
    ok(len(st["sessions"]) == 1, "verbali intatti")
    ok(st["settings"]["geminiKeySet"] and st["settings"]["geminiKeyHint"] == "…1234" and "geminiKey" not in st["settings"],
       "chiave Gemini della 1.3.0 conservata e mai rimandata alla pagina")

    print("schermata «Quale AI hai già?»")
    s, pv = call("GET", "/api/providers?refresh=1")
    ok([p["name"] for p in pv["providers"]] == ["claude", "chatgpt", "gemini", "groq", "openrouter"], "cinque AI, abbonamenti prima")
    ok(pv["keyPages"]["groq"] == "https://console.groq.com/keys" and pv["keyPages"]["gemini"].startswith("https://aistudio.google.com"),
       "pagine ufficiali per prendere la chiave")
    ok(call("POST", "/api/keypage/groq", {}) == (200, {"private": True}) and call("POST", "/api/keypage/claude", {})[0] == 404 and call("POST", "/api/keypage/altro", {})[0] == 404,
       "la pagina della chiave si apre solo per le AI che ne hanno una")
    run, real = [], (browser.app_browser, browser.launch)
    browser.launch = lambda a: run.append(a[1:]) or True
    try:
        for exe in ("C:/x/chrome.exe", "C:/x/msedge.exe", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", None):
            browser.app_browser = lambda e=exe: e
            opened = browser.open_private("https://esempio.it/chiave")
        ok(run == [["--incognito", "https://esempio.it/chiave"], *[["--inprivate", "https://esempio.it/chiave"]] * 2] and opened is False, f"finestra pulita: Chrome in incognito, Edge InPrivate, altrimenti il browser di sempre: {run}")
    finally:
        browser.app_browser, browser.launch = real
    cg = [p for p in pv["providers"] if p["name"] == "chatgpt"][0]
    ok(not cg["ready"], f"ChatGPT non collegato: {cg['detail']}")
    s, r = call("PUT", "/api/settings", {"groqKey": "gsk riga\nspezzata"})
    ok(s == 400, "chiave con a capo rifiutata")
    s, r = call("PUT", "/api/settings", {"provider": "../../etc"})
    ok(s == 400, "AI sconosciuta rifiutata")
    call("PUT", "/api/settings", {"groqKey": "gsk_sbagliata"})
    s, r = call("POST", "/api/providers/test/groq")
    ok(not r["ready"] and "non è valida" in r["detail"], f"«Prova collegamento» con chiave sbagliata: {r['detail']}")
    call("PUT", "/api/settings", {"groqKey": f"  {GROQ_KEY}  "})
    s, r = call("POST", "/api/providers/test/groq")
    ok(r["ready"] and "gpt-oss-120b" in r["detail"], f"chiave Groq valida, modello scelto: {r['detail']}")
    call("PUT", "/api/settings", {"openrouterKey": OR_KEY})
    s, st = call("GET", "/api/state")
    ok(GROQ_KEY not in json.dumps(st) and OR_KEY not in json.dumps(st) and st["settings"]["groqKeyHint"] == "…groq",
       "chiavi nuove mascherate come quella di Gemini")

    print("ripiego automatico")
    evs = stream({**EXAM, "tier": "default"})  # nelle domande veloci Groq risponde già per primo
    d = done(evs)
    ok(d.get("provider") == "groq" and any(e["t"] == "switch" for e in evs), f"Gemini con chiave vecchia non valida: continua Groq ({d.get('provider')})")
    call("PUT", "/api/settings", {"geminiKey": fake_gemini.KEY})
    urllib.request.urlopen(urllib.request.Request(os.environ["VIVAVOCE_GEMINI_BASE"] + "/_mode", data=b'{"mode":"429"}', method="POST"))
    d = done(stream(EXAM))
    ok(d.get("provider") == "groq" and "DOCENTE:" in d.get("text", ""), "Gemini al limite: l'interrogazione continua con Groq")
    groq["mode"] = "429"
    n_or = len(orr["calls"])
    d = done(stream(EXAM))
    ok(d.get("provider") == "openrouter", "anche Groq al limite: continua OpenRouter")
    c = orr["calls"][n_or] if len(orr["calls"]) > n_or else {}
    ok(c.get("model", "").endswith(":free") and (c.get("provider") or {}).get("data_collection") == "deny",
       f"OpenRouter: solo modelli gratuiti e fornitori che non si addestrano sui testi ({c})")
    orr["mode"] = "503"
    d = done(stream(EXAM))
    ok(d.get("t") == "error" and "Gemini" in d.get("message", ""), f"tutte ferme: errore chiaro della prima AI ({d.get('message')})")
    call("PUT", "/api/settings", {"provider": "groq"})
    groq["mode"], orr["mode"] = "429", "ok"
    d = done(stream(EXAM))
    ok(d.get("provider") == "openrouter", "anche con una scelta precisa: se è ferma si continua con un'altra pronta")
    orr["mode"] = "503"
    d = done(stream(EXAM))
    ok(d.get("t") == "error" and "Groq" in d.get("message", ""), "tutte ferme: il motivo è quello dell'AI scelta")
    orr["mode"] = "ok"
    call("PUT", "/api/settings", {"provider": "auto"})
    groq["mode"] = "ok"
    urllib.request.urlopen(urllib.request.Request(os.environ["VIVAVOCE_GEMINI_BASE"] + "/_mode", data=b'{"mode":"ok"}', method="POST"))

    print("analisi con ripiego")
    urllib.request.urlopen(urllib.request.Request(os.environ["VIVAVOCE_GEMINI_BASE"] + "/_mode", data=b'{"mode":"429"}', method="POST"))
    groq["mode"] = "nojson"  # modello che non accetta il formato JSON: si riprova senza
    s, r = call("POST", "/api/paste", {"subject": "s1", "name": "Appunti", "text": "Il ciclo cardiaco ha quattro fasi. " * 40})
    s, j = call("POST", f"/api/materials/{r['material']['id']}/analyze")
    for _ in range(80):
        time.sleep(0.5)
        s, jj = call("GET", f"/api/jobs/{j['job']}")
        if jj["status"] != "running":
            break
    ok(jj["status"] == "done" and jj["result"]["topics"] >= 1, f"Gemini al limite durante l'analisi: la finisce Groq, anche senza formato JSON ({jj.get('status')}, {jj.get('error', '')})")
finally:
    httpd.shutdown()
print("RESULT:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
