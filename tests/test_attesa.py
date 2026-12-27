"""Il codice in comune con un filo solo, come nel sito: mentre un'AI pensa, le altre richieste rispondono; l'analisi va avanti da sola e si annulla;
niente rete, pause o thread fuori da vv/attesa.py. Uso: python tests/test_attesa.py --sospesa"""
import isola  # noqa: F401  (per primo)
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
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import fake_openai  # noqa: E402

obase, orr = fake_openai.start("sk-or-finta-1234", ["z-ai/glm-5.3:free", "google/gemma-4-31b-it:free"])
gbase, groq = fake_openai.start("gsk_finta_groq", ["openai/gpt-oss-120b"])
os.environ.update({"VIVAVOCE_HOME": tempfile.mkdtemp(prefix="vv-attesa-"), "VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_GROQ_BASE": gbase, "VIVAVOCE_GEMINI_BASE": "http://127.0.0.1:9"})
from vv import attesa, gratuite, server  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = server.serve(app_dir(), 0)
app.router.claude.binary = lambda *a, **k: None
threading.Thread(target=httpd.serve_forever, daemon=True).start()
gratuite.FreeAI.SILENCE = {"quick": 3, "default": 4}
gratuite.FreeAI.TOTAL = {"quick": 5, "default": 8}
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def http(method, path, body=None, raw=None):
    req = urllib.request.Request(f"http://127.0.0.1:{app.port}{path}", method=method, data=raw if raw is not None else json.dumps(body).encode() if body is not None else None,
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def job(jid, secs=40):
    end = time.time() + secs
    while time.time() < end:
        j = http("GET", f"/api/jobs/{jid}")[1]
        if j["status"] != "running":
            return j
        time.sleep(0.05)
    return j


ok(attesa.__name__ == "attesa_sospesa", "il collaudo gira con un filo solo")
http("PUT", "/api/settings", {"openrouterKey": "sk-or-finta-1234", "groqKey": "gsk_finta_groq", "provider": "openrouter"})
http("PUT", "/api/doc/subjects/s-1", {"id": "s-1", "name": "Fisiologia", "at": 1})

print("== mentre l'AI pensa, il resto risponde")
orr["mode"] = "commenti"  # muta: solo commenti
out = []
body = {"system": "x", "messages": [{"role": "user", "content": "ciao"}], "tier": "quick"}
req = urllib.request.Request(f"http://127.0.0.1:{app.port}/api/ai", data=json.dumps(body).encode(), method="POST", headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
th = threading.Thread(target=lambda: out.append(urllib.request.urlopen(req, timeout=60).read().decode()))
th.start()
time.sleep(0.4)
times = []
for _ in range(5):
    t = time.time()
    code, st = http("GET", "/api/state")
    times.append(time.time() - t)
ok(code == 200 and not out and max(times) < 0.5, f"cinque letture dei dati durante la domanda, la più lenta in {max(times):.2f} s")
th.join(30)
ok('"done"' in out[0] and '"provider": "groq"' in out[0], "poi la domanda passa da sola a Groq")

print("== due domande insieme")
orr["mode"] = groq["mode"] = "ok"
app.router.wake("openrouter")
res, ths = [], []
for _ in range(2):
    ths.append(threading.Thread(target=lambda: res.append(http("POST", "/api/providers/ask/groq")[1])))
    ths[-1].start()
[x.join(30) for x in ths]
ok(len(res) == 2 and all(r.get("answered") for r in res), "rispondono tutte e due")
ok(http("GET", "/api/providers?refresh=1")[1]["active"] == "openrouter", "lo stato delle AI")

print("== analisi in sottofondo")
text = "§L Ciclo cardiaco :: sistole; diastole\nIl ciclo cardiaco ha una sistole e una diastole. " + "Il cuore si contrae e si rilascia. " * 40
code, up = http("POST", "/api/upload?subject=s-1&name=lezione.txt", raw=text.encode("utf-8"))
ok(code == 200 and up["material"]["chars"] > 300, "il file si legge")
mid = up["material"]["id"]
code, st = http("POST", f"/api/materials/{mid}/analyze")
j = job(st["job"])
ok(j["status"] == "done" and http("GET", "/api/state")[1]["topics"], f"l'analisi finisce e salva gli argomenti ({j['status']} {j.get('error') or ''})")
orr["mode"] = groq["mode"] = "commenti"
code, st = http("POST", f"/api/materials/{mid}/analyze")
time.sleep(0.5)
t = time.time()
http("POST", f"/api/jobs/{st['job']}/cancel")
j = job(st["job"], 5)
ok(j["status"] == "cancelled" and time.time() - t < 1.5, f"«Annulla» vale subito ({time.time() - t:.1f} s)")

print("== domande vere")
orr["mode"] = groq["mode"] = "ok"
code, st = http("POST", "/api/real/file?subject=s-1&name=domande.txt&job=1", raw="1. Il ciclo cardiaco?\n2. La curva di Frank Starling?\n3. Il potenziale di riposo?\n".encode())
j = job(st["job"])
ok(j["status"] == "done" and len(j["result"]["questions"]) == 3, "si leggono in un lavoro a parte")

mancano = {"_answer", "start_job", "_analyze"} - {p for n in attesa.LAVORI for p in n.split(".")}
ok(not mancano, f"richieste, lavori e analisi passano tutti dal filo unico {mancano or chr(39) * 0}")
ok(not attesa.BLOCCHI, f"nessuno ferma il filo unico {attesa.BLOCCHI[:3]}")
httpd.shutdown()
print("\n" + ("TUTTO OK" if not FAILS else f"RESULT: {len(FAILS)} FAILED"))
sys.exit(1 if FAILS else 0)
