"""Archivio locale in una cartella dell'utente (di solito ~/VivaVoce).

dati.json        materie, materiali, argomenti, figure, impostazioni
sessioni/*.json  un file per ogni interrogazione conclusa (il verbale)
in-corso.json    l'interrogazione interrotta, se c'è
materiali/       testo estratto e file originali
figure/          i grafici estratti dai PDF (PNG)
backup/          una copia di dati.json al giorno, ultime 7
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import threading
import time
import zipfile
import zlib
from pathlib import Path

COLLS = ("subjects", "materials", "topics", "figures")
MAPS = ("realLinks", "realSeen", "groups")  # mappe della materia che si salvano a pezzi (vedi Store.patch)
KEY_RE = re.compile(rb'("(?!segKey")\w+Key": *)"(?:[^"\\]|\\.)*"?')  # una chiave delle AI, com'è scritta in un file JSON (segKey è di un'analisi a metà)
MANY = 5_000_000  # valori in un JSON: in anni di studio se ne fanno molti meno, e pochi KB compressi possono contenerne decine di milioni
ID_RE = re.compile(r"[A-Za-z0-9_.~:@+-]{1,80}\Z")


def app_dir() -> Path:
    root = Path(os.environ.get("VIVAVOCE_HOME") or (Path.home() / "VivaVoce"))
    for sub in ("", "materiali", "figure", "sessioni", "backup", "ai-lavoro"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    if os.name == "posix":  # Mac: ci sono le chiavi delle AI, gli altri utenti del computer non devono leggerle
        with contextlib.suppress(OSError):  # un disco esterno può non accettare permessi: si parte lo stesso
            root.chmod(0o700)
    return root


def utf8(text: str) -> bytes:
    """Il testo da scrivere o da mandare, sempre valido: mezzo carattere (un'emoji tagliata a metà) diventa «?»."""
    return text.encode("utf-8", "replace")


def read_json(raw: bytes):
    """Un JSON che arriva da un file: solo testi e numeri che si salvano e si mostrano. ValueError se non lo è."""
    if sum(map(raw.count, (b",", b"{", b"["))) > MANY:
        raise ValueError
    return json.loads(utf8(json.dumps(json.loads(raw), ensure_ascii=False, allow_nan=False)))


def unzip(z: zipfile.ZipFile, name: str) -> bytes:
    """Un file dello zip, al massimo della misura che dichiara. BadZipFile se manca o non si apre."""
    try:
        i = z.getinfo(name)
        if i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):  # le sole che usano i file veri
            raise zipfile.BadZipFile
        with z.open(i) as f:
            return f.read(i.file_size)
    except (KeyError, RuntimeError, zipfile.BadZipFile, zlib.error, EOFError, OSError):
        raise zipfile.BadZipFile(name) from None


def atomic_write(path: Path, data: str | bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(utf8(data) if isinstance(data, str) else data)
    for i in range(20):  # su Windows un antivirus può tenere aperto il file per un attimo
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    os.replace(tmp, path)


def remove(path: Path) -> None:
    path.unlink(missing_ok=True)


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.file = root / "dati.json"
        self.lock = threading.RLock()
        self.data: dict = {c: {} for c in COLLS}
        self.data["settings"] = {}
        self.sessions: dict = {}
        self.current = None
        self._load()

    # ------------------------------------------------------------ caricamento
    def _load(self) -> None:
        if self.file.exists():
            try:
                loaded = json.loads(self.file.read_text("utf-8"))
                for c in COLLS:
                    if isinstance(loaded.get(c), dict):
                        self.data[c] = loaded[c]
                if isinstance(loaded.get("settings"), dict):
                    self.data["settings"] = loaded["settings"]
            except Exception:
                bad = self.file.with_name(f"dati-illeggibile-{int(time.time())}.json")
                shutil.copy2(self.file, bad)
        for p in sorted((self.root / "sessioni").glob("*.json")):
            try:
                s = json.loads(p.read_text("utf-8"))
                if isinstance(s, dict) and s.get("id"):
                    self.sessions[s["id"]] = s
            except Exception:
                continue
        cur = self.root / "in-corso.json"
        if cur.exists():
            try:
                self.current = json.loads(cur.read_text("utf-8"))
            except Exception:
                self.current = None

    def _save(self) -> None:
        atomic_write(self.file, json.dumps(self.data, ensure_ascii=False))
        day = time.strftime("%Y-%m-%d")
        bk = self.root / "backup" / f"dati-{day}.json"
        if not bk.exists():
            atomic_write(bk, self.spare())
            olds = sorted((self.root / "backup").glob("dati-*.json"))
            for o in olds[:-7]:
                o.unlink(missing_ok=True)

    def spare(self) -> str:
        """I dati per una copia di riserva: tutto, tranne le chiavi."""
        return json.dumps({**self.data, "settings": {k: v for k, v in self.settings.items() if not k.endswith("Key")}}, ensure_ascii=False)

    def _forget_keys(self) -> None:
        """Le copie di riserva sono senza chiavi."""
        for p in [*(self.root / "backup").glob("*.json"), *self.root.glob("dati-illeggibile-*.json")]:
            with contextlib.suppress(OSError):
                raw = p.read_bytes()
                if raw != (clean := KEY_RE.sub(rb'\1""', raw)):
                    atomic_write(p, clean)

    # ------------------------------------------------------------ documenti
    def put(self, coll: str, obj: dict) -> dict:
        if coll == "sessions":
            return self.put_session(obj)
        if coll not in COLLS:
            raise ValueError("raccolta sconosciuta")
        if not isinstance(obj, dict) or not ID_RE.match(str(obj.get("id", ""))):
            raise ValueError("documento senza id valido")
        with self.lock:
            self.data[coll][obj["id"]] = obj
            self._save()
        return obj

    def patch(self, coll: str, doc_id: str, fields: dict) -> dict | None:
        """Cambia solo alcuni campi: ciò che nel frattempo hanno scritto l'analisi o un'altra finestra resta.
        Le mappe di MAPS si uniscono chiave per chiave (null toglie la chiave). None se il documento non c'è più."""
        if coll not in COLLS:
            raise ValueError("raccolta sconosciuta")
        if not isinstance(fields, dict):
            raise ValueError("modifica non valida")
        with self.lock:
            cur = self.data[coll].get(doc_id)
            if cur is None:
                return None
            new = dict(cur)
            for k, v in fields.items():
                if k == "id":
                    continue
                if k in MAPS and isinstance(v, dict):
                    v = {a: b for a, b in {**(cur.get(k) if isinstance(cur.get(k), dict) else {}), **v}.items() if b is not None}
                new[k] = v
            self.data[coll][doc_id] = new
            self._save()
        return new

    def delete(self, coll: str, doc_id: str) -> None:
        if coll == "sessions":
            with self.lock:
                self.sessions.pop(doc_id, None)
                remove(self.root / "sessioni" / f"{doc_id}.json")
            return
        if coll not in COLLS:
            raise ValueError("raccolta sconosciuta")
        with self.lock:
            self.data[coll].pop(doc_id, None)
            self._save()

    def get(self, coll: str, doc_id: str):
        if coll == "sessions":
            return self.sessions.get(doc_id)
        return self.data.get(coll, {}).get(doc_id)

    def all(self, coll: str) -> list:
        if coll == "sessions":
            return list(self.sessions.values())
        return list(self.data.get(coll, {}).values())

    def put_many(self, coll: str, objs: list) -> None:
        with self.lock:
            for o in objs:
                if ID_RE.match(str(o.get("id", ""))):
                    self.data[coll][o["id"]] = o
            self._save()

    def put_all(self, docs: dict[str, list]) -> None:
        """Più raccolte insieme: entrano tutte o nessuna."""
        with self.lock:
            before = self.data
            self.data = {**before, **{c: {**before[c], **{o["id"]: o for o in objs}} for c, objs in docs.items()}}
            try:
                self._save()
            except OSError:
                self.data = before
                raise

    def put_session(self, obj: dict) -> dict:
        if not ID_RE.match(str(obj.get("id", ""))):
            raise ValueError("sessione senza id valido")
        with self.lock:
            self.sessions[obj["id"]] = obj
            atomic_write(self.root / "sessioni" / f"{obj['id']}.json", json.dumps(obj, ensure_ascii=False))
        return obj

    # ------------------------------------------------------------ impostazioni e sessione in corso
    @property
    def settings(self) -> dict:
        return self.data["settings"]

    def update_settings(self, patch: dict) -> dict:
        with self.lock:
            for k, v in patch.items():
                if v is None:
                    self.data["settings"].pop(k, None)
                else:
                    self.data["settings"][k] = v
            self._save()
            if any(k.endswith("Key") for k in patch):
                self._forget_keys()
        return self.data["settings"]

    def set_current(self, obj) -> None:
        with self.lock:
            self.current = obj
            path = self.root / "in-corso.json"
            if obj is None:
                remove(path)
            else:
                atomic_write(path, json.dumps(obj, ensure_ascii=False))

    # ------------------------------------------------------------ testo dei materiali
    def text_path(self, mid: str) -> Path:
        return self.root / "materiali" / f"{mid}.txt"

    def pages_path(self, mid: str) -> Path:
        return self.root / "materiali" / f"{mid}.pagine.json"

    def marks_path(self, mid: str) -> Path:
        return self.root / "materiali" / f"{mid}.segni.json"

    async def saved(self) -> None:
        """Torna quando tutto è al sicuro. Sul computer lo è già; nel sito aspetta l'archivio del browser, ed è un errore se lo spazio è finito."""

    def snapshot(self) -> dict:
        with self.lock:
            st = {c: self.all(c) for c in COLLS}
            st["sessions"] = sorted(self.sessions.values(), key=lambda s: s.get("at") or 0, reverse=True)[:300]
            st["current"] = self.current
            settings = {k: v for k, v in self.data["settings"].items() if k != "openrouterTry"}  # nel sito: il collegamento con OpenRouter lasciato a metà
            for name in ("gemini", "groq", "openrouter", "azure"):  # le chiavi non escono mai intere: solo se c'è e le ultime 4 cifre
                key = settings.pop(f"{name}Key", "") or ""
                settings[f"{name}KeySet"] = bool(key)
                settings[f"{name}KeyHint"] = ("…" + key[-4:]) if key else ""
            st["settings"] = settings
            st["home"] = str(self.root)
            return st
