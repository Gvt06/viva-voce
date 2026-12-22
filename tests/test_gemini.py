"""Collaudo della via gratuita con Gemini, contro un finto server Gemini (tests/fake_gemini.py).
Uso: python tests/test_gemini.py <cartella con i file di tests/make_samples.py>"""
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

gsrv = ThreadingHTTPServer(("127.0.0.1", 0), fake_gemini.H)
threading.Thread(target=gsrv.serve_forever, daemon=True).start()
G = f"http://127.0.0.1:{gsrv.server_address[1]}"
os.environ["VIVAVOCE_HOME"] = tempfile.mkdtemp(prefix="vv-gemini-")
os.environ["VIVAVOCE_GEMINI_BASE"] = G
sys.path.insert(0, str(ROOT))
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = serve(app_dir(), 8812)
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
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def stream(body):
    req = urllib.request.Request(B + "/api/ai", data=json.dumps(body).encode(), method="POST",
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return [json.loads(line[5:]) for line in r if line.startswith(b"data:")]


def gemini(prov):
    return [p for p in prov["providers"] if p["name"] == "gemini"][0]


try:
    pv = json.loads(call("GET", "/api/providers?refresh=1")[1])
    ok(pv["active"] is None, "nessuna AI prima della chiave")
    call("PUT", "/api/settings", {"geminiKey": "SBAGLIATA"})
    g = gemini(json.loads(call("GET", "/api/providers?refresh=1")[1]))
    ok(not g["ready"] and "non è valida" in g["detail"], f"chiave sbagliata segnalata: {g['detail']}")
    call("PUT", "/api/settings", {"geminiKey": fake_gemini.KEY})
    pv = json.loads(call("GET", "/api/providers?refresh=1")[1])
    ok(gemini(pv)["ready"] and pv["active"] == "gemini", f"chiave valida, Gemini attivo: {gemini(pv)['detail']}")
    st = json.loads(call("GET", "/api/state")[1])
    ok("geminiKey" not in st["settings"] and st["settings"]["geminiKeySet"], "la chiave non torna mai alla pagina")
    call("PUT", "/api/doc/subjects/subj-1", {"id": "subj-1", "name": "Fisiologia", "notes": "", "style": "severo", "at": 1})
    s, b = call("POST", "/api/upload?subject=subj-1&name=slide_cardio.pdf", raw=(SAMPLES / "slide_cardio.pdf").read_bytes())
    mid = json.loads(b)["material"]["id"]
    job = json.loads(call("POST", f"/api/materials/{mid}/analyze")[1])["job"]
    for _ in range(80):
        time.sleep(0.5)
        j = json.loads(call("GET", f"/api/jobs/{job}")[1])
        if j["status"] != "running":
            break
    ok(j["status"] == "done", f"analisi con Gemini: {j['status']} {j.get('result')}")
    evs = stream({"system": "Sei il professore che conduce l'esame orale.", "tier": "quick", "messages": [
        {"role": "user", "content": "Inizia ora"}, {"role": "assistant", "content": "DOCENTE: buongiorno"},
        {"role": "user", "content": "[Risposta dello studente: 4 s, 3 parole]\nla sistole"}]})
    ok(evs[-1]["t"] == "done" and evs[-1]["provider"] == "gemini", "turno d'esame con Gemini")
    calls = fake_gemini.STATE["calls"]
    ok(calls[0]["model"] == "gemini-3.6-flash" and calls[0]["images"] == 6 and calls[0]["json"] == "application/json",
       f"analisi: modello Flash stabile, 6 immagini, JSON ({calls[0]})")
    ok(calls[-1]["model"] == "gemini-3.5-flash-lite" and calls[-1]["turns"] == 3, f"domande: Flash-Lite con i turni separati ({calls[-1]})")
    fake_gemini.STATE["mode"] = "429"
    ev = stream({"system": "x", "messages": [{"role": "user", "content": "ciao"}]})[-1]
    ok(ev["code"] == "rate_limited" and "domani" in ev["message"], f"quota giornaliera spiegata: {ev['message'][:70]}")
finally:
    fake_gemini.STATE["mode"] = "ok"
    httpd.shutdown()
    gsrv.shutdown()
print("RESULT:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
