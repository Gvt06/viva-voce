"""Collaudo della trascrizione con Groq (Groq.transcribe in vv/gratuite.py, rotta /api/trascrivi): la registrazione arriva intera, il silenzio
non diventa parole inventate, un modello pieno o ritirato passa all'altro, la chiave non esce mai. Uso: python tests/test_trascrivi.py"""
import isola  # noqa: F401  (per primo: niente programmi veri nei collaudi)
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import fake_openai  # noqa: E402

KEY = "gsk_finta_groq_1234567890"
gbase, groq = fake_openai.start(KEY, ["openai/gpt-oss-120b", "whisper-large-v3-turbo"])
os.environ.update({"VIVAVOCE_HOME": tempfile.mkdtemp(prefix="vv-scrivi-"), "VIVAVOCE_GROQ_BASE": gbase, "VIVAVOCE_OPENROUTER_BASE": "http://127.0.0.1:9",
                   "VIVAVOCE_GEMINI_BASE": "http://127.0.0.1:9"})
from vv import server  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = server.serve(app_dir(), 0)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
FAILS = []
SOUND = bytes(range(256)) * 40 + b"\r\n--fine\r\n"  # anche con dentro qualcosa che somiglia al confine del modulo
TURBO, LARGE = "whisper-large-v3-turbo", "whisper-large-v3"


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def write(sound=SOUND, tipo="webm", tema="", token=None):
    q = urllib.parse.urlencode({"tipo": tipo, "tema": tema})
    req = urllib.request.Request(f"http://127.0.0.1:{app.port}/api/trascrivi?{q}", data=sound, method="POST",
                                 headers={"X-VV-Token": token or app.token, "Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


print("Senza chiave e senza permesso")
code, j = write()
ok(code >= 400 and j["code"] == "not_configured" and not groq["heard"], f"senza chiave non parte niente: {j}")
app.store.update_settings({"groqKey": KEY})
ok(write(token="sbagliato")[0] == 403 and not groq["heard"], "senza il permesso della pagina non parte niente")

print("Una risposta detta a voce")
code, j = write(tipo="mp4", tema="Mi parli del ciclo cardiaco e della curva di Frank Starling.")
h = groq["heard"][-1]
ok((code, j) == (200, {"text": "Il ciclo cardiaco comincia con la sistole atriale."}), f"torna il testo pulito: {j}")
ok(h["file"] == SOUND and 'filename="risposta.mp4"' in h["head"], "la registrazione arriva intera, con il suo tipo")
ok((h["model"], h["language"], h["temperature"]) == (TURBO, "it", "0") and "Frank Starling" in h["prompt"], "in italiano, con la domanda del docente come contesto")
ok(KEY not in json.dumps({k: str(v) for k, v in h.items()}) and KEY not in json.dumps(j), "la chiave non sta nel modulo né nella risposta")

print("Silenzi e parole inventate")
groq["said"] = [(" La sistole", 0.02, -0.2), (" Sottotitoli creati dalla comunità Amara.org", 0.93, -1.3), (" ventricolare.", 0.05, -0.3)]
ok(write()[1]["text"] == "La sistole ventricolare.", "i pezzi in cui non parla nessuno si tolgono")
groq["said"] = [(" Grazie.", 0.95, -1.4)]
ok(write()[1]["text"] == "", "un silenzio intero dà un testo vuoto, non una frase inventata")
groq["said"] = [(" La diastole.", 0.01, -0.2)]

print("Modelli pieni, ritirati, chiave sbagliata, registrazioni strane")
groq["per"] = {TURBO: "giorno"}
n = len(groq["heard"])
ok(write()[1].get("text") == "La diastole." and [x["model"] for x in groq["heard"][n:]] == [TURBO, LARGE], "finito il limite del primo modello scrive l'altro")
groq["per"] = {TURBO: "404"}
ok(write()[1].get("text") == "La diastole.", "lo stesso se il primo è stato ritirato")
groq["per"], groq["mode"] = {}, "giorno"
code, j = write()
ok(code >= 400 and j["code"] == "rate_limited" and "Groq" in j["error"], f"pieni tutti e due: lo dice ({j['error']!r})")
groq["mode"] = "ok"
app.store.update_settings({"groqKey": "gsk_sbagliata"})
n = len(groq["heard"])
ok(write()[1]["code"] == "bad_key" and len(groq["heard"]) == n, "una chiave non valida si dice subito, senza riprovare")
app.store.update_settings({"groqKey": KEY})
ok(write(tipo="exe")[0] == 400 and write(tipo='webm"\r\nX: 1')[0] == 400 and write(sound=b"")[0] == 400, "tipi inventati e registrazioni vuote si rifiutano")
ok(len(groq["heard"]) == n, "e non partono")

httpd.shutdown()
print("RESULT:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
