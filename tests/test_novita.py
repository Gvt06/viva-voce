"""Avviso di versione nuova (vv/novita.py) con un GitHub finto: una richiesta al giorno al massimo, niente dati dello studente,
«Più tardi», spento, versioni e file giusti. Uso: python tests/test_novita.py"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import json
import os
import platform
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import fake_github  # noqa: E402

HOME = Path(tempfile.mkdtemp(prefix="vv-novita-"))
os.environ.update(VIVAVOCE_HOME=str(HOME), VIVAVOCE_GITHUB=fake_github.start())
from vv import novita, server  # noqa: E402
from vv.store import Store, app_dir  # noqa: E402

G, FAILS = fake_github.STATE, []
WANT = {"win32": "Setup.exe", "darwin": "Apple.Silicon.dmg" if platform.machine() == "arm64" else "Intel.dmg"}.get(sys.platform)


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def fresh(rel, **settings):
    """Un archivio nuovo, mai controllato, e la Release che GitHub mostra adesso."""
    G["rel"], G["seen"][:] = rel, []
    st = Store(app_dir())
    st.data["settings"].clear()
    st.update_settings({"micChecked": True, **settings})
    return st


print("== una versione nuova")
st = fresh(fake_github.release("9.0.1"))
n = novita.news(st, "1.8.0")
ok(n.get("v") == "9.0.1" and n["what"] == "ora il docente aspetta che tu finisca.", f"versione e una riga con cosa cambia: {n}")
ok(n["url"].startswith("https://github.com/Gvt06/viva-voce/releases/") and (WANT is None or n["url"].endswith(WANT)), "«Scarica» è il file per questo computer")
for _ in range(5):
    novita.news(st, "1.8.0")
ok(novita.news(Store(app_dir()), "1.8.0") == n and len(G["seen"]) == 1, "una sola richiesta al giorno, anche riaprendo il programma")
req = G["seen"][0]
ok(req["path"] == "/repos/Gvt06/viva-voce/releases/latest" and set(k.lower() for k in req["headers"]) <= {"host", "user-agent", "accept", "accept-encoding", "connection"}
   and req["headers"]["User-Agent"] == "Mozilla/5.0", f"la richiesta non dice niente dello studente: {req['headers']}")
st.update_settings({"update": {**st.settings["update"], "day": "2020-01-01"}})
novita.news(st, "1.8.0")
ok(len(G["seen"]) == 2, "il giorno dopo guarda di nuovo")
ok(novita.news(st, "9.0.1") == {} and novita.news(st, "10.0") == {}, "chi ha già quella versione, o una più nuova, non vede niente")

print("== «Più tardi»")
novita.later(st)
ok(novita.news(st, "1.8.0") == {}, "la riga se ne va")
now, time.time = time.time, lambda: now() + 8 * 86400
ok(novita.news(st, "1.8.0").get("v") == "9.0.1", "torna dopo una settimana")
time.time = now
G["rel"] = fake_github.release("9.0.2")
st.update_settings({"update": {**st.settings["update"], "day": "2020-01-01"}})
ok(novita.news(st, "1.8.0").get("v") == "9.0.2", "o prima, se esce una versione ancora più nuova")

print("== quando non dire niente")
st = fresh(fake_github.release("9.0.1"), updates=False)
ok(novita.news(st, "1.8.0") == {} and not G["seen"], "spento: nessuna richiesta")
for what, rel in [("GitHub non risponde", 503), ("una pagina della rete al suo posto", "<html>Accedi alla rete</html>"), ("una risposta strana", [1, 2]),
                  ("versione senza numero", {**fake_github.release("9.0.1"), "tag_name": "bozza"}),
                  ("file su un altro sito", json.loads(json.dumps(fake_github.release("9.0.1")).replace("https://github.com/", "https://esempio.it/")))]:
    st = fresh(rel)
    ok(novita.news(st, "1.8.0") == {} and novita.news(st, "1.8.0") == {} and len(G["seen"]) == 1, what)
st = fresh({**fake_github.release("9.0.1"), "body": "Novità: <b>testo</b> " + "x" * 900})
ok("<" not in novita.news(st, "1.8.0")["what"] and len(novita.news(st, "1.8.0")["what"]) <= 160, "la riga resta una riga, senza codice")
st = fresh({**fake_github.release("9.0.1"), "body": None})
ok(novita.news(st, "1.8.0")["what"] == "", "senza descrizione l'avviso c'è lo stesso")
import re  # noqa: E402
flow = (ROOT / ".github/workflows/costruisci.yml").read_text("utf-8")
ok("Novità: ${{ steps.v.outputs.novita }}." in flow and "'^NOVITA = \"\\K[^\"]+'" in flow and re.search(r'^NOVITA = "[^"]{20,150}"$', (ROOT / "vv/server.py").read_text("utf-8"), re.M) is not None,
   "la Release scrive la riga «Novità:» che l'app legge")
ok(novita.newer("1.10.0", "1.9.3") and not novita.newer("1.9.3", "1.10.0") and not novita.newer("1.8.0", "1.8.0") and not novita.newer("1.8", "1.8.0"), "1.10 viene dopo 1.9")

print("== il file giusto per ogni computer")
real = sys.platform, platform.machine
for plat, mach, want in [("win32", "AMD64", "Viva.voce.Setup.exe"), ("darwin", "arm64", "Viva.voce.Mac.Apple.Silicon.dmg"), ("darwin", "x86_64", "Viva.voce.Mac.Intel.dmg"), ("linux", "x86_64", "/releases/tag/v9.0.1")]:
    sys.platform, platform.machine = plat, lambda mach=mach: mach
    try:
        got = novita.news(fresh(fake_github.release("9.0.1")), "1.8.0").get("url", "")
    finally:
        sys.platform, platform.machine = real
    ok(got.endswith(want), f"{plat} {mach}: {want}")
sys.platform = "win32"
try:
    st = fresh(fake_github.release("9.0.1", files=["altro.zip"]))
    ok(novita.news(st, "1.8.0") == {} and len(G["seen"]) == 1, "il file per questo computer non c'è ancora: non dice niente")
finally:
    sys.platform, platform.machine = real

print("== dal programma")
fresh(fake_github.release("9.0.1"))
httpd, app = server.serve(app_dir(), 8852)
threading.Thread(target=httpd.serve_forever, daemon=True).start()


def call(method, path, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:{app.port}{path}", data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


ok(call("GET", "/api/novita")[1].get("v") == "9.0.1", "la pagina la chiede al programma")
ok(call("POST", "/api/novita", {})[0] == 200 and call("GET", "/api/novita")[1] == {}, "«Più tardi»")
ok(call("PUT", "/api/settings", {"updates": "no"})[0] == 400 and call("PUT", "/api/settings", {"updates": False})[0] == 200 and app.store.settings["updates"] is False, "si spegne dalle Impostazioni")
ok(call("PUT", "/api/settings", {"update": {"v": "99"}})[0] == 200 and app.store.settings["update"]["v"] == "9.0.1", "la pagina non può scrivere la versione trovata")
ok(call("GET", "/api/state")[1]["version"] == server.VERSION, "la pagina sa la propria versione")
httpd.shutdown()
print("\nTUTTO OK" if not FAILS else f"\n{len(FAILS)} FALLITI")
sys.exit(1 if FAILS else 0)
