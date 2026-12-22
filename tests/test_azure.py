"""Collaudo della voce naturale Azure (vv/azure.py) con un Azure finto: nessuna quota consumata.
Chiave nascosta, regione controllata, SSML e intestazioni, conteggio dei caratteri gratuiti, errori. Uso: python tests/test_azure.py"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

from fake_azure import AzureFinto

ROOT = Path(__file__).resolve().parent.parent
fake = AzureFinto()
os.environ.update({"VIVAVOCE_HOME": tempfile.mkdtemp(prefix="vv-azure-"), "VIVAVOCE_AZURE_BASE": fake.url,
                   "VIVAVOCE_VOCE_BASE": "http://127.0.0.1:9"})
sys.path.insert(0, str(ROOT))
from vv import azure  # noqa: E402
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


def call(method, path, body=None):
    r = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=30) as res:
            return res.status, dict(res.headers), res.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def say(text, voice="isabella"):
    return call("POST", "/api/azure/parla", {"text": text, "voice": voice})


print("== non attivata")
code, _, body = say("Buongiorno.")
ok(code == 502 and json.loads(body)["code"] == "azure_off" and not fake.seen, "without key: azure_off, no network call")

print("== impostazioni")
code, _, body = call("PUT", "/api/settings", {"azureRegion": "west.europe/x"})
ok(code == 400 and "Regione" in json.loads(body)["error"], "region with dots or slashes refused (it goes into the host name)")
code, _, body = call("PUT", "/api/settings", {"azureKey": "a b\nc"})
ok(code == 400, "multi-line key refused")
code, _, body = call("PUT", "/api/settings", {"azureKey": " chiave-giusta ", "azureRegion": "West Europe", "kVoice": "isabella"})
st = json.loads(body)["settings"]
ok(code == 200 and st["azureRegion"] == "westeurope" and st["kVoice"] == "isabella", "West Europe saved as westeurope, Isabella chosen")
ok("azureKey" not in st and st["azureKeySet"] and st["azureKeyHint"] == "…usta", "key never leaves the server, only its last 4 characters")
ok("chiave-giusta" not in json.dumps(app.store.snapshot()), "key absent from the state snapshot")

print("== sintesi")
code, h, body = say("Mi parli del ciclo cardiaco & della <sistole>.")
s = fake.seen[-1]
ok(code == 200 and h["Content-Type"] == "audio/wav" and body[:4] == b"RIFF", "WAV from Azure")
ok(s["key"] == "chiave-giusta" and s["type"] == "application/ssml+xml" and s["format"] == "riff-24khz-16bit-mono-pcm", "headers as documented")
ok(s["voice"] == "it-IT-IsabellaNeural" and "&amp;" in s["text"] and "&lt;sistole&gt;" in s["text"], "Isabella, text escaped in SSML")
n1 = len("Mi parli del ciclo cardiaco & della <sistole>.")
ok(h["X-VV-Azure-Used"] == str(n1) and azure.used(app.store.settings) == n1, f"free characters counted: {h['X-VV-Azure-Used']}")
say("Bene.\x01", "diego")
ok("\x01" not in fake.seen[-1]["text"], "control characters removed from the SSML")
ok(fake.seen[-1]["voice"] == "it-IT-DiegoNeural", "Diego")
code, _, _ = say("Bene.", "nicola")
ok(code == 400, "a Kokoro voice is not sent to Azure")

print("== errori: l'interrogazione passa all'altra voce")
code, _, body = say("QUOTA")
ok(code == 502 and json.loads(body)["code"] == "azure_quota", "429 -> azure_quota")
code, _, body = say("GUASTO")
ok(code == 502 and json.loads(body)["code"] == "azure_down", "500 -> azure_down")
code, _, _ = call("PUT", "/api/settings", {"azureKey": "chiave€"})
ok(code == 400, "non-ASCII key refused")
call("PUT", "/api/settings", {"azureKey": "chiave-sbagliata"})
before = azure.used(app.store.settings)
code, _, body = say("Bene.")
ok(azure.used(app.store.settings) == before, "a refused request is not counted")
ok(code == 502 and json.loads(body)["code"] == "azure_key" and "Chiavi ed endpoint" in json.loads(body)["error"], "wrong key explained")
call("PUT", "/api/settings", {"azureKey": "chiave-giusta"})

print("== limite gratuito: mai oltre, nemmeno con una risorsa a pagamento")
calls = len(fake.seen)
app.store.update_settings({"azureUsage": {"month": azure.month(), "chars": azure.FREE_CHARS - 3}})
code, _, body = say("Bene, continui.")
ok(code == 502 and json.loads(body)["code"] == "azure_month" and len(fake.seen) == calls, "over the free characters: stop before calling Azure")
app.store.update_settings({"azureUsage": {"month": "2000-01", "chars": azure.FREE_CHARS}})
code, h, _ = say("Bene.")
ok(code == 200 and h["X-VV-Azure-Used"] == "5", "a new month starts from zero")

print("== Azure irraggiungibile")
os.environ["VIVAVOCE_AZURE_BASE"] = "http://127.0.0.1:9"
code, _, body = say("Bene.")
ok(code == 502 and json.loads(body)["code"] == "azure_down", "unreachable: azure_down")
os.environ["VIVAVOCE_AZURE_BASE"] = "https://esempio.invalid"
ok(azure._test_base("VIVAVOCE_AZURE_BASE", "https://x.tts.speech.microsoft.com") == "https://x.tts.speech.microsoft.com",
   "the key never goes to a non-local test address")
r = urllib.request.Request(B + "/api/azure/parla", method="POST", data=b'{"text":"x","voice":"isabella"}')
try:
    urllib.request.urlopen(r, timeout=10)
    ok(False, "speech needs the token")
except urllib.error.HTTPError as e:
    ok(e.code in (401, 403), "speech needs the token")

httpd.shutdown()
print("TUTTO OK" if not FAILS else f"FALLITI: {len(FAILS)}")
sys.exit(1 if FAILS else 0)
