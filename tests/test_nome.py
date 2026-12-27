"""Il nome mostrato sta in un punto solo (vv/nome.py). Se cambia, chi ha già il programma ritrova materie, progressi, chiavi e pacchetti.
Uso: python tests/test_nome.py"""
import isola  # noqa: F401  (per primo: niente Codex vero nei collaudi)
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from vv.nome import NOME  # noqa: E402

HOME = Path(tempfile.mkdtemp(prefix="vv-nome-"))
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


# ------------------------------------------------------------ in un punto solo
def py_strings(f):
    """I testi del programma, senza commenti e descrizioni."""
    tree = ast.parse(f.read_text("utf-8"))
    docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and n.body and isinstance(n.body[0], ast.Expr)}
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def bare(text, *marks):
    """Il testo senza i commenti: blocchi /* */ e righe o fine riga che cominciano con uno di marks."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(re.split("|".join(rf"(?:^|\s){re.escape(m)}\s" for m in marks), line)[0] for line in text.splitlines())


spare = [f.name for f in [*ROOT.glob("vv/*.py"), ROOT / "vivavoce.py"] if f.name != "nome.py" and any(NOME in s for s in py_strings(f))]
ok(not spare, f"nel programma il nome è scritto solo in vv/nome.py {spare or ''}")
spare = [f.name for f in ROOT.glob("web/*.*") if NOME in bare(f.read_text("utf-8"), "//")]
ok(not spare, f"nell'interfaccia non è mai scritto a mano {spare or ''}")
build = {f: bare((ROOT / f).read_text("utf-8-sig"), "#", ";") for f in
         ("packaging/vivavoce.spec", "packaging/windows/VivaVoce.iss", "packaging/costruisci-windows.ps1", "packaging/costruisci-mac.sh", "packaging/mac/crea_dmg.sh", ".github/workflows/costruisci.yml")}
build["packaging/windows/VivaVoce.iss"] = build["packaging/windows/VivaVoce.iss"].replace(f'#define PrimoNome "{NOME}"', "").replace('PrimoNome "Viva voce"', "")
spare = [f for f, t in build.items() if NOME in t]
ok(not spare, f"installatori e Release lo leggono da lì {spare or ''}")

# ------------------------------------------------------------ quello che non cambia mai con il nome
iss = (ROOT / "packaging/windows/VivaVoce.iss").read_text("utf-8")
ok("AppId={{4F7C2A9E-3B1D-4C8A-9E5F-6A2B8D1C7E30}" in iss, "Windows: l'installatore riconosce il programma di prima (stesso AppId)")
ok('bundle_identifier="it.vivavoce.app"' in (ROOT / "packaging/vivavoce.spec").read_text("utf-8"), "Mac: stesso identificativo")

# ------------------------------------------------------------ dati creati con il nome di oggi, aperti con un nome nuovo
NEW = "Aula <Magna> & C."


def start(name, port):
    code = (f"import sys; sys.path.insert(0, {str(ROOT)!r}); import vv.nome; vv.nome.NOME = {name!r}; "
            f"sys.argv = ['vivavoce.py', '--no-browser', '--port', '{port}']; import runpy; runpy.run_path({str(ROOT / 'vivavoce.py')!r}, run_name='__main__')")
    env = {k: v for k, v in os.environ.items() if k != "VIVAVOCE_HOME"}  # la cartella di tutti: ~/VivaVoce
    env.update(HOME=str(HOME), USERPROFILE=str(HOME), PYTHONIOENCODING="utf-8")
    p = subprocess.Popen([sys.executable, "-c", code], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    info, end = HOME / "VivaVoce" / "avvio.json", time.time() + 40
    while time.time() < end:
        try:
            base = f"http://127.0.0.1:{json.loads(info.read_text('utf-8'))['port']}"
            html = urllib.request.urlopen(base + "/", timeout=2).read().decode("utf-8")
            return p, base, html, re.search(r'name="vv-token" content="([^"]+)"', html).group(1)
        except (OSError, ValueError, KeyError):
            time.sleep(0.2)
    raise SystemExit("il programma non parte")


def call(base, token, method, path, body=None, raw=None):
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(urllib.request.Request(base + path, data=data, method=method, headers={"X-VV-Token": token, "Content-Type": "application/json"}), timeout=30) as r:
        return r.read()


p, base, html, tok = start(NOME, 8841)
try:
    ok(f"<title>{NOME}</title>" in html, "con il nome di oggi la pagina è quella di sempre")
    call(base, tok, "PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Fisiologia", "notes": "", "style": "equilibrato", "at": 1})
    call(base, tok, "PUT", "/api/doc/topics/t1", {"id": "t1", "subjectId": "s1", "title": "Ciclo cardiaco", "points": ["Sistole"], "mastery": 80, "attempts": 2, "at": 1})
    call(base, tok, "PUT", "/api/settings", {"groqKey": "gsk_finta_1234"})
    pack = call(base, tok, "GET", "/api/export/s1")
finally:
    call(base, tok, "POST", "/api/quit", {})
    p.wait(20)
p, base, html, tok = start(NEW, 8842)
try:
    ok("Aula &lt;Magna&gt; &amp; C." in html and NOME not in html, "con un nome nuovo la pagina mostra solo quello, anche con caratteri speciali")
    st = json.loads(call(base, tok, "GET", "/api/state"))
    t = next((t for t in st["topics"] if t["id"] == "t1"), {})
    ok([s["name"] for s in st["subjects"]] == ["Fisiologia"] and t.get("mastery") == 80 and t.get("attempts") == 2, "chi aveva già il programma ritrova materie e progressi")
    ok(st["settings"].get("groqKeySet") is True, "e le AI collegate")
    r = json.loads(call(base, tok, "POST", "/api/import", raw=pack))
    ok(r["topics"] == 1, "i pacchetti fatti con il nome vecchio si aprono ancora")
    ok([d.name for d in HOME.iterdir() if d.is_dir() and "viva" in d.name.lower()] == ["VivaVoce"], "la cartella dei dati è sempre la stessa")
finally:
    call(base, tok, "POST", "/api/quit", {})
    p.wait(20)

print("\nTUTTO OK" if not FAILS else f"\n{len(FAILS)} FALLITI")
sys.exit(1 if FAILS else 0)
