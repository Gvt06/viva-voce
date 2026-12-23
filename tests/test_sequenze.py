"""Collaudo del motore sulle sequenze di un corso vero: le lezioni arrivano una alla volta, si rianalizzano, si eliminano,
si condividono. Niente AI: le risposte dell'analisi sono scritte qui e passano dalle stesse funzioni dell'app."""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vv.server import App, _alike, _norm_topic, _points, _real_key  # noqa: E402

fails = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


app = App(Path(tempfile.mkdtemp(prefix="vv-seq-")))
for d in ("materiali", "figure", "sessioni", "backup", "ai-lavoro"):
    (app.root / d).mkdir(exist_ok=True)
ST = app.store
ST.put("subjects", {"id": "s", "name": "Microbiologia", "at": 1})


def material(mid, name):
    ST.put("materials", {"id": mid, "subjectId": "s", "name": name, "kind": "testo", "at": 1, "figures": 0})


def analysis(mid, topics=(), updates=()):
    """Un'analisi intera di un materiale. topics: (titolo, punti). updates: (titolo di un argomento già presente, punti)."""
    run = {"seen": [], "touched": set(), "linked": set(), "figs": 0, "new": 0}
    by = {t["title"]: t["id"] for t in ST.all("topics")}
    app._apply_part(ST.get("subjects", "s"), mid, run, [({"titolo": t, "punti": p}, []) for t, p in topics], {},
                    [(by[t], _points(p), []) for t, p in updates], None)
    app._finalize(mid, run)
    return run


T = lambda title: next((t for t in ST.all("topics") if t["title"] == title), None)
SHIG = ["La Shigella causa dissenteria bacillare", "Trasmissione oro-fecale con pochi batteri", "Invasione della mucosa del colon"]

print("lezione che arricchisce un argomento di un'altra")
material("l1", "Lezione 1"), material("l3", "Lezione 3")
analysis("l1", [("Shigella e dissenteria", SHIG), ("Salmonella e febbre tifoide", ["Portatori cronici nella colecisti", "Vaccino orale vivo attenuato", "Rosolie addominali"])])
analysis("l3", [("Malaria e plasmodi", ["Ciclo dei plasmodi nel fegato", "Terzana maligna da falciparum", "Profilassi per i viaggiatori"])],
         [("Shigella e dissenteria", ["Tossina Shiga e sindrome emolitico uremica"])])
s = T("Shigella e dissenteria")
ST.put("topics", dict(s, mastery=80, attempts=3))
ok(len(s["points"]) == 4 and s["extra"] == {"l3": ["Tossina Shiga e sindrome emolitico uremica"]}, "si ricorda quale lezione ha aggiunto cosa")

print("Rianalizza")
analysis("l1", [("Shigella: patogenesi e quadro clinico", SHIG[:2] + ["Invasione della mucosa del colon e del retto"]), ("Salmonella e febbre tifoide", ["Portatori cronici nella colecisti"])])
n = T("Shigella: patogenesi e quadro clinico")
ok(n and n["id"] == s["id"] and n["mastery"] == 80 and n["attempts"] == 3, "titolo cambiato dall'AI: stesso argomento, stessi progressi")
ok(n and "Tossina Shiga e sindrome emolitico uremica" in n["points"], "i punti aggiunti dalla lezione 3 restano")
ok(not T("Shigella e dissenteria") and len(ST.all("topics")) == 3, "nessun doppione")
analysis("l3", [("Malaria e plasmodi", ["Ciclo dei plasmodi nel fegato", "Terzana maligna da falciparum"])], [("Shigella: patogenesi e quadro clinico", ["La tossina Shiga può dare la sindrome emolitico uremica"])])
n = T("Shigella: patogenesi e quadro clinico")
ok("La tossina Shiga può dare la sindrome emolitico uremica" in n["points"] and "Tossina Shiga e sindrome emolitico uremica" not in n["points"],
   "rianalizzare la lezione 3 sostituisce i suoi punti, non li accumula")
analysis("l3", [("Malaria e plasmodi", ["Ciclo dei plasmodi nel fegato"])])
n = T("Shigella: patogenesi e quadro clinico")
ok(len(n["points"]) == 3 and "l3" not in n["materials"], "se la lezione 3 non ne parla più, i suoi punti se ne vanno")

print("argomenti diversi con titoli simili")
a = _norm_topic({"titolo": "Antibiotici inibitori della parete", "punti": ["Beta-lattamici e legame alle PBP", "Vancomicina e D-alanina", "Resistenza da beta-lattamasi"]}, "s", "l1", 1)
b = _norm_topic({"titolo": "Antibiotici inibitori della sintesi proteica", "punti": ["Aminoglicosidi e subunità trenta", "Macrolidi e subunità cinquanta", "Resistenza per metilazione"]}, "s", "l1", 1)
ok(not _alike(a, b), "restano separati")
ok(_alike(a, dict(b, title="Antibiotici e parete batterica", points=a["points"])) > 0, "stessi punti e titolo riformulato: riconosciuto")

print("stesso titolo da due lezioni")
material("l4", "Lezione 4")
n0 = len(ST.all("topics"))
analysis("l4", [("SALMONELLA e febbre tifoide", ["Diagnosi con emocoltura"])])
sal = T("Salmonella e febbre tifoide")
ok(len(ST.all("topics")) == n0 and "Diagnosi con emocoltura" in sal["points"] and sal["materialId"] == "l1", "arricchisce quello che c'è: niente doppioni nei corsi lunghi")

print("Elimina un materiale")
ST.put("topics", dict(T("Salmonella e febbre tifoide"), mastery=65, attempts=2))
app.delete_material("l1")
sal = T("Salmonella e febbre tifoide")
ok(sal and sal["materialId"] == "l4" and sal["mastery"] == 65 and "Portatori cronici nella colecisti" in sal["points"], "ne parla anche la lezione 4: l'argomento resta, con i progressi")
ok(not T("Shigella: patogenesi e quadro clinico"), "ne parlava solo la lezione eliminata: va via")
app.delete_material("l4")
ok(not T("Salmonella e febbre tifoide") and all(ST.get("materials", t["materialId"]) for t in ST.all("topics")), "eliminata anche l'ultima: nessun argomento orfano")

print("salvataggio dei soli campi cambiati")
mal = T("Malaria e plasmodi")
ST.patch("topics", mal["id"], {"mastery": 90})
ok(T("Malaria e plasmodi")["points"] == mal["points"] and T("Malaria e plasmodi")["mastery"] == 90, "i progressi non cancellano i punti arrivati nel frattempo")
ST.put("subjects", {"id": "s", "name": "Microbiologia", "at": 1, "real": ["Shigella"], "realLinks": {"shigella": {"t": []}, "candida": {"t": []}}})
ST.patch("subjects", "s", {"name": "Micro", "realLinks": {"malaria": {"t": ["x"]}, "candida": None}})
sj = ST.get("subjects", "s")
ok(sj["name"] == "Micro" and sj["real"] == ["Shigella"] and set(sj["realLinks"]) == {"shigella", "malaria"}, "i collegamenti si uniscono uno per uno")
ok(ST.patch("topics", "sparito", {"mastery": 10}) is None and not ST.get("topics", "sparito"), "un argomento eliminato non rinasce")

print("materia condivisa: i collegamenti viaggiano con le domande")
q = ["Malaria?", "Vaccini antinfluenzali"]
ST.patch("subjects", "s", {"real": q, "realLinks": {_real_key(q[0]): {"t": [mal["id"]], "p": {mal["id"]: mal["points"][:1]}, "no": [], "ok": 1, "asked": 5}, _real_key(q[1]): {"t": [], "p": {}, "no": [], "ok": 1}}})
name, data = app.export_pack("s")
r = app.import_pack(data)
new, tops = ST.get("subjects", r["subject"]), {t["id"]: t for t in ST.all("topics")}
l = new["realLinks"].get(_real_key(q[0])) or {}
ok(new["real"] == q and [tops[i]["title"] for i in l.get("t", [])] == ["Malaria e plasmodi"] and l["t"][0] != mal["id"] and list(l["p"].values()) == [mal["points"][:1]], "collegamento portato sul nuovo argomento")
ok("asked" not in l, "le domande già fatte sono progressi: non si esportano")
import io, zipfile  # noqa: E401,E402
z = zipfile.ZipFile(io.BytesIO(data))
pk = json.loads(z.read("pacchetto.json"))
for bad in ({"domanda": 99}, {"domanda": 0, "argomenti": [{"n": 999}, "x"], "no": [True, -1]}, "boh", {"domanda": True}):
    pk["collegamenti"].append(bad)
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z2:
    z2.writestr("pacchetto.json", json.dumps(pk))
ok(app.import_pack(buf.getvalue())["topics"] == 1, "collegamenti rovinati nel pacchetto: ignorati")
pk.pop("collegamenti")
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z2:
    z2.writestr("pacchetto.json", json.dumps(pk))
ok(app.import_pack(buf.getvalue())["topics"] == 1, "pacchetto di una versione precedente: si importa come prima")

print("\nTUTTO OK" if not fails else f"\n{len(fails)} FALLITI")
sys.exit(1 if fails else 0)
