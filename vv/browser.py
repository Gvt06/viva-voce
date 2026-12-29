"""Il browser per Viva voce: quale usare, e come aprire una pagina in una finestra pulita."""
from __future__ import annotations

import hmac
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path


def same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8", "replace"), b.encode("utf-8", "replace"))


def proof(key: str, what: str) -> str:
    return hmac.new(key.encode("utf-8"), what.encode("utf-8", "replace"), "sha256").hexdigest()


def address(port: int, key: str, path: str = "/") -> str:
    """L'indirizzo che apre una pagina del programma: il codice si fa con la chiave di questo avvio, e dura poco (App.opens)."""
    once = secrets.token_urlsafe(12)
    return f"http://127.0.0.1:{port}{path}?k={once}.{proof(key, f'{path}?{once}')}"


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


def launch(args: list[str]) -> bool:
    """Avvia il browser staccato dal programma. False se non parte."""
    flags = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP) if sys.platform == "win32" else 0
    try:
        subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, start_new_session=sys.platform != "win32")
        return True
    except OSError:
        return False


def open_private(url: str) -> bool:
    """Apre la pagina in incognito (InPrivate su Edge), senza accessi e cookie vecchi. False se mancano Chrome ed Edge."""
    exe = app_browser()
    return bool(exe) and launch([exe, "--inprivate" if "edge" in Path(exe).name.lower() else "--incognito", url])
