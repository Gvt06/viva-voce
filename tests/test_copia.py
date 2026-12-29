"""«Salva una copia» e «Carica una copia»: tutto quello che serve per passare a un altro dispositivo, mai una chiave; caricarla aggiunge e non toglie
niente; una copia rovinata non cambia niente.
Uso: python tests/test_copia.py"""
import isola  # noqa: F401  (per primo)
import io
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from copia_finta import DAY, HALF, KEYS, T0, TOKEN, app, dump, every, exam, fill, load, lost, png, same, save, topic  # noqa: E402
from vv import copia, server  # noqa: E402
from vv.store import COLLS  # noqa: E402

FAILS = []
def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


# ------------------------------------------------------------ andata e ritorno
a = fill(app())
data = save(a)
b = app()
got = copia.look(b, data)
ok(got["kind"] == "copia" and [m["name"] for m in got["subjects"]] == ["Fisiologia", "Anatomia"] and got["topics"] == 2 and got["sessions"] == 1 and got["at"] > T0,
   f"prima di caricarla si sa che cosa c'è: {got}")
ok(dump(b) == dump(app()), "guardarla non cambia niente")
load(b, data)
ok(not same(dump(a), dump(b)), f"in un dispositivo nuovo torna tutto uguale: argomenti, voti, grafici, testi, interrogazione a metà {same(dump(a), dump(b))}")
ok(all(b.store.settings.get(k) == v for k, v in {"tts": False, "rate": 1.25, "autoSend": False, "tier": "default", "hideDays": True}.items()), "e anche le abitudini (ritmo, invio, voce spenta)")
ok(server.App(b.root).store.get("topics", "t1") == a.store.get("topics", "t1"), "dopo aver chiuso e riaperto c'è ancora")

full = every(app())
absent = [f"{c}.{k.rstrip('!')}" for c, types in copia.TYPES.items() for k in types if not any(k.rstrip("!") in d for d in dump(full)[c].values())]
ok(not absent and not lost(full.root), f"ogni campo che l'app scrive va e torna, anche i meno frequenti {absent} {lost(full.root)}")

# ------------------------------------------------------------ mai chiavi, accessi o cartelle
z = zipfile.ZipFile(io.BytesIO(data))
raw = b"\n".join([*(i.filename.encode() for i in z.infolist()), *(z.read(i) for i in z.infolist())])
bad = [x for x in [*KEYS.values(), TOKEN, "FINT", "westeurope", str(a.root), a.root.name, os.path.expanduser("~"), "Voce di questo PC", "%PDF"] if x.encode() in raw]
ok(not bad, f"nella copia non ci sono chiavi, accessi, cartelle personali o file originali {bad}")
ok(set(b.store.settings) <= {"tts", "rate", "autoSend", "tier", "hideDays"}, f"solo le impostazioni previste: {sorted(b.store.settings)}")
sly = {**json.loads(z.read("copia.json")), "impostazioni": {"openrouterKey": "sk-or-di-un-altro", "provider": "groq", "tts": False, "rate": "tanto"}}


def with_file(data, **files):
    """La stessa copia con qualche file cambiato."""
    old, out = zipfile.ZipFile(io.BytesIO(data)), io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new:
        for i in old.infolist():
            if files.get(i.filename.replace(".", "_").replace("/", "__"), b"") is not None:
                new.writestr(i.filename, files.get(i.filename.replace(".", "_").replace("/", "__")) or old.read(i))
        for k, v in files.get("extra", {}).items():
            new.writestr(k, v)
    return out.getvalue()


c = app()
load(c, with_file(data, copia_json=json.dumps(sly).encode()))
ok("openrouterKey" not in c.store.settings and "provider" not in c.store.settings and "rate" not in c.store.settings and c.store.settings["tts"] is False,
   "una copia preparata da altri non può mettere una chiave o un valore strano")

# ------------------------------------------------------------ due dispositivi usati tutti e due
pc, phone = fill(app()), app()
load(phone, save(pc))
pc.store.put("topics", {**pc.store.get("topics", "t1"), "mastery": 90, "attempts": 3, "lastAt": T0 + 5 * DAY, "gaps": [], "asked": {"q1": 5, "q2": 9}})
pc.store.put_session({"id": "x2", "subjectId": "s1", "subjectName": "Fisiologia", "mode": "flash", "at": T0 + 5 * DAY, "items": []})
phone.store.put("topics", {**phone.store.get("topics", "t2"), "mastery": 40, "attempts": 1, "lastAt": T0 + 6 * DAY, "asked": {"q3": 7}})
phone.store.put_session({"id": "x3", "subjectId": "s1", "subjectName": "Fisiologia", "mode": "esame", "at": T0 + 6 * DAY, "items": []})
phone.store.patch("subjects", "s1", {"exam": "2027-03-03", "groups": {"t2": "Vasi"}, "real": ["Domanda vera?", "Un'altra?"]})
phone.store.put("subjects", {"id": "s3", "name": "Solo sul telefono", "notes": "", "style": "equilibrato", "at": T0 + 6 * DAY})
phone.store.update_settings({"rate": 0.9})
before = dump(pc)
load(pc, save(phone))
now = dump(pc)
ok(now["topics"]["t1"] == before["topics"]["t1"] and now["topics"]["t2"]["mastery"] == 40, "di ogni argomento resta il progresso più recente, da qualunque parte sia")
ok(set(now["sessions"]) == {"x1", "x2", "x3"}, "i verbali si uniscono")
ok(set(now["subjects"]) == {"s1", "s2", "s3"} and now["subjects"]["s1"]["exam"] == "2027-03-03" and now["subjects"]["s1"]["groups"] == {"t1": "Cuore", "t2": "Vasi"}
   and now["subjects"]["s1"]["real"] == ["Domanda vera?", "Un'altra?"], "le materie si uniscono, con le domande vere e i gruppi")
ok(pc.store.settings["rate"] == 1.25 and pc.store.settings["openrouterKey"] == KEYS["openrouterKey"], "le impostazioni e le chiavi di qui restano")
again = dump(pc)
load(pc, save(phone))
ok(not same(again, dump(pc)), "caricarla due volte non cambia niente")
old = save(pc)
pc.store.patch("materials", "m1", {"queued": 1})
pc.store.put("topics", {**pc.store.get("topics", "t2"), "mastery": 80, "lastAt": T0 + 9 * DAY})
load(pc, old)
ok(pc.store.get("topics", "t2")["mastery"] == 80, "una copia vecchia non riporta indietro i progressi")
ok(not server.copia._clean(json.loads(zipfile.ZipFile(io.BytesIO(save(pc))).read("dati.json")))["materials"]["m1"].get("queued"), "un'analisi in attesa di là non parte da sola qui")
ok(any(p.name.startswith("prima-di-una-copia") for p in (pc.root / "backup").iterdir()), "sul computer resta una copia di com'era prima")

# stesso file rianalizzato da una parte sola: valgono gli argomenti nuovi, senza doppioni
one, two = fill(app()), app()
load(two, save(one))
for t in ("t1", "t2"):
    one.store.delete("topics", t)
one.store.put("topics", topic("n1", title="Nuovo"))
one.store.patch("materials", "m1", {"analyzedAt": T0 + 8 * DAY})
two_now = save(two)
load(two, save(one))
ok(set(dump(two)["topics"]) == {"n1", "t1"} and dump(two)["topics"]["t1"]["mastery"] == 70,
   f"file rianalizzato di là: valgono gli argomenti nuovi, e quello già studiato qui resta con il suo progresso ({sorted(dump(two)['topics'])})")
load(one, two_now)
ok(set(dump(one)["topics"]) == {"n1", "t1"}, "e una copia di prima riporta solo quello che si era studiato, non i doppioni")

# ------------------------------------------------------------ copie rovinate o strane
d = fill(app())
was = dump(d)


def refused(data, what, words):
    for fn in (copia.look, load):
        try:
            fn(d, data)
        except ValueError as e:
            if not re.search(words, str(e)):
                ok(False, f"{what}: messaggio «{e}»")
                return
        else:
            ok(False, f"{what}: accettata da {fn.__name__}")
            return
    ok(not same(was, dump(d)), f"{what}: lo dice e non cambia niente")


middle = bytearray(data)
info = z.getinfo("figure/m1-p1.png")
at = data.index(png("f1")[:60])
middle[at + 30] ^= 0xFF
refused(data[:len(data) // 2], "copia a metà", "rovinata|incompleta")
refused(bytes(middle), "un grafico rovinato", "rovinata|incompleta")
refused(b"non e uno zip", "un file qualunque", "copia")
refused(with_file(data, copia_json=None), "uno zip qualunque", "copia")
refused(with_file(data, dati_json=b"{ rotto"), "dati illeggibili", "rovinata|incompleta")
refused(with_file(data, dati_json=b"[1, 2]"), "dati di un'altra forma", "rovinata|incompleta")
refused(with_file(data, copia_json=json.dumps({**json.loads(z.read("copia.json")), "versione": 2}).encode()), "copia di una versione futura", "ggiorna")
nasty = "<meta http-equiv=refresh content=0;url=//male.example>"
docs = json.loads(z.read("dati.json"))
docs["topics"] += [{"id": "../../x", "subjectId": "s1", "title": "x"}, {"id": "orfano", "subjectId": "non-c-e", "title": "x"}, "testo", {"id": "senza", "subjectId": "s1", "title": 5},
                   {"id": "a-capo\n", "subjectId": "s1", "title": "x"}, {"id": "strano", "subjectId": "s1", "title": "Strano", "points": "abc", "mastery": "tanto", "hist": {}, "altro": nasty}]
docs["materials"][0].update(linked=nasty, altro=nasty)
docs["subjects"][0].update(altro=nasty, realLinks={"k1": {"t": "t1"}, "k2": {"t": ["t1"]}})
docs["figures"] += [{"id": "f7", "subjectId": "s1", "materialId": "m1", "file": "../../fuori.png"}, {"id": "f8", "subjectId": "s1", "materialId": "m1", "file": "senza.png"}]
docs["sessions"] += [{"id": "a/b"}, 7]
e = app()
load(e, with_file(data, dati_json=json.dumps(docs).encode(), extra={"figure/../../fuori.png": png("x"), "materiali/../../fuori.txt": b"x", "figure/finta.png": b"<svg onload=1>", "altro.exe": b"MZ"}))
got = dump(e)
strange = e.store.get("topics", "strano")
ok(set(got["topics"]) == {"t1", "t2", "strano"} and strange == {"id": "strano", "subjectId": "s1", "title": "Strano"}, f"i dati strani si scartano, il resto entra ({sorted(got['topics'])}, {strange})")
ok(nasty not in json.dumps(got, default=str) and got["subjects"]["s1"]["realLinks"] == {"k2": {"t": ["t1"]}} and got["materials"]["m1"]["name"] == "Dispensa",
   f"quello che non è previsto, o ha un'altra forma, resta fuori ({got['subjects']['s1'].get('realLinks')})")
ok(set(got["figures"]) == {"f1", "f2"} and set(got["figure"]) == {"m1-p1.png", "m1-p2.png"} and set(got["sessions"]) == {"x1"} and not list(e.root.parent.glob("fuori*")) and not (e.root.parent.parent / "fuori.png").exists(),
   "niente file fuori dalla cartella, e un grafico entra solo se è un PNG")

# una copia preparata apposta: quello che la pagina scrive senza virgolette (voti, pagine) dev'essere un numero, o non entra
docs = json.loads(z.read("dati.json"))
good = exam("x1")
docs["sessions"] = [exam("v1", report={**good["report"], "voto": nasty}), exam("v2", report={**good["report"], "args": [{**good["report"]["args"][0], "score": nasty}]}),
                    exam("v3", items=[{"who": "fb", **good["evals"][0], "score": nasty}]), exam("v4", items=["testo", 7]), exam("v5", report2={"voto": [nasty]}), good]
docs["materials"][0]["lessons"]["list"][1]["page"] = nasty
e = app()
load(e, with_file(data, dati_json=json.dumps(docs).encode()))
ok(nasty not in json.dumps(dump(e), default=str) and set(dump(e)["sessions"]) == {"v1", "v2", "v3", "v4", "v5", "x1"} and dump(e)["sessions"]["x1"] == good,
   "una copia preparata apposta non mette codice al posto di voti e pagine; il resto entra")
docs, stuck = json.loads(z.read("dati.json")), []
for k, v in [("items", [None]), ("items", None), ("items", [{"who": "stu", "text": 5}]), ("turns", None), ("turns", ["testo"]), ("evals", [{"score": nasty}]), ("map", []), ("figs", None),
             ("system", 5), ("cfg", {"plan": [None]}), ("principale", nasty), ("subjectId", "altra")]:
    docs["current"], e = {**HALF, k: v}, app()
    load(e, with_file(data, dati_json=json.dumps(docs).encode()))
    if e.store.current or set(dump(e)["topics"]) != {"t1", "t2"}:
        stuck.append((k, v))
ok(not stuck, f"un'interrogazione a metà che la pagina non saprebbe riprendere resta fuori, il resto entra {stuck}")
e = fill(app())
was = dump(e)
docs = json.loads(z.read("dati.json"))
docs["figures"].append({**docs["figures"][0], "id": "f9", "file": "nuovo.png"})
more = with_file(data, dati_json=json.dumps(docs).encode(), extra={"figure/nuovo.png": png("f9")})
join, room = copia.merge, OSError(28, "No space left on device")
for err, words in ((KeyError("un caso che non avevo previsto"), "rovinata"), (room, "space")):
    def broken(*_):
        raise err
    copia.merge = broken
    try:
        load(e, more)
        ok(False, "una copia che non si riesce a unire è stata accettata")
    except (ValueError, OSError) as x:
        ok(words in str(x) and not same(was, dump(e)), f"si ferma a metà: lo dice, e non restano grafici a metà ({x}) {same(was, dump(e))}")
copia.merge = join

# ------------------------------------------------------------ qualunque valore in qualunque campo: o entra bene, o resta fuori
for raw in ("NaN", "Infinity", "-Infinity", "1e999"):
    refused(with_file(data, dati_json=z.read("dati.json").replace(b'"mastery": 70', f'"mastery": {raw}'.encode())), f"un numero che la pagina non sa leggere ({raw})", "rovinata")
half = with_file(data, dati_json=z.read("dati.json").replace(b"Argomento t1", b"Cuore \\ud83e"))
e = app()
load(e, half)
e.store.patch("subjects", "s1", {"notes": "dopo"})
ok(server.App(e.root).store.get("subjects", "s1")["notes"] == "dopo" and "Cuore" in e.store.get("topics", "t1")["title"], "un'emoji tagliata a metà: il resto si salva")
whole, wrong = json.loads(zipfile.ZipFile(io.BytesIO(save(full))).read("dati.json")), {}
odd = [None, True, -1, 1e300, "", nasty, [], [None], [[]], [["m1", "l1", "x"]], {}, {"a": None}, {"list": [{}]}]
crash, said = server.segnala.crash, []
server.segnala.crash = lambda *a: said.append(sys.exc_info()[1])  # si apre, ma qualcosa è andato storto lo stesso
paths = [(c, k) for c in (*copia.TYPES, "current") for k in {k for d in ([whole[c]] if c == "current" else whole[c]) for k in d}]
for v in odd:
    for c, field in paths:
        docs = {**whole, c: {**whole[c], field: v} if c == "current" else [{**d, field: v} for d in whole[c]]}
        try:
            got = copia._clean(json.loads(json.dumps(docs)))
            full.store.data, full.store.sessions, full.store.current = {**full.store.data, **{n: got[n] for n in COLLS}}, got["sessions"], got["current"]
            full.arrange()
            json.dumps(full.state(), allow_nan=False)
            for s in list(full.store.data["subjects"]):
                full.export_pack(s)
            if said:
                raise said.pop()
        except Exception as x:
            wrong[f"{c}.{field} = {json.dumps(v)[:20]}"] = f"{type(x).__name__}: {x}"[:120]
server.segnala.crash = crash
ok(not wrong, f"{len(odd) * len(paths)} copie con un campo sbagliato: l'app si apre sempre ({len(wrong)} no: {dict(list(wrong.items())[:6])})")
copia.ONE_MAX, most = 10_000, copia.ONE_MAX
refused(with_file(data, extra={"materiali/m1.txt.bis": b"0" * 20_000}), "un file che da compresso è piccolo e poi riempie la memoria", "troppo grande")
copia.ONE_MAX = most

# ------------------------------------------------------------ un pacchetto si riconosce, e le rotte
_, pack = a.export_pack("s1")
ok(copia.look(b, pack)["kind"] == "pacchetto", "un pacchetto di una materia si riconosce: la pagina lo importa come tale")
srv, a = server.serve(a.root, 0)
port = a.port
threading.Thread(target=srv.serve_forever, daemon=True).start()


def call(method, path, body=None, token=True):
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, method=method, headers={"X-VV-Token": a.token if token else "no"})
    try:
        with urllib.request.urlopen(r, timeout=20) as x:
            return x.status, x.read(), dict(x.headers)
    except urllib.error.HTTPError as x:
        return x.code, x.read(), dict(x.headers)


st, body, heads = call("GET", "/api/copia")
ok(st == 200 and zipfile.ZipFile(io.BytesIO(body)).testzip() is None and ".vivavoce" in heads.get("Content-Disposition", ""), f"la pagina la scarica ({st}, {len(body)} byte)")
ok(call("GET", "/api/copia", token=False)[0] == 403 and call("POST", "/api/copia", body, token=False)[0] == 403, "senza permesso no")
st, res, _ = call("POST", "/api/copia/guarda", body)
ok(st == 200 and json.loads(res)["topics"] == 2, "la pagina la guarda")
ok(call("POST", "/api/copia", body)[0] == 200 and call("POST", "/api/copia", b"PK rotta")[0] == 400, "la carica, e se è rovinata lo dice")
srv.shutdown()

if FAILS:
    print(f"\n{len(FAILS)} controlli falliti:", *FAILS, sep="\n  ")
    sys.exit(1)
print("ALL OK")
