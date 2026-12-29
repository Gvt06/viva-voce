"""Collaudo nel browser di ChatGPT con «Sign in with ChatGPT» e il finto OpenAI (nessun piano consumato).
Primo avvio con ChatGPT, Claude e «Non ho abbonamenti»; accesso con il pulsante ufficiale; avviso del primo uso;
«Altre AI» chiusa; uscita.
Uso: python tests/e2e_chatgpt.py <cartella-screenshot>"""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import ui

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="vv-e2e-chatgpt-"))
fake = subprocess.Popen([sys.executable, str(ROOT / "tests" / "fake_chatgpt.py")], stdout=subprocess.PIPE, text=True)
BASE = fake.stdout.readline().strip()
# nessun claude nel PATH: è il primo avvio di chi ha solo ChatGPT
path = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep)
                       if d and not any((Path(d) / n).exists() for n in ("claude", "claude.exe", "claude.cmd")))
PORT = 8820
env = dict(os.environ, VIVAVOCE_HOME=str(TMP / "dati"), VIVAVOCE_CHATGPT_AUTH=BASE, VIVAVOCE_CHATGPT_API=BASE + "/v1", PATH=path)
srv = subprocess.Popen([sys.executable, str(ROOT / "vivavoce.py"), "--no-browser", "--port", str(PORT)], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try:
        urllib.request.urlopen(URL + "api/ping", timeout=1)
        break
    except Exception:
        time.sleep(0.2)
fails = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


try:
    tok = re.search(r'name="vv-token" content="([^"]+)"', urllib.request.urlopen(isola.door(URL)).read().decode()).group(1)
    pv = json.loads(urllib.request.urlopen(urllib.request.Request(URL + "api/providers?refresh=1", headers={"X-VV-Token": tok})).read())
    if pv["active"]:
        sys.exit(f"C'è già un'AI pronta ({pv['active']}): questo collaudo vuole un primo avvio senza AI.")
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1280, "height": 900}, bypass_csp=True).new_page()
        page.goto(isola.door(URL))
        page.wait_for_selector("#v-home .step h1")

        print("== primo avvio: l'AI si chiede quando serve")
        said = page.inner_text("body")
        ok("ChatGPT" not in said and "collega" not in said.lower(), "the first screen only asks for the slides")
        page.click("[data-act=noFiles]"); page.click("[data-act=startText]")
        page.fill("#f-name", "Fisiologia"); page.fill("#f-mtext", "§L Rene :: il glomerulo filtra; il tubulo riassorbe\n" + "Il rene filtra il sangue. " * 30)
        page.click("#f-add")
        page.wait_for_selector("#v-home [data-step=ai]", timeout=20000)
        said = page.inner_text("#v-home")
        ok("Ho letto il suo testo" in said and "Collega l'AI gratuita" in said and "Non è andata" not in said, "the text is read: it says so, and what comes next")
        ok(page.locator("#v-home .btn.pri").count() == 1 and page.locator("#v-home .btn.pri").get_attribute("data-act") == "connectOr" and "ChatGPT Plus o Pro, o Claude Pro" in said
           and page.inner_text("#v-home [data-act=connectGpt]") == "Continue with ChatGPT", "one big button, the free AI; below, who already has a plan: ChatGPT with the official label, and Claude")
        page.screenshot(path=str(OUT / "c1-primo-avvio.png"), full_page=True)

        print("== accesso con un account gratuito")
        urllib.request.urlopen(BASE + "/test/mode?m=free").read()
        page.click("#v-home [data-act=connectGpt]")
        page.wait_for_selector(".prov[data-prov=chatgpt] a:has-text('Riapri la pagina')", timeout=15000)
        url = page.locator(".prov[data-prov=chatgpt] a:has-text('Riapri la pagina')").get_attribute("href")
        with urllib.request.urlopen(url, timeout=30) as r:
            ok("Plus o Pro" in r.read().decode() and "code=" not in r.geturl(), "browser page: Plus or Pro needed, code gone from the address bar")
        card = ".prov[data-prov=chatgpt]"
        page.wait_for_selector(card + " [data-act=freeAI]", timeout=20000)
        txt = page.inner_text(card)
        ok("ChatGPT non ha autorizzato l'uso del tuo piano" in txt and "Serve ChatGPT Plus o Pro" in txt and page.locator("#ai-chip[hidden]").count() == 1,
           "refused: clear message, «Usa un'AI gratuita», not connected")
        page.screenshot(path=str(OUT / "c1b-account-gratuito.png"))
        held = []  # la risposta sulle AI resta in viaggio: intanto lo studente chiude e preme altro
        page.route("**/api/providers?refresh=1", lambda r: r.continue_() if held else held.append(r))
        page.click(card + " [data-act=freeAI]")
        page.wait_for_function("document.querySelector('#altre-ai')?.open", timeout=10000)
        ok([c.get_attribute("data-prov") for c in page.locator("#altre-ai .prov").all()] == ["groq"] and page.locator(".prov[data-prov=openrouter] [data-act=orLogin]").is_visible(), "«Usa un'AI gratuita» shows OpenRouter; Groq is one of the others")
        page.screenshot(path=str(OUT / "c1c-ai-gratuite.png"))
        page.keyboard.press("Escape")
        page.wait_for_selector("#modal", state="hidden")
        urllib.request.urlopen(BASE + "/test/mode?m=ok").read()

        print("== accesso")
        page.click("#v-home [data-act=connectGpt]")
        page.wait_for_selector(".prov[data-prov=chatgpt] a:has-text('Riapri la pagina')", timeout=15000)
        ok("Accedi nella pagina di OpenAI" in page.inner_text(".prov[data-prov=chatgpt]"), "waiting: says where to sign in")
        ok(page.locator("#altre-ai").get_attribute("open") is None and len(held) == 1, "the other AIs are in «Altre AI», closed")
        held[0].continue_()
        page.unroute("**/api/providers?refresh=1")
        url = page.locator(".prov[data-prov=chatgpt] a:has-text('Riapri la pagina')").get_attribute("href")
        ok(url.startswith(BASE + "/api/accounts/authorize?") and "client_id=oaiapp_" in url and "agent_name_hint" not in url,
           "the page is OpenAI's sign-in, with the client kept from the refused attempt")
        page.goto(isola.door(URL))  # la finestra si chiude e si riapre mentre si accede: torna ad aspettare da sola
        page.wait_for_selector("#v-home [data-act=connectGpt]")
        with urllib.request.urlopen(url, timeout=30) as r:  # lo studente accede e conferma, nel suo browser
            ok("Collegato" in r.read().decode(), "the browser page says it is connected")
        page.wait_for_selector("#m-title:has-text('Stai usando il tuo piano ChatGPT')", timeout=20000)
        ok(page.locator("#m-body a:has-text(\"Gestisci l'uso\")").get_attribute("href") == "https://chatgpt.com/settings/usage",
           "first use: plan notice with «Gestisci l'uso»")
        page.screenshot(path=str(OUT / "c2-primo-uso.png"))
        page.click("[data-act=gptSeen]")
        ui.chip(page, "AI: ChatGPT")
        ok(True, "ChatGPT is the AI in use")
        ui.ready(page, 30000)
        ok("Non è andata" not in page.inner_text("body"), "and the text that was waiting is prepared by itself: «Sono pronto. Cominciamo?»")
        tokfile = json.loads((TMP / "dati" / "chatgpt" / "accesso.json").read_text("utf-8"))
        ok(tokfile["refresh_token"] not in page.content(), "the token never reaches the page")

        print("== impostazioni e uscita")
        ui.settings(page, "ai")
        page.wait_for_selector(".prov[data-prov=chatgpt] [data-act=gptLogout]")
        ok("studente@esempio.it" in page.inner_text(".prov[data-prov=chatgpt]") and "Usi il tuo piano ChatGPT" in page.inner_text(".prov[data-prov=chatgpt]"),
           "settings: account and «Usi il tuo piano ChatGPT»")
        page.screenshot(path=str(OUT / "c3-impostazioni-chatgpt.png"))
        page.click(".prov[data-prov=chatgpt] [data-act=gptLogout]")
        page.wait_for_selector(".prov[data-prov=chatgpt] [data-act=gptLogin]", timeout=10000)
        ok(True, "after «Esci» the button is back")
        b.close()
finally:
    srv.terminate()
    fake.terminate()
print("RESULT:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
