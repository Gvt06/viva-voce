"""Collaudo della voce offline del docente (vv/voce.py) con archivi e motore finti: nessun download vero.
Download interrotto e ripreso, SHA256, archivi con percorsi pericolosi, testo accentato intatto,
motore che si blocca, rotte del server. Uso: python tests/test_voce.py"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(tempfile.mkdtemp(prefix="vv-voce-"))
LOG = HOME / "voce.log"
os.environ.update({"VIVAVOCE_HOME": str(HOME), "FAKE_VOCE_LOG": str(LOG),
                   "VIVAVOCE_VOCE_WORKER": json.dumps([sys.executable, str(ROOT / "tests" / "fake_voce.py")])})
sys.path.insert(0, str(ROOT))
import vv.voce as voce  # noqa: E402
from vv.ai import AIError  # noqa: E402
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def tarbz2(files: dict) -> bytes:
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:bz2") as t:
        for name, data in files.items():
            i = tarfile.TarInfo(name)
            i.size, i.mode = len(data), 0o755
            t.addfile(i, io.BytesIO(data))
    return b.getvalue()


ENGINE = tarbz2({"sherpa/lib/sherpa-onnx-c-api.dll": b"dll" * 5000, "sherpa/lib/sherpa-onnx-c-api.lib": b"x",
                 "sherpa/bin/tool.exe": b"x", "sherpa/../../fuori.txt": b"x", "sherpa/lib/../../../fuori2.dll": b"x"})


def zipped(files: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return b.getvalue()


SAYS = zipped({"pacchetto/espeak-ng-data/it_dict": b"d", "pacchetto/espeak-ng-data/lang/roa/it": b"l", "pacchetto/altro.pyd": b"x",
               "pacchetto/espeak-ng-data/../../../fuori3.txt": b"x", "/espeak-ng-data/fuori4.txt": b"x"})
BIG = os.urandom(200_000)
FILES = {"/e.tar.bz2": ENGINE, "/model.onnx": BIG, "/voices.bin": b"v", "/tokens.txt": b"t", "/says.whl": SAYS}
TOTAL = sum(map(len, FILES.values()))
SEEN = []


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):  # Range come GitHub; la prima richiesta del modello si interrompe a metà
        data = FILES.get(self.path)
        if data is None:
            self.send_response(404)
            self.end_headers()
            return
        rng = self.headers.get("Range")
        start = int(rng.split("=")[1].split("-")[0]) if rng else 0
        SEEN.append((self.path, start))
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(data) - start))
        if start:
            self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
        self.end_headers()
        cut = len(data) // 2 if self.path == "/model.onnx" and start == 0 else len(data)
        self.wfile.write(data[start:cut])
        self.wfile.flush()
        if cut < len(data):
            self.connection.close()


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}/"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def job():
    return {"cancel": threading.Event(), "i": 0, "n": 0, "message": ""}


print("== da dove si scarica")
FIXED = (r"github\.com/[^/]+/[^/]+/releases/download/v\d+\.\d+\.\d+/", r"huggingface\.co/[^/]+/[^/]+/resolve/[0-9a-f]{40}/",
         r"files\.pythonhosted\.org/packages/[0-9a-f]{2}/[0-9a-f]{2}/[0-9a-f]{60}/")  # una versione, una revisione o un'impronta nell'indirizzo
for name, (url, digest, size) in {**{" ".join(k): e[:3] for k, e in voce.ENGINES.items()}, **voce.MODEL}.items():
    ok(any(re.match("https://" + p, url) for p in FIXED) and re.fullmatch("[0-9a-f]{64}", digest) and size > 0, f"{name}: a file that cannot change, with its SHA256")
SITES = {"github.com": "GitHub", "huggingface.co": "Hugging Face", "files.pythonhosted.org": "PyPI"}
asked = {url.split("/")[2] for url, *_ in [*voce.ENGINES.values(), *voce.MODEL.values()]}
for f in ("README.md", "sito/ingresso/privacy/index.html"):
    text = (ROOT / f).read_text("utf-8")
    ok(asked <= set(SITES) and all(SITES[h] in text for h in asked), f"{f} names every site the voice comes from: {sorted(asked)}")
os.environ["VIVAVOCE_VOCE_BASE"] = "http://esempio.invalid"
ok(voce._test_base("VIVAVOCE_VOCE_BASE", "") == "", "only a server on this computer can stand in for the real ones")

print("== installazione")
voce.TEST_BASE = base.rstrip("/")
voce.MODEL = {n: (f"https://esempio.invalid/x/{f}", sha(FILES["/" + f]), len(FILES["/" + f]))
              for n, f in (("model.onnx", "model.onnx"), ("voices.bin", "voices.bin"), ("tokens.txt", "tokens.txt"), ("espeak-ng-data", "says.whl"))}
v = voce.Voce(HOME)
v.engine = ("https://esempio.invalid/e.tar.bz2", sha(ENGINE), len(ENGINE), "sherpa-onnx-c-api.dll")
ok(v.status() == {"supported": True, "ready": False, "rtf": None, "mb": 0}, f"before: not ready ({v.status()})")
try:
    v.say("Buongiorno", "sara")
    ok(False, "say before install refused")
except AIError as e:
    ok(e.code == "voce_assente", "say before install refused")
j = job()
st = v.install(j)
ok(st["ready"] and isinstance(st["rtf"], float), f"installed and speed measured: {st}")
ok(("/model.onnx", len(BIG) // 2) in SEEN, f"interrupted download resumed from the middle: {SEEN}")
ok(TOTAL - len(SAYS) <= j["i"] <= j["n"] == TOTAL, f"progress counts every file: {j['i']} of {j['n']}")
vd = HOME / "voce"
ok((vd / "motore" / "sherpa-onnx-c-api.dll").exists() and not (vd / "motore" / "sherpa-onnx-c-api.lib").exists()
   and not (vd / "motore" / "tool.exe").exists(), "engine: only the libraries")
ok(not list(HOME.rglob("fuori*")) and not (HOME.parent / "fuori.txt").exists(), "paths that leave the folder are skipped")
ok({p.relative_to(vd / "kokoro").as_posix() for p in (vd / "kokoro").rglob("*") if p.is_file()}
   == {"model.onnx", "voices.bin", "tokens.txt", "espeak-ng-data/it_dict", "espeak-ng-data/lang/roa/it"}, "model: only what the engine reads")
ok(not (vd / "scarico").exists(), "downloaded archives removed")

print("== sintesi")
LOG.write_text("", "utf-8")
w = v.say("Perché è così? Più tardi, «città».", "nicola")
ok(w[:4] == b"RIFF" and w[8:16] == b"WAVEfmt " and int.from_bytes(w[20:22], "little") == 3, "float WAV")
logged = [json.loads(x) for x in LOG.read_text("utf-8").splitlines()]
ok(logged and logged[-1] == {"text": "Perché è così? Più tardi, «città».", "sid": 36}, f"accented text and Nicola's id intact: {logged[-1:]}")
v.say("  a\n  capo   ", "sara")
ok(json.loads(LOG.read_text("utf-8").splitlines()[-1])["text"] == "a capo", "whitespace collapsed")
for bad in [("", "sara"), ("ciao", "mario")]:
    try:
        v.say(*bad)
        ok(False, f"refused {bad}")
    except ValueError:
        ok(True, f"refused {bad}")
try:
    v.say("CRASH", "sara")
    ok(False, "crashed engine reported")
except AIError as e:
    ok(e.code == "voce_errore", "crashed engine reported as an error, not a hang")
ok(v.say("Di nuovo", "sara")[:4] == b"RIFF", "after a crash the next sentence starts a new engine")
v.say("Turno nuovo", "sara", turn=20)
try:
    v.say("Turno vecchio", "sara", turn=10)
    ok(False, "sentences of an older turn are skipped")
except AIError as e:
    ok(e.code == "voce_superata", "sentences of an older turn are skipped")
ok(v.say("Stesso turno", "sara", turn=20)[:4] == b"RIFF", "next sentence of the same turn still spoken")
v.stop()

print("== download sbagliato")
v2 = voce.Voce(HOME / "altro")
v2.engine = ("https://esempio.invalid/e.tar.bz2", "0" * 64, len(ENGINE), "sherpa-onnx-c-api.dll")
try:
    v2.install(job())
    ok(False, "wrong SHA256 refused")
except AIError as e:
    ok(e.code == "voce_rete" and not (HOME / "altro" / "voce" / "scarico" / "motore.tar.bz2").exists(), f"wrong SHA256 refused and file removed: {e.message}")
v3 = voce.Voce(HOME / "rete")
v3.engine = ("https://esempio.invalid/manca.tar.bz2", sha(ENGINE), len(ENGINE), "sherpa-onnx-c-api.dll")
t = time.time()
try:
    v3.install(job())
    ok(False, "missing file reported")
except AIError as e:
    ok(e.code == "voce_rete" and time.time() - t < 40, f"unreachable file: clear error in {time.time() - t:.0f} s")
cj = job()
cj["cancel"].set()
v4 = voce.Voce(HOME / "annulla")
v4.engine = v.engine
try:
    v4.install(cj)
    ok(False, "cancel stops the download")
except AIError as e:
    ok(e.code == "cancelled", "cancel stops the download")

print("== rotte del server")
httpd, app = serve(app_dir(), 0)
app.voce = v
threading.Thread(target=httpd.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{app.port}"


def call(method, path, body=None):
    r = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=30) as res:
            return res.status, res.headers.get("Content-Type"), res.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), e.read()


code, ct, body = call("GET", "/api/voce")
ok(code == 200 and json.loads(body)["ready"] and json.loads(body)["job"] is None, f"status: {body[:120]}")
code, ct, body = call("POST", "/api/voce/parla", {"text": "Bene.", "voice": "sara"})
ok(code == 200 and ct == "audio/wav" and body[:4] == b"RIFF", "speech as audio/wav")
code, _, body = call("POST", "/api/voce/parla", {"text": "Bene.", "voice": "boh"})
ok(code == 400, "unknown voice: 400")
code, _, _ = call("PUT", "/api/settings", {"kVoice": "nicola", "hideDays": True})
ok(code == 200 and app.store.snapshot()["settings"]["kVoice"] == "nicola", "voice choice saved")
code, _, _ = call("PUT", "/api/settings", {"kVoice": "../../x"})
ok(code == 400, "invalid voice choice refused")
r = urllib.request.Request(B + "/api/voce/parla", method="POST", data=b'{"text":"x","voice":"sara"}')
try:
    urllib.request.urlopen(r, timeout=10)
    ok(False, "speech needs the token")
except urllib.error.HTTPError as e:
    ok(e.code == 403, "speech needs the token")
v.stop()
httpd.shutdown()

print("\n" + ("TUTTO OK" if not FAILS else f"{len(FAILS)} FALLITI"))
sys.exit(1 if FAILS else 0)
