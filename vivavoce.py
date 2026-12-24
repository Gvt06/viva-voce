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
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from vv.store import app_dir  # noqa: E402

if sys.platform == "darwin":
    import ssl
    # L'app costruita cerca i certificati dove stavano sul Mac di costruzione: senza, ogni richiesta HTTPS di urllib fallisce
    if not ssl.get_default_verify_paths().cafile and os.path.isfile("/etc/ssl/cert.pem"):
        os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"


def already_running(root: Path) -> int | None:
    info = root / "avvio.json"
    if not info.exists():
        return None
    try:
        port = int(json.loads(info.read_text("utf-8"))["port"])
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1.5) as r:
            if json.loads(r.read().decode()).get("app") == "vivavoce":
                return port
    except Exception:
        return None
    return None


def app_browser() -> str | None:
    """Chrome prima di tutto: la sua dettatura è affidabile (quella di Edge in Italia dal 2026 spesso non trascrive).
    Edge resta la riserva su Windows, dove c'è sempre."""
    if sys.platform == "win32":
        import winreg
        for exe in ("chrome.exe", "msedge.exe"):
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}") as k:
                        path = str(winreg.QueryValue(k, None) or "").strip('"')
                    if path and Path(path).exists():
                        return path
                except OSError:
                    pass
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
                if base and (Path(base) / rel).exists():
                    return str(Path(base) / rel)
        return None
    if sys.platform == "darwin":
        for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
            if Path(p).exists():
                return p
        return None  # Safari va bene: ha dettatura e voci italiane
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
        if shutil.which(name):
            return shutil.which(name)
    return None


def open_ui(url: str, how: str) -> None:
    """Apre Viva voce in una finestra a sé di Edge o Chrome; se mancano, nel browser predefinito."""
    exe = app_browser() if how == "app" else None
    if exe:
        try:
            flags = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP) if sys.platform == "win32" else 0
            subprocess.Popen([exe, f"--app={url}", "--window-size=1280,900"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=flags, start_new_session=sys.platform != "win32")
            return
        except OSError:
            pass
    webbrowser.open(url)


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
    ap = argparse.ArgumentParser(description="Viva voce, simulatore d'esame orale")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true", help="non apre la finestra (sviluppo e collaudi)")
    ap.add_argument("--browser", choices=["app", "predefinito"], default="app",
                    help="app: finestra a sé di Edge o Chrome (default); predefinito: il browser di sistema")
    ap.add_argument("--resta-aperto", action="store_true", help="non chiudere il programma quando si chiude la finestra")
    ap.add_argument("--server", action="store_true", help=argparse.SUPPRESS)
    args, _ = ap.parse_known_args()  # macOS a volte aggiunge argomenti suoi
    root = app_dir()
    setup_log(root)
    port = already_running(root)
    if port:
        print(f"Viva voce è già aperto: http://127.0.0.1:{port}/")
        if not args.no_browser:
            open_ui(f"http://127.0.0.1:{port}/", args.browser)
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
    info.write_text(json.dumps({"port": app.port, "pid": os.getpid()}), "utf-8")
    url = f"http://127.0.0.1:{app.port}/"
    print(f"\n  Viva voce è aperto: {url}\n  I tuoi dati sono in: {root}")
    print("  Si chiude da solo quando chiudi la sua finestra (o con Impostazioni > Chiudi Viva voce).\n")
    threading.Thread(target=watchdog, args=(httpd, app, not (args.no_browser or args.resta_aperto)), daemon=True).start()
    edge_mac.start(app, auto=True)  # su Mac la voce naturale si prepara da sola
    if not args.no_browser:
        threading.Timer(0.7, lambda: open_ui(url, args.browser)).start()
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
        print("  Viva voce chiuso.")


if __name__ == "__main__":
    main()
