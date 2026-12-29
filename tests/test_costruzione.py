"""Collaudo di come nascono gli installatori: programmi e librerie a versione fissa, permessi solo a chi pubblica.
Legge i file di .github/workflows e packaging, non costruisce niente. Uso: python tests/test_costruzione.py"""
import isola  # noqa: F401
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOWS = {f.name: f.read_text("utf-8") for f in sorted((ROOT / ".github" / "workflows").glob("*.yml"))}
MAIN = FLOWS["costruisci.yml"]
JOBS = {m[1]: m[2] for m in re.finditer(r"^  ([\w-]+):\n((?:(?:    .*|  #.*)?\n)+)", MAIN.split("\njobs:\n", 1)[1] + "\n", re.M)}
PINNED = re.compile(r"[\w.-]+/[\w.-]+@[0-9a-f]{40} # v[\d.]+")
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


print("== GitHub")
split = [x.strip() for t in FLOWS.values() for x in t.splitlines() if re.match(r"\s*(?:- )?(?:run|name|if): +(?![\"'|>{\[])[^#]*: ", x)]
ok(not split, f"a value with «: » inside is written in quotes, or GitHub refuses the whole file {split[:3]}")
uses = [(n, u.strip()) for n, text in FLOWS.items() for u in re.findall(r"uses: (.+)", text)]
loose = [u for u in uses if not PINNED.fullmatch(u[1])]
ok(len(uses) > 20 and not loose, f"every action is fixed to one commit, with its version next to it {loose[:3]}")
ok(all(re.search(r"^permissions: *(\{\}|\n  contents: read)$", t, re.M) for t in FLOWS.values()), "a job can only read, unless it says otherwise")
ok(len(JOBS) > 8 and set(re.findall(r"^  ([\w-]+):$", MAIN.split("\njobs:\n", 1)[1], re.M)) == set(JOBS), f"jobs found: {sorted(JOBS)}")
writers = {n for n, body in JOBS.items() if ": write" in body}
ok(writers == {n for n in JOBS if n.startswith("pubblica")}, f"only the jobs that publish can write: {sorted(writers)}")
ok(not any(re.search(r"\b(pip|uv|uvx|choco|python)\b +(-m|install|run)", JOBS[n]) for n in writers), "and they run no other people's code")
kept = [n for n, body in JOBS.items() for step in body.split("\n      - ") if step.startswith("uses: actions/checkout@") and "persist-credentials: false" not in step]
ok(not kept, f"the key of the repository does not stay in the copied files {kept}")
ok("pull_request" not in "".join(FLOWS.values()), "code proposed by others does not start anything")

print("== librerie degli installatori")
lock = (ROOT / "packaging" / "requirements.txt").read_text("utf-8")
libs = re.findall(r"^([\w.-]+)==([\w.]+)(.*(?:\n +--hash.*)*)", lock, re.M)
ok(len(libs) >= 8 and all("--hash=sha256:" in rest for *_, rest in libs), f"{len(libs)} libraries, each with its hash")
asked = {re.split(r"[<>=~]", x)[0] for x in (ROOT / "packaging" / "requirements.in").read_text("utf-8").split() if not x.startswith("#")}
ok(asked == {"pyinstaller", "pymupdf", "python-docx"} and asked <= {n for n, *_ in libs}, f"from {sorted(asked)}")
builds = [n for n, body in JOBS.items() if "PyInstaller" in body]
ok(len(builds) == 3 and all("--require-hashes --only-binary :all: -r packaging/requirements.txt" in JOBS[n] for n in builds), f"used by {builds}")
ok(not re.search(r"choco install innosetup(?!.*--version=\d)", MAIN), "Inno Setup has a fixed version")
ok("setup-uv@" in MAIN and not re.search(r"setup-uv@.*\n(?! +with: \{version: \"\d)", MAIN), "uv has a fixed version")

print("== Python")
want = set(re.findall(r'PYTHON: "(\d\.\d+)"', MAIN))
ok(want == {"3.14"} and MAIN.count("python-version: ${{ env.UV_PYTHON }}") == 3, f"tests and installers use the same Python: {want}")
for f in ("costruisci-windows.ps1", "costruisci-mac.sh"):
    text = (ROOT / "packaging" / f).read_text("utf-8")
    ok(set(re.findall(r"--python (\S+)", text)) == want and "packaging" in text and "requirements.txt" in text, f"{f}: same Python, same libraries")
spec = (ROOT / "packaging" / "vivavoce.spec").read_text("utf-8")
ok("sys.version_info < (3, 14)" in spec, "an older Python is refused: it would end up inside the app")

print("\n" + ("TUTTO OK" if not FAILS else f"{len(FAILS)} FALLITI"))
sys.exit(1 if FAILS else 0)
