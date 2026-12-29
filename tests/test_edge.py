"""Collaudo delle voci naturali di Microsoft Edge (vv/edge.py) con un Edge finto (tests/fake_edge.py): nessun audio.
Pagina nascosta con chiave sua, frasi in ordine, stop, letture che si sostituiscono, guasti, chiusura. Uso: python tests/test_edge.py"""
import isola  # noqa: F401  (per primo: niente programmi veri nei collaudi)
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="vv-edge-"))
LOG, MODO = TMP / "edge.log", TMP / "modo"
os.environ.update({"VIVAVOCE_HOME": str(TMP / "dati"), "VIVAVOCE_VOCE_BASE": "http://127.0.0.1:9", "FAKE_EDGE_LOG": str(LOG), "FAKE_EDGE_MODO": str(MODO)})
FAKE = json.dumps([sys.executable, str(ROOT / "tests" / "fake_edge.py")])
sys.path.insert(0, str(ROOT))
from vv import edge, server  # noqa: E402
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


httpd, app = serve(app_dir(), 0)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{app.port}"
seq = 0


def call(method, path, body=None, token=True):
    r = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={**({"X-VV-Token": app.token} if token else {}), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=40) as res:
            return res.status, dict(res.headers), res.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def say(parts, voice="isabella", rate=1, n=None):
    global seq
    seq = n if n is not None else seq + 1
    t = time.time()
    code, h, body = call("POST", "/api/edge/parla", {"parti": parts, "voce": voice, "ritmo": rate, "seq": seq})
    out = json.loads(body) if code != 200 else [json.loads(x) for x in body.decode().splitlines()]
    return code, out, time.time() - t


def log(ev=None):
    rows = [json.loads(x) for x in LOG.read_text("utf-8").splitlines()] if LOG.exists() else []
    return [r for r in rows if ev is None or r["ev"] == ev]


def mode(m):
    MODO.write_text(m, "utf-8")


def until(fn, secs=6):
    t = time.time()
    while time.time() - t < secs:
        if fn():
            return True
        time.sleep(0.05)
    return False


F = ["Buongiorno, si accomodi.", "Mi parli della Shigella.", "Quale tossina produce?"]
steps = lambda out: [(x["ev"], x.get("i")) for x in out]  # noqa: E731

print("== senza Edge")
code, out, _ = say(F)
ok(code == 502 and out["code"] == "edge_off", "without Edge: edge_off")
ok(json.loads(call("GET", "/api/voce")[2])["edge"]["ok"] is False, "the interface knows that Edge is missing")
call("POST", "/api/edge/pronta", {})
time.sleep(0.3)
ok(app.edge.proc is None, "nothing is started")
os.environ["VIVAVOCE_EDGE"] = FAKE
ok(json.loads(call("GET", "/api/voce")[2])["edge"]["ok"] is True, "and that it is there")

print("== pagina nascosta")
ok(call("GET", "/edge-voce", token=False)[0] == 403 and call("GET", "/edge-voce?k=x", token=False)[0] == 403, "the hidden page needs its key")
code, h, body = call("GET", app.edge.door()[len(B):], token=False)
ok(code == 200 and "default-src 'none'" in h["Content-Security-Policy"] and b"edge-voce.js" in body, "with the key it opens, under a strict CSP")
ok(app.token.encode() not in body and app.edge.key != app.token, "it never contains the token of the interface")
ok(app.token.encode() not in call("GET", "/?k=edge-voce" + app.edge.door().split("?k=")[1], token=False)[2], "its address opens nothing else")
ok(call("GET", f"/api/state?k={app.edge.key}", token=False)[0] == 403, "its key does not open the student's data")
ok(call("GET", "/api/edge/prossimo?k=x&n=0", token=False)[0] == 403 and call("POST", "/api/edge/evento?k=x", {"ev": "pronta", "voci": ["x"]}, token=False)[0] == 403
   and not app.edge.ready, "commands and events need the key too")
one = http.client.HTTPConnection("127.0.0.1", app.port, timeout=10)  # una connessione sola, come il browser
one.request("POST", "/api/edge/evento?k=x", json.dumps({"ev": "pronta"}).encode())
refused = one.getresponse()
refused.read()
one.request("GET", "/api/voce", headers={"X-VV-Token": app.token})
after = one.getresponse()
ok((refused.status, after.status) == (403, 200) and json.loads(after.read()), "a refused request leaves the connection clean for the next one")
server.COPY_MAX = 1000
one.request("POST", "/api/copia/guarda", b"x" * (60 << 20), {"X-VV-Token": app.token})
big = one.getresponse()
ok(big.status == 400 and "troppo grande" in json.loads(big.read())["error"], "a file that is too big gets its message, not a broken connection")
one.close()
ok(call("POST", "/api/edge/parla", {"parti": F, "voce": "isabella", "seq": 1}, token=False)[0] == 403, "only the interface can make it speak")
code, h, body = call("GET", "/edge-voce.js", token=False)
ok(code == 200 and h["Content-Type"].startswith("text/javascript"), "script served")

print("== lettura")
code, out, secs = say(F, "isabella", 1.2)
ok(code == 200 and steps(out) == [("inizio", 0), ("fine", 0), ("inizio", 1), ("fine", 1), ("inizio", 2), ("fine", 2), ("chiuso", None)], f"start and end of each sentence: {steps(out)}")
rows = log("legge")
ok([r["testo"] for r in rows] == F and {r["voce"] for r in rows} == {"isabella"} and {r["ritmo"] for r in rows} == {1.2}, "text, voice and speed arrive")
args = log("avvio")[0]["args"]
ok("--headless=new" in args and any(a.startswith("--user-data-dir=") and "edge-voce" in a for a in args), "no window, its own profile")
say(["Bene."], "diego")
ok(len(log("avvio")) == 1 and log("legge")[-1]["voce"] == "diego", "the second reading uses the same Edge")
_, out, _ = say(["Bene.", "  ", "Continui."], "elsa")
ok(steps(out)[-2] == ("fine", 2), "an empty sentence is not a problem")
code, out, _ = say(["Bene."], "sara")
ok(code == 400, "an unknown voice is refused")
ok(say(["", " "])[0] == 400 and say([])[0] == 400, "nothing to read: refused")
ok(call("PUT", "/api/settings", {"kVoice": "giuseppe"})[0] == 200 and call("PUT", "/api/settings", {"kVoice": "cosimo"})[0] == 400, "the four voices can be chosen")
call("PUT", "/api/settings", {"kVoice": None})

print("== ferma")
res = {}


def bg(name, parts, n):
    th = threading.Thread(target=lambda: res.__setitem__(name, say(parts, n=n)), daemon=True)
    th.start()
    return th


n0 = len(log("legge"))
a = bg("a", F, 100)
until(lambda: len(log("legge")) == n0 + 1)
t = time.time()
call("POST", "/api/edge/ferma", {"seq": 100})
a.join(5)
ok(time.time() - t < 1 and steps(res["a"][1])[-1] == ("chiuso", None), f"stop is immediate ({time.time() - t:.2f} s)")
time.sleep(0.6)
ok(len(log("legge")) == n0 + 1, "the other sentences are not read")
n0 = len(log("legge"))
a = bg("a", F, 102)
until(lambda: len(log("legge")) == n0 + 1)
call("POST", "/api/edge/ferma", {"seq": 101})
a.join(5)
ok(len(log("legge")) == n0 + 3, "a late «stop» of an older reading does not stop the new one")
call("POST", "/api/edge/ferma", {"seq": 103})
_, out, _ = say(F, n=103)
ok(steps(out) == [("chiuso", None)] and len(log("legge")) == n0 + 3, "stopped before it began: not read")
a = bg("a", F, 104)
until(lambda: len(log("legge")) == n0 + 4)
_, out, _ = say(["Un'altra."], n=105)
a.join(5)
ok(steps(res["a"][1])[-1] == ("chiuso", None) and log("legge")[-1]["testo"] == "Un'altra." and steps(out)[-2] == ("fine", 0), "a new reading replaces the old one")
n0 = len(log("legge"))
a = bg("a", F, 106)
until(lambda: len(log("legge")) == n0 + 1)
seen = app.last_seen = 5.0
urllib.request.urlopen(urllib.request.Request(f"{B}/api/bye?t={app.token}", data=b"", method="POST")).read()
a.join(5)
ok(len(log("legge")) == n0 + 1, "closing the window silences the teacher")
app.bye_at = None
c = http.client.HTTPConnection("127.0.0.1", app.port)
n0 = len(log("legge"))
c.request("POST", "/api/edge/parla", json.dumps({"parti": F * 4, "voce": "isabella", "seq": 107}), {"X-VV-Token": app.token, "Content-Type": "application/json"})
until(lambda: len(log("legge")) == n0 + 1)
c.sock.close(); c.close()
time.sleep(2)
ok(len(log("legge")) <= n0 + 4, f"if the listener disappears the reading stops ({len(log('legge')) - n0} of 12)")
app.last_seen = 5.0
time.sleep(0.3)
ok(app.last_seen == 5.0, "the hidden page does not keep the program alive")

print("== guasti")
edge.FIRST_S, edge.START_S = 1, 1.5
mode("muto")
code, out, secs = say(F, n=200)
ok(code == 502 and out["code"] == "edge_down" and secs < 2.5, f"Edge stays silent: error after {secs:.1f} s")
mode("")
edge.START_S = 20  # con il PC carico anche l'Edge finto ci mette un po'
code, out, _ = say(F, n=201)
ok(code == 200 and len(log("avvio")) == 2, "the next time Edge starts again")
mode("guasto")
code, out, _ = say(F, n=202)
ok(code == 200 and out[-1]["ev"] == "errore" and steps(out)[:2] == [("inizio", 0), ("fine", 0)], f"error at the second sentence: the first one counts {steps(out)}")
mode("crolla")
code, out, secs = say(F, n=203)
ok(out[-1]["ev"] == "errore" and secs < 3, f"Edge dies while reading: noticed in {secs:.1f} s")
mode("senza")
app.edge.stop()
code, out, _ = say(F, n=204)
ok(code == 502 and "internet" in out["error"], f"no natural voices: {out}")
n0 = len(log("avvio"))
call("POST", "/api/edge/pronta", {})
time.sleep(0.4)
ok(len(log("avvio")) == n0, "after a failure it is not opened in advance for a minute")
mode("fermo")
edge.START_S = 1.5
code, out, secs = say(F, n=205)
ok(code == 502 and secs < 3, f"Edge opens and never connects: error after {secs:.1f} s")
edge.START_S = 20
os.environ["VIVAVOCE_EDGE"] = json.dumps([str(TMP / "non-esiste")])
code, out, _ = say(F, n=206)
ok(code == 502 and out["code"] == "edge_down", "Edge cannot start: plain error")
os.environ["VIVAVOCE_EDGE"] = FAKE
mode("")

print("== apertura e chiusura")
app.edge.retry_at = 0
n0 = len(log("avvio"))
call("POST", "/api/edge/pronta", {}); call("POST", "/api/edge/pronta", {})
until(lambda: app.edge.ready)
t = time.time()
say(["Bene."], n=300)
t = time.time() - t
ok(len(log("avvio")) == n0 + 1 and t < 3, f"opened in advance once, then the first sentence is immediate ({t:.1f} s)")
proc = app.edge.proc
edge.IDLE_S = 0.5
ok(until(lambda: proc.poll() is not None) and app.edge.proc is None, "after a long silence Edge closes")
edge.IDLE_S = 240
code, out, _ = say(["Di nuovo."], n=301)
ok(code == 200, "and opens again when needed")
proc = app.edge.proc
app.edge.stop()
ok(until(lambda: proc.poll() is not None, 4), "closed together with the program")
httpd.shutdown(); httpd.server_close()
os.environ["VIVAVOCE_EDGE"] = "no"
print("RESULT:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
