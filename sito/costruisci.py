"""Costruisce il sito: pagine, programma e librerie in una cartella sola, pronta per Cloudflare Pages. Non pubblica niente.

    python sito/costruisci.py [cartella] [--senza-pacchi]      di partenza dist-sito/. Si ferma se alle pagine legali manca un dato (vv/nome.py)
    python sito/costruisci.py --prova                          in dist-prova/, solo per provarlo: dove manca un dato si legge «da completare»

Le librerie e i modelli della voce si scaricano una volta sola in build/sito, con impronte fisse, e non entrano nel repository.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import re
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
CACHE = REPO / "build" / "sito"
MAX = 25 * 1024 * 1024  # il limite di Cloudflare Pages per un file
sys.path[:0] = [str(REPO), str(HERE)]
import pacchi  # noqa: E402
from vv.nome import NOME, fill, missing  # noqa: E402
from vv.novita import REPO as GITHUB, SITE as RELEASES  # noqa: E402

PYODIDE = ("https://registry.npmjs.org/pyodide/-/pyodide-0.29.5.tgz", "6749b10ee515a1458ecea36d860c8ce2a48366e85b3f92d749ad1840e4aff181")
CDN = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/"
RUNTIME = ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
WHEELS = [  # nell'ordine in cui si caricano
    ("https://files.pythonhosted.org/packages/58/8c/d897dcd32a25b58186c968b15ce4324ca029e9d96460de12325314e390be/pymupdf-1.28.2-cp313-abi3-pyemscripten_2025_0_wasm32.whl",
     "2e1b574c0fd2cb238021033fd3c0f9c4388816638df064e4bfb56d9d81736dc8"),
    (CDN + "lxml-6.0.2-cp313-cp313-pyemscripten_2025_0_wasm32.whl", "726fd93726e98fb9472d6ded592bc1a564e7e1bf1895bd51fb86cd0b03aac43f"),
    (CDN + "typing_extensions-4.15.0-py3-none-any.whl", "42190f892f6219350c50e107954f57cb6196acac818fece4a7d21689c94f71de"),
    ("https://files.pythonhosted.org/packages/d0/00/1e03a4989fa5795da308cd774f05b704ace555a70f9bf9d3be057b680bcf/python_docx-1.2.0-py3-none-any.whl",
     "3fd478f3250fbbbfd3b94fe1e985955737c145627498896a8a6bf81f4baf66c7"),
]


def fetch(url: str, sha: str) -> bytes:
    """Il file scaricato, controllato ogni volta: se non è quello previsto non si usa."""
    f = CACHE / url.rsplit("/", 1)[-1]
    if not f.exists():
        print(f"Scarico {f.name}…", flush=True)
        CACHE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
            f.write_bytes(r.read())
    data = f.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        f.unlink()
        raise SystemExit(f"{f.name}: impronta diversa da quella prevista. Riprova; se succede ancora, il file è cambiato.")
    return data


def python_in(app: Path) -> None:
    py = app / "py"
    py.mkdir()
    with tarfile.open(fileobj=io.BytesIO(fetch(*PYODIDE))) as t:
        for n in RUNTIME:
            (py / n).write_bytes(t.extractfile(f"package/{n}").read())
    for url, sha in WHEELS:
        (py / url.rsplit("/", 1)[-1]).write_bytes(fetch(url, sha))


def program(app: Path) -> None:
    """Il programma: gli stessi file di vv/, più l'avvio e il lettore del sito."""
    with zipfile.ZipFile(app / "programma.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in [*sorted((REPO / "vv").glob("*.py")), HERE / "nucleo.py", HERE / "lettore.py"]:
            info = zipfile.ZipInfo(f"vv/{f.name}" if f.parent.name == "vv" else f.name)  # senza data: a file uguali, zip uguale
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())


HEAD = f"""<link rel="stylesheet" href="style.css">
<link rel="manifest" href="app.webmanifest">
<link rel="icon" href="icona-192.png">
<link rel="apple-touch-icon" href="icona-180.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="{html.escape(NOME)}">
<meta name="theme-color" content="#fff8f3" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#150b24" media="(prefers-color-scheme: dark)">
<meta name="description" content="Un docente AI ti interroga a voce sulle tue slide e sbobine. Gratis, senza installare.">"""
OURS = ("db.js", "ponte.js", "voce.js", "pagina.js")
SCRIPTS = "\n".join(f'<script src="{n}"></script>' for n in (*OURS, "app.js"))


def page(name: str) -> str:
    return (REPO / "web" / name).read_text("utf-8").replace("__VV_NAME__", html.escape(NOME)).replace("__VV_TOKEN__", "")


def old_phones(css: str) -> str:
    """Safari prima della 17.5 (gli iPhone fermi a iOS 16) non conosce light-dark(): senza questa riga la pagina non avrebbe colori."""
    root = re.search(r":root\{[^}]*\}", css)[0]
    light = re.sub(r"light-dark\(([^,()]+),[^()]+\)", r"\1", root).replace("color-scheme:light dark", "color-scheme:light")
    if "light-dark" in light or css.count("light-dark") != root.count("light-dark"):
        raise SystemExit("Lo stile usa light-dark() in un modo che i telefoni meno recenti non capirebbero: solo in :root, con due colori semplici.")
    return css.replace(root, f"{root}\n@supports not (color:light-dark(#fff,#000)){{{light}}}", 1)


def pages(app: Path) -> None:
    text = page("index.html").replace('<link rel="stylesheet" href="style.css">', HEAD).replace('<script src="app.js"></script>', SCRIPTS)
    (app / "index.html").write_bytes(text.encode("utf-8"))
    (app / "app.webmanifest").write_text(json.dumps({
        "name": NOME, "short_name": NOME, "lang": "it", "start_url": "./", "scope": "./", "display": "standalone", "background_color": "#fff8f3", "theme_color": "#fff8f3",
        "icons": [{"src": "icona-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "icona-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "icona-piena.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}, ensure_ascii=False), "utf-8")
    shutil.copyfile(REPO / "web" / "app.js", app / "app.js")
    (app / "style.css").write_bytes(old_phones((REPO / "web" / "style.css").read_text("utf-8")).encode("utf-8"))
    shutil.copytree(REPO / "web" / "font", app / "font")
    for f in [HERE / n for n in (*OURS, "nucleo.js")] + sorted(HERE.glob("*.mjs")) + sorted((HERE / "icone").iterdir()):
        shutil.copyfile(f, app / f.name)
    names = json.dumps([u.rsplit("/", 1)[-1] for u, _ in WHEELS])
    (app / "lettore.js").write_text((HERE / "lettore.js").read_text("utf-8").replace("const WHEELS = [];", f"const WHEELS = {names};"), "utf-8")


def front(out: Path) -> None:
    """La pagina di ingresso (/), la privacy, le condizioni d'uso, le licenze e la 404. I pulsanti scaricano sempre l'ultima versione: il nome dei file non cambia (costruisci.yml)."""
    shutil.copytree(HERE / "ingresso", out, dirs_exist_ok=True)
    words = {"__VV_REPO__": f"https://github.com/{GITHUB}", "__VV_DOWNLOAD__": f"{RELEASES}latest/download/{NOME.replace(' ', '.')}."}
    for f in [out / "index.html", out / "404.html", *(out / n / "index.html" for n in ("privacy", "condizioni", "licenze"))]:
        text = fill(f.read_text("utf-8"))
        for k, v in words.items():
            text = text.replace(k, v)
        f.write_bytes(text.encode("utf-8"))
    (out / "ingresso.css").write_bytes(old_phones((HERE / "ingresso" / "ingresso.css").read_text("utf-8")).encode("utf-8"))
    shutil.copyfile(REPO / "LICENSE", out / "licenze" / "testi" / "AGPL-3.0.txt")


def extras(app: Path, packs: dict) -> None:
    """I pacchetti che si scaricano solo se lo studente vuole, e ONNX Runtime che li fa andare. Senza, la pagina non li propone."""
    if not packs:
        return
    url, sha, names = pacchi.ENGINE
    (app / "ort").mkdir()
    with tarfile.open(fileobj=io.BytesIO(fetch(url, sha))) as t:
        for n in names:
            (app / "ort" / n).write_bytes(t.extractfile(f"package/dist/{n}").read())
    index = json.dumps(pacchi.write(app, packs))
    text = (app / "voce.js").read_text("utf-8").replace("const PACKS = {}, ENGINE = [],", f"const PACKS = {index}, ENGINE = {json.dumps([f'ort/{n}' for n in names])},")
    (app / "voce.js").write_text(text, "utf-8")


def real_packs() -> dict:
    return {"voce": pacchi.voice(CACHE, fetch), "scritto": pacchi.speech(CACHE, fetch)}


def worker(app: Path) -> None:
    """sw.js con l'impronta di ogni file e delle intestazioni: si aggiorna da solo quando ne cambia uno."""
    files = {f.relative_to(app).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()[:20] for f in sorted(app.rglob("*")) if f.is_file() and f.name != "sw.js"}
    files[""] = files.pop("index.html")
    core = [f"py/{n}" for n in RUNTIME]
    rules = hashlib.sha256((app.parent / "_headers").read_bytes()).hexdigest()[:8]
    (app / "sw.js").write_text((HERE / "sw.js").read_text("utf-8").replace("const FILES = {}, CORE = [], RULES = '';", f"const FILES = {json.dumps(files)}, CORE = {json.dumps(core)}, RULES = '{rules}';"), "utf-8")


def build(out: Path, packs: dict) -> Path:
    if out.exists():
        if not (out / "_headers").exists():
            raise SystemExit(f"{out} esiste e non è un sito costruito da qui: non lo tocco.")
        shutil.rmtree(out)
    app = out / "app"
    app.mkdir(parents=True)
    python_in(app)
    program(app)
    pages(app)
    extras(app, packs)
    shutil.copyfile(HERE / "_headers", out / "_headers")
    worker(app)
    front(out)
    for f in out.rglob("*"):
        if f.is_file() and f.stat().st_size >= MAX:
            raise SystemExit(f"{f.relative_to(out)} supera i 25 MB di Cloudflare Pages.")
    return out


if __name__ == "__main__":
    where, trial = [a for a in sys.argv[1:] if not a.startswith("--")], "--prova" in sys.argv
    if missing() and not trial:
        raise SystemExit("Il sito così non si pubblica: le pagine legali non sono complete. In vv/nome.py manca: " + ", ".join(missing()) + ".\nPer provarlo e basta: python sito/costruisci.py --prova")
    out = build(Path(where[0]) if where else REPO / ("dist-prova" if trial else "dist-sito"), {} if "--senza-pacchi" in sys.argv else real_packs())
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"Sito pronto in {out} ({size / 1e6:.0f} MB). {'È solo una prova. ' if trial else ''}Per vederlo: python sito/servi.py {out}")
