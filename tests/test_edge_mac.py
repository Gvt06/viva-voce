"""Collaudo della voce naturale che si prepara da sola su Mac (vv/edge_mac.py) con un sito Microsoft finto: gira ovunque.
pkgutil e codesign ci sono solo su Mac: qui sono finti. Uso: python tests/test_edge_mac.py"""
import isola  # noqa: F401  (per primo: niente programmi veri nei collaudi)
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["VIVAVOCE_HOME"] = tempfile.mkdtemp(prefix="vv-edge-mac-")
FAILS, PKG = [], os.urandom(300_000)
SLOW = threading.Event()


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


class Site(BaseHTTPRequestHandler):
    change = {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        art = {"ArtifactName": "pkg", "Location": f"{BASE}/e.pkg", "Hash": hashlib.sha256(PKG).hexdigest().upper(), "HashAlgorithm": "SHA256",
               "SizeInBytes": len(PKG), **Site.change}
        rel = [{"Platform": "Windows", "Architecture": "x64", "Artifacts": []}, {"Platform": "MacOS", "Architecture": "universal", "Artifacts": [{"ArtifactName": "plist"}, art]}]
        data = PKG if self.path == "/e.pkg" else json.dumps([{"Product": "Beta", "Releases": []}, {"Product": "Stable", "Releases": rel}]).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data[:1000])
        self.wfile.flush()
        while SLOW.is_set() and data is PKG:
            time.sleep(0.05)
        try:
            self.wfile.write(data[1000:])
        except OSError:
            pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = os.environ["VIVAVOCE_EDGE_BASE"] = f"http://127.0.0.1:{srv.server_address[1]}"
sys.path.insert(0, str(ROOT))
from vv import edge, edge_mac  # noqa: E402
from vv.ai import AIError  # noqa: E402
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

httpd, app = serve(app_dir(), 0)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
HOME = app.root / edge.MAC_DIR
COPY = HOME / edge.MAC_APP
EXE = COPY / "Contents" / "MacOS" / "Microsoft Edge"


def call(method, path, body=None):
    r = urllib.request.Request(f"http://127.0.0.1:{app.port}{path}", method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=30) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def wait(jid, secs=40):
    t = time.time()
    while app.jobs[jid]["status"] == "running" and time.time() - t < secs:
        time.sleep(0.05)
    return app.jobs[jid]


def fake_expand(pkg, dest):
    inner = dest / "MicrosoftEdge-1.pkg" / "Payload" / edge.MAC_APP / "Contents" / "MacOS"
    inner.mkdir(parents=True)
    (inner / "Microsoft Edge").write_bytes(pkg.read_bytes()[:10])


def bad_sign(app_path):
    raise AIError("voce_errore", "firma")


print("== solo dove serve")
ok(not edge_mac.supported() and edge_mac.start(app, auto=True) is None and not HOME.exists(), "never in the tests, never by itself elsewhere")
ok(call("POST", "/api/edge/prepara", {})[0] == 400 and call("GET", "/api/voce")[1]["edge"]["can"] is False, "the interface knows it cannot")
ok([edge_mac._trusted(u) for u in ("https://msedge.sf.dl.delivery.mp.microsoft.com/x.pkg", "http://a.microsoft.com/x", "https://microsoft.com.evil.it/x",
                                  "https://evilmicrosoft.com/x", "file:///x")] == [True, False, False, False, False], "only https and only Microsoft")

edge_mac.supported = lambda: True
edge_mac.expand, edge_mac.verify = fake_expand, lambda p: None
edge.find = lambda: [str(EXE)] if EXE.is_file() else None

print("== annullare")
SLOW.set()
jid = edge_mac.start(app, auto=True)
ok(call("POST", "/api/edge/prepara", {})[1]["job"] == jid and call("GET", "/api/voce")[1]["edge"]["job"] == jid, "one download at a time")
part = HOME / "scarico" / f"{hashlib.sha256(PKG).hexdigest()}.pkg"
t = time.time()
while not part.exists() and time.time() - t < 10:
    time.sleep(0.05)
app.stop_downloads()
ok(app.jobs[jid]["status"] == "cancelled" and part.exists(), "closing the program stops curl and keeps what was downloaded")
SLOW.clear()
call("PUT", "/api/settings", {"edgeGet": "no"})
ok(edge_mac.start(app, auto=True) is None and not part.exists(), "«Annulla» is remembered and frees the disk")
ok(call("PUT", "/api/settings", {"edgeGet": "x"})[0] == 400, "unknown choice refused")
call("PUT", "/api/settings", {"edgeGet": ""})

print("== elenco e file non validi")
for change, why in (({"Location": "https://example.com/e.pkg"}, "another site"), ({"HashAlgorithm": "MD5"}, "another hash"), ({"SizeInBytes": 10**10}, "too large"),
                    ({"Hash": "../" + "a" * 61}, "hash that is a path"), ({"Hash": "0" * 64}, "wrong SHA256")):
    Site.change = change
    j = wait(edge_mac.start(app))
    ok(j["status"] == "error" and j["code"] == "voce_rete" and not COPY.exists(), f"refused: {why}")
Site.change = {}
edge_mac.verify = bad_sign
j = wait(edge_mac.start(app))
ok(j["status"] == "error" and not COPY.exists() and not (HOME / "nuovo").exists(), "not signed by Microsoft: refused and removed")
edge_mac.verify = lambda p: None

print("== preparazione")
j = wait(edge_mac.start(app, auto=True))
ok(j["status"] == "done" and EXE.is_file() and j["n"] == len(PKG), f"ready: {j['error']}")
ok(sorted(p.name for p in HOME.iterdir()) == [edge.MAC_APP, "pronta"], "only the app is left")
ok(call("GET", "/api/voce")[1]["edge"]["ok"] is True, "the interface sees it")
ok(edge_mac.start(app, auto=True) is None, "not repeated at the next start")
os.utime(HOME / "pronta", (1, 1))
j = wait(edge_mac.start(app, auto=True))
ok(j["status"] == "done" and EXE.is_file() and edge_mac.start(app, auto=True) is None, "after 180 days it is renewed")
edge.find = lambda: ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
ok(edge_mac.start(app, auto=True) is None and not HOME.exists(), "with Edge in Applications the copy is deleted")

httpd.shutdown(); httpd.server_close()
print("RESULT:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
