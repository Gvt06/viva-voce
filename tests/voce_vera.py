"""La voce e la trascrizione vere del sito, in un browser vero: il docente legge sei frasi e Whisper le riscrive. Non fa parte dei collaudi
automatici: usa i pacchetti veri (180 MB), già pronti in dist-prova.

    python sito/costruisci.py --prova
    uv run --with "pymupdf<2" --with python-docx --with playwright==1.63.0 python tests/voce_vera.py [chromium|webkit|firefox] [sara|nicola]
"""
from __future__ import annotations

import re
import sys
import threading

from sito_base import ROOT, browser, call, end, ok, servi, until

NAME = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
VOICE = "nicola" if "nicola" in sys.argv else "sara"
TEXTS = ["Buongiorno. Cominciamo dal ciclo cardiaco: mi descriva che cosa succede durante la sistole isovolumetrica.",
         "Bene. E perché la pressione aortica continua a salire anche dopo l'apertura della valvola semilunare?",
         "Non proprio. Il potenziale di membrana a riposo dipende soprattutto dal potassio, non dal sodio.",
         "D'accordo, passiamo oltre. Quali sono i fattori di rischio per la trombosi venosa profonda?"]
SAY = """async ([text, voice]) => {
  const t = performance.now(), r = await VV_NET('/api/voce/parla', {method: 'POST', body: JSON.stringify({text, voice})}), b = await r.arrayBuffer(), ms = performance.now() - t;
  const a = new Int16Array(b, 44), k = 44100 / 16000, n = Math.floor(a.length / k) - 1;  // a mano: il Safari di prova non ha AudioContext
  window.SUONO = Float32Array.from({length: n}, (_, i) => { let s = 0; for (let j = Math.floor(i * k); j < Math.floor((i + 1) * k); j++) s += a[j]; return s / (Math.floor((i + 1) * k) - Math.floor(i * k)) / 32768; });
  return [r.status, ms / 1000, a.length / 44100];
}"""
WRITE = """async () => { const t = performance.now(), r = await VV_NET('/api/scritto/trascrivi', {method: 'POST', body: SUONO}); return [(await r.json()).text, (performance.now() - t) / 1000]; }"""


def words(t: str) -> list[str]:
    return re.sub(r"[^\w ]", " ", t.lower().replace("'", " ")).split()


def wrong(a: list[str], b: list[str]) -> int:
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1]


srv = servi.serve(ROOT / "dist-prova")
threading.Thread(target=srv.serve_forever, daemon=True).start()
with browser(NAME) as ctx:
    page = ctx.new_page()
    page.on("console", lambda m: print("   ", m.text[:200]) if m.type in ("error", "warning") else None)
    page.goto(f"http://127.0.0.1:{srv.server_address[1]}/app/")
    until(lambda: page.evaluate("!!window.VV_SITE?.app?.S.loaded && !!navigator.serviceWorker.controller"), "il sito pronto")
    for name in ("voce", "scritto"):
        call(page, "POST", f"/api/{name}/install")
    for name in ("voce", "scritto"):
        st = until(lambda: (s := call(page, "GET", f"/api/{name}")[1]) and (s["ready"] or s["err"]) and s, f"{name} pronta", 90)
        ok(st["ready"], f"{name}: {st}")
    work = sound = bad = total = took = 0
    for t in TEXTS:
        status, secs, long = page.evaluate(SAY, [t, VOICE])
        text, wrote = page.evaluate(WRITE)
        a, b = words(t), words(text)
        work, sound, bad, total, took = work + secs, sound + long, bad + wrong(a, b), total + len(a), took + wrote
        print(f"    {long:.1f} s di voce in {secs:.1f} s, riscritta in {wrote:.1f} s: {text}", flush=True)
    ok(bad / total < 0.3, f"{NAME}, {VOICE}: {work / sound:.2f} secondi di lavoro per ogni secondo di voce; parole sbagliate {bad} su {total}; trascrizione {took / sound:.2f}")
end()
