"""Trasforma CardioFisio in una materia pronta per Viva voce (file .vivavoce):
un argomento per ogni grafico, con i passi come punti attesi, «Da ricordare» come sintesi, le domande del docente
e di verifica, e le immagini dei grafici descritte con la spiegazione passo per passo. In più i valori di riferimento e le formule."""
import json
import re
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
data = json.loads((BASE / "dati.json").read_text("utf-8"))
extra = json.loads((BASE / "dati-extra.json").read_text("utf-8"))
scelte = json.loads((BASE / "scelte.json").read_text("utf-8"))

gruppi = [g for arr in extra["gruppi"] for g in arr if isinstance(g, dict) and "voci" in g and "argomento" in g]
formule = max((a for a in extra["formule"] if a and isinstance(a[0], dict) and "formula" in a[0]), key=len, default=[])
domande = {}
for q in data["domande"]:
    domande.setdefault(q.get("scena"), []).append(q)
SCHEMI = {"M9"}  # motore degli schemi a blocchi


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()


def short(t, n):
    t = clean(t)
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + "…"


materiali, figure, argomenti = [], [], []
for arg in sorted(data["argomenti"], key=lambda a: a["id"]):
    num = int(arg["id"][1:])
    mkey = f"m{num}"
    materiali.append({"key": mkey, "name": f"CardioFisio {num}. {arg['titolo']}", "chars": 0})
    scene = sorted([s for s in data["scene"] if s["id"].startswith(arg["id"] + "-")], key=lambda s: s["id"])
    for n, sc in enumerate(scene, 1):
        passi = [p for p in sc["passi"] if clean(p.get("testo"))]
        qs = domande.get(sc["id"], [])
        aula = [clean(q.get("domanda")) for q in sc.get("domandeAula") or [] if clean(q.get("domanda"))]
        verifica = []
        for q in qs:
            opz = q.get("opzioni") or []
            ok = opz[q["corretta"]] if isinstance(q.get("corretta"), int) and q["corretta"] < len(opz) else ""
            verifica.append((clean(q.get("testo")), clean(ok), clean(q.get("spiegazione"))))
        # descrizione della figura: cosa mostra, passo per passo (serve al docente per valutare chi la commenta)
        desc = " ".join(f"{clean(p.get('titolo'))}: {short(p.get('testo'), 260)}" for p in passi)
        imgs = scelte.get(sc["id"], {}).get("immagini", [])
        fkeys = []
        for k, im in enumerate(imgs):
            key = re.sub(r"[^\w-]", "", f"{sc['id']}-{k + 1}")[:40]
            viste = f" ({', '.join(im['viste'])})" if len(imgs) > 1 and im["viste"] else ""
            figure.append({"key": key, "material": mkey, "page": n, "kind": "schema" if sc.get("motore") in SCHEMI else "grafico",
                           "caption": f"Grafico {n} – {sc['titolo']}", "context": arg["titolo"], "useful": True,
                           "title": short(sc["titolo"] + viste, 150),
                           "desc": short(f"Grafico di CardioFisio «{sc['titolo']}»{viste}. {desc}", 2900),
                           "questions": (aula or [f"Mi descriva questo grafico: {sc['titolo']}."])[:2], "_file": im["file"]})
            fkeys.append(key)
        punti = [f"{clean(p.get('titolo'))}: {short(p.get('testo'), 560)}" for p in passi]
        if sc.get("enfasi"):
            punti.append(f"Da ricordare: {short(sc['enfasi'], 560)}")
        for q in sc.get("domandeAula") or []:
            if clean(q.get("risposta")):
                punti.append(f"{short(q.get('domanda'), 200)} → {short(q.get('risposta'), 360)}")
        for t, ok, sp in verifica:
            punti.append(f"{short(t, 200)} → {ok}. {short(sp, 340)}")
        argomenti.append({"title": short(sc["titolo"], 150), "summary": short(sc.get("enfasi") or (passi[0]["testo"] if passi else ""), 690),
                          "points": punti[:24], "questions": (aula + [t for t, _, _ in verifica])[:6],
                          "links": [], "src": "materiale", "material": mkey, "figures": fkeys})
    for g in [g for g in gruppi if g["argomento"] == arg["id"]]:
        argomenti.append({"title": short(f"Valori di riferimento: {g.get('titolo', '')}", 150),
                          "summary": "Valori normali da sapere a memoria, utili nelle domande flash.",
                          "points": [f"{clean(v.get('grandezza'))}: {clean(v.get('valore'))}" for v in g["voci"]][:24],
                          "questions": [f"Quanto vale normalmente {clean(v.get('grandezza')).lower()}?" for v in g["voci"][:3]],
                          "links": [], "src": "materiale", "material": mkey, "figures": []})
materiali.append({"key": "m99", "name": "CardioFisio: formule", "chars": 0})
argomenti.append({"title": "Formule della fisiologia cardiovascolare", "summary": "Le formule del corso, con i valori a riposo.",
                  "points": [f"{clean(f.get('nome'))}: {clean(f.get('formula'))}" + (f" ({clean(f.get('nota'))})" if f.get("nota") else "")
                             for f in formule][:24],
                  "questions": [f"Come si calcola {clean(f.get('nome')).lower()}?" for f in formule[:4]],
                  "links": [], "src": "materiale", "material": "m99", "figures": []})

pack = {"formato": "vivavoce-pacchetto", "versione": 1, "app": "1.2.0",
        "materia": {"name": "Fisiologia cardiovascolare",
                    "notes": "Interroga partendo dai grafici: chiede di descrivere assi, fasi e valori, e cosa cambia quando si modifica un parametro "
                             "(frequenza, precarico, postcarico, contrattilità). Vuole i meccanismi, la loro regolazione e i valori normali.",
                    "style": "equilibrato"},
        "materiali": materiali, "argomenti": argomenti,
        "figure": [{k: v for k, v in f.items() if k != "_file"} for f in figure]}
out = BASE / "Fisiologia cardiovascolare - CardioFisio.vivavoce"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("pacchetto.json", json.dumps(pack, ensure_ascii=False, indent=1))
    for f in figure:
        z.write(BASE / "img2" / f["_file"], f"figure/{f['key']}.png")
print(out.name, f"{out.stat().st_size / 1e6:.1f} MB:", len(argomenti), "argomenti,", len(figure), "grafici,", len(materiali), "materiali")
