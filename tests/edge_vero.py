"""Prova con il Microsoft Edge vero di questo computer: le voci naturali ci sono, leggono due frasi e avvisano quando finiscono.
Non è un collaudo: dipende da internet e dai server di Microsoft. Usa dati e profilo temporanei. Se c'è una cassa, si sente.
Uso: uv run tests/edge_vero.py [isabella|diego|elsa|giuseppe]"""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ["VIVAVOCE_HOME"] = tempfile.mkdtemp(prefix="vv-edge-vero-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vv import edge  # noqa: E402
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

if not edge.find():
    sys.exit("Microsoft Edge non è installato su questo computer.")
httpd, app = serve(app_dir(), 0)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
edge.START_S, edge.FIRST_S = 30, 20  # un server di collaudo è lento
code, t = 1, time.time()
try:
    app.edge.ensure()
    print(f"aperto in {time.time() - t:.1f} s, voci: {', '.join(app.edge.names)}", flush=True)
    t, frasi = time.time(), ["Buongiorno, si accomodi.", "Mi parli della Shigella: come si trasmette?"]
    for e in app.edge.say(frasi, sys.argv[1] if len(sys.argv) > 1 else "isabella", 1, 1):
        print(f"{time.time() - t:5.1f} s  {e['ev']} {e['i']}", flush=True)
        code = 0 if e == {"ev": "fine", "i": 1} else 1
    print("Funziona." if not code else "Si è fermato prima della fine.")
except edge.AIError as e:
    print(f"Non va: {e.message}")
finally:
    app.edge.stop()
    httpd.shutdown()
sys.exit(code)
