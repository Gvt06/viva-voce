# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf>=1.24,<2", "python-docx>=1.1,<2", "matplotlib", "numpy", "pillow", "playwright==1.63.0"]
# ///
"""Tutti i collaudi, senza consumare il piano Claude né quote Gemini (AI finte).

    uv run tests/run_all.py            # la prima volta: uv run --with playwright==1.63.0 playwright install chromium
    uv run tests/run_all.py --no-ui    # senza il collaudo dell'interfaccia nel browser
    uv run tests/run_all.py --sito webkit   # il sito invece del programma: chromium, webkit (Safari) o firefox
    uv run tests/run_all.py --solo domande --solo chatgpt   # solo i collaudi con quel pezzo nel nome del file
    uv run tests/run_all.py --breve    # solo esito ed errori; tutto il resto nel registro, di cui stampa il percorso
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import isola  # noqa: F401  (prima di tutto: niente Codex vero, vale anche per i processi figli)

HERE = Path(__file__).resolve().parent
work = Path(tempfile.mkdtemp(prefix="vv-tests-"))
for old in work.parent.glob("vv-*"):  # ogni giro ne lascia fino a un gigabyte: quelle di due giorni fa non servono più
    if old.is_dir() and time.time() - old.stat().st_mtime > 2 * 86400:
        shutil.rmtree(old, ignore_errors=True)
samples, shots = work / "samples", work / "screenshot"
steps = [("PDF e immagini di prova", ["make_samples.py", samples]),
         ("motore + Claude Code finto", ["test_backend.py", samples]),
         ("il codice in comune con un filo solo, come nel sito", ["test_attesa.py", "--sospesa"]),
         ("sequenze di un corso: lezioni una alla volta, rianalisi, eliminazioni, condivisione", ["test_sequenze.py"]),
         ("lezioni dentro i file: PDF, date, segnalibri, Word, pacchetti", ["test_lezioni.py"]),
         ("via gratuita Gemini finta", ["test_gemini.py", samples]),
         ("AI gratuite con ripiego, aggiornamento dalla 1.3.0", ["test_free.py", samples]),
         ("AI gratuite piene: altri modelli, pause, testi lunghi, OpenRouter con un clic", ["test_rotazione.py"]),
         ("risposte in disordine, mute o piene di ragionamenti (OpenRouter finto)", ["test_formato.py"]),
         ("copie di sicurezza", ["test_copia.py"]),
         ("risposte registrate e trascritte (Groq finto)", ["test_trascrivi.py"]),
         ("ChatGPT con «Sign in with ChatGPT» (OpenAI finto)", ["test_chatgpt.py"]),
         ("domande vere da file e da link Google (Google finto)", ["test_domande.py"]),
         ("voce offline del docente (archivi e motore finti)", ["test_voce.py"]),
         ("il nome mostrato: in un punto solo, e i dati si ritrovano se cambia", ["test_nome.py"]),
         ("pagine legali: complete prima di pubblicare, e d'accordo con il codice", ["test_privacy.py"]),
         ("come nascono gli installatori: versioni fisse e permessi", ["test_costruzione.py"]),
         ("segnala un problema: mai chiavi, testi o cartelle (chiavi finte)", ["test_segnala.py"]),
         ("avviso di versione nuova (GitHub finto)", ["test_novita.py"]),
         ("voci naturali di Edge (Edge finto)", ["test_edge.py"]),
         ("voce naturale che si prepara da sola su Mac (sito Microsoft finto)", ["test_edge_mac.py"]),
         ("voce naturale Azure (Azure finto)", ["test_azure.py"])]
if "--no-ui" not in sys.argv:
    steps.append(("interfaccia nel browser", ["e2e.py", samples, shots]))
    steps.append(("primo avvio: Claude Code con un clic", ["e2e_setup.py", shots]))
    steps.append(("dettatura che non trascrive", ["e2e_dettatura.py", shots]))
    steps.append(("segnala un problema e avviso di versione nuova", ["e2e_segnala.py", shots]))
    steps.append(("voce offline, giorni di studio, testo letto", ["e2e_voce.py", shots]))
    steps.append(("voci naturali di Edge: pagina nascosta e interfaccia", ["e2e_edge.py", shots]))
    steps.append(("voce: stop uscendo e pausa (Azure, Edge, Kokoro, browser)", ["e2e_stop.py", shots]))
    steps.append(("AI gratuite nel browser: un clic, chiave incollata, server pieni", ["e2e_gratis.py", shots]))
    steps.append(("interrogazione intera con ogni AI e cambio di AI a metà", ["e2e_cambio.py", shots]))
    steps.append(("Claude: piano o chiave API (chiave finta)", ["e2e_chiave.py", shots]))
    steps.append(("ChatGPT nel browser: primo avvio, accesso, uscita (OpenAI finto)", ["e2e_chatgpt.py", shots]))
    steps.append(("domande vere da file nel browser: anteprima, trascinamento, link", ["e2e_domande.py", shots]))
    steps.append(("domande vere collegate agli argomenti", ["e2e_collegate.py", shots]))
    steps.append(("scelta delle domande: quattro subito, poi per capitolo e argomento", ["e2e_scelta.py", shots]))
    steps.append(("le schermate non ricrescono: parole, cose da toccare, altezza", ["e2e_misure.py", shots]))
    steps.append(("pagine legali nel programma, che cosa si carica, età, a chi segnalare", ["e2e_legali.py", shots]))
    steps.append(("prima di cominciare si sa che il docente è un'AI, da ogni strada", ["e2e_avvisi.py", shots]))
    steps.append(("sequenze di un semestre nel browser", ["e2e_sequenze.py", shots]))
    steps.append(("argomenti per lezione: 600 pagine, 400 schede", ["e2e_lezioni.py", shots]))
    steps.append(("tanti file, correzioni delle lezioni, pacchetto", ["e2e_tanti_file.py", shots]))
    steps.append(("quello che aspetta il suo turno: file ed elenchi", ["e2e_coda.py", shots]))
if "--sito" in sys.argv:
    b = (sys.argv[sys.argv.index("--sito") + 1:] or [""])[0]
    if b not in ("chromium", "webkit", "firefox"):
        sys.exit("Quale browser? --sito chromium, --sito webkit oppure --sito firefox")
    steps = [(f"sito in {b}: {title}", [f"sito_{name}.py", b]) for name, title in [
        ("ingresso", "pagina del QR, prova di una domanda, download, privacy"),
        ("nuovo", "lo studente nuovo, dal sito vuoto alla prima domanda"),
        ("dati", "materiali letti come sul computer, ripresa, spazio finito, due schede"),
        ("ai", "chiavi al sicuro, passaggio all'altra AI, rete che cade"),
        ("uso", "PDF, analisi, interrogazione, verbale, domande degli esami"),
        ("pagina", "senza rete, versione nuova, due schede, avvisi"),
        ("copia", "copie di sicurezza, anche rovinate"),
        ("voce", "voce del docente: scaricata, del dispositivo, audio bloccato"),
        ("microfono", "risposte a voce, microfono muto o negato"),
        ("telefono", "telefono piccolo")]]
solo = [a for i, a in enumerate(sys.argv[1:], 1) if sys.argv[i - 1] == "--solo"]
if solo:
    picked = [st for st in steps if any(n.lower() in st[1][0].lower() for n in solo)]
    if not picked:
        sys.exit("Nessun collaudo con quel nome: " + ", ".join(st[1][0] for st in steps))
    if any(samples in st[1] for st in picked) and steps[0] not in picked:
        picked.insert(0, steps[0])  # servono i PDF di prova
    steps = picked
brief = "--breve" in sys.argv
DIED = 75  # come in tests/sito_base.py: il browser si è chiuso da solo
log = work / "registro.txt"
failed = []
for title, (script, *args) in steps:
    cmd, t0 = [sys.executable, str(HERE / script), *map(str, args)], time.time()
    if not brief:
        print(f"\n=== {title} ===", flush=True)
        code = subprocess.run(cmd).returncode
        if code == DIED:  # sul Mac il motore di Safari a volte cade da solo: una volta su centinaia di aperture
            print("Rifaccio questa parte, una volta sola.", flush=True)
            code = subprocess.run(cmd).returncode
    else:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"})  # su Windows una pipe sarebbe cp1252
        code = res.returncode
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"\n=== {title} ===\n{res.stdout}")
        print(f"{'ok   ' if not code else 'FAIL '}{title} ({time.time() - t0:.0f} s)", flush=True)
        if code:  # solo le righe che dicono cosa non va, e la fine di un eventuale errore
            out = res.stdout.splitlines()
            bad = [x for x in out if "FAIL" in x or "Error" in x or "error:" in x.lower()]
            for x in (bad[-15:] or out[-15:]):
                print("     " + x[:300])
    if code:
        failed.append(title)
print("\n" + ("TUTTO OK" if not failed else "FALLITI: " + ", ".join(failed)))
if brief:
    print("Registro completo:", log)
if "--no-ui" not in sys.argv and "--sito" not in sys.argv and not solo or any(st[1][0].startswith("e2e") for st in steps):
    print("Screenshot dell'interfaccia:", shots)
sys.exit(1 if failed else 0)
