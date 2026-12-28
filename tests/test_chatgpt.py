"""Collaudo di «Sign in with ChatGPT» con il finto OpenAI (tests/fake_chatgpt.py): nessun piano consumato.
Aggiornamento da Codex, accesso con registrazione dinamica e PKCE, controlli di sicurezza (state, client, firma, permesso
del piano), token solo nel file locale, richieste a /v1/responses, rinnovo, limite d'uso con ripiego, uscita con revoca.
Uso: python tests/test_chatgpt.py"""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import fake_chatgpt  # noqa: E402

HOME = Path(tempfile.mkdtemp(prefix="vv-chatgpt-"))
# un archivio della 1.4: ChatGPT scelto quando era Codex
(HOME / "dati.json").write_text(json.dumps({"subjects": {}, "materials": {}, "figures": {}, "topics": {},
                                            "settings": {"provider": "codex", "tts": True}}), encoding="utf-8")
BASE, F = fake_chatgpt.start()
os.environ.update({"VIVAVOCE_HOME": str(HOME), "VIVAVOCE_CHATGPT_AUTH": BASE, "VIVAVOCE_CHATGPT_API": BASE + "/v1"})
sys.path.insert(0, str(ROOT))
from vv.server import serve  # noqa: E402
from vv.store import app_dir  # noqa: E402

ASKED = []
socket.getfqdn = lambda name='': ASKED.append(name) or name  # «chi è 127.0.0.1?»: su certi Mac la rete risponde dopo 36 secondi
httpd, app = serve(app_dir(), 8814)
app.router.claude.binary = lambda *a, **k: None  # come su un PC senza Claude Code
threading.Thread(target=httpd.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{app.port}"
FAILS = []
CG = app.router.chatgpt


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        FAILS.append(m)


def call(method, path, body=None):
    req = urllib.request.Request(B + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def stream(body):
    req = urllib.request.Request(B + "/api/ai", data=json.dumps(body).encode(), method="POST",
                                 headers={"X-VV-Token": app.token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        evs = [json.loads(line[5:]) for line in r if line.startswith(b"data:")]
    return next((e for e in evs if e["t"] in ("done", "error")), {})


def browser(url):
    """Lo studente nel browser: la pagina di OpenAI rimanda al ritorno su 127.0.0.1, che risponde con una pagina."""
    global LAST_URL
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            LAST_URL = r.geturl()
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


LAST_URL = ""


def chatgpt():
    return [p for p in call("GET", "/api/providers")[1]["providers"] if p["name"] == "chatgpt"][0]


def login():
    s, r = call("POST", "/api/chatgpt/login")
    return r["url"], browser(r["url"])


EXAM = {"system": "Sei il professore che conduce l'esame orale di Fisiologia.", "messages": [{"role": "user", "content": "Iniziamo."}], "tier": "quick"}
SECRET_FILE = HOME / "chatgpt" / "accesso.json"

try:
    print("aggiornamento dalla 1.4")
    s, st = call("GET", "/api/state")
    ok(st["settings"]["provider"] == "chatgpt", "ChatGPT scelto con Codex resta scelto, ora con «Sign in with ChatGPT»")
    names = [p["name"] for p in call("GET", "/api/providers")[1]["providers"]]
    ok(names == ["claude", "chatgpt", "gemini", "groq", "openrouter"] and "codex" not in json.dumps(call("GET", "/api/providers")[1]),
       f"Codex sostituito: {names}")
    ok(not chatgpt()["ready"] and "Continue with ChatGPT" in chatgpt()["detail"], "non collegato: si spiega cosa premere")
    ok(stream(EXAM).get("code") == "not_configured", "senza accesso nessuna richiesta")

    print("accesso: l'utente rifiuta")
    F["mode"] = "deny"
    url, (code, page) = login()
    ok("Non collegato" in page and chatgpt()["login"] == "error" and "annullato" in chatgpt()["loginError"], "rifiuto spiegato")
    ok(not SECRET_FILE.exists() or not json.loads(SECRET_FILE.read_text()).get("refresh_token"), "nessun token salvato")

    print("accesso: niente permesso del piano")
    F["mode"] = "noplan"
    url, (code, page) = login()
    ok(not chatgpt()["ready"] and "piano ChatGPT" in chatgpt()["loginError"], f"senza chatgpt.tokens.use.direct non si collega: {chatgpt()['loginError']}")

    print("accesso: firma del token sbagliata")
    F["mode"] = "badsig"
    url, (code, page) = login()
    ok(not chatgpt()["ready"] and "non valida" in chatgpt()["loginError"], "id_token con firma non di OpenAI rifiutato")

    print("accesso: account gratuito (OpenAI risponde invalid_grant)")
    F["mode"] = "free"
    url, (code, page) = login()
    q1 = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
    st1, n_clients = chatgpt(), F["clients"]
    kept = json.loads(SECRET_FILE.read_text()) if SECRET_FILE.exists() else {}
    ok(q1["client_id"] == "dynamic_agent_client" and q1["agent_name_hint"] == "Viva voce", "primo tentativo: registrazione dinamica")
    ok(not st1["ready"] and st1["login"] == "error" and "serve ChatGPT Plus o Pro" in st1["loginError"] and st1["loginCode"] == "not_eligible"
       and "Plus o Pro" in page, f"rifiuto spiegato, non collegato: {st1['loginError']}")
    ok(kept.get("client_id", "").startswith("oaiapp_") and "refresh_token" not in kept and "access_token" not in kept,
       f"client registrato conservato, nessun token: {sorted(kept)}")
    ok(urllib.parse.urlparse(LAST_URL).path == "/auth/fatto" and "code=" not in LAST_URL and "state=" not in LAST_URL,
       f"il codice d'accesso esce dalla barra dell'indirizzo ({urllib.parse.urlparse(LAST_URL).path})")

    print("accesso: ritorno con un altro state")
    F["mode"] = "ok"
    s, r = call("POST", "/api/chatgpt/login")
    q = urllib.parse.parse_qs(urllib.parse.urlparse(r["url"]).query)
    redirect = q["redirect_uri"][0]
    code, _ = browser(redirect + "?code=x&state=sbagliato&client_id=oaiapp_x")
    ok(code == 400 and chatgpt()["login"] == "waiting", "un ritorno estraneo è ignorato: l'accesso vero continua")
    ok(not ASKED, f"il programma e il ritorno da OpenAI si aprono senza chiedere niente alla rete {ASKED}")

    print("accesso riuscito")
    code, page = browser(r["url"])
    q = {k: v[0] for k, v in q.items()}
    ok("Collegato" in page and chatgpt()["ready"] and "studente@esempio.it" in chatgpt()["detail"], f"collegato: {chatgpt()['detail']}")
    ok(q["client_id"] == kept["client_id"] and "agent_name_hint" not in q and "dynamic_agent_client" not in r["url"]
       and all(q[k] != q1[k] for k in ("state", "nonce", "code_challenge")),
       "secondo tentativo: stesso client, senza agent_name_hint, con state, nonce e PKCE nuovi")
    ok(F["clients"] == n_clients, "nessuna seconda registrazione")
    ok(q["ext_agent_host_id"].startswith("urn:uuid:")
       and q["code_challenge_method"] == "S256" and "chatgpt.tokens.use.direct" in q["scope"] and q["resource"] == BASE + "/v1"
       and redirect.startswith("http://127.0.0.1:") and redirect.endswith("/auth/callback"),
       "PKCE, host anonimo e ritorno su 127.0.0.1")
    ok(chatgpt()["firstUse"], "al primo uso c'è l'avviso «Stai usando il tuo piano ChatGPT»")
    call("POST", "/api/chatgpt/seen")
    ok(not chatgpt()["firstUse"], "l'avviso si mostra una volta")

    print("token solo sul computer")
    saved = json.loads(SECRET_FILE.read_text())
    s, st = call("GET", "/api/state")
    blob = json.dumps(st) + json.dumps(call("GET", "/api/providers")[1]) + (HOME / "dati.json").read_text("utf-8")
    ok(saved["refresh_token"] not in blob and saved["access_token"] not in blob, "i token non arrivano mai alla pagina né in dati.json")
    log = HOME / "registro.txt"
    ok(not log.exists() or saved["refresh_token"] not in log.read_text("utf-8", "replace"), "i token non sono nel registro")
    if os.name != "nt":
        ok(oct(SECRET_FILE.stat().st_mode & 0o777) == "0o600", "file dei token leggibile solo dal proprietario")
    ok(saved["client_id"].startswith("oaiapp_"), "client registrato salvato per i prossimi accessi")

    print("il docente risponde con ChatGPT")
    d = stream(EXAM)
    ok(d.get("provider") == "chatgpt" and "DOCENTE:" in d.get("text", ""), f"risposta in streaming ({d.get('provider')})")
    c = F["calls"][-1]
    ok(c["store"] is False and c["stream"] is True and c["model"] == "gpt-finto-mini" and "instructions" in c,
       "store false, stream true, istruzioni a parte, modello rapido per le domande")
    s, r = call("POST", "/api/providers/test/chatgpt")
    ok(r["ready"] and "gpt-finto" in r["detail"] and "gpt-nascosto" not in r["detail"], f"«Prova collegamento»: {r['detail']}")

    print("connessione caduta a metà risposta")
    F["mode"] = "cut"
    d = stream(EXAM)
    ok(d.get("t") == "error" and d.get("code") == "upstream", f"errore di rete in streaming: AI successiva o messaggio chiaro ({d.get('code')}, {d.get('message', '')[:60]})")
    s, r = call("POST", "/api/providers/test/chatgpt")
    ok(r["ready"], "una risposta interrotta non scollega ChatGPT")
    F["mode"] = "ok"

    print("accesso revocato da ChatGPT con il token ancora valido")
    F["access"].clear()
    CG._models = None
    s, r = call("POST", "/api/providers/test/chatgpt")
    ok(not r["ready"] and "Continue with ChatGPT" in r["detail"], f"«Prova collegamento» fallita non è verde: {r['detail']}")
    d = stream(EXAM)
    ok(d.get("provider") == "chatgpt", f"al tentativo dopo si rinnova da solo e risponde ({d.get('code') or d.get('provider')})")

    print("rinnovo del token")
    old = json.loads(SECRET_FILE.read_text())
    SECRET_FILE.write_text(json.dumps({**old, "expires_at": time.time() - 10}))
    d = stream(EXAM)
    new = json.loads(SECRET_FILE.read_text())
    ok(d.get("provider") == "chatgpt" and new["refresh_token"] != old["refresh_token"], "token scaduto: si rinnova da solo, con rotazione")

    print("limite d'uso del piano: si continua con un'altra AI")
    F["mode"] = "limit"
    call("PUT", "/api/settings", {"provider": "auto"})
    d = stream(EXAM)
    ok(d.get("t") == "error" and d.get("code") == "usage_limit" and "Gestisci l'uso" in d.get("message", ""),
       f"limite a metà risposta spiegato ({d.get('code')})")
    F["mode"] = "ok"

    print("rinnovo rifiutato: si riaccede")
    old = json.loads(SECRET_FILE.read_text())
    SECRET_FILE.write_text(json.dumps({**old, "expires_at": time.time() - 10}))
    F["mode"] = "dead"
    d = stream({**EXAM, "tier": "default"})
    ok(d.get("code") in ("not_logged_in", "not_configured") and not chatgpt()["ready"], f"token di rinnovo scaduto: torna «Continue with ChatGPT» ({d.get('code')})")
    F["mode"] = "ok"

    print("di nuovo dentro: si riusa il client registrato")
    url, (code, page) = login()
    q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
    ok(chatgpt()["ready"] and q["client_id"] == saved["client_id"] and "agent_name_hint" not in q, "riaccesso con il client già registrato")
    F["mode"] = "evil_client"
    url, (code, page) = login()
    ok("diversa" in chatgpt()["loginError"], "client diverso al ritorno: rifiutato")
    F["mode"] = "ok"

    print("uscita")
    rt = json.loads(SECRET_FILE.read_text())["refresh_token"]
    call("POST", "/api/chatgpt/logout")
    ok(F["revoked"] and F["revoked"][-1]["token"] == rt and not chatgpt()["ready"], "esci: token revocato da OpenAI e cancellato qui")
    ok("refresh_token" not in json.loads(SECRET_FILE.read_text()), "nessun token rimasto sul computer")
finally:
    httpd.shutdown()
print("TUTTO OK" if not FAILS else f"FALLITI: {len(FAILS)}")
sys.exit(1 if FAILS else 0)
