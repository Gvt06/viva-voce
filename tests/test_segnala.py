"""«Segnala un problema» (vv/segnala.py): il testo dice versione, sistema, AI e ultimi errori, e non contiene MAI chiavi, accessi,
testi dei materiali, risposte o nomi di cartelle personali. Con chiavi finte di ogni tipo. Uso: python tests/test_segnala.py"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import json
import os
import re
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

USER = "Mario Rossi-Bianchi"
BASE = Path(tempfile.mkdtemp(prefix="vv-segnala-")) / "Users" / USER
HOME = BASE / "VivaVoce"
HOME.mkdir(parents=True)
os.environ.update(HOME=str(BASE), USERPROFILE=str(BASE))
KEYS = {"geminiKey": "VECCHIA-CHIAVE-1234", "groqKey": "gsk_FintaFintaFinta0123456789abcdefXYZ", "openrouterKey": "sk-or-v1-0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c4b5a6978",
        "azureKey": "Fz9finta0AzureFinta1AzureFinta2AzureFinta3AzureFinta4AzureFinta5AzureFinta6AzureFin7"}
OTHERS = ["sk-ant-api03-FintaFinta_123-abcDEF", "sk-proj-Finta123Finta456", "AIzaSyFintaFintaFinta0123456789abcdef", "AQ.Ab8RFintaFinta0123456789",
          "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJtYXJpbyJ9.Zmlu-dGE_ZmludGE", "rt_FintaFintaFinta0123456789"]
SLIDE, ANSWER = "SEGRETOSLIDE la sistole dura 0,27 secondi", "SEGRETORISPOSTA credo che sia la diastole"
gbase, groq = fake_openai.start(KEYS["groqKey"], ["openai/gpt-oss-120b"])
os.environ.update(VIVAVOCE_HOME=str(HOME), VIVAVOCE_GROQ_BASE=gbase, VIVAVOCE_OPENROUTER_BASE="http://127.0.0.1:9", VIVAVOCE_GEMINI_BASE="http://127.0.0.1:9")
(HOME / "dati.json").write_text(json.dumps({"settings": {**KEYS, "provider": "groq"}}), "utf-8")
sys.path.insert(0, str(ROOT))
from vv import segnala, server  # noqa: E402
from vv.nome import NOME  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = server.serve(app_dir(), 8851)
app.router.claude.binary = lambda *a, **k: None
threading.Thread(target=httpd.serve_forever, daemon=True).start()
(HOME / "chatgpt").mkdir(exist_ok=True)
(HOME / "chatgpt" / "accesso.json").write_text(json.dumps({"access_token": OTHERS[4], "refresh_token": OTHERS[5], "email": "mario.rossi@unimi.it"}), "utf-8")
B = f"http://127.0.0.1:{app.port}"
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def call(method, path, body=None, raw=None):
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(B + path, data=data, method=method, headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


def report(text="", **page):
    code, out = call("POST", "/api/segnala", {"text": text, **page})
    return json.loads(out)["text"] if code == 200 else f"[{code}] {out}"


def leaks(txt):
    low = txt.lower()
    return [w for w in [*KEYS.values(), *OTHERS, app.token, "SEGRETO", "Mario", "Rossi", "Appunti", str(BASE), BASE.as_posix()] if w.lower() in low]


print("== errori veri, ognuno con un segreto dentro")
call("PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "SEGRETOMATERIA", "at": 1})
code, _ = call("POST", "/api/upload?subject=s1&name=Appunti%20di%20Mario.pdf", raw=b"%PDF-1.7 " + SLIDE.encode())
ok(code == 400, "un PDF rovinato dà un errore")
code, _ = call("POST", "/api/import", raw=b"non e' un pacchetto " + SLIDE.encode())
ok(code == 400, "un pacchetto sbagliato dà un errore")
real = app.export_pack
app.add_text = lambda *a: (_ for _ in ()).throw(OSError(28, "No space left on device", str(HOME / "materiali" / "Appunti.txt")))
code, out = call("POST", "/api/paste", {"subject": "s1", "name": "Appunti", "text": SLIDE})
ok(code == 500, "disco pieno: errore imprevisto")
groq["mode"] = "503"
code, out = call("POST", "/api/ai", {"system": SLIDE, "messages": [{"role": "user", "content": ANSWER}], "tier": "quick"})
ok('"error"' in out, "l'AI non risponde")
app.export_pack = lambda *a, **k: (_ for _ in ()).throw(KeyError(SLIDE))
code, out = call("GET", "/api/export/s1")
ok(code == 500 and json.loads(out)["code"] == "internal", "anche un errore durante una lettura dà una risposta, non una pagina che aspetta")
app.export_pack = real
code, out = call("DELETE", "/api/doc/niente/x")
ok(code == 400, "una richiesta sbagliata resta un errore normale")

print("== il testo")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
out = report("Ho premuto «Interrogami» e non succede niente.", browser=UA, view="session",
             errors=["27/12 18:31 TypeError in app.js:1234:56", "27/12 18:32 dettatura: network", f"27/12 18:33 {SLIDE} «{ANSWER}»", {"x": 1}])
print("\n".join("    " + line for line in out.splitlines()))
ok(out.startswith(f"{NOME} {server.VERSION}") and "Ho premuto «Interrogami» e non succede niente." in out, "comincia con nome e versione, poi quello che ha scritto lo studente")
ok(UA in out and re.search(r"Sistema: (Windows|macOS|Linux)", out) is not None, "dice sistema e browser")
ok("AI scelta: Groq" in out and "collegate: ChatGPT, Gemini, Groq, OpenRouter" in out and "Archivio: materie 1, file 0" in out, "dice l'AI scelta, quelle collegate e quanto è grande l'archivio")
ok(re.search(r"\d\d/\d\d \d\d:\d\d Groq, openai/gpt-oss-120b: upstream \(HTTP 503\)", out) is not None, "dice quale AI non ha risposto e perché")
ok(re.search(r"lettura di un file: FileDataError in ingest\.py:\d+", out) is not None and re.search(r"POST /api/paste: OSError in ", out) is not None, "dice che cosa si faceva, il tipo di errore e il punto del programma")
ok("TypeError in app.js:1234:56" in out and "dettatura: network" in out, "ci sono anche gli errori della pagina")
ok(not leaks(out), f"niente chiavi, testi, risposte, nomi di file o cartelle personali {leaks(out) or ''}")

print("== chiavi incollate per sbaglio")
typed = "Non va: " + " | ".join([*KEYS.values(), *OTHERS, "Bearer abc123", app.token]) + f" | {HOME}\\registro.txt | {HOME.as_posix()}/dati.json | C:\\Users\\{USER}\\Desktop | /Users/{USER}/Desktop | /home/{USER}/x | " + repr(str(HOME / "dati.json")) + f" | {str(HOME).upper()} | D:\\Users\\{USER}\\x | MARIO.ROSSI@unimi.it | fine."
out = report(typed)
ok(not leaks(out) and "abc123" not in out, f"tolte anche da quello che scrive lo studente {leaks(out) or ''}")
ok("Non va:" in out and "| fine." in out, "il resto della frase resta")
ok("elettrocardiogramma" in report("elettrocardiogramma, ipercolesterolemia familiare, 2026-12-27, app.js:1234:56") and "ipercolesterolemia" in report("ipercolesterolemia"), "le parole lunghe normali non si toccano")

print("== nomi dei modelli e ordine")
segnala.note("OpenRouter, nvidia/nemotron-3-super-120b-a12b:free meta-llama/llama-4-maverick-17b-128e-instruct: upstream")
out = report()
ok("nvidia/nemotron-3-super-120b-a12b:free meta-llama/llama-4-maverick-17b-128e-instruct" in out, "il nome del modello che non ha risposto resta intero")
real_now, months = time.localtime, lambda m: time.struct_time((2027, m, 2, 10, 0, 0, 0, 2, 0))
time.localtime = lambda *a: months(1)
segnala._last[:] = ["30/12 10:00 dicembre", "02/01 09:00 gennaio"]
out = report()
time.localtime = real_now
ok(out.index("dicembre") < out.index("gennaio 1") if "gennaio 1" in out else out.index("30/12") < out.index("02/01 09:00"), "a cavallo dell'anno l'ultimo errore resta l'ultimo")

print("== quanti e per quanto")
for k in range(40):
    segnala.note(f"prova {k}")
out = report()
ok("prova 39" in out and "prova 19" not in out and out.count("prova ") == segnala.KEEP, f"solo gli ultimi {segnala.KEEP}")
segnala.open_log(HOME / "errori.json")
ok("prova 39" in report(), "restano anche dopo aver riaperto il programma")
(HOME / "errori.json").write_text("{rovinato", "utf-8")
segnala.open_log(HOME / "errori.json")
ok("nessuno" in report().lower(), "un elenco rovinato non ferma niente")
ok(not leaks((HOME / "errori.json").read_text("utf-8")), "nemmeno il file degli errori contiene segreti")
code, _ = call("POST", "/api/segnala", {"text": "x" * 100000, "errors": "no", "view": 5, "browser": None})
ok(code == 200 and len(report("x " * 100000)) < 12000, "testi enormi o campi sbagliati non danno problemi")

httpd.shutdown()
print("\nTUTTO OK" if not FAILS else f"\n{len(FAILS)} FALLITI")
sys.exit(1 if FAILS else 0)
