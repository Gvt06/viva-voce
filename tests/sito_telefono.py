"""Il sito su un telefono piccolo (360×640): niente esce dai bordi, e quello che serve per andare avanti si vede sempre senza scorrere.
Uso: python tests/sito_telefono.py [chromium|webkit|firefox]"""
import json

from sito_base import browser, call, end, ok, seen, site, sys, until, watch

import fake_openai

WHICH = next((a for a in sys.argv[1:] if a in ("chromium", "webkit", "firefox")), "chromium")
KEY = "sk-or-v1-finta-abcdef0123456789"
obase, orr = fake_openai.start(KEY, ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free"])
ENV = {"VIVAVOCE_OPENROUTER_BASE": obase, "VIVAVOCE_OPENROUTER_SITE": obase.removesuffix("/v1")}
MANY = 40
PARTS = ["Glomerulonefrite membranosa", "Carcinoma squamocellulare", "Tiroidite linfocitaria", "Cirrosi epatica", "Infarto del miocardio", "Linfoma follicolare", "Polmonite interstiziale", "Melanoma cutaneo"]


def fill(page, url):
    page.goto(url)
    page.wait_for_selector("#v-home .band.wine")
    call(page, "PUT", "/api/settings", {"openrouterKey": KEY, "tts": False, "micChecked": True, "onboarded": True, "homeTold": True, "voiceTold": True})
    call(page, "PUT", "/api/doc/subjects/s1", {"id": "s1", "name": "Anatomia patologica e istologia speciale", "at": 1})
    for i in range(MANY):
        call(page, "PUT", f"/api/doc/topics/t{i}", {
            "id": f"t{i}", "subjectId": "s1", "title": f"{PARTS[i // 5]}: classificazione e quadri istologici {i % 5 + 1}", "points": ["Un punto da sapere", "Un altro punto"],
            "questions": [f"{PARTS[i // 5]}, aspetto {i % 5 + 1}: mi descriva la lesione al microscopio ottico."], "figureIds": [], "mastery": 0, "attempts": 0, "at": i})
    page.goto(url)
    until(lambda: "OpenRouter" in page.inner_text("#ai-chip"), "un'AI è pronta")


inside = lambda page: page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")


def fits(page, what):
    page.wait_for_timeout(320)
    got = inside(page)
    ok(got[0] <= got[1], f"{what}: niente esce dai bordi {got}")
    cut = page.evaluate("[...document.querySelectorAll('button,.btn')].filter(e => e.offsetParent && e.scrollWidth > e.clientWidth + 1).map(e => e.innerText)")
    ok(not cut, f"{what}: nessun pulsante con il testo tagliato {cut or ''}")


def walk(page):
    fits(page, "materie")
    ok(page.evaluate("document.querySelector('.top').offsetHeight") <= 104, "intestazione su due righe")
    ok(seen(page, "[data-act=hstart]"), "si inizia senza scorrere")
    page.click("#v-home .card [data-act=open]")
    fits(page, "materia")
    page.click(".sh [data-act=custom]")
    page.wait_for_selector("#su-tree .tree")
    fits(page, "scelta delle domande")
    tall = page.evaluate("document.documentElement.scrollHeight")
    page.evaluate("window.scrollTo(0, 900)")
    ok(tall > 1500 and seen(page, "#su-go") and seen(page, "#su-n"), f"con {MANY} sottoargomenti «Inizia» e il numero di domande restano visibili")
    page.evaluate("window.scrollTo(0, 1e6)")
    page.wait_for_timeout(100)
    last = page.evaluate("[...document.querySelectorAll('#v-setup .setup > :first-child *')].filter(e => e.offsetParent).reduce((a, e) => Math.max(a, e.getBoundingClientRect().bottom), 0)")
    ok(last <= page.evaluate("document.querySelector('#su-sum').getBoundingClientRect().top") + 1, "in fondo alla pagina la barra non copre niente")


def exam(page):
    page.click("#su-go")
    until(lambda: page.inner_text("#ss-state") == "Tocca a te", "la prima domanda")
    mic = page.evaluate("!document.querySelector('#mic').hidden")
    fits(page, "interrogazione")
    ok(seen(page, "#ss-line") and (seen(page, "#mic") and seen(page, "#ss-type") if mic else page.is_visible("#ans")), f"domanda e {'microfono' if mic else 'casella'} insieme sullo schermo")
    if mic:
        page.click("#ss-type")
        ok(page.evaluate("document.activeElement.id") == "ans", "«Scrivi invece» apre la casella")
    page.fill("#ans", "La lesione è segmentale e focale.")
    said = page.evaluate("document.querySelectorAll('#ss-log li').length")
    orr["mode"] = "giorno"
    page.click("#send")
    until(lambda: page.is_visible("#ss-err"), "l'errore")
    ok(seen(page, "#ss-err") and seen(page, "#ss-retry"), f"se l'AI non risponde, l'errore e «Riprova» si vedono subito ({page.inner_text('#ss-err span')[:70]!r})")
    fits(page, "errore")
    orr["mode"] = "ok"
    page.click("#ss-retry")
    until(lambda: page.inner_text("#ss-state") == "Tocca a te" and page.evaluate("document.querySelectorAll('#ss-log li').length") > said, "la domanda dopo")
    ok(seen(page, "#ss-line"), "dopo la risposta si vede subito la domanda nuova")
    page.click(".brand")
    ok(until(lambda: page.is_visible("#sess-chip"), "si esce"), "dal nome in alto si torna alle materie, e resta il pulsante per rientrare")
    fits(page, "materie con l'interrogazione aperta")


def rest(page):
    page.click("#v-home [data-go=setup]")
    page.click("#ss-end")
    page.click(".modal:not([hidden]) .btn.pri")
    until(lambda: page.is_visible("#v-report"), "il verbale")
    fits(page, "verbale")
    page.click(".top [data-go=history]")
    fits(page, "storico")
    page.click(".top [data-act=settings]")
    page.wait_for_selector("#ai-pick")
    fits(page, "impostazioni")
    wide = page.evaluate("(() => { const b = document.querySelector('#m-body'); return b.scrollWidth - b.clientWidth; })()")
    ok(wide <= 0 and seen(page, "#m-body [data-act=close]"), f"Impostazioni: «Fatto» si vede sempre ({wide})")
    low = page.evaluate("""[...document.querySelectorAll('#m-body button,#m-body summary,#m-body select,#m-body input:not([type=checkbox]),#m-body .check')].filter(e => e.offsetParent)
      .map(e => [Math.round(e.getBoundingClientRect().height), (e.innerText || e.id).slice(0, 20)]).filter(x => x[0] < 32)""")
    ok(not low, f"pulsanti abbastanza grandi per un dito {low}")


phone = {"viewport": {"width": 360, "height": 640}, "has_touch": True}
with site() as (url, _), browser(WHICH, **phone) as ctx:
    print(f"telefono piccolo, {WHICH}")
    ctx.add_init_script(f"window.VV_ENV = {json.dumps(ENV)};")
    ctx.set_default_timeout(15000)
    page = ctx.new_page()
    errors = watch(page)
    fill(page, url)
    walk(page)
    exam(page)
    rest(page)
    ok(not errors, f"nessun errore nella pagina {errors[:3]}")
end()
