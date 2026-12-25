"""Collaudo nel browser della scelta delle domande: argomenti e sottoargomenti, tutte, una per sottoargomento, una scheda sola,
a mano; poi il docente le fa tutte, una volta sola e in ordine, anche quando l'AI sbaglia i numeri, insiste o saluta troppo presto.
Uso: python tests/e2e_scelta.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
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

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-scelta-"))
PORT, LOG, MOOD = 8829, TMP / "claude.log", TMP / "umore.txt"
env = dict(os.environ, VIVAVOCE_HOME=str(TMP / "dati"), PATH=str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"],
           FAKE_CLAUDE_PY=sys.executable, FAKE_CLAUDE_LOG=str(LOG), FAKE_DOCENTE_FILE=str(MOOD))
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try:
        urllib.request.urlopen(URL + "api/ping", timeout=1)
        break
    except Exception:
        time.sleep(0.2)
fails = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


TOK = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(URL).read().decode()).group(1)


def req(method, path, body=None):
    r = urllib.request.Request(URL + path, method=method, headers={"X-VV-Token": TOK, "Content-Type": "application/json"},
                               data=None if body is None else json.dumps(body).encode())
    return json.loads(urllib.request.urlopen(r).read() or b"{}")


def until(fn, what, secs=30):
    end = time.time() + secs
    while time.time() < end:
        x = fn()
        if x:
            return x
        time.sleep(0.15)
    raise AssertionError(f"non è successo in {secs} s: {what}")


state = lambda: req("GET", "api/state")
key = lambda q: " ".join(re.sub(r"[^\w<>=+−%]+", " ", q.lower()).split())
calls = lambda k: [x for x in map(json.loads, LOG.read_text("utf-8").splitlines()) if k in x.get("system", "")] if LOG.exists() else []
teacher = lambda: calls("conduce l'esame orale")
COURSE = {  # scheda: domande d'esame, domande ricavate dalla lezione
    "Shigella e dissenteria": (["Shigella", "Tossina Shiga"], ["Mi descriva la dissenteria bacillare"]),
    "Salmonella e febbre tifoide": (["Portatori cronici"], ["Come si trasmette la febbre tifoide?", "Che cosa sono le salmonelle minori?"]),
    "Escherichia coli": (["Sindrome emolitico uremica"], ["Quali sono i patotipi intestinali?"]),
    "Candida e micosi opportunistiche": (["Mughetto"], []),
    "Aspergillosi": ([], ["Che cosa fa Aspergillus nel polmone?"]),
    "Toxoplasma gondii": ([], []),
}


def subject(sid, name, course, **more):
    real, links = [], {}
    for k, (title, (qs, own)) in enumerate(course.items()):
        tid = f"{sid}{k}"
        for q in qs:
            real.append(q)
            links[key(q)] = {"t": [tid], "p": {tid: ["Quadri clinici"]}, "ok": 1}
        req("PUT", f"api/doc/topics/{tid}", {"id": tid, "subjectId": sid, "materialId": None, "materials": [], "src": "programma", "title": title, "summary": "", "points": ["Fattori di virulenza", "Quadri clinici"],
                                             "questions": own, "links": [], "figures": [], "mastery": 0, "attempts": 0, "gaps": [], "hist": [], "interval": 0, "at": k + 1})
    req("PUT", f"api/doc/subjects/{sid}", {"id": sid, "name": name, "notes": "", "style": "equilibrato", "at": 1, "real": real, "realLinks": links, "realSeen": {}, **more})


try:
    req("PUT", "api/settings", {"micChecked": True, "tts": False, "onboarded": True})
    subject("m", "Microbiologia", COURSE)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        num = lambda: int(page.inner_text("#su-n"))
        half = lambda: page.evaluate("document.querySelector('#su-all').indeterminate")

        def home():
            page.goto(URL)
            page.wait_for_selector("#ai-chip:not([hidden]):not(.off)", timeout=30000)
            page.wait_for_selector("#v-home .card [data-act=open]")  # la home è disegnata: se c'è un'interrogazione a metà si vede

        def choose(sid="m"):
            home()
            if page.is_visible("[data-act=resumeDrop]"):
                page.click("[data-act=resumeDrop]")
                page.click("#a-yes")
            page.click(f"#v-home .card [data-act=open][data-id={sid}]")
            page.click(".sh [data-act=custom]")
            page.wait_for_selector("#su-tree .tree")

        def play(limit=200):
            """Risponde fino alla fine e restituisce le domande principali lette sullo schermo."""
            page.click("#su-go")
            seen = []
            for _ in range(limit):
                page.wait_for_function("!document.querySelector('#send').disabled || !document.querySelector('#v-report').hidden", timeout=20000)
                if page.is_visible("#v-report"):
                    return seen
                line = page.inner_text("#ss-line")
                if line.startswith("Domanda"):
                    seen.append(line.split(": ", 1)[1].replace(" Guardi questo grafico.", ""))
                n = page.locator("#ss-log > li").count()
                page.evaluate("document.querySelector('#ans').value = 'Una risposta di prova'; document.querySelector('#send').click()")
                page.wait_for_function(f"document.querySelectorAll('#ss-log > li').length > {n + 1} || !document.querySelector('#v-report').hidden", timeout=20000)
            raise AssertionError("l'interrogazione non finisce")

        print("== argomenti e sottoargomenti")
        home()
        page.click("#v-home .card [data-act=open]")
        until(lambda: len(state()["subjects"][0].get("groups") or {}) == 6, "l'AI ha raggruppato le schede")
        ok(len(calls("Organizzi le schede")) == 1 and "Fattori di virulenza" not in calls("Organizzi le schede")[0]["text"], "one light call: only the titles")
        page.wait_for_selector("#v-subject .gh:has-text('Batteri Gram negativi')")
        ok([x.split("\n")[0] for x in page.locator("#v-subject .gt b").all_inner_texts()] == ["Batteri Gram negativi", "Micologia", "Parassitologia"], "subject page: sheets under their topic")
        page.click(".sh [data-act=custom]")
        page.wait_for_selector("#su-tree .tree")
        ok(num() == 6 and page.locator("#qt-una[aria-pressed=true]").count() == 1, f"starts with one per sub-topic ({num()})")
        ok("Tutte (11)" in page.inner_text("#qt-tutte"), f"every available question is counted ({page.inner_text('#qt-tutte')})")
        page.click("[data-act=expT] >> nth=0")
        q = page.inner_text("#su-tree .tq")
        ok("Shigella" in q and "d'esame" in q and "Mi descriva la dissenteria bacillare" in q, "a sub-topic opens on its questions, exam ones marked")
        ok(not page.locator("#su-tree .tq input").count(), "one at random: no empty boxes that look like questions taken away")
        page.screenshot(path=str(OUT / "sc1-scelta.png"), full_page=True)

        print("== la regola scritta è quella vera")
        src = (ROOT / "web" / "app.js").read_text("utf-8")
        code = re.search(r"^const shuffle = .*$", src, re.M).group(0) + re.search(r"^function pickOne.*?^}", src, re.M | re.S).group(0)
        draws = page.evaluate("""code => { const pick = new Function(code + ';return pickOne')(), q = (id, k, asked) => ({id, k, asked}), all = xs => [...new Set(Array.from({length: 200}, () => pick(xs).id))].sort().join();
          return [all([q('a', 'vera', 0), q('b', 'vera', 0), q('c', 'vera', 5), q('d', 'lezione', 0)]), all([q('c', 'vera', 5), q('d', 'lezione', 0), q('e', 'grafico', 0)]),
            all([q('c', 'vera', 5), q('d', 'lezione', 3), q('e', 'grafico', 9)]), all([q('x', 'lacuna', 0), q('y', 'lacuna', 0)])]; }""", code)
        ok(draws == ["a,b", "d,e", "d", "x,y"], f"exam questions never asked, then the others never asked, then the oldest one; gaps at random ({draws})")
        why = page.inner_text("#su-why")
        ok("Una domanda a caso per ogni sottoargomento, prima quelle mai fatte." in why and "per prime quelle d'esame" in why and "torna quella fatta da più tempo" in why, f"and the box says so: {why!r}")

        print("== argomento e sottoargomento si distinguono a colpo d'occhio")
        LOOK = """() => { const bg = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (c !== 'rgba(0, 0, 0, 0)') return c; } };
          const x = e => e.getBoundingClientRect().left, g = document.querySelector('.tg'), a = g.querySelector('.tr'), s = g.querySelector(':scope > ul > li > .tr'), q = g.querySelector('.tq li');
          return {arg: bg(a), sub: bg(s), item: bg(q), steps: [x(a.querySelector('input')), x(s.querySelector('input')), x(q)], tag: a.querySelector('.lv').innerText,
            big: parseFloat(getComputedStyle(a.querySelector('b')).fontSize) - parseFloat(getComputedStyle(s.querySelector('label')).fontSize), line: getComputedStyle(g.querySelector(':scope > ul')).borderLeftWidth}; }"""
        for scheme in ("light", "dark"):
            for wide in (1280, 380):
                page.emulate_media(color_scheme=scheme); page.set_viewport_size({"width": wide, "height": 900})
                page.hover("#su-tree .tg ul .tr >> nth=0")
                v = page.evaluate(LOOK)
                x1, x2, x3 = v["steps"]
                ok(v["arg"] not in (v["sub"], v["item"]) and x1 + 8 < x2 and x2 + 8 < x3 and v["tag"] == "ARGOMENTO" and v["big"] >= 4 and v["line"] == "4px", f"{scheme}, {wide} px, open and under the mouse: {v}")
                page.screenshot(path=str(OUT / f"sc1-{scheme}-{wide}.png"), full_page=True)
        page.emulate_media(color_scheme="light"); page.set_viewport_size({"width": 1280, "height": 900})

        print("== una per argomento")
        page.click("#qt-gruppo")
        ok(num() == 3 and "Una domanda a caso per ogni argomento, prima quelle mai fatte." in page.inner_text("#su-why"), f"one per topic: {num()} ({page.inner_text('#su-why')})")
        page.click("#su-tree .tg [data-grp='Micologia']")
        ok(num() == 2 and half(), f"without Mycology: {num()}, «Tutti» half full")
        page.click("#su-all")
        ok(num() == 3 and page.is_checked("#su-all"), "«Tutti» half full: one click ticks everything")
        each, tops = set(), set()
        for _ in range(12):  # «Le scelgo io» parte dalle domande appena sorteggiate: così si vedono
            page.click("#qt-gruppo"); page.click("#qt-mie")
            each |= {tuple("1 scelta" in x for x in page.locator("#su-tree .tg > .tr small").all_inner_texts())}
            tops |= {x.split("\n")[0] for x in page.locator("#su-tree .tg ul > li > .tr label span").all_inner_texts() if "1 di" in x or "scelta" in x}
        ok(each == {(True, True, False)} and num() == 3, f"twelve draws: always one for each topic ({each})")  # il terzo ha una scheda sola: è scelto tutto
        ok(len(tops) >= 3, f"and not always the same sub-topics ({sorted(tops)})")  # Candida e almeno due Gram negativi: pretenderli tutti e tre fallirebbe per caso 6 volte su 100
        page.click("#qt-una")
        ok(num() == 6 and page.is_checked("#su-all"), f"back from «Le scelgo io»: everything is ticked ({num()})")
        page.click("#qt-mie"); page.check("#su-all"); page.uncheck("#su-all")
        ok(num() == 0, "by hand: «Tutti» empties the list")
        page.locator("#su-tree [data-act=expT]").first.click() if not page.locator("#su-tree .tq").count() else None
        page.locator("#su-tree .tq input").first.check()
        ok(num() == 1 and half(), "one question by hand")
        for k, n in (("una", 6), ("gruppo", 3), ("tutte", 11)):
            page.click("#qt-mie"); page.check("#su-all"); page.uncheck("#su-all"); page.locator("#su-tree .tq input").first.check()
            page.click(f"#qt-{k}")
            ok(num() == n and page.is_checked("#su-all") and not half(), f"«{page.inner_text('#qt-' + k)}» after choosing by hand: everything ticked by itself ({num()})")
        page.click("#su-tree [data-top] >> nth=0")
        ok(num() == 8, "the student only takes away what they do not want")
        page.click("#qt-una")

        print("== tutte, un argomento, un sottoargomento, a mano")
        page.click("#qt-tutte")
        ok(num() == 11, f"all: {num()}")  # 10 pronte più una scelta dal docente per la scheda senza domande
        page.uncheck("#su-tree .tq input >> nth=0")
        ok(num() == 10 and page.locator("#qt-mie[aria-pressed=true]").count() == 1, f"all but one: {num()}")
        page.click("#qt-tutte")
        page.click("[data-act=soloG] >> nth=0")
        ok(num() == 8, f"only Gram negative: {num()}")
        page.click("[data-act=soloT] >> nth=1")
        ok(num() == 3, f"only Salmonella: {num()}")
        page.click("#qt-una")
        page.click("[data-act=soloT] >> nth=0")
        ok(num() == 3 and page.locator("#qt-tutte[aria-pressed=true]").count() == 1, f"«Solo questo» on one sub-topic gives all its questions ({num()})")
        page.click("#su-all")
        page.check("#su-only")
        ok(num() == 5 and page.inner_text("#su-real") == "5 su 5", f"only exam questions: {num()}")
        page.uncheck("#su-only")
        page.click("#qt-una")
        page.click("#su-tree [data-grp='Micologia']")
        ok(num() == 4, f"a whole topic unticked: {num()}")
        page.click("#qt-mie")
        ok(num() == 4 and "1 di 3 scelta" in page.inner_text("#su-tree"), "by hand starts from the current choice")
        page.check("#su-all"); page.uncheck("#su-all")
        ok(num() == 0 and page.locator("#su-go:disabled").count() == 1 and "Spunta almeno una domanda" in page.inner_text("#su-sum"), "nothing ticked: says what to do")
        page.locator("#su-tree .tq label", has_text="Tossina Shiga").locator("input").check()
        page.click("[data-act=oneG] >> nth=1")
        ok(num() == 3, f"one question by hand plus one for each in Micologia: {num()}")
        ok("Con meno di 4 domande" in page.inner_text("#su-tip"), "short exam: says there is no grade")
        page.screenshot(path=str(OUT / "sc2-a-mano.png"), full_page=True)
        got = play()
        ok(len(got) == 3 and "Tossina Shiga" in got and "Mughetto" in got and "Che cosa fa Aspergillus nel polmone?" in got, f"the teacher asks exactly those ({got})")

        print("== una per sottoargomento, prima quelle mai fatte")
        choose()
        got = play()
        ok(len(got) == 6 and "Tossina Shiga" not in got and "Shigella" in got, f"six sub-topics, six questions, not the one already asked ({got})")
        t = next(x for x in state()["topics"] if x["title"] == "Aspergillosi")
        ok(len(t.get("asked") or {}) == 1, "questions from the lesson remember they were asked")

        print("== il programma tiene il conto, non l'AI")
        for mood, turns in (("numeri", 11), ("saluta", 11), ("insiste", 33)):
            MOOD.write_text(mood, "utf-8")
            choose()
            page.click("#qt-tutte")
            n0 = len(teacher())
            got = play()
            ok(sorted(set(got)) == sorted(got) and len(got) == 11, f"teacher «{mood}»: eleven questions, each once ({len(got)}, {len(teacher()) - n0} turns)")
            last = state()["sessions"][0]
            answers = sum(i["who"] == "stu" for i in last["items"])
            ok(len(last["evals"]) == answers, f"one mark for each answer ({len(last['evals'])} for {answers})")
        MOOD.write_text("", "utf-8")

        print("== corso intero: ogni battuta resta leggera, il verbale pure")
        big = {f"Batterio {k} card": ([f"Domanda d'esame {k} {x}" for x in "abc"], []) for k in range(1, 21)}
        subject("g", "Corso intero", big)
        choose("g")
        ok(num() == 20, f"twenty sub-topics: {num()}")
        page.click("#qt-tutte")
        ok(num() == 60 and "ore" in page.inner_text("#su-sum"), f"sixty questions, no limit of eight ({page.inner_text('#su-sum')[:60]!r})")
        n0 = len(teacher())
        page.click("#su-go")
        for k in range(1, 9):
            page.wait_for_selector(f"#ss-prog:has-text('Domanda {k} di 60')", timeout=20000)
            page.wait_for_selector("#send:not([disabled])", timeout=20000)
            page.evaluate("document.querySelector('#ans').value = 'Una risposta lunga. '.repeat(60); document.querySelector('#send').click()")
        page.wait_for_selector("#ss-prog:has-text('Domanda 9 di 60')", timeout=20000)
        page.wait_for_selector("#send:not([disabled])", timeout=20000)
        sizes = [len(x["system"]) + len(x["text"]) for x in teacher()[n0:]]
        ok(max(sizes) < 26000 and sizes[-1] < sizes[0] + 14000, f"characters per turn: first {sizes[0]}, last {sizes[-1]}, longest {max(sizes)}")
        ok("Ultime domande principali fatte" in teacher()[-1]["text"], "older turns become one line of summary")
        page.goto(URL)
        page.click("[data-act=resume]")
        page.wait_for_selector("#ss-prog:has-text('Domanda 9 di 60')", timeout=20000)
        ok(True, "left at question 9 of 60 and resumed from there")
        page.click("#ss-end")
        page.click("#a-yes")
        page.wait_for_selector("#v-report h1", timeout=30000)
        ok(page.locator("#v-report .arg").count() >= 1, "ended early: the report covers what was asked")

        print("== corso lungo: si parte da una domanda per argomento, tutto spuntato")
        many = {f"Scheda {k}": ([f"Domanda lunga {k}"], []) for k in range(1, 25)}
        subject("h", "Corso lungo", many, groups={f"h{k}": f"Parte {k % 3 + 1}" for k in range(24)})
        choose("h")
        ok(num() == 3 and page.is_checked("#su-all") and page.locator("#qt-gruppo[aria-pressed=true]").count() == 1, f"twenty-four sheets in three topics: three questions ({num()})")
        page.click("#tl-rec")
        ok(half() and "8 di 24" in page.inner_text("#su-tree .all"), f"«Consigliati oggi» ticks eight ({page.inner_text('#su-tree .all')!r})")
        page.click("#qt-una")
        ok(num() == 24 and page.is_checked("#su-all"), f"«Una per sottoargomento»: all of them, without other clicks ({num()})")
        page.screenshot(path=str(OUT / "sc5-corso-lungo.png"), full_page=True)

        print("== lacune e domande flash")
        for t in state()["topics"]:
            if t["title"] in ("Shigella e dissenteria", "Candida e micosi opportunistiche"):
                req("PUT", f"api/doc/topics/{t['id']}?patch=1", {"gaps": ["Meccanismo della tossina", "Terapia"] if "Shig" in t["title"] else ["Diagnosi"]})
            else:
                req("PUT", f"api/doc/topics/{t['id']}?patch=1", {"gaps": []})
        choose()
        page.check("#su-only")  # qui non c'è la casella per toglierla: non deve restare accesa
        page.click("[data-act=mode][data-k=lacune]")
        ok(num() == 2 and "Lacune da riprendere" in page.inner_text("#v-setup"), f"gaps: one per sub-topic ({num()})")
        ok(page.inner_text("#su-why").strip() == "Una lacuna a caso per ogni sottoargomento.", f"gaps: only at random, and it says so ({page.inner_text('#su-why')!r})")
        page.click("#qt-tutte")
        ok(num() == 3 and page.locator("#su-tree [data-top]").count() == 2, "gaps: all of them, only the sub-topics that have some")
        page.screenshot(path=str(OUT / "sc3-lacune.png"), full_page=True)
        got = play()
        ok(sorted(got) == ["Diagnosi", "Meccanismo della tossina", "Terapia"], f"the teacher goes back to each gap ({got})")
        choose()
        page.click("[data-act=mode][data-k=flash]")
        page.click("#nn-8")
        page.click("[data-act=soloG] >> nth=0")
        ok(num() == 8, "flash questions keep their number")
        ok(len(play()) == 8, "eight flash questions")
        plan = state()["sessions"][0]["cfg"]["plan"]
        points = [(x["id"], x["q"]) for x in plan if x["k"] == "punto"]
        ok(len(plan) == 8 and len(points) == len(set(points)) == 6, f"three sheets with two points: each point once, the rest up to the teacher ({len(points)}, {len(set(points))})")

        print("== spostare e rinominare, cercare")
        choose()
        page.click(".top nav >> text=Materie")
        page.click("#v-home .card [data-act=open][data-id=m]")
        page.click("[data-act=grpName] >> nth=1")
        page.fill("#gr-name", "Miceti")
        page.click("#gr-ok")
        page.wait_for_selector("#v-subject .gh:has-text('Miceti')")
        page.click("#v-subject .th:has-text('Toxoplasma')")
        page.click("#v-subject [data-act=grpMove]")
        page.select_option("#gr-sel", "Miceti")
        page.click("#gr-ok")
        until(lambda: sorted(set(next(x for x in state()["subjects"] if x["id"] == "m")["groups"].values())) == ["Batteri Gram negativi", "Miceti"], "spostata e rinominata")
        mic = until(lambda: next((x for x in page.locator("#v-subject .gt").all_inner_texts() if "Miceti" in x and "3 sottoargomenti" in x), ""), "tre schede in Miceti")
        ok("Miceti" in mic, f"sheet moved, topic renamed ({mic!r})")
        choose("g")
        page.fill("#su-find", "esame 7 b")
        ok(page.locator("#su-tree [data-top]").count() == 1 and page.evaluate("document.activeElement.id") == "su-find" and "Domanda d'esame 7 b" in page.inner_text("#su-tree"), "search finds a question and keeps the cursor")
        page.set_viewport_size({"width": 380, "height": 800})
        page.fill("#su-find", "")
        ok(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "narrow window: no sideways scrolling")
        page.screenshot(path=str(OUT / "sc4-stretta.png"), full_page=True)
        ok(not errors, f"no page errors: {errors}")
        b.close()
except Exception as e:
    ok(False, f"interrotto: {type(e).__name__}: {str(e)[:500]}")
finally:
    srv.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
