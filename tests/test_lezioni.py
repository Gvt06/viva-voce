"""Collaudo delle lezioni dentro i materiali: trovarle senza AI in PDF, Word e testo, correggerle, dire a quale va ogni scheda,
tagliare l'analisi al confine giusto, portarle nel pacchetto e nelle materie già caricate. I PDF sono costruiti qui; nessuna AI vera."""
import isola  # noqa: F401  (per primo: niente AI vere nei collaudi)
import datetime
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

from vv import attesa, ingest, lezioni  # noqa: E402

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
righe = TESTO.replace(". ", ".\n") * 6  # solo testo, senza passare da un PDF
cerca = lambda pages, marks=(), paged=True, name="": lezioni.find(["\n".join(p) for p in pages], marks, paged, name)
tema = lambda t, *punti: " ".join(f"TEMA {t}: {p}." for p in punti)  # righe che l'AI finta trasforma in schede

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

testo = lambda *fine: [righe, "La gittata dipende dal precarico, come si diceva", "nella lezione 2, il volume residuo resta nel ventricolo.", *fine]
ls = cerca([x for k in range(1, 6) for x in ([f"Lezione {k} – Tema {k}", *testo()], testo(), testo())])
ok(nomi(ls) == [f"Lezione {k}: Tema {k}" for k in range(1, 6)], f"una frase con «nella lezione 2» in fondo a ogni pagina non è un'intestazione: {nomi(ls)}")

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
ok(not cerca([[f"Caso del {d}/11/2026" if d % 2 else "", f"{d}/11/2026", righe] for d in range(2, 20)]), "una data su ogni pagina: casi clinici, non lezioni")
ok(not cerca([[righe]] * 12, [(1, t, p) for t, p in (("Introduzione", 1), ("Metodi", 3), ("Risultati", 6), ("Discussione", 9))]), "i capitoli di un articolo di 12 pagine non sono lezioni")
ok(not cerca([[righe]] * 60, [(1, f"Parte {k}", 1 + 12 * k) for k in range(5)], name="Lezione 5 - il cuore"), "«Lezione 5.pdf»: i suoi paragrafi non sono lezioni")
ok(not cerca([["Lezione 3", righe]] * 4 + [["Lezione 2", righe]] + [["Lezione 3", righe]] * 5), "una pagina che richiama la lezione 2 non spezza la 3")

libro = [(1, "Parte I", 1), (1, "Parte II", 151), *[(2, f"Capitolo {k}", 1 + 15 * (k - 1)) for k in range(1, 21)], *[(3, f"Paragrafo {k}", 1 + 3 * k) for k in range(90)]]
libro.sort(key=lambda m: (m[2], m[0]))
ok(nomi(cerca([[righe]] * 300, libro)) == [f"Capitolo {k}" for k in range(1, 21)], "un manuale in due parti enormi si divide nei suoi capitoli")
ok(nomi(cerca([[righe]] * 120, [m for m in libro if m[2] <= 120 and m[0] > 1])) == [f"Capitolo {k}" for k in range(1, 9)], "e non nei paragrafi")

punti = "." * 150
voci = [[f"{x} {punti} {4 * k}" for x in (f"Lezione {k} – Tema {k}", "Introduzione", "Anatomia", "Fisiologia", "Clinica", "Terapia")] for k in range(1, 11)]
ls = cerca([["Sbobine di Fisiologia"], sum(voci[:6], []), sum(voci[6:], []), *[x for k in range(1, 11) for x in ([f"Lezione {k} – Tema {k}", righe], [righe], [righe], [righe])]])
ok(nomi(ls) == [f"Lezione {k}: Tema {k}" for k in range(1, 11)], f"il sommario automatico di Word, pieno di puntini, non è una «Parte iniziale»: {nomi(ls)[:2]}")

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

print("titoli come li scrivono gli sbobinatori")
corso_di = lambda titolo, n=4: [x for k in range(1, n + 1) for x in ([titolo(k), righe], [righe], [righe])]
giorno = lambda k: f"{[2, 9, 16, 23][k - 1]}/10"
for nome, titolo in (("materia davanti", lambda k: f"Fisiologia umana - Lezione {k}"), ("in maiuscolo", lambda k: f"FISIOLOGIA LEZIONE {k} PROF. VERDI"),
                     ("«Lezione 5 di Fisiologia»", lambda k: f"Lezione {k} di Fisiologia"), ("«Lezione n°: 5»", lambda k: f"Docente: Prof. Verdi\nData: {giorno(k)}/2026\nLezione n°: {k}"),
                     ("tabella «N. lezione | 5»", lambda k: f"Materia\nFisiologia\nN. lezione\n{k}\nData\n{giorno(k)}/2026"), ("«Sbobina lezione #5»", lambda k: f"Sbobina lezione #{k}"),
                     ("«5º lezione»", lambda k: f"{k}º lezione"), ("«V lezione»", lambda k: f"{lezioni._roman(k)} LEZIONE"), ("«Lezione 5 del 12/10»", lambda k: f"Lezione {k} del {giorno(k)}")):
    for paged in (True, False):
        p = corso_di(titolo)
        ls = cerca(p) if paged else cerca([sum(p, [])], paged=False)
        ok(nomi(ls) == [f"Lezione {k}" for k in range(1, 5)] and (not paged or pagine(ls) == [1, 4, 7, 10]), f"{nome}{'' if paged else ', nel testo'}: {nomi(ls)}")
ls = cerca([x for m, n in ((1, 3), (2, 4)) for k in range(1, n + 1) for x in ([f"Modulo {m} - Lezione {k}", righe], [righe], [righe])])
ok(numeri(ls) == [1, 2, 3, 1, 2, 3, 4], f"i numeri che ricominciano a ogni modulo: {numeri(ls)}")
ls = cerca(corso_di(lambda k: f"Lezione del {giorno(k)}"))
ok(nomi(ls) == [f"Lezione del {d} ottobre" for d in (2, 9, 16, 23)], f"giorno e mese, senza anno: {nomi(ls)}")
ls = cerca([x for k in (1, 2, 3) for x in ([f"Lezione {k}A - Prof. Verdi", righe], [righe], [f"Lezione {k}B - Prof. Verdi", righe], [righe])])
ok(numeri(ls) == [1, 2, 3] and pagine(ls) == [1, 5, 9], f"1A e 1B sono la stessa lezione: {pagine(ls)}")
ls = cerca(corso_di(lambda k: f"Lezione {k}\n{['Profilassi antibiotica', 'Dotti biliari', 'Materia grigia', 'Dottor Verdi'][k - 1]}"))
ok(nomi(ls) == ["Lezione 1: Profilassi antibiotica", "Lezione 2: Dotti biliari", "Lezione 3: Materia grigia", "Lezione 4"], f"«Profilassi» non è un professore: {nomi(ls)}")
ls = cerca(corso_di(lambda k: f"Lezione {k}\nSbobinatore: Rossi\nArgomenti: Tema {k}"))
ok(nomi(ls) == [f"Lezione {k}: Tema {k}" for k in range(1, 5)], f"il titolo dopo «Argomenti:»: {nomi(ls)}")
ok(len(cerca(corso_di(lambda k: f"Fisiologia - Lezione {k}"), name="Lezioni 1-4.pdf")) == 4 and not cerca(corso_di(lambda k: f"Esercizi - Lezione {k}"), name="Lezione 5.pdf"),
   "«Lezioni 1-4.pdf» si divide, «Lezione 5.pdf» no")
for nome, titolo in (("casi clinici con la data", lambda k: f"Caso clinico {k}\n{giorno(k)}/2026"), ("appelli d'esame", lambda k: f"Appello del {giorno(k)}/2026"),
                     ("numeri in disordine", lambda k: f"Fisiologia - Lezione {[3, 1, 4, 2][k - 1]}"), ("rimandi sparsi", lambda k: f"Approfondimento: lezione {[2, 4, 7, 11][k - 1]}"),
                     ("rimandi tra parentesi", lambda k: f"Il nefrone (Lezione {k})"), ("«si veda»", lambda k: f"Si veda Lezione {k}"), ("capitoli", lambda k: f"Capitolo {k}")):
    ok(not cerca(corso_di(titolo)) and not cerca([sum(corso_di(titolo), [])], paged=False), f"{nome}: il file resta intero")
ok(not cerca([["Sbobine", str(k), righe] for k in range(1, 30)]) and not cerca([[x for k in range(1, 30) for x in ("Sbobine", str(k), righe)]], paged=False), "il numero di pagina sotto «Sbobine» non è una lezione")
ok(not cerca(corso_di(lambda k: f"Fisiologia - Lezione {k}", 2)), "due soli titoli insoliti non bastano")

print("Word e testo")
import docx  # noqa: E402
from docx.oxml.ns import nsdecls  # noqa: E402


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



def con_tabelle(testa) -> bytes:
    """Cinque lezioni in un Word: ognuna comincia con una tabella e ne ha un'altra nel mezzo, con un punto che c'è solo lì."""
    d = docx.Document()
    for k in range(1, 6):
        testa(d, k)
        d.add_paragraph(tema(f"Tema {k}", f"il testo della lezione numero {k} parla di questo"))
        t = d.add_table(rows=2, cols=3)
        t.rows[0].cells[0].merge(t.rows[0].cells[2]).text = f"Classificazione {k}"
        t.rows[1].cells[0].text, t.rows[1].cells[2].text = tema(f"Tabella {k}", f"nella tabella numero {k} la soglia vale {k} millivolt"), "nota"
        for _ in range(8):
            d.add_paragraph(TESTO)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def griglia(d, righe):
    t = d.add_table(rows=0, cols=len(righe[0]))
    for r in righe:
        for c, x in zip(t.add_row().cells, r):
            c.text = x


in_colonna = con_tabelle(lambda d, k: griglia(d, [("Materia", "Fisiologia"), ("N. lezione", str(k)), ("Data", f"{k + 1}/10/2026"), ("Docente", "Prof. Verdi"), ("Argomento", "Cuore Polmone Rene Fegato Milza".split()[k - 1])]))
ls = trova(in_colonna, "sbobine.docx")
ok(nomi(ls) == ["Lezione 1: Cuore", "Lezione 2: Polmone", "Lezione 3: Rene", "Lezione 4: Fegato", "Lezione 5: Milza"], f"Word con la tabellina in testa a ogni lezione: {nomi(ls)}")
ls = trova(con_tabelle(lambda d, k: griglia(d, [("Materia", "Lezione", "Data", "Docente"), ("Fisiologia", str(k), f"{k + 1}/10/2026", "Prof. Verdi")])), "sbobine.docx")
ok(nomi(ls) == [f"Lezione del {k} ottobre 2026" for k in range(2, 7)], f"tabellina in orizzontale: basta la data ({nomi(ls)})")
ls = trova(con_tabelle(lambda d, k: d.add_heading(f"Fisiologia - Lezione {k}: il cuore {k}", 1)), "sbobine.docx")
ok(nomi(ls) == [f"Lezione {k}: il cuore {k}" for k in range(1, 6)], f"materia davanti e titolo dopo: {nomi(ls)}")
testo_w = ingest.read_docx(in_colonna).text
ok(testo_w.count("Classificazione 1") == 1 and testo_w.index("Classificazione 1") < testo_w.index("N. lezione | 2"), "le tabelle restano al loro posto, una cella unita si legge una volta sola")


def unite(d):
    t = d.add_table(rows=5, cols=4)
    for i, r in enumerate(t.rows):
        for j, c in enumerate(r.cells):
            c.text = f"{i}.{j}"
    t.cell(0, 0).merge(t.cell(0, 2)); t.cell(1, 0).merge(t.cell(3, 0)); t.cell(2, 2).merge(t.cell(4, 3))
    d.add_paragraph("Dopo la tabella")


d, buf = docx.Document(), io.BytesIO()
unite(d)
d.save(buf)
righe = [" | ".join(dict.fromkeys(c.text.strip() for c in r.cells)) for r in docx.Document(io.BytesIO(buf.getvalue())).tables[0].rows]
letto = ingest.read_docx(buf.getvalue()).text
ok(letto == ingest.clean("\n".join([*righe, "Dopo la tabella"])), f"celle unite in largo e in lungo: ogni riga si legge come la vede chi apre il Word ({letto!r})")


def grezzo(*blocchi) -> bytes:
    """Un Word con dentro questo XML, com'è."""
    d, buf = docx.Document(), io.BytesIO()
    for x in blocchi:
        d.element.body.insert(len(d.element.body) - 1, docx.oxml.parse_xml(re.sub(r"^<w:\w+", rf"\g<0> {nsdecls('w')}", x)))
    d.save(buf)
    return buf.getvalue()


t, chi = lambda x: f'<w:r><w:t xml:space="preserve">{x}</w:t></w:r>', 'w:id="1" w:author="Anna" w:date="2026-01-01T00:00:00Z"'  # noqa: E731
letto = ingest.read_docx(grezzo(
    f'<w:p>{t("Il cuore ha ")}<w:del {chi}><w:r><w:delText>tre </w:delText></w:r></w:del><w:ins {chi}>{t("quattro ")}</w:ins>{t("cavità.")}</w:p>',
    f'<w:p><w:pPr><w:pStyle w:val="Heading1"/><w:rPr><w:ins {chi}/></w:rPr></w:pPr><w:ins {chi}>{t("Titolo aggiunto")}</w:ins></w:p>',
    f'<w:p><w:moveFrom {chi}>{t("Spostato")}</w:moveFrom></w:p>', f'<w:p><w:moveTo {chi}>{t("Spostato")}</w:moveTo></w:p>',
    f'<w:p>{t("Un nodulo di ")}<w:smartTag w:element="metricconverter">{t("5 cm")}</w:smartTag>{t(", figura ")}<w:fldSimple w:instr=" SEQ Figura ">{t("2")}</w:fldSimple></w:p>',
    f'<w:sdt><w:sdtPr><w:id w:val="7"/></w:sdtPr><w:sdtContent><w:p>{t("Un riquadro ")}<w:sdt><w:sdtContent><w:ins {chi}>{t("intero")}</w:ins></w:sdtContent></w:sdt></w:p></w:sdtContent></w:sdt>',
    f'<w:sdt><w:sdtPr><w:docPartObj><w:docPartGallery w:val="Table of Contents"/></w:docPartObj></w:sdtPr><w:sdtContent><w:p>{t("Il cuore, pagina 3")}</w:p></w:sdtContent></w:sdt>'))
ok(letto.text.split() == "Il cuore ha quattro cavità. Titolo aggiunto Spostato Un nodulo di 5 cm, figura 2 Un riquadro intero".split() and letto.marks == [(1, "Titolo aggiunto", 1)],
   f"revisioni come se fossero accettate, riquadri, campi e misure; il sommario no ({letto.text!r}, {letto.marks})")

print("ordine naturale")
file = ["Lezione 10 - rene", "Slide extra", "Lezione 2", "lez_03 cuore", "Sbobina 4", "Lezione XI", "1. Introduzione"]
ok(sorted(file, key=lezioni.order) == ["1. Introduzione", "Lezione 2", "lez_03 cuore", "Sbobina 4", "Lezione 10 - rene", "Lezione XI", "Slide extra"], "la 2 prima della 10")
file = ["2-11-2026 rene", "Lezione_15_10_2026", "12-10-2026 cuore", "14 ottobre 2026", "2026-10-13"]
ok(sorted(file, key=lezioni.order) == ["12-10-2026 cuore", "2026-10-13", "14 ottobre 2026", "Lezione_15_10_2026", "2-11-2026 rene"], "i nomi con una data vanno per data")

mat = lambda name, *ls: {"id": name, "name": name, "at": 1, "lessons": {"list": [{"k": f"l{i}", "name": x, "page": 0, "at": i} for i, x in enumerate(ls)]}}
fila = lambda *mats: [(x["name"], x["file"]) for x in lezioni.arrange(list(mats), [], {}, None)[0][:-2]]
ok([x for x, _ in fila(mat("Appunti", "Lezione 13", "Lezione 14: Sinapsi"), mat("Slide extra"), mat("Lezione 12 - Linfa"), mat("Sbobine 2026", "Parte iniziale", "Lezione 1", "Lezione 2"))]
   == ["Parte iniziale", "Lezione 1", "Lezione 2", "Lezione 12 - Linfa", "Lezione 13", "Lezione 14: Sinapsi", "Slide extra"], "più file dello stesso corso: conta il numero delle lezioni, non il nome del file")
ok([f for _, f in fila(mat("Polmone", "Lezione 1", "Lezione 2"), mat("Cuore", "Lezione 1", "Lezione 2"))] == ["Cuore", "Cuore", "Polmone", "Polmone"], "due corsi che partono da 1 non si mescolano")
ok([f for _, f in fila(mat("B", "Lezione del 9 gennaio 2027"), mat("A", "Lezione del 16 gennaio 2027"), mat("C", "Lezione del 2 ottobre 2026"))] == ["C", "B", "A"], "e con le date vale la data")

# ---------------------------------------------------------------- dentro l'app, con un'AI finta che risponde dalle righe «TEMA»
import re as _re  # noqa: E402
import unicodedata  # noqa: E402

from vv.server import App  # noqa: E402


def metti(app, *a) -> dict:
    return attesa.run(app.ingest(*a))


def app_nuova():
    a = App(Path(tempfile.mkdtemp(prefix="vv-lezioni-")))
    for d in ("materiali", "figure", "sessioni", "backup", "ai-lavoro"):
        (a.root / d).mkdir(exist_ok=True)
    a.store.put("subjects", {"id": "s", "name": "Fisiologia", "at": 1})
    a.router.pick = lambda *x: "finta"
    a.chiamate = []

    async def read_part(job, prompt, text, images, short=False):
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


RIGA = "Una riga di testo qualunque che serve solo a riempire la pagina del documento."

print("venti file da una lezione")
A = app_nuova()
ids = {}
for k in [10, 2, *[x for x in range(1, 21) if x not in (2, 10)]]:
    r = metti(A, "s", f"Lezione {k}.pdf", pdf([[f"Lezione {k}", tema(f"Tema {k}", f"primo punto della lezione numero {k}", f"secondo punto della lezione numero {k}"), *[RIGA] * 6]]))
    ids[k] = r["material"]["id"]
    analizza(A, ids[k])
st = A.state()
ok([x["name"] for x in st["sections"]["s"]] == [f"Lezione {k}" for k in range(1, 21)] + ["Lezione non riconosciuta", "Dal programma"], "una sezione per file, da 1 a 20, non in ordine di caricamento")
ok(all(v == [f"Lezione {t.split()[1]}"] for t, v in dove(A).items()) and len(dove(A)) == 20, "ogni scheda sta nella sua lezione")

print("si elimina un file le cui schede stanno anche altrove")
Z = app_nuova()
uno = pdf([["Lezione 1", tema("Shock", "la gittata cardiaca scende molto", "la cute diventa fredda e sudata"), tema("Edema", "aumenta la pressione idrostatica"), *[RIGA] * 6]])
due = metti(Z, "s", "Corso.pdf", pdf([["Lezione 2", tema("Shock", "nella sepsi la cute resta calda a lungo"), *[RIGA] * 25], ["Lezione 3", tema("Febbre", "la prostaglandina alza il punto di regolazione"), *[RIGA] * 25]]))["material"]
analizza(Z, due["id"])
for giro in (1, 2):  # anche ricaricando lo stesso file
    m1 = metti(Z, "s", "Lezione 1.pdf", uno)["material"]
    analizza(Z, m1["id"])
    d = dove(Z)
    ok(sorted(d["Shock"]) == ["Lezione 1", "Lezione 2"] and d["Edema"] == ["Lezione 1"], f"giro {giro}: la scheda sta in due lezioni ({d['Shock']})")
    Z.store.patch("topics", next(t["id"] for t in Z.store.all("topics") if t["title"] == "Shock"), {"mastery": 61})
    Z.delete_material(m1["id"])
    d = dove(Z)
    ok(d == {"Shock": ["Lezione 2"], "Febbre": ["Lezione 3"]}, f"giro {giro}: tolto il file, resta nell'altra lezione ({d})")
    ok(next(t["mastery"] for t in Z.store.all("topics") if t["title"] == "Shock") == 61 and [x["name"] for x in Z.state()["sections"]["s"]][:2] == ["Lezione 2", "Lezione 3"], "con i suoi progressi, e la sezione vuota sparisce")

print("un file con più lezioni")
B = app_nuova()
corso = [["Lezione 1 - Il cuore", tema("Ciclo cardiaco", "la sistole dura trecento millisecondi", "la diastole dura cinquecento millisecondi"), *[RIGA] * 20],
         [*[RIGA] * 10, tema("Polso venoso", "onda a della contrazione atriale"), "Lezione 2 - Il polmone", tema("Surfattante", "lo producono i pneumociti di secondo tipo"), *[RIGA] * 10],
         [tema("Ciclo cardiaco", "la pressione polmonare resta bassa durante la sistole"), tema("Volumi polmonari", "la capacita vitale non comprende il volume residuo"), *[RIGA] * 20],
         ["Lezione 3 - Il rene", tema("Filtrazione glomerulare", "la clearance della creatinina la misura bene"), *[RIGA] * 20]]
m = metti(B, "s", "Corso intero.pdf", pdf(corso))["material"]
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
w = metti(C, "s", "Sbobine.docx", word(["Lezione 1", tema("Shigella", "dissenteria bacillare con pochi batteri"), *[RIGA] * 30, "Lezione 2", tema("Malaria", "terzana maligna da falciparum"),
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

print("tabelle nei Word, anche caricati con la 1.6.1")
Y = app_nuova()
y = metti(Y, "s", "Sbobine.docx", in_colonna)["material"]
analizza(Y, y["id"])
giuste = {f"{x} {k}": [f"Lezione {k}: {n}"] for k, n in enumerate("Cuore Polmone Rene Fegato Milza".split(), 1) for x in ("Tema", "Tabella")}
ok(dove(Y) == giuste, f"quello che sta in una tabella è della sua lezione ({dove(Y).get('Tabella 1')})")
nuovo = Y.store.text_path(y["id"]).read_text("utf-8")
in_fondo = sorted(nuovo.split("\n"), key=lambda r: " | " in r or r.startswith("Classificazione"))  # la 1.6.1 scriveva prima i paragrafi e poi tutte le tabelle
Y.store.text_path(y["id"]).write_text("\n".join(in_fondo), "utf-8")
Y.store.pages_path(y["id"]).write_text(json.dumps(["\n".join(in_fondo)]), "utf-8")
vecchio = {k: v for k, v in Y.store.get("materials", y["id"]).items() if k not in ("lessons", "segStarts")}
Y.store.put("materials", {**vecchio, "partial": True})
Y = App(Y.root)
Y.state()
ok(Y.store.get("materials", y["id"]).get("lessons") is None and Y.store.text_path(y["id"]).read_text("utf-8") == "\n".join(in_fondo), "con l'analisi a metà il testo non si tocca, così si può riprendere")
Y.store.put("materials", vecchio)
scrivi = Path.write_bytes


def disco_pieno(p, *a, **k):
    if not p.name.startswith((y["id"], "dati.json")):
        return scrivi(p, *a, **k)
    open(p, "w").close()  # come quello vero: il file si svuota e poi la scrittura fallisce
    raise OSError("disco pieno")


Path.write_bytes = disco_pieno
try:
    st = Y.state()
except OSError as e:
    st = {"topics": e}
finally:
    Path.write_bytes = scrivi
ok(st["topics"] == Y.store.all("topics"), "disco pieno alla prima apertura: i propri dati si aprono lo stesso")
ok(Y.store.text_path(y["id"]).read_text("utf-8") == "\n".join(in_fondo), "e il testo di prima resta")
Y.store.put("materials", vecchio)
ok(dove(Y) == giuste and Y.store.text_path(y["id"]).read_text("utf-8") == nuovo, "finita quella, il testo torna nell'ordine del documento e ogni scheda va al suo posto")

print("materia nata con la 1.6.1")
D = app_nuova()
v = metti(D, "s", "Corso intero.pdf", pdf(corso, [[1, "Lezione 1", 1], [1, "Lezione 2", 2], [1, "Lezione 3", 4]]))["material"]
analizza(D, v["id"])
W = metti(D, "s", "Sbobine.docx", word(["Lezione 1", *[RIGA] * 30, "Lezione 2", *[RIGA] * 30]))["material"]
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
    g = metti(G, "s", "Corso.pdf", lungo)["material"]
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

print("nomi e testi che non devono fermare niente")
K = app_nuova()
for i, nome in enumerate(("❶", "12 ſettembre", "Lezione İ", "Lezione ²", "１２", "9" * 119, "Lezione ٣", "31 febbraio", "._.")):
    metti(K, "s", nome + ".txt", f"{nome}\n{RIGA} {i}\n".encode() * 3)
    try:
        n = len(K.state()["sections"]["s"])
    except Exception as e:
        n = f"{type(e).__name__}: {e}"
    ok(n == i + 3, f"un file di nome {nome[:14]!r} non blocca l'apertura ({n})")
sano = lezioni.arrange
lezioni.arrange = lambda *a: 1 / 0
try:
    st = K.state()
finally:
    lezioni.arrange = sano
ok(len(st["materials"]) == 9 and st["sections"] == {} and not K.arrange()["places"], "se le lezioni non si calcolano, i dati si aprono lo stesso")
t0 = time.process_time()  # non l'orologio: con il PC carico la prova falliva senza motivo
puntini = "a" + ". " * 20000 + "x"
giorno = datetime.date(1990, 1, 1)
lezioni.find([RIGA] * 5, [[1, puntini, 1], [1, puntini, 3]], True)
lezioni.find(["\n".join(f"{giorno + datetime.timedelta(k):%d/%m/%Y}" for k in range(12000))], [], False)
lezioni.find(["\n".join(f"Titolo {k}\n{RIGA}" for k in range(3000))], [[1, f"Titolo {k}", 0] for k in range(3000)], False)
for x in ("data", "Lezione", "Lezione n", "caso", "Fisiologia - Lezione", "12 ottobre", "(", "V"):
    lezioni.find(["\n".join(f"{x}{c * 100000}x" for c in (" ", ".", ": ", "# "))], [(1, x + " " * 100000 + "x", 0)], False)
lezioni.find([("Lezione 1\n" + "x " * 200 + "\nLezione 2\n" + "x " * 200 + "\n") * 4000], [], False)
dt = time.process_time() - t0
ok(dt < 6, f"puntini, date, titoli e numeri a migliaia: {dt:.1f} s")
w = metti(K, "s", "Appunti.docx", word(["Lezione 1", tema("Alfa", "il primo punto della prima lezione"), *[RIGA] * 30, "Lezione 2", tema("Beta", "il primo punto della seconda lezione"), *[RIGA] * 30]))["material"]
analizza(K, w["id"])
ok(dove(K) == {"Alfa": ["Lezione 1"], "Beta": ["Lezione 2"]}, "un Word diviso")
for f in (K.store.pages_path(w["id"]), K.store.text_path(w["id"])):
    f.unlink(missing_ok=True)
K.wheres.clear()
ok(set(map(tuple, dove(K).values())) == {("Lezione non riconosciuta",)}, "il suo testo sparisce dal disco: i dati si aprono, la lezione non si sa più")

print("pacchetto")
B.store.patch("subjects", "s", {"groups": {}})
B.store.put("topics", {**base, "id": "t-prog", "title": "Dal programma d'esame", "src": "programma", "materialId": None, "materials": [], "points": ["x"], "sources": {}, "extra": {}})
name, data = B.export_pack("s")
pk = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("pacchetto.json"))
ok(pk["versione"] == 1 and set(pk) == {"formato", "versione", "app", "generatoConAI", "materia", "collegamenti", "materiali", "figure", "argomenti"}, "stesso formato: le versioni vecchie lo aprono")
H = app_nuova()
new = H.import_pack(data)["subject"]
ok(dove(H) == dove(B), f"reimportato: ogni scheda nella stessa lezione ({dove(H)['Ciclo cardiaco']})")
imp = next(x["id"] for x in H.store.all("materials") if lezioni.of(x))
H.store.put("figures", {"id": "f-imp", "materialId": imp, "subjectId": new, "page": 2, "file": "x.png", "at": 1})
H.store.put("topics", {**base, "id": "t-imp", "title": "Solo un grafico", "subjectId": new, "materialId": imp, "materials": [imp], "points": ["x"], "sources": {}, "extra": {}, "figures": ["f-imp"]})
ok(dove(H)["Solo un grafico"] == ["Lezione non riconosciuta"], "importata senza posizione: un grafico non basta a scegliere una lezione")
H.store.delete("topics", "t-imp")
ok([(x["name"], x["file"]) for x in H.state()["sections"][new]] == [(x["name"], x["file"]) for x in B.state()["sections"]["s"]], "stesse sezioni nello stesso ordine")
again = H.export_pack(new)[1]
I = app_nuova()
I.import_pack(again)
ok(dove(I) == dove(B), "e di nuovo esportato e importato")
more = metti(I, "s", "x.txt", ("x " * 200).encode())  # un materiale nuovo accanto a quelli importati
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
z = metti(big_app, "s", "Fisiologia completa.pdf", big)["material"]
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
