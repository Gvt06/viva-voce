"""Collaudo del motore con un finto Claude Code (tests/fake_claude): caricamento, grafici, analisi, streaming, errori.
Uso: python tests/test_backend.py <cartella con i file di tests/make_samples.py>"""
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
os.environ["ANTHROPIC_API_KEY"] = "sk-da-non-usare"  # deve sparire dall'ambiente del comando claude
sys.path.insert(0, str(ROOT))
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = serve(app_dir(), 8811)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{app.port}"
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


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
    log = claude_log()
    ok(all(a["args"][a["args"].index("--tools") + 1] == "" for a in log), "Claude Code sempre senza strumenti")
    ok(all({"--system-prompt-file", "--no-session-persistence", "--strict-mcp-config"} <= set(a["args"]) for a in log), "prompt di sistema da file, niente sessioni salvate, niente MCP")
    ok(any(a["images"] == 6 for a in log), f"immagini dei grafici inviate all'analisi: {[a['images'] for a in log]}")
    ok(not any(a["has_api_key"] for a in log), "ANTHROPIC_API_KEY tolta: nessun addebito a consumo")
    with urllib.request.urlopen(B + "/figure/" + useful[0]["file"]) as r:
        ok(r.headers["Content-Type"] == "image/png" and len(r.read()) > 5000, "PNG del grafico servito")

    print("immagini sciolte")
    imgs = [{"name": n, "data": base64.b64encode((SAMPLES / n).read_bytes()).decode()} for n in ("grafico_wiggers.png", "curva_frank-starling.jpg")]
    s, b = call("POST", "/api/upload-images", {"subject": "subj-1", "name": "2 immagini", "files": imgs})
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
    s, b = call("POST", "/api/upload-images", {"subject": "subj-1", "files": [{"name": "rotta.png", "data": base64.b64encode(b"non sono un png").decode()}]})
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
    s, b = call("POST", "/api/upload?subject=subj-1&name=deck.pptx", raw=b"PK\x03\x04")
    ok(s == 400 and "PDF" in json.loads(b)["error"], "PowerPoint: chiede di esportare in PDF")

    print("materie pronte da condividere")
    before = state()
    n_t = len([t for t in before["topics"] if t["subjectId"] == "subj-1"])
    n_f = len([f for f in before["figures"] if f["subjectId"] == "subj-1"])
    with urllib.request.urlopen(urllib.request.Request(B + "/api/export/subj-1", headers={"X-VV-Token": app.token})) as resp:
        cd, pack = resp.headers["Content-Disposition"], resp.read()
    ok("Fisiologia.vivavoce" in urllib.parse.unquote(cd), f"esportata: {urllib.parse.unquote(cd)}")
    s, b = call("POST", "/api/import", raw=pack)
    r = json.loads(b)
    ok(s == 200 and r["topics"] == n_t and r["figures"] == n_f and r["name"] == "Fisiologia (2)", f"importata come nuova materia: {r}")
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
