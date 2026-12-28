"""Uno studente nuovo che arriva dal QR, da telefono e da PC: dal sito vuoto alla prima domanda, senza aprire le Impostazioni, senza nessun
«Non è andata», con la pagina che riparte da sola dopo il ritorno da OpenRouter. Conta i tocchi.
Uso: python tests/sito_nuovo.py [chromium|webkit|firefox] [cartella per le schermate]"""
import json
from pathlib import Path

from sito_base import ROOT, attempt, browser, call, end, loaded, ok, seen, site, sys, until, watch

import fake_openai
import ui

WHICH = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
OUT = next((Path(a) for a in sys.argv[1:] if a != WHICH), None)
KEY = "sk-or-v1-finta-abcdef0123456789"
obase, orr = fake_openai.start(KEY, ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free"])
orr["meta"] = {"google/gemma-4-31b-it:free": {"architecture": {"input_modalities": ["text", "image"]}}}
ENV = {"VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_OPENROUTER_SITE": obase.removesuffix("/v1")}
SLIDES = ROOT / "tests" / "fixtures" / "prova_grafici.pdf"
PHONE = {"viewport": {"width": 375, "height": 812}, "has_touch": True}
PC = {"viewport": {"width": 1280, "height": 800}}
SCREENS = {"empty": "prima apertura", "ai": "file letto", "first": "pronto"}
# tutto quello che la pagina ha fatto vedere, anche per un attimo e anche prima di andare da OpenRouter
SPY = """(() => { const seen = new Set(JSON.parse(sessionStorage.getItem('spia') || '[]'));
  const look = () => { if (!document.body) return;
    for (const w of ['Non è andata', 'AI non collegata', 'Non riesco']) if (document.body.innerText.includes(w)) seen.add(w);
    if (document.querySelector('#alert:not([hidden])')) seen.add('avviso: ' + document.querySelector('#a-body').innerText.slice(0, 80));
    if (document.querySelector('#m-title[data-set]')) seen.add('Impostazioni');
    sessionStorage.setItem('spia', JSON.stringify([...seen])); };
  new MutationObserver(look).observe(document, {childList: true, subtree: true, attributes: true, characterData: true}); })()"""


class Student:
    """Tocca solo quello che vede sullo schermo, senza scorrere, e tiene il conto."""

    def __init__(self, page, who):
        self.page, self.who, self.taps = page, who, []

    def tap(self, q):
        until(lambda: seen(self.page, q), f"{self.who}: si vede {q}")
        self.taps.append(self.page.inner_text(q).split("\n")[0])
        self.page.click(q)

    def step(self, k, shot=""):
        self.page.wait_for_selector(f"{ui.STEP}[data-step={k}]", timeout=90000)
        big = self.page.locator(f"{ui.STEP} .btn.pri").count()
        ok(big == (0 if k in ("read", "prep") else 1), f"{self.who}, «{self.page.inner_text(ui.STEP + ' h1')}»: {'si aspetta' if not big else 'un solo pulsante corallo'}")
        if k in SCREENS:
            ok(*ui.small(self.page, SCREENS[k]))
        self.shot(shot or k)

    def shot(self, name):
        if OUT:
            OUT.mkdir(parents=True, exist_ok=True)
            self.page.wait_for_timeout(500)
            self.page.screenshot(path=str(OUT / f"{self.who}-{name}.png"))


def path(who, size, url, late=False):
    """late: dice «Più tardi», chiude la pagina, e torna un altro giorno."""
    with browser(WHICH, **size) as ctx:
        ctx.add_init_script(f"window.VV_ENV = {json.dumps(ENV)}; {SPY}")
        page = ctx.new_page()
        bad = watch(page)
        me = Student(page, who)
        page.goto(url)
        loaded(page)
        me.step("empty", "1-prima-apertura")
        with page.expect_file_chooser() as fc:
            me.tap("label:has(#h-files)")
        fc.value.set_files(str(SLIDES))
        me.step("ai", "2-file-letto")
        if late:
            me.tap(f"{ui.STEP} [data-act=later]")
            ok("Manca l'AI" in page.inner_text("#v-home .items"), f"{who}: «Più tardi» lascia le materie, e il file resta ad aspettare")
            page.close()
            page = me.page = ctx.new_page()
            bad += watch(page)
            page.goto(url)
            me.step("ai", "3-riaperta")
        me.tap(f"{ui.STEP} [data-act=connectOr]")  # si va sul sito di OpenRouter (finto), che autorizza subito, e si torna nella stessa scheda
        until(lambda: page.is_visible(f"{ui.STEP}[data-step=prep], {ui.STEP}[data-step=first]"), f"{who}: tornato, prepara le domande da solo", 90)
        ok(page.url == url and page.is_hidden("#note"), f"{who}: tornato da OpenRouter riparte da solo, senza toccare niente e senza avvisi sopra la schermata")
        me.shot("4-prepara")
        me.step("first", "5-pronto")
        me.tap(f"{ui.STEP} [data-act=first]")
        until(lambda: page.is_visible("#mc-skip") or page.inner_text("#ss-state") == "Tocca a te", f"{who}: comincia")
        if page.is_visible("#mc-skip"):
            me.shot("6-microfono")
            me.tap("#mc-skip")
        until(lambda: page.inner_text("#ss-state") == "Tocca a te" and page.inner_text("#ss-line"), f"{who}: la prima domanda")
        me.shot("7-prima-domanda")
        n = len(me.taps)
        ok(n <= 4 + late, f"{who}: dal sito vuoto alla prima domanda in {n} tocchi: {', '.join(me.taps)}")
        spied = page.evaluate("JSON.parse(sessionStorage.getItem('spia'))")
        ok(not spied, f"{who}: mai le Impostazioni, mai un allarme {spied}")
        st = call(page, "GET", "/api/state")[1]
        ok([s["name"] for s in st["subjects"]] == ["Prova grafici"] and st["topics"], f"{who}: la materia ha preso il nome dal file ({[s['name'] for s in st['subjects']]})")
        ok(not bad, f"{who}: nessun errore nella pagina {bad}")


with site() as (url, _):
    print(f"uno studente nuovo, {WHICH}")
    attempt("telefono", lambda: path("telefono", PHONE, url))
    attempt("pc", lambda: path("pc", PC, url, late=True))
end()
