"""«Salva una copia» e «Carica una copia»: materie, progressi e verbali in un file solo, per passare da un dispositivo all'altro. Lo stesso file va
bene nel programma e nel sito.

Mai una chiave, un accesso o una cartella: entra solo quello che si elenca qui. Caricarla aggiunge e non toglie niente: di un file vale
l'analisi più recente (più gli argomenti già studiati dell'altra), di un argomento il progresso più recente. Si controlla tutta prima di
scrivere; se qualcosa va storto torna com'era.
"""
from __future__ import annotations

import json
import re
import time
import zipfile
import zlib

from . import attesa, segnala
from .ai import AIError
from .nome import NOME
from .store import COLLS, atomic_write, remove

FORMAT = "vivavoce-copia"
SETTINGS = {"tts": lambda v: isinstance(v, bool), "autoSend": lambda v: isinstance(v, bool), "hideDays": lambda v: isinstance(v, bool),
            "tier": lambda v: v in ("quick", "default"), "rate": lambda v: isinstance(v, (int, float)) and 0.5 <= v <= 2}
NAME = re.compile(r"^[A-Za-z0-9_.-]{1,120}\.png$")
ID = re.compile(r"^[\w.~@+-]{1,80}$", re.A)
BATCH = 20                  # grafici per volta: nel sito passano dalla memoria del telefono
FIG_MAX = 20 * 1024 ** 2
ONE_MAX = 100 * 1024 ** 2   # un file della copia: compresso può sembrare piccolissimo, e poi riempire la memoria
ALL_MAX = 4 * 1024 ** 3
PROGRESS = ("mastery", "attempts", "last", "lastAt", "due", "interval", "gaps", "hist")
NOT_ONE = f"Questo file non è una copia di {NOME}. La copia si fa sull'altro dispositivo: Menu, «Salva una copia»."
BROKEN = "Questa copia è rovinata o incompleta: non ho cambiato niente. Prova a scaricarla o a copiarla di nuovo."
NUM = (int, float)
MARK = {"who": str, "text": str, "score": NUM, "ok": [str], "miss": [str], "wrong": [str], "model": str, "secs": NUM}
# un'interrogazione a metà (saveCurrent in app.js): entra solo se la pagina può riprenderla
HALF = {"subjectId": str, "cfg": {"mode": str, "n": NUM, "follow": NUM, "plan": [{"id": str, "q": str}]}, "map": dict, "figs": dict, "system": str, "turns": [{"role": str, "content": str}],
        "items": [MARK], "evals": [MARK], "principale": NUM}
REPORT = {"voto": NUM, "giudizio": str, "forza": [str], "ripasso": [str], "espo": [str], "domande": [str], "args": [{"title": str, "score": NUM, "comment": str, "gaps": [str]}]}
TYPES = {  # quello che la pagina si aspetta (vedi _fits): un campo di un'altra forma si scarta, così una copia strana non la blocca
    "subjects": {"name": str, "notes": str, "style": str, "exam": str, "view": str, "at": NUM, "real": list, "realLinks": dict, "realSeen": dict, "groups": dict, "todo": [str], "hold": bool},
    "materials": {"subjectId": str, "name": str, "kind": str, "digest": str, "chars": NUM, "pages": NUM, "figures": NUM, "at": NUM, "analyzedAt": NUM,
                  "topicCount": NUM, "warnings": list, "lessons": {"list": [{"k": str, "name": str, "page": NUM, "at": NUM}]}, "segStarts": list, "seenTopics": list, "linkedTopics": list},
    "topics": {"subjectId": str, "materialId": str, "title": str, "summary": str, "src": str, "mastery": NUM, "attempts": NUM, "last": NUM, "lastAt": NUM, "due": str,
               "interval": NUM, "at": NUM, "materials": list, "points": list, "questions": list, "links": list, "figures": list, "gaps": list, "hist": list,
               "newPoints": list, "places": list, "sources": dict, "extra": dict, "asked": dict},
    "figures": {"subjectId": str, "materialId": str, "file": str, "title": str, "desc": str, "caption": str, "context": str, "kind": str, "page": NUM, "w": NUM,
                "h": NUM, "at": NUM, "questions": list},
    "sessions": {"subjectId": str, "subjectName": str, "mode": str, "at": NUM, "end": NUM, "items": [MARK], "evals": [MARK], "report": REPORT, "report2": REPORT},
}


# ------------------------------------------------------------------ salvare
async def write(app, out, version: str = "") -> None:
    """Scrive la copia in out poco per volta: un archivio grosso non passa tutto dalla memoria."""
    s = app.store
    with s.lock:
        docs = {c: s.all(c) for c in (*COLLS, "sessions")} | {"current": s.current}
        head = {"formato": FORMAT, "versione": 1, "app": version, "fatta": int(time.time() * 1000), "impostazioni": {k: s.settings[k] for k in SETTINGS if k in s.settings}}
    figs = [app.root / "figure" / f["file"] for f in docs["figures"] if NAME.match(str(f.get("file") or ""))]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("copia.json", json.dumps(head, ensure_ascii=False))
        z.writestr("dati.json", json.dumps(docs, ensure_ascii=False))
        for m in docs["materials"]:
            for p in _texts(s, m["id"]):
                if p.exists():
                    z.write(p, f"materiali/{p.name}")
        for k in range(0, len(figs), BATCH):
            part = figs[k:k + BATCH]
            await attesa.figures(part, lambda part=part: [z.write(p, f"figure/{p.name}", zipfile.ZIP_STORED) for p in part if p.exists()])


def _texts(store, mid: str) -> list:
    return [store.text_path(mid), store.pages_path(mid), store.marks_path(mid)]


# ------------------------------------------------------------------ guardare e controllare
def look(app, data) -> dict:
    """Che cosa c'è nel file, prima di caricarlo. Un pacchetto con una materia sola si riconosce: si importa in un altro modo."""
    with _open(data) as z:
        if "pacchetto.json" in z.namelist():
            return {"kind": "pacchetto"}
        head, docs = _check(z)
    n = lambda c, sid: sum(d.get("subjectId") == sid for d in docs[c].values())
    subjects = [{"name": d.get("name") or "Materia", "topics": n("topics", k), "here": bool(app.store.get("subjects", k))} for k, d in docs["subjects"].items()]
    at = head.get("fatta")
    return {"kind": "copia", "at": at if isinstance(at, int) else 0, "subjects": subjects, "topics": len(docs["topics"]), "sessions": len(docs["sessions"]),
            "figures": len(docs["figures"])}


def _open(data) -> zipfile.ZipFile:
    f = attesa.seekable(data)
    try:
        return zipfile.ZipFile(f)
    except (zipfile.BadZipFile, OSError):
        f.seek(0)
        raise ValueError(BROKEN if f.read(2) == b"PK" else NOT_ONE) from None


def _check(z: zipfile.ZipFile) -> tuple[dict, dict]:
    """La testata e i dati, dopo aver riletto ogni file della copia."""
    infos = z.infolist()
    if "copia.json" not in z.namelist():
        raise ValueError(NOT_ONE)
    if sum(i.file_size for i in infos) > ALL_MAX or len(infos) > 100_000 or any(i.file_size > ONE_MAX for i in infos):
        raise ValueError("Questa copia è troppo grande.")
    try:
        head = json.loads(z.read("copia.json"))
        if head["formato"] != FORMAT:
            raise ValueError
        new = isinstance(head["versione"], int) and head["versione"] > 1
        if not new:
            if z.testzip():
                raise ValueError
            docs = json.loads(z.read("dati.json"))
            if not isinstance(docs, dict) or not all(isinstance(docs.get(c), list) for c in (*COLLS, "sessions")):
                raise ValueError
    except (ValueError, KeyError, TypeError, zipfile.BadZipFile, zlib.error, EOFError, OSError, RuntimeError, RecursionError):
        raise ValueError(BROKEN) from None
    if new:
        raise ValueError(f"Questa copia viene da una versione più nuova di {NOME}: aggiornalo qui, poi riprova.")
    return head, _clean(docs)


def _fits(v, shape) -> bool:
    """[x]: un elenco di x. {campo: x}: un oggetto, e i campi che ci sono vanno bene. Altrimenti un tipo."""
    if isinstance(shape, list):
        return isinstance(v, list) and all(_fits(x, shape[0]) for x in v)
    if isinstance(shape, dict):
        return isinstance(v, dict) and all(v.get(k) is None or _fits(v[k], s) for k, s in shape.items())
    return isinstance(v, shape) and not (shape is NUM and isinstance(v, bool))


def _clean(docs: dict) -> dict:
    """{raccolta: {id: documento}}, solo con documenti che hanno senso."""
    out = {}
    for c, types in TYPES.items():
        rows = [d for d in docs[c] if isinstance(d, dict) and ID.match(str(d.get("id") or ""))]
        out[c] = {d["id"]: {k: v for k, v in d.items() if v is None or k not in types or _fits(v, types[k])} for d in rows}
    for d in out["materials"].values():
        d.pop("queued", None)  # un'analisi in attesa di là non parte da sola qui
    sids = out["subjects"]
    for c in ("materials", "topics", "figures"):
        out[c] = {k: d for k, d in out[c].items() if d.get("subjectId") in sids}
    out["figures"] = {k: d for k, d in out["figures"].items() if d.get("materialId") in out["materials"] and NAME.match(d.get("file") or "")}
    cur = docs.get("current")
    ok = _fits(cur, HALF) and all(cur.get(k) is not None for k in HALF) and cur["subjectId"] in sids
    return {**out, "current": cur if ok else None}


# ------------------------------------------------------------------ caricare
async def load(app, data) -> dict:
    s = app.store
    with _open(data) as z:
        head, theirs = _check(z)
        names, made, before = set(z.namelist()), [], []
        try:
            here = {f.get("file") for f in s.all("figures")}
            todo = [f for f in theirs["figures"].values() if f["file"] not in here]
            for k in range(0, len(todo), BATCH):
                for f in todo[k:k + BATCH]:
                    if png := _png(z, names, f"figure/{f['file']}"):
                        made.append(app.root / "figure" / f["file"])
                        atomic_write(made[-1], png)
                    else:
                        del theirs["figures"][f["id"]]
                await s.saved()
            res = _join(app, z, names, head, theirs, made, before)
            await s.saved()
            return res
        except Exception as e:  # spazio finito, o dati impossibili: torna com'era
            if before:
                s.data, s.sessions, s.current = before
            for p in made:
                remove(p)
            await s.saved()
            if isinstance(e, (AIError, OSError)):
                raise
            segnala.crash("copia")
            raise ValueError(BROKEN) from None


def _png(z, names: set, name: str) -> bytes:
    raw = z.read(name) if name in names and z.getinfo(name).file_size <= FIG_MAX else b""
    return raw if raw.startswith(b"\x89PNG") else b""


def _join(app, z, names: set, head: dict, theirs: dict, made: list, before: list) -> dict:
    """Unisce e scrive, senza altre richieste in mezzo. made: i file scritti; before: com'erano i dati. Servono se non va a buon fine."""
    s = app.store
    with s.lock:
        before += [dict(s.data), s.sessions, s.current]
        mine = {**{c: s.data[c] for c in COLLS}, "sessions": s.sessions}
        new = merge(mine, theirs)
        texts = [(p, raw) for m in theirs["materials"] if new["materials"][m] is theirs["materials"][m] for p in _texts(s, m)
                 if f"materiali/{p.name}" in names and _readable(p.name, raw := z.read(f"materiali/{p.name}"))]
        fresh = [v for k, v in new["sessions"].items() if k not in s.sessions]
        if s.file.exists():  # sul computer
            atomic_write(app.root / "backup" / "prima-di-una-copia.json", json.dumps(s.data, ensure_ascii=False))
        s.data = {**s.data, **{c: new[c] for c in COLLS}}
        s.sessions, s.current = new["sessions"], s.current or theirs["current"]
        app.arrange()  # le lezioni e i posti si ricavano dai dati a ogni apertura
        for p, raw in [*texts, *((app.root / "sessioni" / f"{x['id']}.json", json.dumps(x, ensure_ascii=False)) for x in fresh)]:
            made += [] if p.exists() else [p]
            atomic_write(p, raw)
        s.set_current(s.current)
        give = head.get("impostazioni") if isinstance(head.get("impostazioni"), dict) else {}
        s.update_settings({k: v for k, v in give.items() if k in SETTINGS and k not in s.settings and SETTINGS[k](v)})
        return {c: len(new[c]) - len(mine[c]) for c in ("subjects", "topics", "sessions", "figures")}


def _readable(name: str, raw: bytes) -> bool:
    try:
        x = raw.decode("utf-8") if name.endswith(".txt") else json.loads(raw)
    except ValueError:
        return False
    return not name.endswith(".pagine.json") or isinstance(x, list) and all(isinstance(p, str) for p in x)


def merge(mine: dict, theirs: dict) -> dict:
    """Le raccolte unite: {raccolta: {id: documento}}. Non cambia quelle di partenza."""
    when = lambda side, m: side["materials"][m].get("analyzedAt") or 0
    both = mine["materials"].keys() & theirs["materials"].keys()
    late = {m for m in both if when(theirs, m) > when(mine, m)}  # rianalizzati di là: valgono i loro argomenti e i loro grafici
    early = {m for m in both if when(theirs, m) < when(mine, m)}
    stays = lambda d, gone: d.get("materialId") not in gone or d.get("attempts")  # un argomento già studiato resta sempre
    pick = lambda c: {**{k: d for k, d in theirs[c].items() if stays(d, early)}, **{k: d for k, d in mine[c].items() if stays(d, late)}}
    out = {"materials": {**theirs["materials"], **{k: d for k, d in mine["materials"].items() if k not in late}}, "figures": pick("figures"), "topics": pick("topics"),
           "sessions": {**theirs["sessions"], **mine["sessions"]}, "subjects": {**theirs["subjects"], **mine["subjects"]}}
    for k in mine["topics"].keys() & theirs["topics"].keys() & out["topics"].keys():
        out["topics"][k] = _topic(mine["topics"][k], theirs["topics"][k], late, early)
    for k, t in out["topics"].items():
        if any(f not in out["figures"] for f in t.get("figures") or []):
            out["topics"][k] = {**t, "figures": [f for f in t["figures"] if f in out["figures"]]}
    for k in mine["subjects"].keys() & theirs["subjects"].keys():
        old, new = sorted((mine, theirs), key=lambda side: _last(side, k))
        old, new = old["subjects"][k], new["subjects"][k]
        out["subjects"][k] = {**old, **new, **{m: {**(old.get(m) or {}), **(new.get(m) or {})} for m in ("realLinks", "realSeen", "groups") if old.get(m) or new.get(m)},
                              **({"real": list(dict.fromkeys([*(old.get("real") or []), *(new.get("real") or [])]))[:200]} if old.get("real") else {})}
    return out


def _topic(mine: dict, theirs: dict, late: set, early: set) -> dict:
    """Lo stesso argomento qui e là: il testo dell'analisi più recente (o con più lezioni), il progresso dell'ultima interrogazione."""
    newer = (theirs.get("lastAt") or 0) > (mine.get("lastAt") or 0)
    more = len(theirs.get("materials") or []) - len(mine.get("materials") or [])
    m = mine.get("materialId")
    body = theirs if m in late or m not in early and (more > 0 or more == 0 and newer) else mine
    last, first = (theirs, mine) if newer else (mine, theirs)
    asked = {**(first.get("asked") or {}), **(last.get("asked") or {})}
    return {**body, **{k: last[k] for k in PROGRESS if k in last}, **({"asked": asked} if asked else {})}


def _last(side: dict, sid: str) -> int:
    """Quando si è usata una materia l'ultima volta."""
    return max((d.get(f) or 0 for c in ("subjects", "materials", "topics", "sessions") for d in side[c].values() if sid in (d["id"], d.get("subjectId"))
                for f in ("at", "analyzedAt", "lastAt")), default=0)
