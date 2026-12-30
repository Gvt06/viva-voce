"""Le pagine legali: chi gestisce il sito è scritto in un punto solo, non si pubblicano con un campo vuoto, e dicono quello che fa il codice.
Uso: python tests/test_privacy.py"""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "sito")]
import costruisci  # noqa: E402
from vv import nome  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="vv-privacy-"))
FIELDS = ("CONTATTO", "FORNITORE_MAIL", "DATA_LEGALE")
FULL = {"CONTATTO": "prova@example.org", "FORNITORE_MAIL": "Posta <Finta> & C.", "DATA_LEGALE": "1 gennaio 2030"}
FAILS = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def front(name, **values):
    """Le pagine del sito fuori dall'app (percorso: testo), con questi dati al posto di quelli veri."""
    was = {k: getattr(nome, k) for k in FIELDS}
    for k in FIELDS:
        setattr(nome, k, values.get(k, ""))
    try:
        costruisci.front(TMP / name)
    finally:
        for k, v in was.items():
            setattr(nome, k, v)
    return {f.relative_to(TMP / name).as_posix(): f.read_text("utf-8") for f in (TMP / name).rglob("*.html")}


print("== chi gestisce il sito, in un punto solo")
empty, full = front("vuoto"), front("pieno", **FULL)
ok(not any("__VV" in t for t in [*empty.values(), *full.values()]), "nelle pagine non resta nessun segnaposto")
ok(all(nome.TITOLARE in t and "da completare" in t and "mailto:" not in t for t in empty.values()), "senza i dati si legge «da completare», e nessun link va a un indirizzo vuoto")
ok(all('<a href="mailto:prova@example.org">prova@example.org</a>' in t and "da completare" not in t for t in full.values()), "con i dati c'è l'indirizzo vero, che si apre")
ok("Posta &lt;Finta&gt; &amp; C." in full["privacy/index.html"] and "1 gennaio 2030" in full["privacy/index.html"], "anche il fornitore della posta e la data, con i caratteri speciali al sicuro")

links = ("privacy/", "condizioni/", "licenze/")
ok(set(full) == {"index.html", "404.html", *(f"{x}index.html" for x in links)} and all(f'{x}"' in t.split("<footer>")[1] and "Gestito da " in t.split("<footer>")[1] for t in full.values() for x in links),
   "in fondo a ogni pagina: chi gestisce il sito, Privacy, Condizioni d'uso, Codice e licenze")
ok(all(f"Versione {nome.VERSIONE_LEGALE}, del 1 gennaio 2030." in full[f"{x}index.html"] for x in links[:2]), "Privacy e Condizioni dicono la loro versione")

said = (ROOT / "SECURITY.md").read_text("utf-8")
ok("Report a vulnerability" in said and "CONTATTO" not in said and (nome.CONTATTO in said), "SECURITY.md dice come segnalare una falla, con lo stesso indirizzo di vv/nome.py")

print("== una pagina con un campo vuoto non si pubblica")
code = "import sys; sys.path[:0] = ['.', 'sito']; from vv import nome; vars(nome).update({}); sys.argv[0] = 'sito/costruisci.py'; import runpy; runpy.run_path('sito/costruisci.py', run_name='__main__')"
for left in (FIELDS, FIELDS[1:2]):
    values = {k: "" if k in left else FULL[k] for k in FIELDS}
    r = subprocess.run([sys.executable, "-c", code.replace("{}", repr(values)), str(TMP / "online"), "--senza-pacchi"], cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    ok(r.returncode and all((k in r.stderr) == (k in left) for k in FIELDS) and not (TMP / "online").exists(), f"il comando che prepara il sito si ferma e dice che cosa manca: {', '.join(left)} {r.stderr[-200:] if not r.returncode else ''}")
ok(set(nome.missing()) == {k for k in FIELDS if not getattr(nome, k)}, "«che cosa manca» guarda i dati veri")
flow = (ROOT / ".github/workflows/costruisci.yml").read_text("utf-8")
ok(re.search(r"\n  pubblica:.*?run: python3 vv/nome\.py\n.*?action-gh-release", flow, re.S), "nemmeno la Release: anche il programma contiene queste pagine")
r = subprocess.run([sys.executable, "vv/nome.py"], cwd=ROOT, capture_output=True)
ok(bool(r.returncode) == bool(nome.missing()), "e si ferma solo se manca qualcosa")

print("== chi riceve qualcosa è scritto nella Privacy")
privacy = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (ROOT / "sito/ingresso/privacy/index.html").read_text("utf-8")))
services = privacy[privacy.index("Che cosa esce, e a chi va"):privacy.index("A chi diamo i dati")]
# fine dell'indirizzo: come si chiama nella Privacy. Un servizio nuovo si aggiunge qui e, nello stesso commit, in quella pagina
WHO = {"openrouter.ai": "OpenRouter", "groq.com": "Groq", "claude.ai": "Claude (Anthropic)", "openai.com": "ChatGPT (OpenAI)", "chatgpt.com": "ChatGPT (OpenAI)", "googleapis.com": "Gemini (Google)",
       "aistudio.google.com": "Gemini (Google)", "docs.google.com": "Google Documenti", "googleusercontent.com": "Google Documenti", "github.com": "GitHub", "huggingface.co": "Hugging Face",
       "files.pythonhosted.org": "PyPI", "microsoft.com": "Microsoft", "azure.com": "Microsoft"}
SPEC = {"schemas.openxmlformats.org"}  # il nome di un formato, non un indirizzo che si apre
HERE_ONLY = {"127.0.0.1", "localhost", "registry.npmjs.org", "cdn.jsdelivr.net"}  # gli ultimi due: solo chi costruisce il sito
ADDRESS = re.compile(r"(?:https?|wss?)://((?:[\w{}*-]|\\?\.)+)")
BUILD = {"costruisci.py", "pacchi.py", "riduci.py", "servi.py", "etichetta.py"}


def hosts(text):
    return {h.replace("\\", "").strip(".").lower() for h in ADDRESS.findall(text)} - SPEC - HERE_ONLY


def unnamed(found):
    """Gli indirizzi che la Privacy non nomina."""
    return {h for h in found if not any((h == end or h.endswith("." + end)) and name in services for end, name in WHO.items())}


rules = (ROOT / "sito/_headers").read_text("utf-8")
app_csp = re.search(r"^/app/\*\n\s+Content-Security-Policy: (.+)$", rules, re.M)[1]
files = [ROOT / "vivavoce.py", *(ROOT / "vv").glob("*.py"), *(ROOT / "web").glob("*.js"), *(ROOT / "web").glob("*.html"),
         *(f for f in (ROOT / "sito").rglob("*") if f.suffix in (".py", ".js", ".mjs") and f.name not in BUILD)]
found = hosts(app_csp).union(*(hosts(f.read_text("utf-8")) for f in files))
bad = unnamed(found)
ok({"openrouter.ai", "api.groq.com", "docs.google.com", "*.googleusercontent.com", "{region}.tts.speech.microsoft.com", "api.github.com", "auth.openai.com"} <= found, f"gli indirizzi si trovano nel codice ({len(found)})")
ok(not bad, f"ogni indirizzo contattato ha il suo nome nella Privacy{'. Aggiorna la pagina Privacy: ' + ', '.join(sorted(bad)) if bad else ''}")
ok(unnamed(hosts('BASE = "https://api.nuovo-servizio.example/v1"')) and unnamed(hosts("connect-src https://groq.com.example.org")), "un servizio nuovo, o uno che gli somiglia, fa fallire questo collaudo")

print("== i numeri e i fatti scritti lì sono quelli del codice")
store = (ROOT / "vv/store.py").read_text("utf-8")
kept = int(re.search(r"for o in olds\[:-(\d+)\]", store)[1])
ok(f"una per ognuno degli ultimi {kept} giorni di uso" in privacy, f"copie automatiche: {kept}")
from vv import novita, store as store_mod  # noqa: E402
asked = []
was, novita._latest = novita._latest, lambda: asked.append(1) or {}
try:
    for d in ("", "backup", "figure", "materiali", "sessioni"):
        (TMP / "dati" / d).mkdir(parents=True, exist_ok=True)
    box = store_mod.Store(TMP / "dati")
    novita.news(box, "1.0"), novita.news(box, "1.0")
finally:
    novita._latest = was
ok(len(asked) == 1 and "una versione nuova, una volta al giorno (si può spegnere)" in privacy, f"controllo della versione: una volta al giorno {len(asked)}")
prompt = (ROOT / "web/app.js").read_text("utf-8").split("function promptExam")[1].split("\nfunction ")[0]
ok("subj.notes" in prompt and "note sulla materia e sul docente" in services.split("Quando prepari una materia")[0], "le note sul docente vanno all'AI (promptExam), e la Privacy lo dice")

app = (ROOT / "web/app.js").read_text("utf-8")
ok('"prompt": " ".join(about.split())' in (ROOT / "vv/gratuite.py").read_text("utf-8") and "La registrazione della tua risposta e l'ultima domanda del docente" in services, "a Groq, con la voce, va anche l'ultima domanda")
ok("https://claude.ai/install" in (ROOT / "vv/ai.py").read_text("utf-8") and "PyPI, Microsoft e Anthropic" in services and "una voce o Claude Code" in services, "chi scarica Claude Code si collega ad Anthropic")
ok("p.name === 'groq') && 'groq', tr.ready && 'qui'" in app and "const dictOn = () => !!SR && !dictBad" in app and "o hai collegato Groq, si usano prima quelle" in privacy, "prima della trascrizione scaricata vengono la dettatura e Groq")
ok("I verbali nello storico restano." in app and "restano anche i verbali nello storico, con domande e risposte" in privacy, "eliminata una materia, i verbali restano")

print("== nel programma le stesse pagine, dagli stessi file")
real = front("vero", **{k: getattr(nome, k) for k in FIELDS})
from vv import server  # noqa: E402
spec = (ROOT / "packaging/vivavoce.spec").read_text("utf-8")
ok(all(f'"{x}"' in spec for x in ("privacy", "condizioni", "licenze", "ingresso.css", "icona-192.png")) and "LICENSE" in spec, "l'eseguibile le contiene")
words = lambda t: re.sub(r"<[^>]+>|\s+", " ", t.split("<footer>")[0])  # noqa: E731
ok(all(words(server.legal(f"/{x}")[0].decode()).split() == words(real[f"{x}index.html"]).split() for x in links), "e il testo è quello del sito, parola per parola")
ok(not any(server.legal(x) for x in ("/privacy", "/licenze/testi/../../index.html", "/licenze/testi/..txt", "/licenze/testi/x%2f.txt", "/licenze/testi/C:.txt")), "non escono altri file")

print("\n" + ("TUTTO OK" if not FAILS else f"{len(FAILS)} FALLITI"))
sys.exit(1 if FAILS else 0)
