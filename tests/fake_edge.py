"""Microsoft Edge finto per i collaudi: fa quello che fa la pagina web/edge-voce.js, senza audio.

    python fake_edge.py --app=http://127.0.0.1:PORTA/edge-voce?k=CODICE …

FAKE_EDGE_LOG: file in cui scrive quello che gli arriva, una riga JSON per evento.
FAKE_EDGE_MODO: file con il modo in cui si comporta: «» (bene), «muto» (accetta e non legge), «senza» (nessuna voce),
«guasto» (errore alla seconda frase), «crolla» (il processo muore alla seconda frase), «fermo» (non si collega mai).
FAKE_EDGE_PASSO: secondi per frase (0.25)."""
import json
import os
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path

URL = next(a for a in sys.argv if a.startswith("--app="))[6:]
BASE = URL.split("/edge-voce?k=")[0]
LOG, MODO = os.environ.get("FAKE_EDGE_LOG"), os.environ.get("FAKE_EDGE_MODO")
PASSO = float(os.environ.get("FAKE_EDGE_PASSO") or 0.25)
VOCI = [f"Microsoft {v} Online (Natural) - Italian (Italy)" for v in ("Elsa", "Isabella", "Diego", "Giuseppe Multilingual")]
gen = 0
uno = threading.Lock()  # su Windows due fili che aggiungono una riga insieme se la coprono


def log(**o):
    if LOG:
        with uno, open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({**o, "t": time.time(), "pid": os.getpid()}, ensure_ascii=False) + "\n")


def modo() -> str:
    try:
        return Path(MODO).read_text("utf-8").strip() if MODO else ""
    except OSError:
        return ""


def tell(o):
    req = urllib.request.Request(f"{BASE}/api/edge/evento?k={K}", data=json.dumps(o).encode(), method="POST")
    urllib.request.urlopen(req, timeout=5).read()


def read(c, g):
    m = modo()
    if m == "muto":
        return
    for i, t in enumerate(c["parti"]):
        if g != gen:
            return
        if i == 1 and m == "guasto":
            tell({"n": c["n"], "ev": "errore", "i": i})
            return
        if i == 1 and m == "crolla":
            os._exit(3)
        log(ev="legge", i=i, testo=t, voce=c["voce"], ritmo=c["ritmo"])
        tell({"n": c["n"], "ev": "inizio", "i": i})
        end = time.time() + PASSO
        while time.time() < end:
            if g != gen:
                return
            time.sleep(0.01)
        tell({"n": c["n"], "ev": "fine", "i": i})


log(ev="avvio", args=sys.argv[1:])
if modo() == "fermo":
    time.sleep(60)
    sys.exit()
with urllib.request.urlopen(URL, timeout=20) as page:
    K = re.search(r'name="vv-token" content="([^"]+)"', page.read().decode()).group(1)
tell({"ev": "pronta", "voci": [] if modo() == "senza" else VOCI})
n = 0
while True:
    try:
        with urllib.request.urlopen(f"{BASE}/api/edge/prossimo?k={K}&n={n}", timeout=40) as r:
            c = json.loads(r.read())
    except OSError:
        break
    if not c.get("n"):
        continue
    n = c["n"]
    gen += 1
    log(ev=c.get("cmd") or "vuoto", n=n)
    if c.get("cmd") == "chiudi":
        break
    if c.get("cmd") == "leggi":
        threading.Thread(target=read, args=(c, gen), daemon=True).start()
