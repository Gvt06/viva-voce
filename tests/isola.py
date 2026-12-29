"""Importato per primo da ogni collaudo: mai un programma AI vero installato sul PC (un vecchio Codex, per esempio).

Cartelle personali vuote (dove gli installer mettono i programmi), PATH senza codex e niente cartelle di sistema
(`/opt/homebrew/bin`, `/usr/local/bin`). Il browser dei collaudi resta dove l'ha messo Playwright.
"""
import os
import socket
import sys
import tempfile
from pathlib import Path

socket.getfqdn = lambda name="": name  # i server finti partono subito anche dove la rete non risponde (sui Mac di GitHub: 36 secondi l'uno)

if not os.environ.get("VIVAVOCE_ISOLATO"):
    _home, _tmp = Path.home(), Path(tempfile.mkdtemp(prefix="vv-isola-"))
    _pw = (Path(os.environ.get("LOCALAPPDATA", _home)) if os.name == "nt"
           else _home / "Library" / "Caches" if sys.platform == "darwin"
           else Path(os.environ.get("XDG_CACHE_HOME") or _home / ".cache"))
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(_pw / "ms-playwright"))
    for _k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA"):
        (_tmp / _k).mkdir()
        os.environ[_k] = str(_tmp / _k)
    os.environ["PATH"] = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep)
                                         if not any((Path(d) / n).exists() for n in ("codex", "codex.exe", "codex.cmd")))
    os.environ["VIVAVOCE_ISOLATO"] = "1"  # letto da vv/server.py: non apre il browser
    os.environ.setdefault("VIVAVOCE_GITHUB", "http://127.0.0.1:9")  # nessun controllo della versione su internet
    os.environ.setdefault("VIVAVOCE_EDGE", "no")  # mai un Edge vero nei collaudi: lo sostituisce tests/fake_edge.py
    os.environ.setdefault("VIVAVOCE_CHIAVE", "chiave-dei-collaudi")  # serve a door()


def door(url: str) -> str:
    """L'indirizzo che apre la pagina del programma in prova su url: senza codice arriva vuota."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from vv.browser import address
    return address(int(url.split(":")[2].strip("/")), os.environ["VIVAVOCE_CHIAVE"])


if "--sospesa" in sys.argv:  # il collaudo gira come nel sito: un filo solo (tests/attesa_sospesa.py)
    sys.argv.remove("--sospesa")
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
    import attesa_sospesa  # noqa: E402
    import vv  # noqa: E402
    sys.modules["vv.attesa"] = vv.attesa = attesa_sospesa
