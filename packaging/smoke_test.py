"""Prova l'eseguibile costruito come lo userebbe una persona: si avvia, mostra l'interfaccia, ritaglia i grafici
da un PDF e si chiude con «Chiudi Viva voce». Usa solo la libreria standard.

Uso: python packaging/smoke_test.py <eseguibile> <pdf>
  Windows: dist/VivaVoce/VivaVoce.exe      Mac: "dist/Viva voce.app/Contents/MacOS/VivaVoce"
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vv.browser import address  # noqa: E402

exe, pdf = sys.argv[1], Path(sys.argv[2])
home = Path(tempfile.mkdtemp(prefix="vv-prova-"))
proc = subprocess.Popen([exe, "--no-browser", "--port", "8797"], env=dict(os.environ, VIVAVOCE_HOME=str(home), VIVAVOCE_ISOLATO="1"))


def fail(msg):
    print("PROVA FALLITA:", msg)
    log = home / "registro.txt"
    if log.exists():
        print("--- registro.txt ---\n" + log.read_text("utf-8", "replace")[-3000:])
    if proc.poll() is None:
        proc.kill()
    sys.exit(1)


def call(method, path, body=None, raw=None, token=""):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(base + path, data=data, method=method, headers={"X-VV-Token": token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


t0 = time.time()
while True:  # la porta vera la scrive il programma in avvio.json
    if proc.poll() is not None:
        fail(f"il programma si è chiuso subito (codice {proc.returncode})")
    try:
        info = json.loads((home / "avvio.json").read_text("utf-8"))
        base = f"http://127.0.0.1:{info['port']}"
        if json.loads(call("GET", "/api/ping")).get("app") == "vivavoce":
            break
    except Exception:
        pass
    if time.time() - t0 > 120:
        fail("non risponde dopo 2 minuti")
    time.sleep(0.5)
print(f"avviato in {time.time() - t0:.1f} s")

html = call("GET", address(info["port"], info["key"])[len(base):]).decode("utf-8")
token = re.search(r'name="vv-token" content="([^"]+)"', html).group(1)
if token in call("GET", "/").decode("utf-8"):
    fail("la pagina si apre anche senza il suo codice")
if b"use strict" not in call("GET", "/app.js") or not call("GET", "/style.css"):
    fail("interfaccia incompleta")
for x in ("privacy/", "condizioni/", "licenze/", "ingresso.css", "app/icona-192.png", "licenze/testi/AGPL-3.0.txt", "licenze/testi/MIT.txt"):
    if not call("GET", "/" + x) or b"__VV" in call("GET", "/" + x):
        fail(f"manca una pagina legale: {x}")
call("PUT", "/api/doc/subjects/prova", {"id": "prova", "name": "Prova", "notes": "", "style": "equilibrato", "at": 1}, token=token)
res = json.loads(call("POST", "/api/upload?subject=prova&name=" + pdf.name, raw=pdf.read_bytes(), token=token))
figs = res["figures"]
print(f"grafici ritagliati: {len(figs)} ({', '.join(f['kind'] for f in figs)})")
if len(figs) < 2:
    fail("grafici non trovati nel PDF")
if not call("GET", "/figure/" + figs[0]["file"]).startswith(b"\x89PNG"):
    fail("immagine del grafico non valida")
prov = json.loads(call("GET", "/api/providers", token=token))
print("AI:", ", ".join(f"{p['name']}={'pronta' if p['ready'] else 'da collegare'}" for p in prov["providers"]))
print("voce:", call("GET", "/api/voce", token=token).decode())
# HTTPS da dentro l'app: con una chiave finta Groq deve dire «non è valida», non «Non riesco a raggiungere»
call("PUT", "/api/settings", {"groqKey": "gsk_prova_non_valida"}, token=token)
try:
    https = call("POST", "/api/providers/test/groq", {}, token=token).decode("utf-8", "replace")
except urllib.error.HTTPError as e:
    https = e.read().decode("utf-8", "replace")
print("HTTPS:", https[:200])
if "raggiungere" in https:
    fail("l'app non riesce a fare connessioni HTTPS (certificati?)")
# il processo della voce parla su stdin e stdout anche nell'app senza console
try:
    pong = subprocess.run([exe, "--voce-worker", str(home / "voce"), "x", "1"], input=b'{"ping": 1}\n', capture_output=True, timeout=60).stdout
except subprocess.TimeoutExpired:
    pong = b""
if not pong.startswith(b'{"ok": true'):
    fail(f"il processo della voce non risponde: {pong[:200]!r}")
call("POST", "/api/quit", {}, token=token)
try:
    proc.wait(20)
except subprocess.TimeoutExpired:
    fail("«Chiudi Viva voce» non ha spento il programma")
log = home / "registro.txt"
if log.exists() and "Traceback" in log.read_text("utf-8", "replace"):
    fail("errori nel registro")
print("PROVA RIUSCITA")
