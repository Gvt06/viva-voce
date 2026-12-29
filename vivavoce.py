#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf>=1.24,<2", "python-docx>=1.1,<2"]  # PyMuPDF 2.x aggiunge ~50 MB di dipendenze inutili qui
# ///
"""Viva voce: simulatore d'esame orale con docente AI.

Uso normale: l'installatore (Windows) o l'app (Mac) costruiti da packaging/.
Da sorgente:  uv run vivavoce.py   (oppure "Avvia Viva voce Windows.bat" / "Avvia Viva voce Mac.command")
Opzioni: --port 8765  --no-browser  --browser predefinito  --resta-aperto
I dati restano sul computer, nella cartella VivaVoce della home (variabile VIVAVOCE_HOME per cambiarla).
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from vv.browser import address, app_browser, launch, proof, same  # noqa: E402
from vv.nome import NOME  # noqa: E402
from vv.store import app_dir  # noqa: E402

if sys.platform == "darwin":
    import ssl
    # L'app costruita cerca i certificati dove stavano sul Mac di costruzione: senza, ogni richiesta HTTPS di urllib fallisce
    if not ssl.get_default_verify_paths().cafile and os.path.isfile("/etc/ssl/cert.pem"):
        os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"


def already_running(root: Path) -> str | None:
    """L'indirizzo che apre il programma già avviato, se è lui a rispondere. Prima della 1.8.0 avvio.json non aveva la chiave:
    una versione ancora aperta mentre si aggiorna va riconosciuta, due programmi non devono usare gli stessi dati."""
    try:
        info = json.loads((root / "avvio.json").read_text("utf-8"))
        port, key, n = int(info["port"]), info.get("key") or "", secrets.token_urlsafe(12)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping?n={n}", timeout=1.5) as r:
            pong = json.loads(r.read().decode())
        if pong.get("app") != "vivavoce" or not same(pong.get("prova") or "", key and proof(key, "ping:" + n)):
            return None
    except Exception:
        return None
    return address(port, key) if key else f"http://127.0.0.1:{port}/"


def open_ui(url: str, how: str, root: Path) -> None:
    """Apre Viva voce in una finestra a sé di Edge o Chrome; se mancano, nel browser predefinito.
    Su Mac e Linux le righe di comando le leggono tutti gli utenti del computer: lì al browser si dà un file solo tuo, che rimanda all'indirizzo."""
    exe, page = app_browser() if how == "app" else None, url
    if sys.platform != "win32":
        file = root.resolve() / "apri.html"
        with contextlib.suppress(OSError), open(file, "w", encoding="utf-8", opener=mine) as f:
            f.write(f'<!doctype html><meta charset="utf-8"><title>{NOME}</title><meta http-equiv="refresh" content="0;url={url}">')
            page = file.as_uri()
    if not (exe and launch([exe, f"--app={page}", "--window-size=1280,900"])):
        webbrowser.open(url if sys.platform == "darwin" else page)  # il Mac lo passa al browser senza riga di comando


def mine(path: str, flags: int) -> int:
    """Per open(): un file che legge solo il proprietario."""
    return os.open(path, flags, 0o600)


def setup_log(root: Path) -> None:
    """Nell'app installata non c'è la finestra nera: i messaggi finiscono in VivaVoce/registro.txt."""
    if not getattr(sys, "frozen", False) and sys.stdout is not None and sys.stderr is not None:
        return
    log = root / "registro.txt"
    try:
        if log.exists() and log.stat().st_size > 1_000_000:
            log.replace(root / "registro-precedente.txt")
        f = open(log, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 - resta aperto finché gira il programma
        sys.stdout = sys.stderr = f
    except OSError:
        pass


def watchdog(httpd, app, auto: bool) -> None:
    """Spegne il programma con «Chiudi Viva voce», oppure (auto) quando la finestra si chiude o tace da 5 minuti.
    Non interrompe un'analisi o un'installazione in corso."""
    last_tick = time.time()
    while not app.quit.wait(5):
        now = time.time()
        if now - last_tick > 30:  # il computer era in sospensione: do alla finestra il tempo di farsi risentire
            app.last_seen = now
            app.bye_at = now if app.bye_at else None
        last_tick = now
        if not auto or app.busy():
            continue
        if (app.bye_at and now - app.bye_at > 45) or now - app.last_seen > 300:
            break
    httpd.shutdown()


def main() -> None:
    if sys.argv[1:2] == ["--voce-worker"]:  # processo della voce del docente: parla con il server su stdin e stdout
        from vv.voce import worker
        worker(sys.argv[2:])
        return
    ap = argparse.ArgumentParser(description=f"{NOME}, simulatore d'esame orale")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true", help="non apre la finestra (sviluppo e collaudi)")
    ap.add_argument("--browser", choices=["app", "predefinito"], default="app",
                    help="app: finestra a sé di Edge o Chrome (default); predefinito: il browser di sistema")
    ap.add_argument("--resta-aperto", action="store_true", help="non chiudere il programma quando si chiude la finestra")
    ap.add_argument("--server", action="store_true", help=argparse.SUPPRESS)
    args, _ = ap.parse_known_args()  # macOS a volte aggiunge argomenti suoi
    root = app_dir()
    setup_log(root)
    shown = lambda url: url if args.no_browser else url.partition("?")[0]  # noqa: E731  (nel registro niente codici)
    url = already_running(root)
    if url:
        print(f"{NOME} è già aperto: {shown(url)}")
        if not args.no_browser:
            open_ui(url, args.browser, root)
        return
    if sys.platform == "darwin" and getattr(sys, "frozen", False) and not (args.server or args.no_browser):
        # Su Mac un'app resta «aperta» finché il suo processo gira e un nuovo doppio clic non la riavvia:
        # avvio il programma vero in disparte ed esco, così l'icona riapre sempre la finestra.
        subprocess.Popen([sys.executable, "--server", *sys.argv[1:]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return
    from vv import edge_mac
    from vv.server import serve  # qui e non in cima: il processo della voce non deve caricare PyMuPDF
    httpd, app = serve(root, args.port)
    info = root / "avvio.json"
    with open(info, "w", encoding="utf-8", opener=mine) as f:
        json.dump({"port": app.port, "pid": os.getpid(), "key": app.key}, f)
    url = address(app.port, app.key)
    print(f"\n  {NOME} è aperto: {shown(url)}\n  I tuoi dati sono in: {root}")
    print(f"  Si chiude da solo quando chiudi la sua finestra (o con Impostazioni > Chiudi {NOME}).\n")
    threading.Thread(target=watchdog, args=(httpd, app, not (args.no_browser or args.resta_aperto)), daemon=True).start()
    edge_mac.start(app, auto=True)  # su Mac la voce naturale si prepara da sola
    if not args.no_browser:
        threading.Timer(0.7, lambda: open_ui(url, args.browser, root)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.stop_downloads()
        app.edge.stop()
        httpd.server_close()
        try:
            if json.loads(info.read_text("utf-8")).get("pid") == os.getpid():
                info.unlink()
        except (OSError, ValueError):
            pass
        print(f"  {NOME} chiuso.")


if __name__ == "__main__":
    main()
