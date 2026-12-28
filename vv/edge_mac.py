"""Mac: prepara da sola la voce naturale. Su macOS Microsoft Edge non c'è di serie: se manca, l'app ne scarica una copia
dal sito di Microsoft in <home>/edge.noindex (fuori da Applicazioni e da Spotlight) e la usa solo per leggere (vv/edge.py).
Il file si accetta solo se arriva da microsoft.com, ha lo SHA256 dell'elenco ufficiale e l'app è firmata da Microsoft."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import edge
from .ai import AIError, _test_base
from .voce import download

BASE = _test_base("VIVAVOCE_EDGE_BASE", "https://edgeupdates.microsoft.com")
SIGNED = "=anchor apple generic and certificate leaf[subject.OU] = UBF8T346G9"  # il team di Microsoft
MIN_MACOS, MIN_FREE, MAX_PKG = 13, 3 * 10**9, 10**9
MAX_AGE = 180 * 86400  # poi si rifà: una copia vecchia non riceve gli aggiornamenti di Edge
_lock = threading.Lock()


def supported() -> bool:
    major = platform.mac_ver()[0].split(".")[0] if sys.platform == "darwin" else ""
    return major.isdigit() and int(major) >= MIN_MACOS and not os.environ.get("VIVAVOCE_ISOLATO")


def _trusted(url: str) -> bool:
    u = urllib.parse.urlsplit(url)
    return (u.scheme == "https" and (u.hostname or "").endswith(".microsoft.com")) or (BASE.startswith("http://") and url.startswith(BASE + "/"))


def release() -> tuple[str, int, str]:
    """Indirizzo, byte e SHA256 dell'ultimo Edge stabile per Mac, dall'elenco ufficiale."""
    try:
        with urllib.request.urlopen(BASE + "/api/products?view=enterprise", timeout=30) as r:
            products = json.loads(r.read(20_000_000))
    except (OSError, ValueError) as e:
        raise AIError("voce_rete", f"Non riesco a raggiungere Microsoft per la voce naturale: {getattr(e, 'reason', e)}") from None
    try:
        rel = next(r for p in products if p["Product"] == "Stable" for r in p["Releases"]
                   if r["Platform"] == "MacOS" and r["Architecture"] == "universal")
        a = next(a for a in rel["Artifacts"] if a["ArtifactName"] == "pkg")
        url, size, sha = str(a["Location"]), int(a["SizeInBytes"]), str(a["Hash"]).lower()
        good = _trusted(url) and 0 < size < MAX_PKG and a["HashAlgorithm"] == "SHA256" and len(sha) == 64 and sha.isalnum()
    except (StopIteration, KeyError, TypeError, ValueError):
        good = False
    if not good:
        raise AIError("voce_rete", "L'elenco di Microsoft per la voce naturale è cambiato: per ora resta la voce del browser.")
    return url, size, sha


def _run(*cmd) -> None:
    try:
        subprocess.run(list(map(str, cmd)), stdin=subprocess.DEVNULL, capture_output=True, timeout=600, check=True)
    except (OSError, subprocess.SubprocessError) as e:
        print("voce naturale:", e, getattr(e, "stderr", None) or "")
        raise AIError("voce_errore", "Non riesco a preparare la voce naturale: per ora resta la voce del browser.") from None


def expand(pkg: Path, dest: Path) -> None:
    _run("/usr/sbin/pkgutil", "--expand-full", pkg, dest)  # non installa niente e non chiede la password


def verify(app: Path) -> None:
    _run("/usr/bin/codesign", "--verify", "--strict", "-R", SIGNED, app)


def _find_app(top: Path) -> Path:
    for d, subs, _ in os.walk(top):
        if edge.MAC_APP in subs:
            return Path(d) / edge.MAC_APP
    raise AIError("voce_errore", "Nel file di Microsoft non c'è Edge: per ora resta la voce del browser.")


def prepare(voice: edge.EdgeVoice, job: dict) -> None:
    home = voice.root / edge.MAC_DIR
    dl, new, app = home / "scarico", home / "nuovo", home / edge.MAC_APP
    dl.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(home).free < MIN_FREE:
        raise AIError("voce_spazio", "Per la voce naturale servono almeno 3 GB liberi sul disco.")
    url, size, sha = release()
    pkg = dl / f"{sha}.pkg"  # il nome dipende dalla versione: un pezzo vecchio non si mescola con uno nuovo
    for old in dl.iterdir():
        if old != pkg:
            old.unlink()
    job["n"] = size
    download(url, pkg, size, sha, job, 0)
    job["message"] = "Preparo la voce naturale…"
    shutil.rmtree(new, ignore_errors=True)
    try:
        expand(pkg, new)
        fresh = _find_app(new)
        verify(fresh)
        if job["cancel"].is_set():
            raise AIError("cancelled", "Preparazione della voce annullata.")
        with voice.starting:  # nessuno apre Edge mentre si scambia la copia
            voice.stop()
            shutil.rmtree(app, ignore_errors=True)
            fresh.rename(app)
        (home / "pronta").touch()
    finally:
        shutil.rmtree(new, ignore_errors=True)
    shutil.rmtree(dl, ignore_errors=True)


def start(app, auto: bool = False) -> str | None:
    """Avvia la preparazione e ne dà il numero. auto: all'apertura del programma, solo se serve e se non è stata annullata."""
    if not supported():
        return None
    home = app.root / edge.MAC_DIR
    with _lock:
        running = app.running("edge")
        if running:
            return running
        if auto:
            exe = edge.find()
            if exe and not Path(exe[0]).is_relative_to(home):  # c'è Edge in Applicazioni: la copia non serve più
                shutil.rmtree(home, ignore_errors=True)
                return None
            if app.store.settings.get("edgeGet") == "no":
                shutil.rmtree(home / "scarico", ignore_errors=True)
                return None
            mark = home / "pronta"
            if exe and mark.exists() and time.time() - mark.stat().st_mtime < MAX_AGE:
                return None
        return app.start_job("edge", lambda job: prepare(app.edge, job), "Preparo la voce naturale…")
