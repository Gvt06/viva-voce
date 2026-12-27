"""«Segnala un problema»: un testo che lo studente legge tutto e, se vuole, manda lui. Da qui non parte niente.

Degli errori si tiene solo che cosa si faceva, il tipo e il punto del programma, mai il messaggio: lì dentro possono esserci testi
delle slide, risposte, chiavi o nomi di cartelle. Con la versione, file e riga bastano a ritrovare la frase che si è vista.
"""
from __future__ import annotations

import contextlib
import json
import platform
import re
import sys
import threading
import time
import traceback
from pathlib import Path

from .nome import NOME
from .store import atomic_write

KEEP = 20            # errori tenuti
MAX_TEXT = 4000      # caratteri di quello che scrive lo studente
PAGE = re.compile(r"\d\d/\d\d \d\d:\d\d [\w/. ]{1,40}(?: in [\w-]{1,30}\.js:\d+:\d+|: [\w-]{1,40})")  # ciò che la pagina può aggiungere
# Forme conosciute di chiavi e accessi; in quello che scrive lo studente anche ogni altra parola lunga di lettere e numeri mescolati
KEYS = re.compile(r"(?i:\bbearer\s+)\S+|\b(?:sk|pk|rk|rt|gsk)[-_][\w-]{8,}|\bAIza[\w-]{8,}|\bAQ\.[\w-]{8,}|\beyJ[\w-]{8,}(?:\.[\w-]+)*")
LONG = re.compile(r"(?<![\w-])(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[\w-]{24,}")
PEOPLE = re.compile(r"(?i)(?:[a-z]:)?[\\/]+(?:users|home)[\\/]+(?:[^\\/\r\n|\"'«»]{1,60}(?=[\\/])|[^\\/\s|\"'«»]+)")  # «Mario Rossi» compreso

_lock = threading.Lock()
_last: list[str] = []
_file: list[Path] = []  # dove restano se il programma si chiude da solo: sono proprio quelli che si vogliono segnalare


def open_log(path: Path) -> None:
    with _lock:
        _file[:] = [path]
        try:
            old = json.loads(path.read_text("utf-8"))
            _last[:] = [x[:200] for x in old if isinstance(x, str) and re.match(r"\d\d/\d\d \d\d:\d\d ", x)][-KEEP:] if isinstance(old, list) else []
        except (OSError, ValueError):
            _last.clear()


def note(what: str) -> None:
    """Aggiunge un errore all'elenco. Solo nomi e codici del programma, mai testi."""
    with _lock:
        _last.append(f"{time.strftime('%d/%m %H:%M')} {what}")
        del _last[:-KEEP]
        if _file:
            with contextlib.suppress(OSError):  # disco pieno: resta in memoria
                atomic_write(_file[0], json.dumps(_last, ensure_ascii=False))


def error(doing: str, e: BaseException) -> None:
    """Un errore spiegato allo studente: tipo e ultimo punto del nostro programma."""
    ours = [f"{p.name}:{f.lineno}" for f in traceback.extract_tb(e.__traceback__) if (p := Path(f.filename)).parent.name == "vv" or p.name == "vivavoce.py"]
    note(f"{doing}: {type(e).__name__} in {ours[-1] if ours else '?'}")


def crash(doing: str) -> None:
    """Un errore imprevisto, dentro un except: il dettaglio nel registro, il punto nella segnalazione."""
    traceback.print_exc()
    error(doing, sys.exc_info()[1])


def route(method: str, path: str) -> str:
    """La richiesta senza i codici di materie e file: «PUT /api/doc/topics/…»."""
    return method + " " + re.sub(r"(?<=/)[^/]*\d[^/]*", "…", path)[:80]


def clean(text: str, secrets: list[str]) -> str:
    for s in sorted({s for s in secrets if len(s) > 5}, key=len, reverse=True):
        text = re.sub(re.escape(s), "[tolto]", text, flags=re.I)
    home = r"[\\/]+".join(map(re.escape, re.split(r"[\\/]+", str(Path.home()))))  # negli errori le barre sono doppie
    return KEYS.sub("[tolto]", PEOPLE.sub("~", re.sub(home, "~", text, flags=re.I)))


def report(version: str, said: str, page: dict, facts: list[str], secrets: list[str]) -> str:
    """Tutto il testo della segnalazione. page: quello che dice la pagina; facts: righe già sicure sul programma."""
    def strs(k):
        return [x for x in page[k] if isinstance(x, str)] if isinstance(page.get(k), list) else []
    with _lock:
        mine = list(_last)
    month = time.localtime().tm_mon  # l'anno non c'è: a gennaio dicembre viene prima
    theirs = [x for x in strs("errors") if PAGE.fullmatch(x)][-KEEP:]
    view = str(page.get("view") or "")
    rows = [f"{NOME} {version}, segnalazione del {time.strftime('%d/%m/%Y')} alle {time.strftime('%H:%M')}", "", "COSA È SUCCESSO",
            LONG.sub("[tolto]", clean(said.strip()[:MAX_TEXT], secrets)) or "(non scritto)", "", "DATI TECNICI",
            f"Sistema: {platform.platform(terse=True).replace('-', ' ')} ({platform.machine()})",
            "Browser: " + re.sub(r"[^\w ./;:,()-]", "", str(page.get("browser") or "?"))[:250],
            *facts, *([f"Schermata: {view}"] if re.fullmatch(r"[a-z]{2,12}", view) else []),
            "", "ULTIMI ERRORI", *(sorted(mine + theirs, key=lambda x: ((int(x[3:5]) - month - 1) % 12, x[:2], x[6:11])) or ["(nessuno)"])]
    return clean("\n".join(rows), secrets)
