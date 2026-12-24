"""Prova con il Microsoft Edge vero di questo computer: le voci naturali ci sono, leggono due frasi e avvisano quando finiscono.
Non è un collaudo: dipende da internet e dai server di Microsoft. Usa dati e profilo temporanei. Se c'è una cassa, si sente.
Uso: uv run tests/edge_vero.py [isabella|diego|elsa|giuseppe]
Solo su Mac, con --copia: scarica prima la copia di Edge che l'app prepara da sola (450 MB) e usa quella."""
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ["VIVAVOCE_HOME"] = tempfile.mkdtemp(prefix="vv-edge-vero-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vv import edge, edge_mac  # noqa: E402
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

copia = "--copia" in sys.argv
voci = [a for a in sys.argv[1:] if a in edge.VOICES]
if not copia and not edge.find():
    sys.exit("Microsoft Edge non è installato su questo computer.")
httpd, app = serve(app_dir(), 0)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
edge.START_S, edge.FIRST_S = 30, 20  # un server di collaudo è lento
code, t = 1, time.time()
try:
    if copia:
        edge_mac.prepare(app.edge, {"cancel": threading.Event(), "i": 0, "n": 0, "message": ""})
        exe = app.root / edge.MAC_DIR / edge.MAC_APP / "Contents/MacOS/Microsoft Edge"
        os.environ["VIVAVOCE_EDGE"] = json.dumps([str(exe)])  # anche se c'è già Edge in Applicazioni
        print(f"copia preparata in {time.time() - t:.0f} s", flush=True)
        t = time.time()
    app.edge.ensure()
    print(f"aperto in {time.time() - t:.1f} s, voci: {', '.join(app.edge.names)}", flush=True)
    t, frasi = time.time(), ["Buongiorno, si accomodi.", "Mi parli della Shigella: come si trasmette?"]
    for e in app.edge.say(frasi, voci[0] if voci else "isabella", 1, 1):
        print(f"{time.time() - t:5.1f} s  {e['ev']} {e['i']}", flush=True)
        code = 0 if e == {"ev": "fine", "i": 1} else 1
    print("Funziona." if not code else "Si è fermato prima della fine.")
except edge.AIError as e:
    print(f"Non va: {e.message}")
finally:
    app.edge.stop()
    httpd.shutdown()
sys.exit(code)
