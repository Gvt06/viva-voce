"""Per ogni grafico di CardioFisio sceglie il passo più completo (più elementi a colori pieni) per ogni vista
diversa, e lo fotografa. Scrive img2/<scena>[__<vista>].png e scelte.json."""
import json
import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
URL = (BASE / "CardioFisio.html").as_uri()
data = json.loads((BASE / "dati.json").read_text("utf-8"))
only = set(sys.argv[1:])
COUNT = """() => {
  const root = document.querySelector('.palco'); if (!root) return [-1, -1];
  let n = 0, tot = 0;
  for (const el of root.querySelectorAll('path, line, polyline, polygon, rect, circle, ellipse, text')) {
    const r = el.getBoundingClientRect(); if (r.width === 0 && r.height === 0) continue;
    let op = 1;
    for (let e = el; e && e !== root; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden') { op = 0; break; }
      op *= parseFloat(cs.opacity || '1');
    }
    const cs = getComputedStyle(el);
    const eff = op * Math.max(parseFloat(cs.strokeOpacity || '1'), parseFloat(cs.fillOpacity || '1'));
    if (eff >= 0.7) n++;
    if (eff > 0.05) tot++;
  }
  return [tot, n];
}"""


def view_sets(sc):
    base = [v for v in sc.get("viste", []) if v != "valori"]
    sets = []
    for i, st in enumerate(sc["passi"]):
        v = tuple(x for x in (st.get("viste") or base) if x != "valori")
        sets.append(v)
    distinct = []
    for v in sets:
        if v and v not in distinct:
            distinct.append(v)
    keep = [v for v in distinct if not any(set(v) < set(w) for w in distinct)]  # tengo le viste più complete
    return sets, keep


scelte = {}
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
    p.goto(URL); p.wait_for_timeout(1000)
    for sc in data["scene"]:
        sid = sc["id"]
        if only and sid not in only:
            continue
        sets, keep = view_sets(sc)
        if not keep:
            keep = [()]
        ante = (sc.get("anteprima") or {}).get("passo", 0)
        counts = []
        for i in range(len(sc["passi"])):
            p.goto(f"{URL}#/scena/{sid}?passo={i + 1}")
            p.wait_for_timeout(650)
            counts.append(p.evaluate(COUNT))
        out = []
        for v in keep:
            idx = [i for i, s in enumerate(sets) if s == v] or list(range(len(sets)))
            # i passi animati («il ciclo che scorre») danno fotografie a metà: li evito se c'è altro
            fermi = [i for i in idx if not re.search(r"scorr|animaz", sc["passi"][i].get("titolo", ""), re.I)]
            idx = fermi or idx
            # schemi: prima il più completo (tutti i blocchi), poi quello con più blocchi in evidenza; grafici: più elementi in evidenza
            best = max(idx, key=(lambda i: (counts[i][0], counts[i][1], i == ante, -i)) if sc.get("motore") == "M9"
                       else (lambda i: (counts[i][1], i == ante, -i)))
            p.goto(f"{URL}#/scena/{sid}?passo={best + 1}")
            p.wait_for_timeout(700)
            target = None
            for sel in (".palco .viste", ".palco .griglia-grafici", ".palco .motore-schemi", ".palco"):
                loc = p.locator(sel).first
                if loc.count() and (loc.bounding_box() or {}).get("width", 0) > 200:
                    target = loc
                    break
            if target is None:
                continue
            prev = None
            for _ in range(8):
                shot = target.screenshot()
                if shot == prev:
                    break
                prev = shot
                p.wait_for_timeout(700)
            name = sid + ("__" + "-".join(v) if len(keep) > 1 else "") + ".png"
            (BASE / "img2" / name).write_bytes(shot)
            out.append({"file": name, "passo": best, "viste": list(v), "elementi": counts[best][1]})
        scelte[sid] = {"conteggi": counts, "immagini": out}
        print(sid, counts, [o["passo"] + 1 for o in out], flush=True)
    b.close()
old = json.loads((BASE / "scelte.json").read_text("utf-8")) if (BASE / "scelte.json").exists() else {}
old.update(scelte)
(BASE / "scelte.json").write_text(json.dumps(old, ensure_ascii=False, indent=1), "utf-8")
print("FATTO", sum(len(v["immagini"]) for v in scelte.values()), "immagini")
