"""Prima di cominciare si sa che il docente è un'AI: ogni pulsante da cui parte un'interrogazione ha accanto l'avviso, e durante c'è scritto «Docente AI».
Lo chiede l'articolo 50 della legge europea sull'AI. Uso: python tests/e2e_avvisi.py <cartella-screenshot>"""
import isola  # per primo: niente AI vere nei collaudi
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import fake_openai
import ui

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from vv.nome import NOME  # noqa: E402
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-avvisi-"))
KEY, PORT = "sk-or-v1-finta-abcdef0123456789", 8848
obase, orr = fake_openai.start(KEY, ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free"])
clean = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if d and not any((Path(d) / n).exists() for n in ("claude", "claude.exe", "claude.cmd")))
env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_HOME=str(TMP / "dati"), PATH=clean, VIVAVOCE_OPENROUTER_BASE=obase, VIVAVOCE_OPENROUTER_SITE=obase.removesuffix("/v1"))
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
SAYS, TEACHER, VOTE, WROTE = "Il docente è un'AI e può sbagliare.", "Docente AI", "Voto dato da un'AI: è indicativo.", "Scritta da un'AI."
GOES = {"first", "quick", "one", "quickSec", "start", "repGaps", "realQuiz", "resume"}  # le azioni che portano a un'interrogazione
IDS = ["r-go", "mc-skip", "mc-go", "o-new", "o-old"]  # e i pulsanti delle finestre che si aprono prima
fails, errs, met = [], [], set()
# {pulsante: distanza in punti dall'avviso visibile più vicino, nello stesso riquadro; -1 se non c'è}, e il contrasto più basso degli avvisi
LOOK = """([says, goes, ids]) => {
  const shown = e => e.checkVisibility({visibilityProperty: true}) && !e.closest('.sr, [aria-hidden=true]');
  const box = document.querySelector('.modal:not([hidden])') || document.querySelector('.view:not([hidden])');
  const notes = [...box.querySelectorAll('p')].filter(p => p.textContent.trim() === says && shown(p)).map(p => p.getBoundingClientRect());
  const out = {};
  for (const b of box.querySelectorAll('button')) {
    const k = goes.includes(b.dataset.act) ? b.dataset.act : ids.includes(b.id) ? b.id : '';
    if (!k || !shown(b)) continue;
    const r = b.getBoundingClientRect(), near = notes.map(n => Math.max(0, n.top - r.bottom, r.top - n.bottom));
    out[k] = Math.max(out[k] ?? -1, near.length ? Math.min(...near) : 1e6);
  }
  return out;
}"""
CONTRAST = """q => {
  const num = c => { const m = c.match(/[\\d.]+/g).map(Number); return c.startsWith('color(') ? [...m.slice(0, 3).map(x => x * 255), m[3] ?? 1] : [...m.slice(0, 3), m[3] ?? 1]; };
  const lum = c => { const [r, g, b] = c.map(x => { x /= 255; return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const e = [...document.querySelectorAll(q)].find(x => x.checkVisibility()); if (!e) return 0;
  let o = 1, back = null;
  for (let x = e; x; x = x.parentElement) { const s = getComputedStyle(x); if (!back) { const c = num(s.backgroundColor); if (c[3] === 1) back = c.slice(0, 3); else o *= +s.opacity; } }
  const f = num(getComputedStyle(e).color), ink = f.slice(0, 3).map((x, i) => x * f[3] * o + back[i] * (1 - f[3] * o)), [a, b] = [lum(ink), lum(back)].sort((x, y) => y - x);
  return (a + .05) / (b + .05);
}"""


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def req(method, path, body=None):
    r = urllib.request.Request(URL + path, method=method, headers={"X-VV-Token": TOK, "Content-Type": "application/json"}, data=None if body is None else json.dumps(body).encode())
    return json.loads(urllib.request.urlopen(r).read() or b"{}")


def until(cond, seconds=15):  # wait_for_function no: la pagina vieta di eseguire testo
    end = time.time() + seconds
    while not cond():
        if time.time() > end:
            raise SystemExit("  FAIL: aspettato troppo")
        time.sleep(0.05)


def clear(page, q, what):
    for theme in ("light", "dark"):
        page.emulate_media(color_scheme=theme)
        n, size = page.evaluate(CONTRAST, q), page.evaluate("q => parseFloat(getComputedStyle([...document.querySelectorAll(q)].find(x => x.checkVisibility())).fontSize)", q)
        ok(n >= 4.5 and size >= 14, f"{what}, tema {theme}: si legge bene ({n:.1f} a 1, {size:.0f} px)")
    page.emulate_media(color_scheme="light")


def told(page, where, *want):
    """In questa schermata ogni pulsante che comincia ha l'avviso accanto; want: quelli che ci devono essere."""
    page.wait_for_timeout(250)
    got = page.evaluate(LOOK, [SAYS, sorted(GOES), IDS])
    met.update(got)
    ok(set(want) <= set(got) and all(0 <= v <= 130 for v in got.values()), f"{where}: l'avviso è accanto a {', '.join(f'{k} ({v:.0f})' for k, v in got.items()) or 'niente'}")
    page.screenshot(path=str(OUT / f"av-{re.sub(r'[^a-z]+', '-', where.lower())}.png"))


def starts(page, q, where):
    """Parte davvero, e «Docente AI» c'è già prima che arrivi la prima domanda. Poi si butta via."""
    page.click(q)
    page.wait_for_selector("#v-session:not([hidden])")
    ok(page.is_visible(f"#ss-stage >> text={TEACHER}") and page.locator("#ss-log li").count() == 0, f"{where}: «{TEACHER}» si vede prima della prima domanda")
    until(lambda: page.inner_text("#ss-state") == "Tocca a te")


def leave(page):
    ui.menu(page, "home")
    page.click("#v-home [data-act=resumeDrop]")
    if page.is_visible("#a-yes"):
        page.click("#a-yes")
    page.wait_for_selector("#v-home [data-act=resumeDrop]", state="detached")
    ui.home(page)


def answer(page, text="La sistole è la contrazione."):
    if not page.evaluate("document.querySelector('#ss-me').classList.contains('typing')"):
        page.click("#ss-type")
    page.fill("#ans", text)
    n = page.locator("#ss-log li").count()
    page.click("#send")
    until(lambda: page.locator("#ss-log li").count() > n + 1 and page.inner_text("#ss-state") == "Tocca a te")


def data():
    titles, groups = ["Ciclo cardiaco", "Toni cardiaci", "Barocettori", "Ritorno venoso", "Compliance", "Volumi polmonari"], {}
    for k, t in enumerate(titles):
        groups[f"t{k}"] = "Cuore" if k < 3 else "Circolo"
        req("PUT", f"api/doc/topics/t{k}", {"id": f"t{k}", "subjectId": "f", "materialId": None, "materials": [], "src": "programma", "title": t, "summary": "", "points": ["Definizione", "Valori normali"], "questions": [f"Mi parli di: {t}."],
                                            "links": [], "figures": [], "mastery": 40, "attempts": 1 if k < 2 else 0, "gaps": ["Valori normali"] if k < 2 else [], "hist": [], "interval": 0, "at": k, **({"due": "2026-01-01", "lastAt": 1767225600000, "last": 40} if k < 2 else {})})
    req("PUT", "api/doc/subjects/f", {"id": "f", "name": "Fisiologia", "at": 1, "style": "equilibrato", "notes": "", "groups": groups, "real": ["Mi parli del ciclo cardiaco"],
                                      "realLinks": {"mi parli del ciclo cardiaco": {"t": ["t0"], "p": [], "ok": ["t0"], "no": []}}, "realSeen": {}})


def paths(page):
    page.goto(isola.door(URL))
    ui.ready(page)
    told(page, "Sono pronto", "first")
    clear(page, "#v-home .known", "avviso")
    page.click("#v-home [data-act=first]")
    page.wait_for_selector("#mc-skip")
    told(page, "prova del microfono", "mc-skip")
    starts(page, "#mc-skip", "Cominciamo")
    clear(page, "#ss-stage .who", TEACHER)
    page.screenshot(path=str(OUT / "av-interrogazione.png"))
    leave(page)
    told(page, "materie", "quick")
    starts(page, "#v-home [data-act=quick]", "Interrogami dalle materie")
    answer(page)
    ui.menu(page, "home")
    page.reload()
    page.wait_for_selector("#v-home [data-act=resume]")
    told(page, "Riprendi", "resume")
    ui.subject(page, "Fisiologia")
    told(page, "materia", "quick")
    clear(page, "#sj-top .known", "avviso nella materia")
    page.click("#sj-top [data-act=quick]")
    page.wait_for_selector("#o-new")
    told(page, "una a metà", "o-new", "o-old")
    ok(page.evaluate("document.getElementById(document.querySelector('#m-body').getAttribute('aria-describedby'))?.textContent") == SAYS, "nelle finestre il cursore va su un pulsante: il lettore di schermo legge anche l'avviso")
    starts(page, "#o-new", "Inizia una nuova")
    leave(page)
    ui.subject(page, "Fisiologia")
    page.click("#sj-list .gt")
    told(page, "capitolo aperto", "quickSec")
    page.click("#sj-list .topics .th")
    told(page, "argomento aperto", "one")
    clear(page, "#sj-list .tb .known", "avviso nell'argomento")
    starts(page, "#sj-list .topics [data-act=one]", "Interrogami su questo")
    leave(page)
    for k, btn in (("real", "realQuiz"), ("find", "")):
        ui.subject(page, "Fisiologia"); ui.pane(page, k)
        if k == "find" and page.get_attribute("#sj-list .gt", "aria-expanded") == "false":
            page.click("#sj-list .gt")
        told(page, f"pagina {k}", *filter(None, [btn or "quickSec"]))
    ui.subject(page, "Fisiologia")
    page.click("#sj-top [data-act=custom]")
    for k in ("esame", "allenamento", "flash", "lacune"):
        page.click(f"#md-{k}")
        told(page, f"scelta, {k}", "start")
    clear(page, "#su-sum .known", "avviso nella scelta")
    starts(page, "#su-go", "Ripasso lacune")
    leave(page)


def written(page):
    ui.subject(page, "Fisiologia")
    if page.get_attribute("#sj-list .gt", "aria-expanded") == "false":
        page.click("#sj-list .gt")
    if not page.is_visible("#sj-list [data-act=explain]"):
        page.click("#sj-list .topics .th")
    page.click("#sj-list [data-act=explain]")
    page.wait_for_selector(f"#v-explain >> text={WROTE}")
    until(lambda: page.is_enabled("#ex-regen"))
    told(page, "spiegazione", "one")
    ok(page.is_visible(f"#v-explain >> text={WROTE}"), "spiegazione: c'è scritto che l'ha scritta un'AI")
    clear(page, "#ex-ai", "«Scritta da un'AI.»")
    items = [x for i in range(5) for x in ({"who": "prof", "text": f"Domanda {i}"}, {"who": "stu", "text": "Risposta"})]
    rep = {"voto": 26, "lode": False, "giudizio": "Bene.", "forza": [], "ripasso": [], "espo": [], "domande": [], "args": [{"topicId": "t0", "title": "Ciclo cardiaco", "score": 50, "comment": "", "gaps": ["Valori normali"]}]}
    now = int(time.time()) * 1000
    req("PUT", "api/doc/sessions/x", {"id": "x", "subjectId": "f", "subjectName": "Fisiologia", "mode": "esame", "at": now - 600000, "end": now, "items": items, "evals": [], "map": {"A1": "t0"}, "report": rep})
    req("PUT", "api/doc/sessions/y", {"id": "y", "subjectId": "f", "subjectName": "Fisiologia", "mode": "esame", "at": now - 900000, "end": now, "items": items, "evals": [], "map": {"A1": "t0"}, "report": {**rep, "args": []}})
    page.goto(isola.door(URL))
    ui.home(page)
    ui.menu(page, "history")
    told(page, "storico", "one")
    for sid, act in (("x", "repGaps"), ("y", "quick")):
        ui.menu(page, "history")
        page.click(f"#v-history [data-act=openRep][data-id={sid}]")
        told(page, f"verbale {sid}", act)
        ok(page.is_visible(f"#v-report .wine >> text={VOTE}"), "verbale: vicino al voto c'è scritto che lo ha dato un'AI")
    clear(page, "#v-report .known", "avviso nel verbale")
    page.click("#v-report [data-act=repCopy]")
    page.wait_for_selector("#note:has-text('Verbale copiato')")
    copied = page.evaluate("navigator.clipboard.readText()").splitlines()
    ok(copied[0].startswith("Verbale") and copied[-1] == f"Testo generato con un'AI da {NOME}.", f"verbale copiato: l'ultima riga dice chi l'ha scritto {copied[-1]!r}")
    req("PUT", "api/settings", {"openrouterKey": ""})
    page.goto(isola.door(URL))
    ui.home(page)
    page.click("#v-home [data-act=quick]")
    page.click("#m-body [data-act=connectOr]")
    page.wait_for_selector("#or-reopen")
    other = page.context.new_page()
    other.goto(page.get_attribute("#or-reopen", "href"))
    page.bring_to_front()
    page.wait_for_selector("#r-go", timeout=30000)
    told(page, "AI appena collegata", "r-go")
    starts(page, "#r-go", "AI appena collegata")


code = (ROOT / "web/app.js").read_text("utf-8")
acts = {m[1] for m in re.finditer(r"^  (\w+): (.*(?:\n    .*)*)", code[code.index("const ACT = {"):], re.M) if re.search(r"\b(?:startSession|quick|resume)\((?!true\))", m[2])}
ok(acts - {"resumeEnd"} == GOES, f"le strade per cominciare sono quelle controllate qui {sorted(acts ^ GOES)}")
try:
    for _ in range(50):
        try:
            urllib.request.urlopen(URL + "api/ping", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    TOK = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)
    req("PUT", "api/settings", {"openrouterKey": KEY, "tts": False})
    data()
    orr["wait"] = 0.4  # il tempo di guardare la schermata prima della domanda
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 375, "height": 812}, has_touch=True, permissions=["clipboard-read", "clipboard-write"]).new_page()
        page.set_default_timeout(15000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        try:
            paths(page)
            written(page)
        except Exception:
            page.screenshot(path=str(OUT / "av-fermo.png"))
            raise
        ok(GOES <= met and set(IDS) - {"mc-go"} <= met, f"viste tutte le strade {sorted((GOES | set(IDS)) - met)}")
        ok(not errs, f"nessun errore nella pagina {errs}")
        b.close()
finally:
    srv.terminate()
print("Tutto bene" if not fails else f"{len(fails)} problemi")
sys.exit(bool(fails))
