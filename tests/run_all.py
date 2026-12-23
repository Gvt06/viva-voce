# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf>=1.24,<2", "python-docx>=1.1,<2", "matplotlib", "numpy", "pillow", "playwright==1.63.0"]
# ///
"""Tutti i collaudi, senza consumare il piano Claude né quote Gemini (AI finte).

    uv run tests/run_all.py            # la prima volta: uv run --with playwright==1.63.0 playwright install chromium
    uv run tests/run_all.py --no-ui    # senza il collaudo dell'interfaccia nel browser
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import isola  # noqa: F401  (prima di tutto: niente Codex vero, vale anche per i processi figli)

HERE = Path(__file__).resolve().parent
work = Path(tempfile.mkdtemp(prefix="vv-tests-"))
samples, shots = work / "samples", work / "screenshot"
steps = [("PDF e immagini di prova", ["make_samples.py", samples]),
         ("motore + Claude Code finto", ["test_backend.py", samples]),
         ("via gratuita Gemini finta", ["test_gemini.py", samples]),
         ("AI gratuite con ripiego, aggiornamento dalla 1.3.0", ["test_free.py", samples]),
         ("ChatGPT con «Sign in with ChatGPT» (OpenAI finto)", ["test_chatgpt.py"]),
         ("domande vere da file e da link Google (Google finto)", ["test_domande.py"]),
         ("voce offline del docente (archivi e motore finti)", ["test_voce.py"]),
         ("voce naturale Azure (Azure finto)", ["test_azure.py"])]
if "--no-ui" not in sys.argv:
    steps.append(("interfaccia nel browser", ["e2e.py", samples, shots]))
    steps.append(("primo avvio: Claude Code con un clic", ["e2e_setup.py", shots]))
    steps.append(("dettatura che non trascrive", ["e2e_dettatura.py", shots]))
    steps.append(("voce offline, giorni di studio, testo letto", ["e2e_voce.py", shots]))
    steps.append(("voce: stop uscendo e pausa (Azure, Kokoro, browser)", ["e2e_stop.py", shots]))
    steps.append(("Claude: piano o chiave API (chiave finta)", ["e2e_chiave.py", shots]))
    steps.append(("ChatGPT nel browser: primo avvio, accesso, uscita (OpenAI finto)", ["e2e_chatgpt.py", shots]))
    steps.append(("domande vere da file nel browser: anteprima, trascinamento, link", ["e2e_domande.py", shots]))
failed = []
for title, (script, *args) in steps:
    print(f"\n=== {title} ===", flush=True)
    if subprocess.run([sys.executable, str(HERE / script), *map(str, args)]).returncode:
        failed.append(title)
print("\n" + ("TUTTO OK" if not failed else "FALLITI: " + ", ".join(failed)))
if "--no-ui" not in sys.argv:
    print("Screenshot dell'interfaccia:", shots)
sys.exit(1 if failed else 0)
