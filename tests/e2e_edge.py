"""Collaudo nel browser delle voci naturali di Microsoft Edge. Prima la pagina nascosta vera (web/edge-voce.js) con una sintesi
simulata, poi l'interfaccia con un Edge finto: voce pronta senza fare niente, pausa, stop, ripieghi, Edge che manca.
Uso: python tests/e2e_edge.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente programmi veri nei collaudi)
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import ui

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-edge-"))
LOG, MODO = TMP / "edge.log", TMP / "modo"
FAKE = [sys.executable, str(ROOT / "tests" / "fake_edge.py")]
fails, servers = [], []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


def until(fn, secs=12):
    t = time.time()
    while time.time() - t < secs:
        if fn():
            return True
        time.sleep(0.05)
    return False


def log(ev=None):
    rows = [json.loads(x) for x in LOG.read_text("utf-8").splitlines()] if LOG.exists() else []
    return [r for r in rows if ev is None or r["ev"] == ev]


class Srv:
    def __init__(self, port, home, edge):
        env = dict(os.environ, VIVAVOCE_VOCE_BASE="http://127.0.0.1:9", VIVAVOCE_HOME=str(TMP / home), FAKE_CLAUDE_PY=sys.executable,
                   PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"], VIVAVOCE_EDGE=json.dumps(edge) if edge else "no",
                   FAKE_EDGE_LOG=str(LOG), FAKE_EDGE_MODO=str(MODO), FAKE_EDGE_PASSO="0.5")
        env.pop("ANTHROPIC_API_KEY", None)
        self.p = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(port)], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        servers.append(self)
        self.url = f"http://127.0.0.1:{port}/"
        until(self.up)
        self.tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(self.url)).read().decode()).group(1)

    def up(self):
        try:
            return urllib.request.urlopen(self.url + "api/ping", timeout=1).status == 200
        except OSError:
            return False

    def req(self, method, path, doc=None):
        r = urllib.request.Request(self.url + path, data=json.dumps(doc).encode(), method=method, headers={"X-VV-Token": self.tok, "Content-Type": "application/json"})
        return urllib.request.urlopen(r, timeout=30).read()

    def seed(self):
        self.req("PUT", "api/settings", {"micChecked": True, "onboarded": True})
        self.req("PUT", "api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
        self.req("PUT", "api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "materialId": None, "materials": [], "src": "programma", "title": "Ciclo cardiaco",
                 "summary": "", "points": ["Sistole e diastole"], "questions": [], "links": [], "figures": [], "mastery": 0, "attempts": 0, "last": None,
                 "lastAt": None, "due": None, "interval": 0, "gaps": [], "hist": [], "at": 1,
                 "explain": {"text": EXPLAIN, "at": int(time.time() * 1000), "figCodes": {}}})


EXPLAIN = ("La gittata sistolica dipende dal precarico e dalla contrattilità del cuore, e aumenta quando il ritorno venoso distende di più le fibre del ventricolo. "
           "Quando aumenta il ritorno venoso aumenta anche la forza della contrazione successiva, senza che serva l'intervento dei nervi o degli ormoni circolanti. "
           "Questo è il meccanismo di Frank e Starling, che adatta la gittata al ritorno venoso e tiene in equilibrio il cuore destro e il cuore sinistro. "
           "Un aumento della contrattilità sposta la curva verso l'alto e a sinistra: a parità di riempimento il cuore espelle più sangue a ogni battito.")
# sintesi simulata per la pagina nascosta: voci come in Edge su Windows, cancel() come in Chromium (errore «interrupted» in ritardo)
SYNTH = r"""
(() => {
  const S = window.__s = {said: [], cancels: 0, late: LATE, fail: -1};
  let q = [], cur = null, t = 0;
  window.SpeechSynthesisUtterance = class { constructor(x) { this.text = x; } };
  const V = n => ({name: n + ' - Italian (Italy)', lang: 'it-IT'});
  const all = [V('Microsoft Elsa'), V('Microsoft Cosimo'), V('Microsoft Elsa Online (Natural)'), V('Microsoft Isabella Online (Natural)'), V('Microsoft Diego Online (Natural)'),
    V('Microsoft Giuseppe Multilingual Online (Natural)'), {name: 'Microsoft Aria Online (Natural) - English', lang: 'en-US'}];
  const t0 = performance.now();
  const next = () => { cur = q.shift(); synth.speaking = !!cur; synth.pending = !!q.length; if (!cur) return;
    S.said.push([cur.text, cur.voice.name, cur.rate]); const u = cur;
    setTimeout(() => u.onstart && u === cur && u.onstart({}), 10);
    t = setTimeout(() => { cur = null; if (S.said.length - 1 === S.fail) u.onerror && u.onerror({error: 'network'}); else u.onend && u.onend({}); next(); }, 150); };
  const synth = {speaking: false, pending: false, getVoices: () => performance.now() - t0 < S.late ? [] : all,
    speak(u) { q.push(u); synth.pending = true; if (!cur) next(); },
    cancel() { S.cancels++; clearTimeout(t); const old = [cur, ...q].filter(Boolean); q = []; cur = null; synth.speaking = synth.pending = false; setTimeout(() => old.forEach(u => u.onerror && u.onerror({error: 'interrupted'})), 20); }};
  Object.defineProperty(window, 'speechSynthesis', {value: synth, configurable: true});
  window.close = () => { S.closed = true; };
})();
"""


def say(s, parts, seq, voce="isabella", ritmo=1):
    try:
        return [json.loads(x) for x in s.req("POST", "api/edge/parla", {"parti": parts, "voce": voce, "ritmo": ritmo, "seq": seq}).decode().splitlines()]
    except urllib.error.HTTPError as e:
        return [{"ev": "http", "m": json.loads(e.read())["error"]}]


try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])

        print("== pagina nascosta vera, sintesi simulata")
        # «Edge» qui apre un processo che scrive il suo indirizzo e aspetta: la pagina la apre Playwright
        opener = [sys.executable, "-c", "import json,sys,time;open(sys.argv[1],'w').write(next(a for a in sys.argv if a.startswith('--app='))[6:]);time.sleep(90)", str(TMP / "url")]
        s = Srv(8832, "pagina", opener)
        s.req("POST", "api/edge/pronta", {})
        ok(until(lambda: (TMP / "url").exists() and (TMP / "url").read_text()), "the program opens its page")
        ctx = b.new_context(bypass_csp=True)
        ctx.add_init_script(SYNTH.replace("LATE", "400"))
        page = ctx.new_page(); errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto((TMP / "url").read_text())
        ev = [None]

        def bg(fn):  # la richiesta parte da un altro thread: Playwright resta libero di far girare la pagina
            ev[0] = None
            th = threading.Thread(target=lambda: ev.__setitem__(0, fn()), daemon=True)
            th.start()
            return th

        def done(th, secs=15):
            t = time.time()
            while th.is_alive() and time.time() - t < secs:
                page.wait_for_timeout(50)
            return ev[0]
        F = ["Buongiorno, si accomodi.", "Mi parli della Shigella.", "", "Quale tossina produce?"]
        out = done(bg(lambda: say(s, F, 1, "diego", 1.2)))
        ends = [x["i"] for x in out if x["ev"] == "fine"]
        ok(ends == [0, 1, 3] and out[-1]["ev"] == "chiuso", f"all the sentences are read and confirmed: {out}")
        said = page.evaluate("window.__s.said")
        ok([x[0] for x in said] == [f for f in F if f] and all(x[1].startswith("Microsoft Diego Online (Natural)") and x[2] == 1.2 for x in said), f"natural voice and speed: {said[:1]}")
        out = done(bg(lambda: say(s, ["Prova."], 2, "elsa")))
        ok(page.evaluate("window.__s.said.at(-1)[1]").startswith("Microsoft Elsa Online (Natural)"), "Elsa: the natural one, not the old robotic one")
        out = done(bg(lambda: say(s, ["Prova."], 3, "giuseppe")))
        ok("Giuseppe" in page.evaluate("window.__s.said.at(-1)[1]"), "Giuseppe too")
        th = bg(lambda: say(s, ["Uno.", "Due.", "Tre.", "Quattro."], 4))
        n = page.evaluate("window.__s.said.length")
        page.wait_for_timeout(200)
        s.req("POST", "api/edge/ferma", {"seq": 4})
        out = done(th)
        n = page.evaluate("window.__s.said.length"); page.wait_for_timeout(500)
        ok(page.evaluate("window.__s.said.length") == n and out[-1]["ev"] == "chiuso", "stop: silent at once")
        th = bg(lambda: say(s, ["Uno.", "Due.", "Tre."], 5)); page.wait_for_timeout(120)
        late = []
        th2 = threading.Thread(target=lambda: late.append(say(s, ["Nuova.", "Seconda."], 6)), daemon=True); th2.start()
        done(th)
        t = time.time()
        while th2.is_alive() and time.time() - t < 10:
            page.wait_for_timeout(50)
        ok([x["ev"] for x in late[0]] == ["inizio", "fine", "inizio", "fine", "chiuso"], f"a new reading over the old one is complete: {late}")
        ok([x[0] for x in page.evaluate("window.__s.said.slice(-2)")] == ["Nuova.", "Seconda."], "and nothing of the old one is heard after it")
        page.evaluate("window.__s.fail = window.__s.said.length + 1")
        out = done(bg(lambda: say(s, ["Uno.", "Due.", "Tre."], 7)))
        ok([x["ev"] for x in out] == ["inizio", "fine", "inizio", "errore"], f"network error in the middle: {out}")
        ok(not errs, f"no errors in the page: {errs}")
        s.p.terminate(); s.p.wait(10)
        for _ in range(100):
            if page.evaluate("window.__s.closed"):
                break
            page.wait_for_timeout(200)
        ok(page.evaluate("window.__s.closed"), "if the program disappears the page closes by itself")
        ctx.close()

        print("== interfaccia, Edge finto: tutto pronto senza fare niente")
        s = Srv(8833, "dati", FAKE); s.seed()
        page = b.new_page(viewport={"width": 1280, "height": 900}); errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))

        def cls(c):
            return c in (page.get_attribute("body", "class") or "")

        def voce():
            return page.get_attribute("body", "data-voce")
        def show(sel):  # solo per lo screenshot: le Impostazioni possono ridisegnarsi proprio ora (stato delle AI)
            for _ in range(5):
                try:
                    return page.locator(sel).scroll_into_view_if_needed(timeout=2000)
                except Exception:
                    time.sleep(0.3)
        page.goto(isola.door(s.url)); ui.home(page)
        ok(not log("avvio"), "nothing is opened until it is needed")
        ui.settings(page, "voce"); page.wait_for_selector("[data-act=kvPick]")
        ok(page.get_attribute("[data-act=kvPick][data-k=isabella]", "aria-pressed") == "true", "Isabella without choosing anything")
        ok([page.inner_text(f"[data-act=kvPick][data-k={k}] .small") for k in ("isabella", "diego", "elsa", "giuseppe")] == ["✓ naturale"] * 4, "four natural voices ready")
        ok("già pronte" in page.inner_text("#ed-line") and page.locator("#ed-get").count() == 0 and not page.get_attribute("#v-more", "open"), "nothing to set up; the other voices are closed below")
        show("#ed-line")
        page.screenshot(path=str(OUT / "ed0-impostazioni.png"))
        page.click("[data-act=kvPick][data-k=diego]")
        ok(until(lambda: log("legge")) and log("legge")[0]["voce"] == "diego" and "Buongiorno" in log("legge")[0]["testo"], "choosing Diego: he introduces himself")
        ok(until(lambda: cls("speaking")), "the interface shows that he is speaking")
        page.click("[data-act=kvPick][data-k=isabella]")
        page.click("#m-body [data-act=close]")
        ok(until(lambda: voce() == "off" and not cls("speaking")), "closing the window stops the preview")
        time.sleep(0.5)
        page.goto(isola.door(s.url)); ui.home(page)

        n0 = len(log("legge"))
        page.click("#v-home .step [data-act=quick]")
        until(lambda: page.inner_text("#ss-state") == "Tocca a te", 25)
        ok(until(lambda: len(log("legge")) > n0) and {r["voce"] for r in log("legge")[n0:]} == {"isabella"}, f"the teacher speaks with Isabella: {[r['testo'] for r in log('legge')[n0:]]}")
        ok(len(log("avvio")) == 1, "always the same Edge")
        page.screenshot(path=str(OUT / "ed1-interrogazione.png"))
        ui.menu(page, "home")
        until(lambda: voce() == "off")
        s.req("PUT", "api/current", None)

        print("== pausa, ripresa e velocità")
        page.goto(isola.door(s.url)); ui.home(page)
        s.req("PUT", "api/settings", {"rate": 1.15})
        page.goto(isola.door(s.url)); ui.home(page); page.click("#v-home .item[data-act=open]"); page.click("[data-act=toggle][data-id=t1]")
        page.click("[data-act=explain][data-id=t1]"); page.wait_for_selector("#ex-vc")
        n0 = len(log("legge"))
        page.click("#ex-vc [data-act=vPlay]")
        until(lambda: len(log("legge")) == n0 + 2)
        page.click("#ex-vc [data-act=vPlay]"); time.sleep(1.3)
        rows = log("legge")[n0:]
        ok(voce() == "pausa" and len(rows) == 2 and rows[0]["ritmo"] == 1.15, f"pause at the second sentence, speed 1.15 ({len(rows)})")
        page.click("#ex-vc [data-act=vPlay]")
        ok(until(lambda: voce() == "off", 15), "resumed until the end")
        rows = [r["testo"] for r in log("legge")[n0:]]
        ok(rows[2] == rows[1] and " ".join(rows[:1] + rows[2:]) == EXPLAIN, f"it starts again from the interrupted sentence and loses nothing ({len(rows)} readings)")
        n0 = len(log("legge"))
        page.click("#ex-vc [data-act=vPlay]"); page.click("#ex-vc [data-act=vPlay]"); page.click("#ex-vc [data-act=vPlay]"); page.click("#ex-vc [data-act=vPlay]"); page.click("#ex-vc [data-act=vPlay]")
        ok(until(lambda: voce() == "off", 20) and log("legge")[-1]["testo"] == rows[-1], "play, pause and play in a hurry: it still gets to the end")

        time.sleep(0.1)
        s.req("POST", "api/edge/ferma", {"seq": int(time.time() * 1000) - 50})  # un'altra finestra, aperta dopo questa, ha letto e si è chiusa
        n0 = len(log("legge"))
        page.click("#ex-vc [data-act=vPlay]")
        ok(until(lambda: len(log("legge")) > n0, 5), "a second window that read something and closed does not leave this one silent")
        until(lambda: voce() == "off", 20)

        print("== Edge non risponde")
        MODO.write_text("guasto", "utf-8")
        page.click("#ex-vc [data-act=vPlay]")
        ok(until(lambda: "Continuo con la voce del browser" in page.inner_text("#note")), f"the reading goes on with the next voice: {page.inner_text('#note')[:120]!r}")
        ui.menu(page, "home")
        MODO.write_text("", "utf-8")
        ui.settings(page, "voce"); page.wait_for_selector("[data-act=kvPick]")
        ok(page.inner_text("[data-act=kvPick][data-k=isabella] .small") == "in pausa" and "Per ora parla la voce del browser" in page.inner_text("#m-body"), "the settings say it is paused and who speaks")
        n0 = len(log("legge"))
        page.click("[data-act=kvPick][data-k=isabella]")
        ok(until(lambda: len(log("legge")) > n0), "choosing it again tries it at once")
        page.click("#m-body [data-act=close]")
        ok(not errs, f"no errors in the page: {errs}")
        s.p.terminate(); s.p.wait(10)

        print("== senza Edge")
        s = Srv(8834, "senza", None); s.seed()
        page = b.new_page(viewport={"width": 1280, "height": 900})
        page.goto(isola.door(s.url)); ui.home(page); page.click("#v-home .item[data-act=open]"); page.click("#sj-top [data-act=custom]"); ui.picks(page, "prof")
        page.wait_for_selector("[data-act=voiceHelp]")
        page.click("[data-act=voiceHelp]"); page.wait_for_selector("#ed-get")
        ok("Scarica Microsoft Edge" in page.inner_text("#ed-get") and "microsoft.com/edge" in page.get_attribute("#ed-get a", "href"), "without Edge: where to get it, in one click")
        page.screenshot(path=str(OUT / "ed2-senza-edge.png"))
        page.click("[data-act=edCheck]")
        ok(until(lambda: "Non lo trovo ancora" in page.inner_text("#note")), "«L'ho installato» checks again")
        page.click("[data-act=kvPick][data-k=isabella]")
        ok(until(lambda: "Isabella parla con Microsoft Edge, che qui non c'è" in page.inner_text("#m-body")), "Isabella chosen without Edge: explained")
        page.close()

        print("== Mac: la voce si prepara da sola (risposte del server simulate)")
        mac = {"ok": False, "can": True, "job": "job-x"}
        job = {"id": "job-x", "status": "running", "i": 30, "n": 100, "error": None}
        page = b.new_page(viewport={"width": 1280, "height": 900}); errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.route("**/api/voce", lambda r: r.fulfill(json={"supported": True, "ready": False, "rtf": None, "mb": 375, "job": None, "edge": mac}))
        page.route("**/api/jobs/job-x", lambda r: r.fulfill(json=job))

        def cancel(r):
            mac["job"] = None; job["status"] = "cancelled"
            r.fulfill(json={"ok": True})

        def prepare(r):
            mac["job"] = "job-x"; job.update(status="running", i=80)
            r.fulfill(json={"job": "job-x"})
        page.route("**/api/jobs/job-x/cancel", cancel)
        page.route("**/api/edge/prepara", prepare)

        def text(sel):  # senza bloccare Playwright: le risposte simulate partono da questo stesso thread
            page.wait_for_timeout(50)
            return page.inner_text(sel) if page.locator(sel).count() else ""
        s.req("PUT", "api/doc/sessions/s0", {"id": "s0", "at": 1, "subjectId": "s1", "subjectName": "Fisiologia", "mode": "esame", "report": {"voto": 27}})  # le proposte arrivano dopo la prima interrogazione
        page.goto(isola.door(s.url)); page.wait_for_selector("#ed-band")
        ok(until(lambda: "30%" in text("#ed-band")) and page.is_visible("#v-home .step"), "home, below the subjects: the percentage")
        page.screenshot(path=str(OUT / "ed3-mac-home.png"))
        page.click("#ed-band [data-act=edCancel]")
        ok(until(lambda: page.locator("#ed-band").count() == 0 or page.wait_for_timeout(50)), "«Annulla» removes the line")
        ok(json.loads(urllib.request.urlopen(urllib.request.Request(s.url + "api/state", headers={"X-VV-Token": s.tok})).read())["settings"].get("edgeGet") == "no", "and it is remembered")
        ui.settings(page, "voce"); page.wait_for_selector("#ed-get [data-act=edGet]")
        page.click("#ed-get [data-act=edGet]")
        ok(until(lambda: "80%" in text("#ed-get")), "the settings can start it again")
        page.screenshot(path=str(OUT / "ed4-mac-impostazioni.png"))
        mac.update(ok=True, job=None); job["status"] = "done"
        ok(until(lambda: "La voce naturale è pronta" in text("#note")), "when it is ready the teacher changes voice by itself, with a notice")
        ok(until(lambda: "già pronte" in text("#ed-line")) and not errs, f"the settings agree, no errors: {errs}")
        b.close()
finally:
    for x in servers:
        if x.p.poll() is None:
            x.p.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
