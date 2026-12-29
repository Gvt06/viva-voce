"""Un archivio finto e completo, con chiavi e accessi finti in ogni posto dove possono stare: serve ai collaudi delle copie, nel programma e nel sito."""
import isola  # noqa: F401  (per primo)
import copy
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vv import attesa, copia, server  # noqa: E402

KEYS = {"geminiKey": "AIzaFINTA-0123456789abcdef", "groqKey": "gsk_FINTA0123456789abcdef", "openrouterKey": "sk-or-v1-FINTA0123456789", "azureKey": "FINTAazure0123456789abcdef012345"}
TOKEN = "eyJFINTO.accesso-chatgpt.0123456789"
DAY = 86_400_000
T0 = 1_760_000_000_000


def app():
    root = Path(tempfile.mkdtemp(prefix="vv-copia-"))
    for d in ("materiali", "figure", "sessioni", "backup", "ai-lavoro"):
        (root / d).mkdir()
    return server.App(root)


png = lambda tag: b"\x89PNG\r\n\x1a\n" + hashlib.sha256(tag.encode()).digest() * 40


def topic(tid, **more):
    return {"id": tid, "subjectId": "s1", "materialId": "m1", "materials": ["m1"], "src": "materiale", "title": f"Argomento {tid}", "summary": "s", "points": ["uno", "due"],
            "questions": ["q"], "links": [], "figures": [], "mastery": 0, "attempts": 0, "last": None, "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [],
            "at": T0, "sources": {"uno": {"material": "m1", "page": 3, "quote": "àèì «x» 🫀", "found": True}}, **more}


HALF = {"id": "x9", "subjectId": "s1", "subjectName": "Fisiologia", "cfg": {"subjectId": "s1", "mode": "esame", "n": 4, "follow": 2, "plan": [{"id": "t1", "k": "vera", "q": "Mi parli del cuore.", "code": "A1"}]},
        "map": {"A1": "t1"}, "figs": {"G1": "f1"}, "system": "Sei il docente.", "turns": [{"role": "assistant", "content": "DOCENTE: Mi parli del cuore.", "pr": 1}, {"role": "user", "content": "Pompa il sangue.", "pr": 1}],
        "items": [{"who": "prof", "text": "Mi parli del cuore.", "arg": "A1"}, {"who": "stu", "text": "Pompa il sangue.", "secs": 12}], "evals": [], "principale": 1, "startedAt": T0, "fig": None,
        "realDone": [1], "nudge": 0, "at": T0}  # un'interrogazione lasciata a metà, come la scrive la pagina


def exam(sid, **more):
    """Un'interrogazione finita, con la forma che le dà la pagina (finish e takeEval in app.js)."""
    mark = {"arg": "A1", "topicId": "t1", "score": 7, "ok": ["dice le fasi"], "miss": ["le valvole"], "wrong": [], "model": "Il ciclo ha due fasi.", "fig": None}
    return {"id": sid, "subjectId": "s1", "subjectName": "Fisiologia", "mode": "flash", "at": T0 + DAY, "end": T0 + DAY + 60_000, "cfg": {"mode": "flash"}, "map": {"A1": "t1"}, "figs": {},
            "items": [{"who": "prof", "text": "Mi parli del cuore.", "az": "domanda", "arg": "A1", "pr": 1, "fig": None},
                      {"who": "stu", "text": "la mia risposta", "secs": 12.5, "words": 3, "kind": ""}, {"who": "fb", **mark}],
            "evals": [mark], "report": {"voto": 27, "lode": False, "giudizio": "Bene.", "forza": ["chiaro"], "ripasso": [], "espo": [], "domande": ["E le valvole?"],
                                        "args": [{"code": "A1", "topicId": "t1", "title": "Cuore", "asked": True, "score": 70, "comment": "", "gaps": ["valvole"]}]}, **more}


def fill(a):
    """Quello che ha uno studente dopo un po' d'uso, con chiavi e accessi (finti) in ogni posto dove possono stare."""
    s = a.store
    s.put("subjects", {"id": "s1", "name": "Fisiologia", "notes": "Chiede i grafici", "style": "severo", "at": T0, "exam": "2027-02-01", "real": ["Domanda vera?"],
                       "realLinks": {"k1": {"t": ["t1"], "asked": 1}}, "realSeen": {"t1": "x"}, "groups": {"t1": "Cuore"}, "view": "lezione"})
    s.put("subjects", {"id": "s2", "name": "Anatomia", "notes": "", "style": "equilibrato", "at": T0 + 1})
    s.put("materials", {"id": "m1", "subjectId": "s1", "name": "Dispensa", "kind": "pdf", "pages": 3, "chars": 90, "figures": 2, "at": T0, "analyzedAt": T0 + 5, "topicCount": 2,
                        "warnings": [], "digest": "abc", "lessons": {"list": [{"k": "l1", "name": "Lezione 1", "page": 1, "at": 0}, {"k": "l2", "name": "Lezione 2", "page": 2, "at": 0}], "hand": True}})
    s.put("topics", topic("t1", mastery=70, attempts=2, last=7, lastAt=T0 + DAY, due="2026-01-02", interval=3, gaps=["due"], hist=[{"d": "2025-10-10", "s": 70}], asked={"q1": 5}, figures=["f1"]))
    s.put("topics", topic("t2"))
    for k in (1, 2):
        (a.root / "figure" / f"m1-p{k}.png").write_bytes(png(f"f{k}"))
        s.put("figures", {"id": f"f{k}", "materialId": "m1", "subjectId": "s1", "page": k, "file": f"m1-p{k}.png", "w": 10, "h": 10, "kind": "immagine", "caption": "", "context": "",
                          "useful": True, "title": f"Grafico {k}", "desc": "assi", "questions": [], "at": T0})
    (a.root / "materiali" / "m1.txt").write_text("Il ciclo cardiaco è …", "utf-8")
    (a.root / "materiali" / "m1.pagine.json").write_text(json.dumps(["pagina 1", "pagina 2", "pagina 3"]), "utf-8")
    (a.root / "materiali" / "m1.segni.json").write_text("{}", "utf-8")
    (a.root / "materiali" / "m1.pdf").write_bytes(b"%PDF-1.7 il file originale")
    s.put_session(exam("x1"))
    s.set_current(HALF)
    s.update_settings({**KEYS, "provider": "groq", "openrouterTry": {"state": "FINTOstato0123456789", "verifier": "FINTOverifier0123456789"}, "azureRegion": "westeurope",
                       "tts": False, "rate": 1.25, "autoSend": False, "tier": "default", "hideDays": True, "claudeAuth": {"x": "FINTAimpronta"}, "voice": "Voce di questo PC"})
    (a.root / "chatgpt").mkdir(exist_ok=True)
    (a.root / "chatgpt" / "accesso.json").write_text(json.dumps({"access_token": TOKEN}), "utf-8")
    return a


def every(a):
    """fill, con anche i campi meno frequenti: devono esserci tutti quelli di copia.TYPES."""
    s = fill(a).store
    s.patch("subjects", "s1", {"todo": ["Rene"], "hold": True, "realLinks": {"k1": {"t": ["t1"], "p": {"t1": ["uno"]}, "no": ["t2"], "ok": 1, "asked": T0}}})
    s.patch("materials", "m1", {"linked": 1, "partial": True, "doneParts": 2, "segKey": "ab12", "segStarts": [[0, 0], [2, 150]], "seenTopics": ["t1"], "linkedTopics": ["t2"], "warnings": ["pagina 3: vuota"]})
    s.patch("topics", "t1", {"newPoints": ["due"], "extra": {"m1": ["due"]}, "places": [["m1", "l1"], ["m1", None]],
                             "explain": {"text": "Il cuore è una pompa.", "at": T0, "figCodes": {"G1": "f1"}}})
    s.put("figures", {**s.get("figures", "f1"), "type": "grafico", "questions": ["Che cosa mostra?"], "useful": None})
    s.put_session(exam("x2", report2=exam("x")["report"], appealAt=T0 + DAY, figs={"G1": "f1"}, cfg={
        "subjectId": "s1", "mode": "esame", "style": "severo", "tier": "default", "n": 4, "follow": 2, "free": True, "topicIds": ["t1", "t2"],
        "plan": [{"id": "t1", "k": "grafico", "q": "Descriva il grafico.", "code": "A1", "item": "q1", "fig": "f1", "cov": True}]}))
    return a


def lost(root) -> str:
    """Che cosa si perderebbe passando da una copia: niente. Un campo nuovo va aggiunto in vv/copia.py (TYPES)."""
    a, b = server.App(Path(root)), app()
    load(b, save(a))
    x, y = dump(a), dump(b)
    gone = [f"{c}.{k}" for c in copia.TYPES for i, d in x[c].items() for k in d if k != "queued" and d[k] != y[c].get(i, {}).get(k)]
    return ", ".join(sorted(set(gone))) + ("" if x["current"] == y["current"] else " l'interrogazione a metà") + ("" if x["texts"] == y["texts"] and x["figure"] == y["figure"] else " i file")


def save(a) -> bytes:
    out = io.BytesIO()
    attesa.run(copia.write(a, out))
    return out.getvalue()


def load(a, data):
    return attesa.run(copia.load(a, data))


def dump(a) -> dict:
    """Tutto quello che si vede, senza le impostazioni."""
    s = a.store
    texts = {p.name: p.read_text("utf-8") for p in (a.root / "materiali").iterdir() if p.suffix != ".pdf"}
    return copy.deepcopy({**{c: dict(sorted(s.data[c].items())) for c in ("subjects", "materials", "topics", "figures")}, "sessions": dict(sorted(s.sessions.items())), "current": s.current,
                          "texts": texts, "figure": {p.name: p.read_bytes() for p in (a.root / "figure").iterdir()}})


def same(x, y):
    return ", ".join(k for k in x if x[k] != y[k])
