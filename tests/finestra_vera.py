"""La finestra di Viva voce si apre davvero, con i browser veri di questo computer: Chrome, poi quello predefinito (Safari su Mac).
Non è un collaudo: apre due finestre e le lascia aperte. Serve sui server di GitHub. Usa dati temporanei.
Uso: uv run --with "pymupdf<2" --with python-docx tests/finestra_vera.py"""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ["VIVAVOCE_HOME"] = tempfile.mkdtemp(prefix="vv-finestra-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vivavoce import open_ui  # noqa: E402
from vv.browser import address, app_browser  # noqa: E402
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

out = 0
for how, name in (("app", app_browser()), ("predefinito", "browser predefinito")):
    httpd, app = serve(app_dir(), 0)  # uno per finestra: la prima resta aperta e continua a farsi sentire
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    app.last_seen, t = 0, time.time()
    open_ui(address(app.port, app.key), how, app.root)
    while not app.last_seen and time.time() - t < 45:  # cambia solo quando la pagina chiede qualcosa con il suo token
        time.sleep(0.2)
    print(f"{name}: " + (f"dentro in {time.time() - t:.1f} s" if app.last_seen else "la pagina non è arrivata"), flush=True)
    out |= not app.last_seen
os._exit(out)  # le finestre stanno ancora chiedendo qualcosa: niente messaggi di chiusura
