"""Collaudo delle lezioni dentro i materiali: trovarle senza AI in PDF, Word e testo, correggerle, dire a quale va ogni scheda,
tagliare l'analisi al confine giusto, portarle nel pacchetto e nelle materie già caricate. I PDF sono costruiti qui; nessuna AI vera."""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
import io
import json
import re
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pymupdf as fitz  # noqa: E402

from vv import ingest, lezioni  # noqa: E402

fails = []


def ok(c, m):
    print(("  ok: " if c else "  FAIL: ") + m, flush=True)
    if not c:
        fails.append(m)


TESTO = ("Il ciclo cardiaco comprende la sistole e la diastole. Durante la contrazione isovolumetrica tutte le valvole sono chiuse e la "
         "pressione ventricolare sale rapidamente fino a superare quella aortica. Nel 1628 Harvey descrisse la circolazione del sangue; il 12 "
         "ottobre 1928 non successe niente di importante. La gittata sistolica dipende da precarico, postcarico e contrattilità. ")


def pdf(pages, toc=None, size=(595, 842)) -> bytes:
    """Un PDF vero. Ogni pagina è un elenco di pezzi: una riga corta va scritta com'è, un testo lungo va a capo da solo."""
    doc = fitz.open()
    for parts in pages:
        p, y = doc.new_page(width=size[0], height=size[1]), 40
        for x in parts:
            if len(x) < 90:
                p.insert_text((50, y), x, fontsize=11)
                y += 18
            else:
                h = 15 * (len(x) // 88 + 2)
                p.insert_textbox(fitz.Rect(50, y, 545, y + h), x, fontsize=10)
                y += h
    if toc:
        doc.set_toc(toc)
    return doc.tobytes()


TMP = Path(tempfile.mkdtemp(prefix="vv-lezioni-"))


def trova(data: bytes, name="prova.pdf"):
    ex = ingest.read_any(name, data, TMP / "figure", "m")
    return lezioni.find(ex.pages, ex.marks, ex.kind == "pdf")


nomi = lambda ls: [x["name"] for x in ls]
pagine = lambda ls: [x["page"] for x in ls]
numeri = lambda ls: [int(re.search(r"\d+", x["name"])[0]) for x in ls]
corpo = lambda n=1: [TESTO * 3] * n  # una pagina piena

print("titoli")
for scritto, numero, nome in (("Lezione 3", 3, "Lezione 3"), ("LEZIONE 03", 3, "Lezione 3"), ("Lez. n. 4", 4, "Lezione 4"), ("Sbobina 5", 5, "Sbobina 5"),
                              ("Lezione IV", 4, "Lezione 4"), ("LEZIONE XII", 12, "Lezione 12"), ("Lezione n° 7: il rene", 7, "Lezione 7: il rene"),
                              ("Lezione 2 - Il ciclo cardiaco", 2, "Lezione 2: Il ciclo cardiaco"), ("Lezione 6 del 12/10/2026", 6, "Lezione 6"),
                              ("3ª lezione", 3, "Lezione 3"), ("# Lezione 8", 8, "Lezione 8"), ("LEZIONE 9 IL POLMONE", 9, "Lezione 9: IL POLMONE"),
                              ("Lezioni 12-13", 12, "Lezioni 12-13")):
    x = lezioni.title(scritto)
    ok(x and (x["n"], x["name"]) == (numero, nome), f"«{scritto}» → {x and (x['n'], x['name'])}")
for no in ("come visto nella lezione 2", "lezione 2, abbiamo visto il cuore", "Lezione 2 per i dettagli sul ciclo cardiaco", "La lezione 3 tratta il rene",
           "Lezione mi piace", "Lezione di fisiologia", "Lezioni di anatomia", "Lezione 2026", "Selezione 3", "Lezione 4 è stata annullata"):
    ok(not lezioni.title(no), f"«{no}» non è un titolo")

print("un file grosso: 600 pagine, 25 lezioni")
t0 = time.time()
pages = [["Fisiologia umana", "Sbobine del corso 2026/2027"], ["Indice", *[f"Lezione {k}: argomento {k}" for k in range(1, 26)]]]
for k in range(1, 26):
    for j in range(24 if k < 25 else 22):
        head = [f"Fisiologia umana - Lezione {k} - pag. {len(pages) + 1}", "Stampato il 25/12/2026"]
        pages.append(head + ([f"LEZIONE {k:02d}", f"Argomento numero {k}"] if not j else []) + corpo())
big = pdf(pages)
ls = trova(big, "Fisiologia completa.pdf")
ok(len(pages) == 600 and numeri(ls) == list(range(1, 26)), f"{len(pages)} pagine: {len(ls)} lezioni")
ok(pagine(ls) == [1] + [3 + 24 * k for k in range(1, 25)], f"ognuna comincia alla pagina giusta, e copertina e indice stanno con la prima ({pagine(ls)[:4]}…)")
ok(ls and ls[2]["name"] == "Lezione 3: Argomento numero 3", f"il titolo della riga sotto entra nel nome ({ls and ls[2]['name']})")
print(f"     letto e diviso in {time.time() - t0:.1f} s")

print("solo date")
dates = ["12/10/2026", "14 ottobre 2026", "Lunedì 19 ottobre 2026", "21.10.2026"]
ls = trova(pdf([p for d in dates for p in ([[d] + corpo(), corpo(), corpo()])]))
ok(nomi(ls) == ["Lezione del 12 ottobre 2026", "Lezione del 14 ottobre 2026", "Lezione del 19 ottobre 2026", "Lezione del 21 ottobre 2026"] and pagine(ls) == [1, 4, 7, 10],
   f"una data da sola in cima alla pagina: {nomi(ls)} {pagine(ls)}")
ls = trova(pdf([[f"Patologia generale   {d}", *corpo()] for d in ("5/10/2026", "7/10/2026", "9/10/2026") for _ in range(4)]))
ok(pagine(ls) == [1, 5, 9], f"la data che cambia nell'intestazione ripetuta: {pagine(ls)}")
ls = trova(pdf([["25/12/2026", *([d] if not j else []), *corpo()] for d in dates for j in range(3)]))
ok(pagine(ls) == [1, 4, 7, 10], f"con la data di stampa uguale su ogni pagina contano solo le altre: {pagine(ls)}")
ok(not trova(pdf([["25/12/2026"] + corpo() for _ in range(12)])), "la sola data di stampa non divide niente")
ok(not trova(pdf([["12/10/2026"] + corpo(), corpo(), ["12/10/1999"] + corpo(), corpo()])), "due date a distanza di anni non sono due lezioni")

print("solo segnalibri")
ls = trova(pdf([corpo() for _ in range(30)], [[1, f"Lezione {k + 1} - Tema {k + 1}", 1 + 10 * k] for k in range(3)]))
ok(nomi(ls) == ["Lezione 1: Tema 1", "Lezione 2: Tema 2", "Lezione 3: Tema 3"] and pagine(ls) == [1, 11, 21], f"con il numero: {nomi(ls)}")
ls = trova(pdf([corpo() for _ in range(30)], [[1, "Fisiologia", 1], [2, "Cuore_slide.pdf", 1], [2, "Polmone.pdf", 13], [3, "Volumi", 15], [2, "Rene", 22]]))
ok(nomi(ls) == ["Cuore slide", "Polmone", "Rene"] and pagine(ls) == [1, 13, 22], f"senza numero (PDF uniti in uno): {nomi(ls)}")
ok(not trova(pdf([corpo() for _ in range(30)], [[1, f"Diapositiva {k}", k] for k in range(1, 31)])), "un segnalibro per ogni slide (PowerPoint) non sono trenta lezioni")

print("lezione che comincia a metà pagina")
half = [corpo(), corpo(), [TESTO * 2, "Lezione 2 - Il polmone", TESTO.replace("ciclo cardiaco", "respiro") * 2], corpo(), corpo(), ["Lezione 3 - Il rene"] + corpo(), corpo()]
half[0] = ["Lezione 1 - Il cuore"] + corpo()
ls = trova(pdf(half))
ok(pagine(ls) == [1, 3, 6] and ls[1]["at"] > 300 and not ls[2]["at"], f"pagina e punto esatto: {[(x['page'], x['at']) for x in ls]}")
ls2 = trova(pdf([(["Anatomia - Lezione %d" % (1 if k < 3 else 2 if k < 5 else 3)] + p) for k, p in enumerate(half)]))
ok(pagine(ls2) == [1, 3, 6] and ls2[1]["at"] > 300, f"anche con l'intestazione che cambia dalla pagina dopo: {[(x['page'], x['at']) for x in ls2]}")

print("indice iniziale")
voci = [f"Lezione {k}: tema {k} ........ {k * 6}" for k in range(1, 6)]
ls = trova(pdf([["Indice", *voci]] + [p for k in range(1, 6) for p in ([[f"Lezione {k}"] + corpo()] + [corpo() for _ in range(5)])]))
ok(numeri(ls) == [1, 2, 3, 4, 5] and pagine(ls) == [1, 8, 14, 20, 26], f"le voci dell'indice non sono lezioni: {pagine(ls)}")
ls = trova(pdf([["Lezione 1: cuore", "Lezione 2: polmone"], ["Lezione 1"] + corpo(), corpo(), ["Lezione 2"] + corpo(), corpo()]))
ok(numeri(ls) == [1, 2] and pagine(ls) == [1, 4], f"anche un indice di due voci: {pagine(ls)}")
ok(not trova(pdf([["Programma del corso", *[f"Lezione {k}: tema {k}" for k in range(1, 13)]]] + [corpo() for _ in range(8)])), "il programma del corso, da solo, non divide il file")

print("citazioni di altre lezioni")
cit = [["Lezione 1"] + corpo(), ["come abbiamo visto nella", "Lezione 5"] + corpo(), ["Lezione 2"] + corpo(), ["(vedi", "lezione 1)"] + corpo(),
       ["Lezione 3"] + corpo(), ["Ripasso", "Lezione 1"] + corpo(), corpo(), ["Lezione 4"] + corpo(), corpo()]
ls = trova(pdf(cit))
ok(numeri(ls) == [1, 2, 3, 4] and pagine(ls) == [1, 3, 5, 8], f"restano solo le lezioni vere: {list(zip(numeri(ls), pagine(ls)))}")
one = [["Lezione 3: il ciclo cardiaco"] + corpo(), *[corpo() for _ in range(6)], ["Riprende la lezione 2"] + corpo(), ["Prossima volta", "Lezione 4: il rene"]]
ok(not trova(pdf(one)), "il file di una lezione sola che cita la 2 e annuncia la 4 resta intero")
ok(not trova(pdf([[f"vedi lezione {k}"] + corpo() for k in range(1, 9)])), "«vedi lezione 1», «vedi lezione 2»… sono rimandi")

print("intestazioni e sequenze")
ls = trova(pdf([[f"C.I. Patologia | Lezione {1 + k // 4} | Prof. Rossi | {k + 1}"] + corpo() for k in range(16)]))
ok(numeri(ls) == [1, 2, 3, 4] and pagine(ls) == [1, 5, 9, 13], f"il numero che cambia nell'intestazione: {pagine(ls)}")
ok(not trova(pdf([[f"Fisiologia - Lezione 3 - pag. {k}"] + corpo() for k in range(1, 20)])), "la stessa intestazione su tutte le pagine è una lezione sola")
ls = trova(pdf([p for n in [1, 2, 3, 4, 5, 1, 2, 3, 4] for p in ([[f"Lezione {n}"] + corpo(), corpo(), corpo()])]))
ok(numeri(ls) == [1, 2, 3, 4, 5, 1, 2, 3, 4], f"due docenti che ricominciano da 1: {numeri(ls)}")
ok(not trova(pdf([p for n in [7, 2, 9, 1, 5, 3] for p in ([[f"Lezione {n}"] + corpo(), corpo()])])), "numeri in disordine: nel dubbio il file resta intero")
ls = trova(pdf([p for n in ["I", "II", "III", "IV"] for p in ([[f"LEZIONE {n}"] + corpo(), corpo()])]))
ok(numeri(ls) == [1, 2, 3, 4], f"numeri romani: {numeri(ls)}")
long_intro = trova(pdf([corpo(2) for _ in range(6)] + [p for n in (2, 3) for p in ([[f"Lezione {n}"] + corpo(), corpo()])]))
ok(nomi(long_intro) == ["Parte iniziale", "Lezione 2", "Lezione 3"], f"molte pagine prima della prima lezione trovata: hanno un posto loro ({nomi(long_intro)})")

print("nessuna lezione")
ok(not trova(pdf([corpo() for _ in range(20)])), "un testo senza indizi resta intero")
ok(not trova(pdf([["Capitolo 1"] + corpo(), ["1. Introduzione"] + corpo(), ["2. Metodi"] + corpo()])), "i capitoli di un articolo non sono lezioni")
ok(not lezioni.find([]) and not lezioni.find([""] * 30), "pagine vuote o scansionate: nessun errore")
righe = TESTO.replace(". ", ".\n") * 6  # da qui solo testo, senza passare da un PDF
cerca = lambda pages, marks=(), paged=True, name="": lezioni.find(["\n".join(p) for p in pages], marks, paged, name)
ok(not cerca([[f"Caso del {d}/11/2026" if d % 2 else "", f"{d}/11/2026", righe] for d in range(2, 20)]), "una data su ogni pagina: casi clinici, non lezioni")
ok(not cerca([[righe]] * 12, [(1, t, p) for t, p in (("Introduzione", 1), ("Metodi", 3), ("Risultati", 6), ("Discussione", 9))]), "i capitoli di un articolo di 12 pagine non sono lezioni")
ok(not cerca([[righe]] * 60, [(1, f"Parte {k}", 1 + 12 * k) for k in range(5)], name="Lezione 5 - il cuore"), "«Lezione 5.pdf»: i suoi paragrafi non sono lezioni")
ok(not cerca([["Lezione 3", righe]] * 4 + [["Lezione 2", righe]] + [["Lezione 3", righe]] * 5), "una pagina che richiama la lezione 2 non spezza la 3")

print("altri casi difficili")
ls = cerca([x for k in range(1, 5) for x in ([f"Lezione {k}", "Cardiologia"], ["Programma", *[f"Lezione {j}: tema {j}" for j in range(1, 5)]], [righe], [righe])])
ok(pagine(ls) == [1, 5, 9, 13], f"il programma ripetuto all'inizio di ogni lezione: {pagine(ls)}")
ls = cerca([["Programma", *[y for k in range(1, 5) for y in (f"Lezione {k}", TESTO)]]] + [x for k in range(1, 5) for x in ([f"Lezione {k}", righe], [righe], [righe])])
ok(pagine(ls) == [1, 5, 8, 11], f"il programma con un riassunto per lezione: {pagine(ls)}")
ls = cerca([["Indice", *[f"Lezione {k}: tema {k}" for k in range(1, 4)]], *[[righe]] * 5, ["Lezione 2", righe], [righe], ["Lezione 3", righe], [righe]])
ok(nomi(ls) == ["Lezione 1: tema 1", "Lezione 2", "Lezione 3"] and pagine(ls) == [1, 7, 9], f"la prima senza titolo prende il nome dall'indice: {nomi(ls)}")
ls = cerca([x for k in (2, 5, 9) for x in ([f"Lezione {k}", righe], [righe])])
ok(numeri(ls) == [2, 5, 9], "solo alcune lezioni del corso: numeri che saltano")
ls = cerca([[]] * 60, [(1, f"Scansione {x}", 1 + 20 * k) for k, x in enumerate("ABC")])
ok(pagine(ls) == [1, 21, 41], "scansioni senza testo: bastano i segnalibri")
ls = cerca([["Appunti", "Lezione 1", righe, "come visto nella", "lezione 1", righe, "Lezione 2 - Il polmone", righe]], paged=False)
ok(nomi(ls) == ["Lezione 1", "Lezione 2: Il polmone"], f"testo con una citazione andata a capo: {nomi(ls)}")

print("Word e testo")
import docx  # noqa: E402


def word(parts) -> bytes:
    d = docx.Document()
    for x in parts:
        d.add_heading(x[1:], 1) if x.startswith("#") else d.add_paragraph(x)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


ls = trova(word(["Lezione 1 - Il cuore", *[TESTO] * 6, "Lezione 2 - Il polmone", *[TESTO] * 6, "come visto nella lezione 1", TESTO, "Lezione 3", *[TESTO] * 6]), "sbobine.docx")
ok(nomi(ls) == ["Lezione 1: Il cuore", "Lezione 2: Il polmone", "Lezione 3"] and {x["page"] for x in ls} == {0} and ls[1]["at"] > 1500, f"Word: {[(x['name'], x['at']) for x in ls]}")
ls = trova(word([x for t in ("#Il cuore", "#Il polmone", "#Il rene") for x in (t, *[TESTO] * 40)]), "sbobine.docx")
ok(nomi(ls) == ["Il cuore", "Il polmone", "Il rene"], f"Word: solo i titoli del documento ({nomi(ls)})")
ls = trova("\n\n".join(x for d in ("12/10/2026", "14/10/2026", "16/10/2026") for x in (d, *[TESTO] * 6)).encode(), "appunti.txt")
ok(nomi(ls) == ["Lezione del 12 ottobre 2026", "Lezione del 14 ottobre 2026", "Lezione del 16 ottobre 2026"], f"testo: date da sole su una riga ({nomi(ls)})")
ok(not trova(("Appunti\n\n" + TESTO * 20).encode(), "appunti.txt"), "testo senza lezioni: resta intero")

print("ordine naturale")
file = ["Lezione 10 - rene", "Slide extra", "Lezione 2", "lez_03 cuore", "Sbobina 4", "Lezione XI", "1. Introduzione"]
ok(sorted(file, key=lezioni.order) == ["1. Introduzione", "Lezione 2", "lez_03 cuore", "Sbobina 4", "Lezione 10 - rene", "Lezione XI", "Slide extra"], "la 2 prima della 10")
file = ["2-11-2026 rene", "Lezione_15_10_2026", "12-10-2026 cuore", "14 ottobre 2026", "2026-10-13"]
ok(sorted(file, key=lezioni.order) == ["12-10-2026 cuore", "2026-10-13", "14 ottobre 2026", "Lezione_15_10_2026", "2-11-2026 rene"], "i nomi con una data vanno per data")

# ---------------------------------------------------------------- dentro l'app, con un'AI finta che risponde dalle righe «TEMA»
import re as _re  # noqa: E402
import unicodedata  # noqa: E402

from vv.server import App  # noqa: E402


def app_nuova():
    a = App(Path(tempfile.mkdtemp(prefix="vv-lezioni-")))
    for d in ("materiali", "figure", "sessioni", "backup", "ai-lavoro"):
        (a.root / d).mkdir(exist_ok=True)
    a.store.put("subjects", {"id": "s", "name": "Fisiologia", "at": 1})
    a.router.pick = lambda *x: "finta"
    a.chiamate = []

    def read_part(job, prompt, text, images, short=False):
        a.chiamate.append(text)
        if a.stop_at and len(a.chiamate) >= a.stop_at:
            job["cancel"].set()
        out, page = {}, None
        for line in text.split("\n"):
            if m := _re.match(r"\[Pagina (\d+)\]", line):
                page = int(m[1])
            for m in _re.finditer(r"TEMA ([^:.]+): ([^.]+)\.", line):
                out.setdefault(m[1], []).append({"testo": m[2].strip(), "pagina": page, "frase": m[2].strip()})
        return {"argomenti": [{"titolo": t, "punti": p, "domande": [f"Mi parli di {t}"]} for t, p in out.items()]}, "finta"
    a._read_part, a.stop_at = read_part, 0
    return a


def analizza(a, mid, resume=False):
    a.chiamate.clear()
    jid = a.start_analysis(mid, resume)
    end = time.time() + 60
    while a.jobs[jid]["status"] == "running" and time.time() < end:
        time.sleep(0.02)
    return a.jobs[jid]


def dove(a) -> dict:
    """Titolo della scheda → nomi delle sue sezioni, la principale per prima."""
    st = a.state()
    name = {x["key"]: x["name"] for ss in st["sections"].values() for x in ss}
    return {t["title"]: [name[k] for k in st["places"][t["id"]]] for t in st["topics"]}


tema = lambda t, *punti: " ".join(f"TEMA {t}: {p}." for p in punti)
RIGA = "Una riga di testo qualunque che serve solo a riempire la pagina del documento."

print("venti file da una lezione")
A = app_nuova()
ids = {}
for k in [10, 2, *[x for x in range(1, 21) if x not in (2, 10)]]:
    r = A.ingest("s", f"Lezione {k}.pdf", pdf([[f"Lezione {k}", tema(f"Tema {k}", f"primo punto della lezione numero {k}", f"secondo punto della lezione numero {k}"), *[RIGA] * 6]]))
    ids[k] = r["material"]["id"]
    analizza(A, ids[k])
st = A.state()
ok([x["name"] for x in st["sections"]["s"]] == [f"Lezione {k}" for k in range(1, 21)] + ["Lezione non riconosciuta", "Dal programma"], "una sezione per file, da 1 a 20, non in ordine di caricamento")
ok(all(v == [f"Lezione {t.split()[1]}"] for t, v in dove(A).items()) and len(dove(A)) == 20, "ogni scheda sta nella sua lezione")

print("un file con più lezioni")
B = app_nuova()
corso = [["Lezione 1 - Il cuore", tema("Ciclo cardiaco", "la sistole dura trecento millisecondi", "la diastole dura cinquecento millisecondi"), *[RIGA] * 20],
         [*[RIGA] * 10, tema("Polso venoso", "onda a della contrazione atriale"), "Lezione 2 - Il polmone", tema("Surfattante", "lo producono i pneumociti di secondo tipo"), *[RIGA] * 10],
         [tema("Ciclo cardiaco", "la pressione polmonare resta bassa durante la sistole"), tema("Volumi polmonari", "la capacita vitale non comprende il volume residuo"), *[RIGA] * 20],
         ["Lezione 3 - Il rene", tema("Filtrazione glomerulare", "la clearance della creatinina la misura bene"), *[RIGA] * 20]]
m = B.ingest("s", "Corso intero.pdf", pdf(corso))["material"]
ok(nomi(m["lessons"]["list"]) == ["Lezione 1: Il cuore", "Lezione 2: Il polmone", "Lezione 3: Il rene"], f"trovate al caricamento: {nomi(m['lessons']['list'])}")
analizza(B, m["id"])
d = dove(B)
ok(d["Ciclo cardiaco"] == ["Lezione 1: Il cuore", "Lezione 2: Il polmone"], f"vale la lezione con più punti, l'altra si ricorda ({d['Ciclo cardiaco']})")
ok(d["Polso venoso"] == ["Lezione 1: Il cuore"] and d["Surfattante"] == ["Lezione 2: Il polmone"], "nella pagina a metà decide la frase")
ok(d["Volumi polmonari"] == ["Lezione 2: Il polmone"] and d["Filtrazione glomerulare"] == ["Lezione 3: Il rene"], "nelle altre basta la pagina")
ok([x["file"] for x in B.state()["sections"]["s"]][:3] == ["Corso intero"] * 3, "accanto alla lezione c'è il nome del file")

print("fonti mancanti o non ritrovate")
ST = B.store
base = ST.all("topics")[0]
chiave = lambda i: "x-" + i.encode().hex()[:70]
scheda = lambda i, **f: ST.put("topics", {**base, "id": chiave(i), "title": i, "points": ["x"], "sources": {}, "figures": [], "extra": {}, **f})
scheda("senza fonte")
scheda("pagina dichiarata", sources={"x": {"material": m["id"], "page": 4, "quote": "frase che non esiste nel testo", "found": False}})
scheda("pagina dichiarata a metà", sources={"x": {"material": m["id"], "page": 2, "quote": "frase che non esiste nel testo", "found": False}})
scheda("programma", src="programma", materialId=None, materials=[])
scheda("da una figura", figures=["f-1"])
scheda("materiale sparito", materialId="m-sparito", materials=["m-sparito"])
ST.put("figures", {"id": "f-1", "materialId": m["id"], "subjectId": "s", "page": 4, "file": "x.png", "at": 1})
d = dove(B)
ok(d["senza fonte"] == d["materiale sparito"] == d["pagina dichiarata a metà"] == ["Lezione non riconosciuta"], "senza prove: «Lezione non riconosciuta», mai una a caso")
ok(d["pagina dichiarata"] == d["da una figura"] == ["Lezione 3: Il rene"], "bastano la pagina indicata o quella di un grafico")
ok(d["programma"] == ["Dal programma"], "le schede dal programma hanno la loro sezione")
for i in ("senza fonte", "pagina dichiarata", "pagina dichiarata a metà", "programma", "da una figura", "materiale sparito"):
    ST.delete("topics", chiave(i))

print("Word senza pagine")
C = app_nuova()
w = C.ingest("s", "Sbobine.docx", word(["Lezione 1", tema("Shigella", "dissenteria bacillare con pochi batteri"), *[RIGA] * 30, "Lezione 2", tema("Malaria", "terzana maligna da falciparum"),
                                       tema("Shigella", "richiamo sulla tossina di Shiga"), *[RIGA] * 30]))["material"]
analizza(C, w["id"])
ok(dove(C) == {"Shigella": ["Lezione 1", "Lezione 2"], "Malaria": ["Lezione 2"]}, f"la frase si cerca nel testo di ogni lezione: {dove(C)}")

print("correzioni a mano")
mid = m["id"]
prima = {t["id"]: t for t in ST.all("topics")}
r = B.edit_lessons(mid, {"op": "rename", "k": "l2", "name": "  Respiro  "})
ok(nomi(r["material"]["lessons"]["list"])[1] == "Respiro" and r["material"]["lessons"]["hand"], "rinomina")
r = B.edit_lessons(mid, {"op": "split", "page": 3})
ok(pagine(r["material"]["lessons"]["list"]) == [1, 2, 3, 4] and nomi(r["material"]["lessons"]["list"])[2] == "Da pagina 3", f"spezza a pagina 3: {nomi(r['material']['lessons']['list'])}")
ok(dove(B)["Volumi polmonari"] == ["Da pagina 3"], "le schede si spostano da sole")
r = B.edit_lessons(mid, {"op": "merge", "k": r["material"]["lessons"]["list"][2]["k"]})
r = B.edit_lessons(mid, {"op": "merge", "k": "l3"})
ok(nomi(r["material"]["lessons"]["list"]) == ["Lezione 1: Il cuore", "Respiro"] and dove(B)["Filtrazione glomerulare"] == ["Respiro"], "unisci alla lezione prima")
analizza(B, mid)
ok(nomi(ST.get("materials", mid)["lessons"]["list"]) == ["Lezione 1: Il cuore", "Respiro"], "le correzioni restano dopo «Rianalizza»")
ok({t["id"] for t in ST.all("topics")} == set(prima), "e le schede sono le stesse")
for op, why in (({"op": "split", "page": 1}, "pagina 1"), ({"op": "split", "page": 99}, "pagina che non c'è"), ({"op": "split", "page": "3"}, "pagina non numerica"), ({"op": "split", "page": 2}, "lì comincia già una lezione"),
                ({"op": "rename", "k": "l1", "name": " "}, "nome vuoto"), ({"op": "rename", "k": "l99", "name": "x"}, "lezione sparita"), ({"op": "merge", "k": "l1"}, "la prima non ha una prima"), ({"op": "boh"}, "operazione sconosciuta")):
    try:
        B.edit_lessons(mid, op)
        ok(False, f"rifiutata: {why}")
    except ValueError as e:
        ok(bool(str(e)), f"rifiutata: {why} («{e}»)")
r = B.edit_lessons(mid, {"op": "whole"})
analizza(B, mid)
ok(r["material"]["lessons"] == {"list": [], "hand": True} and not lezioni.of(ST.get("materials", mid)) and dove(B)["Surfattante"] == ["Corso intero"], "«Non dividere» resta anche dopo «Rianalizza»")
B.state()
ok(not lezioni.of(ST.get("materials", mid)), "e anche alla prossima apertura")
r = B.edit_lessons(mid, {"op": "auto"})
ok(len(lezioni.of(r["material"])) == 3 and not r["material"]["lessons"].get("hand"), "«Cerca le lezioni» le ritrova")

print("materia nata con la 1.6.1")
D = app_nuova()
v = D.ingest("s", "Corso intero.pdf", pdf(corso, [[1, "Lezione 1", 1], [1, "Lezione 2", 2], [1, "Lezione 3", 4]]))["material"]
analizza(D, v["id"])
W = D.ingest("s", "Sbobine.docx", word(["Lezione 1", *[RIGA] * 30, "Lezione 2", *[RIGA] * 30]))["material"]
im = D.store.put("materials", {"id": "m-img", "subjectId": "s", "name": "Foto", "kind": "immagini", "at": 5, "pages": 2})
for i in (v["id"], W["id"]):  # com'erano salvati prima
    D.store.put("materials", {k: x for k, x in D.store.get("materials", i).items() if k not in ("lessons", "segStarts")})
t0 = next(t for t in D.store.all("topics") if t["title"] == "Surfattante")
D.store.patch("topics", t0["id"], {"mastery": 70, "attempts": 3, "gaps": [{"p": "x"}], "title": "Surfattante (mio nome)"})
D.store.patch("subjects", "s", {"real": ["Il surfattante?"], "realLinks": {"il surfattante?": {"t": [t0["id"]]}}, "groups": {t0["id"]: "Respiratorio, spostato da me"}})
before = json.dumps([D.store.all("topics"), D.store.all("subjects")], sort_keys=True)
D.chiamate.clear()
E = App(D.root)  # la nuova versione apre la cartella vecchia
st = E.state()
ok([len(lezioni.of(E.store.get("materials", i))) for i in (v["id"], W["id"])] == [3, 2] and not D.chiamate, "divise alla prima apertura, senza AI")
ok(dove(E)["Surfattante (mio nome)"] == ["Lezione 2: Il polmone"], "la scheda rinominata sta nella sua lezione")
ok(json.dumps([E.store.all("topics"), E.store.all("subjects")], sort_keys=True) == before, "progressi, lacune, domande collegate, nomi e argomenti: niente è cambiato")
(D.root / "materiali" / f"{v['id']}.pagine.json").unlink()
(D.root / "materiali" / f"{v['id']}.txt").unlink()
D.store.put("materials", {k: x for k, x in D.store.get("materials", v["id"]).items() if k != "lessons"})
ok(D.state() and D.store.get("materials", v["id"])["lessons"] == {"list": []}, "file spariti dalla cartella: il materiale resta intero, senza errori")

print("parti per l'AI")
F = app_nuova()
pag = lambda k, n: [f"pagina {n} della lezione {k} " + "x" * 1900]


def parti(lez):  # lez: pagine di ogni lezione → (parti, parti senza lezioni, tagli dentro una lezione)
    pages, starts = [], []
    for k, n in enumerate(lez, 1):
        starts.append([len(pages) + 1, 0])
        pages += [pag(k, j)[0] for j in range(n)]
    mat = {"id": "x", "kind": "pdf"}
    new, old = F._segments(mat, pages, [], starts), F._segments(mat, pages, [])
    first = [int(_re.match(r"\[Pagina (\d+)\]", t)[1]) for t, _ in new]
    ok(_re.sub(r"\s+", "", "".join(t for t, _ in new)) == _re.sub(r"\s+", "", "".join(t for t, _ in old)), f"lezioni da {sorted(set(lez))} pagine: niente testo perso né ripetuto")
    ok(max(len(t) for t, _ in new) < 30000 and len(new[0][0]) < 9000, "limiti rispettati, prima parte piccola")
    return len(new), len(old), sum([p, 0] not in starts for p in first)


for lez, tagli in (([2] * 25, 0), ([10] * 12, 6), ([14] * 10, 1), ([24] * 25, 39)):  # una richiesta in più vale quattro tagli evitati
    new, old, dentro = parti(lez)
    ok(new <= old * 1.25 and dentro <= tagli, f"{len(lez)} lezioni da {lez[0]} pagine: {new} parti (prima {old}), {dentro} tagli dentro una lezione")
half = F._segments({"id": "x", "kind": "pdf"}, ["a" * 7000, "b" * 3000 + "c" * 3000, "d" * 24000], [{"id": "f", "page": 2}], [[1, 0], [2, 3000]])
ok([t for t, _ in half] == ["[Pagina 1]\n" + "a" * 7000, "[Pagina 2]\n" + "b" * 3000, "[Pagina 2]\n" + "c" * 3000 + "\n\n[Pagina 3]\n" + "d" * 24000],
   f"una lezione che comincia a metà pagina non si porta dietro la fine dell'altra ({[len(t) for t, _ in half]})")
ok(sum(len(f) for _, f in half) == 1, "la figura di quella pagina si manda una volta sola")
F.store.text_path("w").write_text("\n".join(["Lezione 1", *[RIGA] * 300, "Lezione 2", *[RIGA] * 300]), "utf-8")
at = F.store.text_path("w").read_text("utf-8").index("Lezione 2")
new = F._segments({"id": "w", "kind": "docx"}, [], [], [[0, 0], [0, at]])
ok(any(t.startswith("Lezione 2") for t, _ in new) and len(new) <= len(F._segments({"id": "w", "kind": "docx"}, [], [])) + 1, f"Word: si taglia dove comincia la lezione 2 ({[len(t) for t, _ in new]})")

print("analisi interrotta prima dell'aggiornamento")
lungo = pdf([[*([f"Lezione {k}"] if not j else []), tema(f"Tema {k}.{j}".replace(".", " bis "), f"punto della lezione {k} pagina {j} del corso"), *corpo(2)] for k in range(1, 7) for j in range(6)])
for caso in ("ripresa", "con lezioni corrette", "da capo"):
    G = app_nuova()
    g = G.ingest("s", "Corso.pdf", lungo)["material"]
    lez = g["lessons"]
    if caso != "con lezioni corrette":  # come la lasciava la 1.6.1: niente lezioni, parti tagliate alla vecchia maniera
        G.store.put("materials", {k: x for k, x in g.items() if k != "lessons"})
    G.stop_at = 2
    j = analizza(G, g["id"])
    fatte, tutte = G.store.get("materials", g["id"])["doneParts"], j["n"]
    schede = {t["title"]: t["id"] for t in G.store.all("topics")}
    G.store.patch("topics", next(iter(schede.values())), {"mastery": 55, "attempts": 1})
    G.stop_at = 0
    if caso != "con lezioni corrette":
        old = {k: x for k, x in G.store.get("materials", g["id"]).items() if k not in ("segStarts", "lessons")}
        G.store.put("materials", old)
        G.state()
        ok(len(lezioni.of(G.store.get("materials", g["id"]))) == 6, "alla prima apertura le lezioni si trovano anche a metà analisi")
    else:
        G.edit_lessons(g["id"], {"op": "merge", "k": "l2"})
    j2 = analizza(G, g["id"], resume=caso != "da capo")
    ora = {t["title"]: t for t in G.store.all("topics")}
    if caso == "da capo":
        ok(j2["status"] == "done" and len(G.chiamate) == j2["n"], "«Rianalizza» riparte da capo")
    else:
        ok(0 < fatte < tutte and j2["status"] == "done" and len(G.chiamate) == tutte - fatte, f"{caso}: riprende dalla parte {fatte + 1} di {tutte}, {len(G.chiamate)} richieste")
    ok(len(ora) == 36 and all(ora[t]["id"] == i for t, i in schede.items()) and sum(t["mastery"] == 55 for t in ora.values()) == 1, f"{caso}: tutte le schede, con i progressi, e nessun doppione ({len(ora)})")

print("pacchetto")
B.store.patch("subjects", "s", {"groups": {}})
B.store.put("topics", {**base, "id": "t-prog", "title": "Dal programma d'esame", "src": "programma", "materialId": None, "materials": [], "points": ["x"], "sources": {}, "extra": {}})
name, data = B.export_pack("s")
pk = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("pacchetto.json"))
ok(pk["versione"] == 1 and set(pk) == {"formato", "versione", "app", "materia", "collegamenti", "materiali", "figure", "argomenti"}, "stesso formato: le versioni vecchie lo aprono")
H = app_nuova()
new = H.import_pack(data)["subject"]
ok(dove(H) == dove(B), f"reimportato: ogni scheda nella stessa lezione ({dove(H)['Ciclo cardiaco']})")
ok([(x["name"], x["file"]) for x in H.state()["sections"][new]] == [(x["name"], x["file"]) for x in B.state()["sections"]["s"]], "stesse sezioni nello stesso ordine")
again = H.export_pack(new)[1]
I = app_nuova()
I.import_pack(again)
ok(dove(I) == dove(B), "e di nuovo esportato e importato")
more = I.ingest("s", "x.txt", ("x " * 200).encode())  # un materiale nuovo accanto a quelli importati
ok(len(I.state()["places"]) == len(dove(B)), "la materia importata convive con materiali nuovi")


def con(pk):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pacchetto.json", json.dumps(pk))
    a = app_nuova()
    a.import_pack(buf.getvalue())
    return dove(a)


old = json.loads(json.dumps(pk))
for x in old["materiali"] + old["argomenti"]:
    x.pop("lezioni", None)
ok(set(map(tuple, con(old).values())) == {("Corso intero",), ("Dal programma",)}, "pacchetto della 1.6.1: si apre come prima, una sezione per file")
bad = json.loads(json.dumps(pk))
bad["materiali"][0]["lezioni"] = [5, None, {"a": 1}, "x" * 5000, "Lezione 2"]
for a, v in zip(bad["argomenti"], ("boh", [["m1", 99]], [["m9", 0]], [["m1", True], ["m1"], 7, ["m1", 0]], [[["m1"], 0]], None)):
    a["lezioni"] = v
ok(len(con(bad)) == len(pk["argomenti"]), "dati rovinati nel pacchetto: ignorati, si importa lo stesso")

print("quattrocento schede")
big_app = app_nuova()
z = big_app.ingest("s", "Fisiologia completa.pdf", big)["material"]
for k in range(400):
    page = 3 + (k * 599 // 400) % 598
    big_app.store.data["topics"][f"t{k}"] = {**base, "id": f"t{k}", "title": f"Scheda {k}", "materialId": z["id"], "materials": [z["id"]], "extra": {}, "figures": [],
                                            "points": [f"p{j}" for j in range(10)], "sources": {f"p{j}": {"material": z["id"], "page": page, "quote": "Durante la contrazione isovolumetrica", "found": True} for j in range(10)}}
t0 = time.time()
st = big_app.state()
dt = time.time() - t0
ok(len(st["places"]) == 400 and dt < 1, f"sezioni e posti calcolati in {dt * 1000:.0f} ms")
print("\nTUTTO OK" if not fails else f"\n{len(fails)} FALLITI: " + "; ".join(fails))
sys.exit(1 if fails else 0)
