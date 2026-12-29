"""Le mosse comuni dei collaudi con il browser: Menu, «Più tardi», le pagine di una materia, le voci di «Come vuoi farla?»."""

STEP = ".view:not([hidden]) .step"
# Quanto può essere grande una schermata sul telefono: parole, cose da toccare, altezza in schermate.
# Prima di alzare un limite rileggi «Semplicità» in CLAUDE.md. I numeri di prima e di dopo sono in PIANO.md.
LIMITS = {"prima apertura": (40, 4, 1), "file letto": (55, 7, 1.1), "prepara": (15, 3, 1), "pronto": (30, 5, 1), "materie": (45, 9, 1.2), "materia": (45, 11, 1.1),
          "scegli le domande": (50, 11, 1.15), "impostazioni": (35, 6, 1), "storico": (55, 8, 1.2)}
# quello che si vede davvero: niente testi solo per il lettore di schermo, niente parti chiuse; con una finestra aperta conta solo quella.
# L'altezza si misura con lo stesso carattere su ogni sistema (Liberation Sans è largo come Arial): con i loro, una riga in più dipenderebbe dal computer
COUNT = """() => {
  document.body.style.fontFamily = 'Arial, "Liberation Sans"';
  const box = document.querySelector('#modal:not([hidden]) #m-body'), parts = box ? [box] : [document.querySelector('.top'), ...document.querySelectorAll('.view:not([hidden]), #avvisi')];
  const seen = e => e.checkVisibility({visibilityProperty: true}) && !e.closest('.sr');
  let words = 0, things = 0;
  for (const p of parts) {
    const w = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) if (seen(w.currentNode.parentElement)) words += w.currentNode.data.split(/\\s+/).filter(x => /[\\p{L}\\p{N}]/u.test(x)).length;
    things += [...p.querySelectorAll('button, a[href], input:not([type=file]), select, textarea, summary, label:has(input[type=file])')].filter(seen).length;
  }
  const tall = (box || document.documentElement).scrollHeight / innerHeight;
  document.body.style.fontFamily = '';
  return [words, things, tall];
}"""


def small(page, what):
    """(sta nei limiti, i numeri): da passare a ok()."""
    page.wait_for_timeout(350)
    n, top, size = page.evaluate(COUNT), LIMITS[what], page.viewport_size
    return all(a <= b + 0.005 for a, b in zip(n, top)), f"{what}, {size['width']}×{size['height']}: {n[0]} parole, {n[1]} cose da toccare, {n[2]:.2f} schermate (al massimo {top[0]}, {top[1]}, {top[2]})"


def menu(page, voce):
    """Il Menu, poi una voce: home, history, settings, importPack, tell."""
    if page.get_attribute("#menu", "open") is None:
        page.click("#menu > summary")
    page.click(f"#menu [data-go={voce}], #menu [data-act={voce}]")


def chip(page, testo, timeout=15000):
    """Aspetta l'AI in uso, scritta nel Menu accanto a «Impostazioni»."""
    page.wait_for_selector(f"#ai-chip:has-text('{testo}')", state="attached", timeout=timeout)


def ready(page, timeout=60000):
    """Le prime domande sono pronte: «Sono pronto. Cominciamo?»."""
    page.wait_for_selector(f"{STEP}[data-step=first]", timeout=timeout)


def later(page):
    """«Più tardi»: la schermata con un passo solo lascia il posto alle materie."""
    page.click(f"{STEP} [data-act=later]")


def drop(page):
    """«Scarta» l'interrogazione a metà: chiede conferma solo se c'è già una risposta."""
    page.click("#v-home [data-act=resumeDrop]")
    if page.is_visible("#a-yes"):
        page.click("#a-yes")
    page.wait_for_selector("#v-home [data-act=resumeDrop]", state="detached")


def home(page, timeout=30000):
    """La home con le materie: se all'apertura c'è un passo solo, «Più tardi»."""
    page.wait_for_selector("#v-home .item[data-act=open], #v-home [data-act=later]", timeout=timeout)
    if not page.locator("#v-home .item[data-act=open]").count():
        later(page)
    page.wait_for_selector("#v-home .item[data-act=open]")


def subject(page, nome=""):
    """Dalle materie a una di loro."""
    menu(page, "home")
    page.click(f"#v-home .item[data-act=open]:has-text('{nome}')")
    page.wait_for_selector("#v-subject h1")


def back(page):
    if page.is_visible("#v-subject [data-act=pane].back"):
        page.click("#v-subject [data-act=pane].back")


def more(page, voce, k=""):
    """«Altro» della materia, poi una voce: addTop, editSubj, exportPack, delSubj, oppure pane con k."""
    back(page)
    page.click("#v-subject .step .more > summary, #sj-foot .more > summary")
    page.click(f"#v-subject .more[open] [data-act={voce}]" + (f"[data-k={k}]" if k else ""))


def pane(page, k):
    """Una pagina della materia, da «Altro»: files, real, find."""
    more(page, "pane", k)
    page.wait_for_selector("#v-subject .pane h1")


def picks(page, k):
    """«Argomenti» (tops) o «Docente» (prof) in «Come vuoi farla?»: aperta."""
    if page.get_attribute(f"#v-setup [data-pick={k}]", "open") is None:
        page.click(f"#v-setup [data-pick={k}] > summary")


def every(page):
    """Tutte le domande: il pulsante c'è solo se sono più di quelle consigliate."""
    page.click("#qt-tutte" if page.locator("#qt-tutte").count() else "#qt-rec")


def settings(page, k=""):
    """Le Impostazioni, e una delle cinque righe: ai, voce, mic, dati, aiuto."""
    menu(page, "settings")
    if k:
        page.click(f"#m-body [data-act=setPane][data-k={k}]")
