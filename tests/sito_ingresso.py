"""La pagina di ingresso (/), quella del QR: i tre pulsanti, «Prova una domanda» senza AI e senza account, i download, la privacy e le licenze.
Uso: python tests/sito_ingresso.py [chromium|webkit|firefox]"""
import re
import subprocess
import urllib.request

from sito_base import ROOT, browser, end, ok, seen, site, sys, until, watch
import etichetta
from vv.nome import NOME

WHICH = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.2 Mobile/15E148 Safari/604.1"
WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.2 Safari/605.1.15"
THREE = ("#apri-prova", ".invito [href='app/']", ".invito [href='#pc']")
SILENT = "HTMLMediaElement.prototype.play = () => Promise.reject(new DOMException('bloccato', 'NotAllowedError'));"

wide = lambda p: p.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
text = lambda p, q: p.inner_text(q).strip()
ticks = lambda p: p.evaluate("[...document.querySelectorAll('#d-punti input')].map(b => b.checked)")


def files(home, out):
    """Quello che si vede senza aprire un browser: collegamenti, nome, intestazioni."""
    pages = {n: (out / n / "index.html").read_text("utf-8") for n in ("", "privacy", "condizioni", "licenze")}
    ok(all(NOME in t and "__VV" not in t for t in pages.values()), "il nome viene da vv/nome.py e non restano segnaposti")
    gone = [h for n, t in pages.items() for h in re.findall(r'(?:href|src)="([^"#]+)', t) if not h.startswith(("https://", "mailto:"))
            and not ((out / n / h) / "index.html" if h.endswith("/") else out / n / h).resolve().is_file()]
    ok(not gone, f"tutti i collegamenti interni esistono {gone or ''}")
    asks = [(q, len(re.findall(r"^\s+\['", block, re.M))) for q, block in re.findall(r"\{id: '(\w+)'(.+?)\n    \]\}", (out / "domande.js").read_text("utf-8"), re.S)]
    mute = [n for n in ["bene", *(q for q, _ in asks), *(f"{q}-{i + 1}" for q, n in asks for i in range(n))] if not (out / "audio" / f"{n}.mp3").is_file()]
    ok(len(asks) == 3 and sum(n for _, n in asks) == 13 and not mute, f"ogni domanda e ogni insistenza del docente ha la sua voce {mute or ''}")
    ok(all(etichetta.SAYS.encode() in etichetta.split(f.read_bytes())[0] for f in (out / "audio").glob("*.mp3")), "nei file audio c'è scritto che la voce è sintetica (python sito/etichetta.py)")
    published = (ROOT / ".github/workflows/costruisci.yml").read_text("utf-8")
    links = re.findall(r'href="(https://github\.com/[^"]+/releases/latest/download/([^"]+))"', pages[""])
    names = [f"{NOME} {x}" for x in ("Setup.exe", "Mac Apple Silicon.dmg", "Mac Intel.dmg")]
    ok([n for _, n in links] == [n.replace(" ", ".") for n in names] and all(n.removeprefix(NOME) in published or "Mac Intel" in n for n in names),
       "i pulsanti scaricano l'ultima versione, con i nomi dei file che pubblica GitHub")
    for path in ("", "privacy/", "condizioni/", "licenze/", "app/"):
        with urllib.request.urlopen(home + path) as r:
            csp = r.headers.get_all("Content-Security-Policy") or []
        ok(len(csp) == 1 and "default-src 'none'" in csp[0] and ("connect-src" in csp[0]) == (path == "app/"), f"/{path}: una sola CSP, e solo l'app parla con altri siti")
        ok(path != "" or "media-src 'self'" in csp[0], "la pagina può far sentire la voce") if not path else None
    ok(max(f.stat().st_size for f in out.rglob("*") if f.is_file()) < 25 * 1024 * 1024, "ogni file sta nei 25 MB di Cloudflare Pages")
    r = subprocess.run([sys.executable, "-c", "import sys; sys.modules.update(pymupdf=None, fitz=None, docx=None); sys.path[:0] = ['sito', '.']; import costruisci, servi"], cwd=ROOT, capture_output=True, text=True)
    ok(r.returncode == 0, f"costruirlo e aprirlo non chiede librerie da installare {r.stderr[-160:]}")


def demo(p):
    """La prova dal telefono: ascolto, risposta scritta, confronto, chi incalza."""
    p.click("#apri-prova")
    until(lambda: p.evaluate("document.activeElement.id") == "d-testo", "si legge la domanda")
    ok("dimostrazione" in text(p, "#prova .nota") and seen(p, "#prova .nota"), "c'è scritto che è una dimostrazione")
    ok(seen(p, "#d-confronta") and seen(p, "#d-chiudi") and wide(p) <= 0, "domanda aperta: i pulsanti si vedono senza scorrere")
    ok(p.is_visible("#d-fig svg") and not p.is_visible("#d-fig text.dopo"), "c'è il grafico, senza la soluzione")
    if text(p, "#d-voce") == "Ferma":  # non tutti i browser dei collaudi suonano
        p.click("#d-voce")
    until(lambda: text(p, "#d-tempo") != "0:00", "finita la domanda, parte il tempo", 10)
    until(lambda: int(text(p, "#d-tempo")[2:]) >= 2, "il tempo va avanti", 10)
    p.click("#d-voce")
    p.wait_for_timeout(200)
    if text(p, "#d-voce") == "Ferma":
        p.click("#d-voce")
    p.wait_for_timeout(700)
    ok(int(text(p, "#d-tempo")[2:]) >= 2, "riascoltare la domanda non azzera il tempo")
    p.click("#d-scrivi")
    p.fill("#d-risposta", "È la curva di dissociazione; ha forma sigmoide perché il legame è COOPERATIVO. Nel muscolo si sposta a destra.")
    p.click("#d-confronta")
    ok(ticks(p) == [True, True, False, True, False] and text(p, "#d-esito").split() == ["3", "su", "5"], f"scrivendo, i punti detti sono già spuntati {ticks(p)}")
    p.wait_for_timeout(400)  # il timbro arriva con un piccolo salto
    ok(p.evaluate("""() => { const t = document.createRange(), s = document.querySelector('#d-esito').getBoundingClientRect(); t.selectNodeContents(document.querySelector('#d-confronto h2'));
      return [...t.getClientRects()].every(r => r.right <= s.left || r.left >= s.right || r.bottom <= s.top || r.top >= s.bottom); }"""), "il timbro col conto non copre il titolo")
    ok("sigmoide" in text(p, "#d-detto") and not p.is_visible("#d-rispondi"), "la mia risposta resta accanto ai punti attesi")
    ok(p.is_visible("#d-fig text.dopo") and "P50" in text(p, "#d-incalza-t"), "si vede la soluzione, e il docente insiste sul primo punto che manca")
    p.click("#d-punti li:nth-child(3) label")
    ok("4" in text(p, "#d-esito") and "vantaggio" in text(p, "#d-incalza-t"), "se correggo, il conto e la domanda cambiano")
    p.click("#d-punti li:nth-child(5) label")
    ok("5" in text(p, "#d-esito") and "non manca niente" in text(p, "#d-incalza-t"), "detti tutti: il docente passa oltre")
    p.click("#d-altra")
    until(lambda: "aorta" in text(p, "#d-testo"), "un'altra domanda")
    ok(not p.is_visible("#d-fig") and not p.is_visible("#d-foglio") and p.input_value("#d-risposta") == "", "la domanda nuova riparte pulita")
    p.click("#d-scrivi")
    p.fill("#d-risposta", "Tronco brachiocefalico, che succede dare carotide destra e succlavia destra poi la carotide comune sinistra")
    p.click("#d-confronta")
    ok(ticks(p) == [True, True, True, False] and "sinistro" in text(p, "#d-incalza-t"), f"un ramo dimenticato non viene spuntato per sbaglio {ticks(p)}")
    p.click("#d-altra")
    p.click("#d-altra") if not p.is_visible("#d-rispondi") else p.click("#d-confronta")
    ok(not any(ticks(p)) and "Spunta" in text(p, "#d-aiuto") and not p.is_visible("#d-detto") and p.evaluate("getComputedStyle(document.querySelector('#d-esito')).opacity") == "0", "a voce, i punti li spunto io, e il conto compare dal primo")
    p.click("#d-altra")
    ok("grafico" in text(p, "#d-testo"), "dopo l'ultima si ricomincia")


def back(p, home):
    p.click("#d-chiudi")
    until(lambda: p.is_visible("#ingresso") and not p.is_visible("#prova"), "«Chiudi» torna all'ingresso")
    ok(p.url == home and p.evaluate("document.activeElement.id") == "apri-prova", "e si riparte da dove si era")
    p.click("#apri-prova")
    until(lambda: p.is_visible("#prova"), "si riapre")
    p.go_back()
    until(lambda: p.is_visible("#ingresso") and not p.is_visible("#prova"), "«Indietro» chiude la prova")
    p.goto(home + "#prova")
    p.reload()
    until(lambda: p.is_visible("#prova") and text(p, "#d-testo"), "anche il collegamento diretto apre la prova")
    p.click("#d-chiudi")
    until(lambda: p.is_visible("#ingresso") and p.url == home, "e si chiude lo stesso")


def silent(ctx, home):
    """Il browser non fa partire l'audio: la prova va avanti lo stesso."""
    p = ctx.new_page()
    p.add_init_script(SILENT)
    p.goto(home)
    p.click("#apri-prova")
    until(lambda: text(p, "#d-tempo") != "0:00", "audio bloccato: il tempo parte lo stesso", 10)
    ok(text(p, "#d-voce") == "Ascolta" and seen(p, "#d-testo"), "audio bloccato: la domanda si legge e si può riprovare")
    p.close()


def phone():
    with site() as (url, out), browser(WHICH, viewport={"width": 375, "height": 553}, user_agent=IPHONE, has_touch=True) as ctx:
        home = url.removesuffix("app/")
        files(home, out)
        p = ctx.new_page()
        bad, asked = watch(p), []
        p.on("request", lambda r: asked.append(r.url))
        p.goto(home)
        p.wait_for_timeout(300)
        ok(all(seen(p, q) for q in THREE) and wide(p) <= 0, f"iPhone piccolo: i tre pulsanti nella prima schermata {[q for q in THREE if not seen(p, q)] or ''}")
        demo(p)
        back(p, home)
        silent(ctx, home)
        ok(p.is_visible("#manda") and not p.is_visible(".scarica"), "dal telefono: niente file per PC, ci si manda il link")
        p.evaluate("() => { navigator.share = async d => { window.sent = d.url; }; }")
        p.click("#manda-b")
        ok(p.evaluate("window.sent") == home + "#pc", "il link porta ai download")
        p.evaluate("() => { navigator.share = undefined; Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true}); }")
        p.click("#manda-b")
        until(lambda: home + "#pc" in text(p, "#manda"), "se il browser non sa condividere, il link si legge")
        for n in ("privacy", "condizioni", "licenze"):
            p.click(f"footer [href='{n}/']")
            until(lambda: p.url == f"{home}{n}/", n)
            p.wait_for_load_state()  # l'indirizzo cambia prima che ci sia la pagina
            ok(wide(p) <= 0 and p.is_visible("h1") and p.locator("footer nav a").count() == 4, f"{n}: niente esce dai bordi, e in fondo ci sono le altre pagine")
            for q in range(3):  # solo con la tastiera: ogni link si raggiunge e si vede dove si è
                p.keyboard.press("Tab")
            ok(WHICH == "webkit" or p.evaluate("document.activeElement.localName === 'a' && getComputedStyle(document.activeElement).outlineStyle !== 'none'"), f"{n}: si usa da tastiera")
            p.click("footer [href='../']")
            until(lambda: p.url == home, "si torna indietro")
        ok(all(u.startswith((home, "data:", "blob:")) for u in asked), f"nessuna richiesta ad altri siti {[u for u in asked if not u.startswith(home)][:3] or ''}")
        ok(not ctx.cookies() and p.evaluate("localStorage.length + sessionStorage.length") == 0, "niente cookie e niente di salvato")
        ok(not bad, f"nessun errore {bad or ''}")


def computer():
    for name, ua, chip, first in (("Windows", WINDOWS, "", "Setup.exe"), ("Mac con Safari", MAC, "", "Apple.Silicon.dmg"), ("Mac Intel con Chrome", MAC, "x86", "Intel.dmg")):
        with site() as (url, out), browser(WHICH, viewport={"width": 1280, "height": 660}, user_agent=ua) as ctx:
            home = url.removesuffix("app/")
            ctx.add_init_script(f"Object.defineProperty(navigator, 'userAgentData', {{value: {f'{{getHighEntropyValues: async () => ({{architecture: {chip!r}}})}}' if chip else 'undefined'}}});")
            p = ctx.new_page()
            bad = watch(p)
            ctx.route("https://github.com/**", lambda r: r.fulfill(status=204))  # il pulsante giusto, senza scaricare davvero
            p.goto(home)
            p.wait_for_timeout(300)
            ok(all(seen(p, q) for q in THREE) and wide(p) <= 0, f"{name}: i tre pulsanti nella prima schermata")
            p.click(".invito [href='#pc']")
            until(lambda: seen(p, "#pc h3"), "«Scarica per PC» porta ai download", 10)
            ok(p.get_attribute(".scarica a:first-child", "href").endswith(first) and p.evaluate("document.querySelectorAll('.scarica .primo').length") == 1, f"{name}: il primo pulsante è quello giusto")
            p.click(".scarica .primo")
            step = "Apri comunque" if ua == MAC else "Esegui comunque"
            until(lambda: p.is_visible(f"details[open] >> text={step}"), f"{name}: mentre scarica si aprono i passi per l'avviso", 10)
            p = ctx.new_page()
            bad += watch(p)
            p.goto(home + "#prova")
            until(lambda: p.is_visible("#prova"), "la prova dal computer")
            p.wait_for_timeout(300)
            ok(seen(p, "#d-confronta") and seen(p, "#d-fig") and wide(p) <= 0, f"{name}: domanda, grafico e risposta insieme sullo schermo")
            ok(not bad, f"{name}: nessun errore {bad or ''}")


phone()
computer()
end()
