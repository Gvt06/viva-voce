"""Collaudo del motore con un finto Claude Code (tests/fake_claude): caricamento, grafici, analisi, streaming, errori.
Uso: python tests/test_backend.py <cartella con i file di tests/make_samples.py>"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import base64
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = Path(sys.argv[1])
HOME = tempfile.mkdtemp(prefix="vv-backend-")
os.environ["VIVAVOCE_HOME"] = HOME
os.environ["PATH"] = str(ROOT / "tests" / "fake_claude") + os.pathsep + os.environ["PATH"]
os.environ["FAKE_CLAUDE_LOG"] = HOME + "/claude.log"
os.environ["FAKE_CLAUDE_PY"] = sys.executable  # usato da tests/fake_claude/claude.cmd su Windows
os.environ["ANTHROPIC_API_KEY"] = "sk-da-non-usare"  # arriva a claude solo se lo studente sceglie la chiave
sys.path.insert(0, str(ROOT))
from http.server import BaseHTTPRequestHandler  # noqa: E402
from vv.server import _Server, serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = serve(app_dir(), 8811)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{app.port}"
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


try:  # una porta occupata non si divide con un altro programma (su Windows SO_REUSEADDR lo permetteva)
    _Server(("127.0.0.1", app.port), BaseHTTPRequestHandler).server_close()
    ok(False, "port already in use: a second server must not open it")
except OSError:
    ok(True, "port already in use: a second server cannot open it")


if os.name == "posix":
    ok(app_dir().stat().st_mode & 0o77 == 0, "Mac and Linux: other users of the computer cannot open the data folder")


import vivavoce  # noqa: E402
from vv import browser  # noqa: E402
door, opened, was = browser.address(app.port, app.key), [], (vivavoce.app_browser, vivavoce.launch, sys.platform)
vivavoce.app_browser, vivavoce.launch = lambda: "chrome", lambda args: opened.append(args[1]) or True
for sys.platform in dict.fromkeys((was[2], "darwin")):  # come su questo computer, e come sul Mac
    vivavoce.open_ui(door, "app", Path(HOME))
sys.platform = was[2]
vivavoce.app_browser, vivavoce.launch = was[:2]
page = Path(HOME).resolve() / "apri.html"
ok(opened[-1] == f"--app={page.as_uri()}" and f"url={door}" in page.read_text("utf-8") and (os.name == "nt" or page.stat().st_mode & 0o77 == 0)
   and opened[0] == (f"--app={door}" if os.name == "nt" else opened[-1]), f"the window opens at the right address ({opened})")


def call(method, path, body=None, raw=None, token=True):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(B + path, data=data, method=method,
                                 headers={"X-VV-Token": app.token if token else "x", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def stream(body):
    req = urllib.request.Request(B + "/api/ai", data=json.dumps(body).encode(), method="POST",
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return [json.loads(line[5:]) for line in r if line.startswith(b"data:")]


def analyze(mid):
    s, b = call("POST", f"/api/materials/{mid}/analyze")
    job = json.loads(b)["job"]
    for _ in range(120):
        time.sleep(0.5)
        st = json.loads(call("GET", f"/api/jobs/{job}")[1])
        if st["status"] != "running":
            return st
    return st


def state():
    return json.loads(call("GET", "/api/state")[1])


def claude_log():
    return [json.loads(line) for line in open(HOME + "/claude.log", encoding="utf-8")]


try:
    print("sicurezza e rilevamento")
    ok(call("GET", "/api/state", token=False)[0] == 403, "richiesta senza token rifiutata")
    pv = json.loads(call("GET", "/api/providers?refresh=1")[1])
    ok(pv["active"] == "claude", f"Claude Code trovato da solo ({pv['active']})")
    if [p for p in pv["providers"] if p["name"] == "claude"][0].get("version") != "0.0.0-finto":
        print("  Il comando claude trovato non è quello finto dei test: mi fermo per non consumare il tuo piano.")
        sys.exit(2)

    print("chiave API di Anthropic nel computer: decide lo studente")
    cl = lambda: [p for p in json.loads(call("GET", "/api/providers")[1])["providers"] if p["name"] == "claude"][0]
    ok(cl()["billing"] == "chiedi" and cl()["apiKeyEnv"], "chiave trovata: si chiede piano o chiave")
    ev = stream({"system": "x", "messages": [{"role": "user", "content": "ciao"}]})
    ok(any(e.get("code") == "claude_billing" for e in ev), f"prima della scelta Claude non parte: {ev[-1]}")
    ok(not os.path.exists(HOME + "/claude.log"), "nessuna richiesta a Claude prima della scelta")
    ok(call("PUT", "/api/settings", {"claudeAuth": "boh"})[0] == 400, "scelta sconosciuta rifiutata")
    call("PUT", "/api/settings", {"claudeAuth": "piano"})
    ok(cl()["billing"] == "piano", "scelto il piano")
    call("PUT", "/api/doc/subjects/subj-1", {"id": "subj-1", "name": "Fisiologia", "notes": "Chiede i grafici", "style": "equilibrato", "at": 1})

    print("PDF: sbobina e slide")
    for name in ["sbobina_cardio.pdf", "slide_cardio.pdf"]:
        s, b = call("POST", f"/api/upload?subject=subj-1&name={name}", raw=(SAMPLES / name).read_bytes())
        r = json.loads(b)
        ok(s == 200, f"caricato {name}: {r['material']['pages']} pagine, {len(r['figures'])} grafici")
        st = analyze(r["material"]["id"])
        ok(st["status"] == "done", f"analisi {name}: {st['status']} {st.get('result')} {st.get('error') or ''}")
    S = state()
    figs, tops = S["figures"], S["topics"]
    ok(len(tops) == 3, f"{len(tops)} argomenti")
    useful = [f for f in figs if f.get("useful")]
    ok(len(useful) == 5 and len([f for f in figs if f.get("useful") is False]) == 1, "5 grafici utili, 1 decorativo")
    ok(all(t.get("figures") for t in tops), "ogni argomento ha almeno un grafico")
    ok(any("Punto aggiunto dalle slide" in t.get("points", []) for t in tops), "le slide arricchiscono l'argomento della sbobina")
    iso = next(t for t in tops if t["title"].startswith("Contrazione isovolumetrica"))
    cyc = next(t for t in tops if t["title"].startswith("Ciclo cardiaco"))
    good, slide = iso["sources"].get("Tutte le valvole chiuse", {}), cyc["sources"].get("Contrazione isovolumetrica con valvole chiuse", {})
    ok(good.get("found") and good.get("page") == 1 and good.get("material") == iso["materialId"], f"fonte vera trovata nella sbobina, pagina 1: {good}")
    ok(slide.get("found") and slide.get("page") == 2, f"fonte trovata nelle slide, con la pagina giusta: {slide.get('page')}")
    ok(not cyc["sources"]["Eiezione rapida e lenta"]["found"], "frase inventata dall'AI: «fonte non trovata»")
    ok("La pressione ventricolare supera quella aortica" not in iso["sources"], "punto senza frase: niente da controllare, nessuna fonte")
    from vv.server import _page_texts, _source  # noqa: E402  (il confronto sul testo vero dei PDF)
    pdf = _page_texts("[Pagina 1]\nLa di\ufb03coltà dell'e\ufb03cienza del \ufb02usso e la per\xadfusione\n\n[Pagina 2]\nl'emo-\ndinamica"
                      " cambia se pO2 < 60 mmHg e l'ipotensione arteriosa compare a fine\n\n[Pagina 3]\npagina con la frase che continua qui")
    ok(_source(pdf, "m", 1, "la difficoltà dell'efficienza del flusso e la perfusione")["found"], "legature e trattino morbido dei PDF")
    ok(_source(pdf, "m", 2, "l'emodinamica cambia")["found"], "parola spezzata a fine riga")
    ok(not _source(pdf, "m", 2, "cambia se pO2 > 60 mmHg")["found"], "«>» al posto di «<»: frase diversa, non trovata")
    ok(not _source(pdf, "m", 2, "la tensione arteriosa compare")["found"], "parole intere: «tensione» non è «ipotensione»")
    ok(_source(pdf, "m", 2, "compare a fine pagina con la frase")["found"], "frase a cavallo di due pagine")
    ok(_source(_page_texts("Testo di Word senza pagine, con una frase utile"), "m", 3, "con una frase utile")["page"] is None, "Word: nessuna pagina inventata")
    log = claude_log()
    ok(all(a["args"][a["args"].index("--tools") + 1] == "" for a in log), "Claude Code sempre senza strumenti")
    ok(all({"--system-prompt-file", "--no-session-persistence", "--strict-mcp-config"} <= set(a["args"]) for a in log), "prompt di sistema da file, niente sessioni salvate, niente MCP")
    ok(any(a["images"] == 6 for a in log), f"immagini dei grafici inviate all'analisi: {[a['images'] for a in log]}")
    ok(not any(a["has_api_key"] for a in log), "piano scelto: ANTHROPIC_API_KEY non arriva a Claude Code")
    call("PUT", "/api/settings", {"claudeAuth": "chiave"})
    stream({"system": "x", "messages": [{"role": "user", "content": "ciao"}]})
    ok(claude_log()[-1]["has_api_key"], "chiave scelta: Claude Code la riceve")
    call("PUT", "/api/settings", {"claudeAuth": "piano"})
    with urllib.request.urlopen(B + "/figure/" + useful[0]["file"]) as r:
        ok(r.headers["Content-Type"] == "image/png" and len(r.read()) > 5000, "PNG del grafico servito")

    print("immagini sciolte")
    imgs = [(n, (SAMPLES / n).read_bytes()) for n in ("grafico_wiggers.png", "curva_frank-starling.jpg")]
    several = lambda items, **q: call("POST", "/api/upload-images?" + urllib.parse.urlencode({"subject": "subj-1", **q, "files": json.dumps([[n, len(d)] for n, d in items])}), raw=b"".join(d for _, d in items))
    s, b = several(imgs, name="2 immagini")
    r = json.loads(b)
    ok(s == 200 and r["material"]["kind"] == "immagini" and len(r["figures"]) == 2, f"due immagini, un materiale ({s})")
    ok(r["figures"][1]["caption"] == "curva frank starling", f"titolo dal nome del file: {r['figures'][1]['caption']!r}")
    st = analyze(r["material"]["id"])
    S2 = state()
    ok(st["status"] == "done" and len(S2["topics"]) == 3, f"nessun argomento doppio: {st.get('result')}")
    new_ids = {f["id"] for f in r["figures"]}
    ok(any(new_ids <= set(t.get("figures", [])) for t in S2["topics"]), "le immagini sono collegate a un argomento esistente")
    from PIL import Image  # noqa: E402
    with Image.open(Path(HOME) / "figure" / r["figures"][0]["file"]) as im:
        ok(im.mode == "RGB" and im.getpixel((3, 3)) == (255, 255, 255), "trasparenza resa su bianco")
    s, b = call("POST", "/api/upload?subject=subj-1&name=solo.png", raw=(SAMPLES / "grafico_wiggers.png").read_bytes())
    ok(s == 200 and json.loads(b)["material"]["kind"] == "immagini", "una sola immagine anche dal caricamento normale")
    s, b = several([("rotta.png", b"non sono un png")])
    ok(s == 400 and "PNG o JPG" in json.loads(b)["error"], "immagine rotta: errore chiaro")

    print("streaming e modelli")
    evs = stream({"system": "Sei il professore che conduce l'esame orale. [G1] figura", "messages": [{"role": "user", "content": "Inizia ora"}], "tier": "quick"})
    ok(evs[0]["t"] == "start" and evs[-1]["t"] == "done" and "DOCENTE" in evs[-1]["text"], f"risposta in streaming ({len(evs)} eventi)")
    ok("haiku" in claude_log()[-1]["args"], "ritmo rapido con Haiku")
    stream({"system": "x", "messages": [{"role": "user", "content": "Hai appena interrogato"}], "tier": "default"})
    ok("sonnet" in claude_log()[-1]["args"], "analisi e voto con Sonnet")
    call("PUT", "/api/settings", {"claudeModel": "opus"})
    stream({"system": "x", "messages": [{"role": "user", "content": "ciao"}], "tier": "default"})
    ok("opus" in claude_log()[-1]["args"], "modello scelto nelle impostazioni rispettato")

    print("errori")
    os.environ["FAKE_CLAUDE_MODE"] = "logout"
    ev = stream({"system": "x", "messages": [{"role": "user", "content": "ciao"}]})[-1]
    ok(ev["t"] == "error" and ev["code"] == "not_logged_in" and "scrivi claude" in ev["message"], "non collegato: spiega cosa fare")
    os.environ["FAKE_CLAUDE_MODE"] = "limit"
    ev = stream({"system": "x", "messages": [{"role": "user", "content": "ciao"}]})[-1]
    ok(ev["code"] == "usage_limit", f"limite del piano: {ev['message'][:60]}")
    os.environ["FAKE_CLAUDE_MODE"] = "ok"
    s, b = call("POST", "/api/upload?subject=subj-1&name=rotto.pdf", raw=b"%PDF-1.4 non sono un pdf vero")
    ok(s == 400 and "non si riesce ad aprire" in json.loads(b)["error"], "PDF danneggiato: risposta immediata con errore chiaro")
    s, b = call("POST", "/api/upload?subject=subj-1&name=deck.pptx", raw=b"PK\x03\x04")
    ok(s == 400 and "PDF" in json.loads(b)["error"], "PowerPoint: chiede di esportare in PDF")

    print("analisi parte per parte")
    call("PUT", "/api/doc/subjects/subj-lungo", {"id": "subj-lungo", "name": "Testo lungo", "notes": "", "style": "equilibrato", "at": 2})
    lungo = "\n\n".join(f"§SEZIONE-{k} " + "Frase di fisiologia sul cuore e sui suoi meccanismi. " * 40 for k in range(1, 7) for _ in range(12))
    s, b = call("POST", "/api/paste", {"subject": "subj-lungo", "name": "Dispensa lunga", "text": lungo})
    mid_l = json.loads(b)["material"]["id"]
    n_log = len(claude_log())
    os.environ["FAKE_CLAUDE_DELAY"] = "1.2"
    job = json.loads(call("POST", f"/api/materials/{mid_l}/analyze")[1])["job"]
    st = {}
    for _ in range(80):
        time.sleep(0.25)
        st = json.loads(call("GET", f"/api/jobs/{job}")[1])
        if st.get("topics", 0) >= 1 or st["status"] != "running":
            break
    mine = [t for t in state()["topics"] if t["subjectId"] == "subj-lungo"]
    ok(st["status"] == "running" and st["n"] >= 3 and len(mine) >= 1, f"argomenti salvati mentre l'analisi continua (parte {st['i'] + 1} di {st['n']}, {len(mine)} argomenti)")
    ok(claude_log()[n_log]["chars"] < 12000, f"prima parte piccola: {claude_log()[n_log]['chars']} caratteri")
    call("POST", f"/api/jobs/{job}/cancel")
    for _ in range(40):
        time.sleep(0.25)
        st = json.loads(call("GET", f"/api/jobs/{job}")[1])
        if st["status"] != "running":
            break
    mat_l = [m for m in state()["materials"] if m["id"] == mid_l][0]
    kept = [t for t in state()["topics"] if t["subjectId"] == "subj-lungo"]
    ok(st["status"] == "cancelled" and kept and mat_l.get("partial") and mat_l.get("doneParts", 0) >= 1,
       f"annullata a metà: restano {len(kept)} argomenti, parti fatte {mat_l.get('doneParts')}")
    os.environ["FAKE_CLAUDE_DELAY"] = "0"
    n_log = len(claude_log())
    s, b = call("POST", f"/api/materials/{mid_l}/analyze?resume=1")
    job = json.loads(b)["job"]
    for _ in range(120):
        time.sleep(0.25)
        st = json.loads(call("GET", f"/api/jobs/{job}")[1])
        if st["status"] != "running":
            break
    mat_l2 = [m for m in state()["materials"] if m["id"] == mid_l][0]
    ok(st["status"] == "done" and len(claude_log()) - n_log == st["n"] - mat_l["doneParts"] and not mat_l2.get("partial") and mat_l2.get("analyzedAt"),
       f"ripresa dalla parte {mat_l['doneParts'] + 1}: {len(claude_log()) - n_log} chiamate su {st['n']} parti")
    all_l = [t for t in state()["topics"] if t["subjectId"] == "subj-lungo"]
    ok({t["id"] for t in kept} <= {t["id"] for t in all_l} and mat_l2["topicCount"] == len(all_l) >= 3,
       f"dopo la ripresa: {len(all_l)} argomenti, nessuno perso")
    t0 = all_l[0]
    call("PUT", f"/api/doc/topics/{t0['id']}", dict(t0, mastery=77, attempts=2))
    call("PUT", "/api/doc/topics/stale-1", {"id": "stale-1", "subjectId": "subj-lungo", "materialId": mid_l, "title": "Argomento che non c'è più",
                                             "points": [], "figures": [], "mastery": 0, "attempts": 0})
    st = analyze(mid_l)
    after_l = {t["id"]: t for t in state()["topics"] if t["subjectId"] == "subj-lungo"}
    ok(st["status"] == "done" and after_l.get(t0["id"], {}).get("mastery") == 77, "rianalisi: stesso argomento, padronanza conservata")
    ok("stale-1" not in after_l and len(after_l) == len(all_l), "rianalisi riuscita: tolto l'argomento non più ritrovato")

    def start_and_wait_first(mid):
        os.environ["FAKE_CLAUDE_DELAY"] = "1.2"
        jb = json.loads(call("POST", f"/api/materials/{mid}/analyze")[1])["job"]
        for _ in range(80):
            time.sleep(0.25)
            if json.loads(call("GET", f"/api/jobs/{jb}")[1]).get("topics", 0) >= 1:
                break
        return jb

    def wait_job(jb):
        for _ in range(160):
            time.sleep(0.25)
            s_ = json.loads(call("GET", f"/api/jobs/{jb}")[1])
            if s_["status"] != "running":
                return s_
        return s_

    s, b = call("POST", "/api/paste", {"subject": "subj-lungo", "name": "La stessa dispensa", "text": lungo})
    ok(s == 400 and "Dispensa lunga" in json.loads(b)["error"], f"stesso testo nella stessa materia: non si ricarica ({json.loads(b)['error']})")
    lungo2 = lungo.replace("§SEZIONE-", "§SEZIONE-9")  # un'altra dispensa, con altri argomenti
    mid_2 = json.loads(call("POST", "/api/paste", {"subject": "subj-lungo", "name": "Seconda dispensa", "text": lungo2})[1])["material"]["id"]
    jb = start_and_wait_first(mid_2)
    call("POST", f"/api/jobs/{jb}/cancel")
    ok(wait_job(jb)["status"] == "cancelled", "annullata: l'analisi finisce, e solo allora si riprende")
    m2 = [m for m in state()["materials"] if m["id"] == mid_2][0]
    call("PUT", f"/api/doc/materials/{mid_2}", dict(m2, segKey="parti-di-una-versione-vecchia"))
    os.environ["FAKE_CLAUDE_DELAY"] = "0"
    n_log = len(claude_log())
    st = wait_job(json.loads(call("POST", f"/api/materials/{mid_2}/analyze?resume=1")[1])["job"])
    ok(st["status"] == "done" and len(claude_log()) - n_log == st["n"], f"parti cambiate: la ripresa riparte da capo ({len(claude_log()) - n_log} chiamate su {st['n']})")
    jb = start_and_wait_first(mid_2)
    call("DELETE", f"/api/doc/materials/{mid_2}")
    st = wait_job(jb)
    os.environ["FAKE_CLAUDE_DELAY"] = "0"
    time.sleep(1.5)
    ok(st["status"] == "cancelled" and not [t for t in state()["topics"] if t.get("materialId") == mid_2],
       f"materiale eliminato durante l'analisi: analisi fermata ({st['status']}), nessun argomento orfano")

    print("materie pronte da condividere")
    subj1 = next(x for x in state()["subjects"] if x["id"] == "subj-1")
    call("PUT", "/api/doc/subjects/subj-1", dict(subj1, real=["Mi parli del diagramma di Wiggers", "Cos'è la legge di\n\n  Frank-Starling?"]))
    before = state()
    n_t = len([t for t in before["topics"] if t["subjectId"] == "subj-1"])
    n_f = len([f for f in before["figures"] if f["subjectId"] == "subj-1"])
    with urllib.request.urlopen(urllib.request.Request(B + "/api/export/subj-1", headers={"X-VV-Token": app.token})) as resp:
        plain = resp.read()
    import zipfile  # noqa: E402
    with zipfile.ZipFile(__import__("io").BytesIO(plain)) as z:
        pk = json.loads(z.read("pacchetto.json"))
        ok(not pk["figure"] and not any(n.startswith("figure/") for n in z.namelist()) and not any(a["figures"] for a in pk["argomenti"]),
           "senza scelta esplicita i grafici delle slide restano fuori")
        ok(pk["generatoConAI"] is True, "nel pacchetto c'è scritto che le domande le ha fatte un'AI")
        ok(pk["materia"]["domande_vere"] == ["Mi parli del diagramma di Wiggers", "Cos'è la legge di Frank-Starling?"],
           "le domande vere viaggiano nel pacchetto, anche senza slide")
    s, b = call("POST", "/api/import", raw=plain)
    ok(s == 200 and json.loads(b)["topics"] == n_t and json.loads(b)["figures"] == 0, f"pacchetto senza grafici importato: {b[:120]}")
    imp = next(x for x in state()["subjects"] if x["id"] == json.loads(b)["subject"])
    ok(len(imp.get("real", [])) == 2, "materia importata: domande vere comprese")
    call("PUT", "/api/doc/subjects/subj-2", {"id": "subj-2", "name": "Altra", "at": 2, "real": ["mi parli del diagramma di wiggers", "Domanda solo mia"]})
    s, b = call("POST", "/api/import?subject=subj-2", raw=plain)
    merged = next(x for x in state()["subjects"] if x["id"] == "subj-2").get("real")
    ok(s == 200 and merged == ["mi parli del diagramma di wiggers", "Domanda solo mia", "Cos'è la legge di Frank-Starling?"],
       f"importata in una materia esistente: domande unite senza doppioni ({merged})")
    with urllib.request.urlopen(urllib.request.Request(B + "/api/export/subj-1?figure=1", headers={"X-VV-Token": app.token})) as resp:
        cd, pack = resp.headers["Content-Disposition"], resp.read()
    ok("Fisiologia.vivavoce" in urllib.parse.unquote(cd), f"esportata: {urllib.parse.unquote(cd)}")
    s, b = call("POST", "/api/import", raw=pack)
    r = json.loads(b)
    ok(s == 200 and r["topics"] == n_t and r["figures"] == n_f and r["name"] == "Fisiologia (3)", f"con i grafici, scelti: importata come nuova materia: {r}")
    after = state()
    new_t = [t for t in after["topics"] if t["subjectId"] == r["subject"]]
    new_f = [f for f in after["figures"] if f["subjectId"] == r["subject"]]
    ok(all(t["attempts"] == 0 and t["mastery"] == 0 for t in new_t), "progressi azzerati")
    ok(all((Path(HOME) / "figure" / f["file"]).exists() for f in new_f), "grafici copiati")
    ok(any(t["figures"] for t in new_t) and all(set(t["figures"]) <= {f["id"] for f in new_f} for t in new_t), "argomenti ancora collegati ai loro grafici")
    s, b = call("POST", "/api/import", raw=b"non sono un pacchetto")
    ok(s == 400 and ".vivavoce" in json.loads(b)["error"], "file sbagliato: errore chiaro")

    print("chiusura automatica")
    import vivavoce  # noqa: E402

    class _Httpd:
        down = False

        def shutdown(self):
            self.down = True

    class _App:
        def __init__(self, bye_ago, busy):
            self.quit, self.last_seen, self.bye_at, self._busy = threading.Event(), time.time(), time.time() - bye_ago, busy

        def busy(self):
            return self._busy

    h, t0 = _Httpd(), time.time()
    vivavoce.watchdog(h, _App(60, False), True)
    ok(h.down and time.time() - t0 < 8, "finestra chiusa: il programma si spegne da solo")
    h, a2 = _Httpd(), _App(60, True)
    th = threading.Thread(target=vivavoce.watchdog, args=(h, a2, True), daemon=True)
    th.start()
    time.sleep(6.5)
    ok(not h.down, "con un'analisi in corso resta acceso")
    a2.quit.set()
    th.join(7)
    ok(h.down, "«Chiudi Viva voce» lo spegne comunque")

    print("eliminazione")
    slides = [m for m in S["materials"] if m["name"] == "slide_cardio"][0]["id"]
    gone = {f["id"] for f in figs if f["materialId"] == slides}
    call("DELETE", f"/api/doc/materials/{slides}")
    S3 = state()
    ok(not [f for f in S3["figures"] if f["materialId"] == slides], "grafici del materiale eliminati")
    ok(all(not (set(t.get("figures", [])) & gone) for t in S3["topics"]), "collegamenti rimossi dagli altri argomenti")
finally:
    httpd.shutdown()
print("RESULT:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
