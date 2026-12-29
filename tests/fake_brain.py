"""Risposte finte ma realistiche per i test: imitano un'AI che segue le istruzioni di Viva voce."""
import json
import os
import re


GRUPPI = (("Batteri Gram negativi", r"shigella|salmonella|escherichia|klebsiella"), ("Batteri Gram positivi", r"stafilo|strepto|clostrid"),
          ("Micologia", r"candida|aspergill|micos"), ("Parassitologia", r"malaria|plasmodi|toxoplasm"), ("Cuore", r"card|ciclo|frank|wiggers"))


def carattere() -> str:
    f = os.environ.get("FAKE_DOCENTE_FILE")
    return open(f, encoding="utf-8").read().strip() if f and os.path.exists(f) else ""


def docente(system: str, text: str) -> str:
    """Il docente con le domande già decise: legge la parte ADESSO e va avanti di una domanda a ogni risposta.
    FAKE_DOCENTE_FILE cambia carattere: «insiste» (approfondisce finché può), «numeri» (sbaglia il numero), «saluta» (chiude troppo presto),
    «a parole» (scrive i punteggi come capita), «senza punteggi», «distratto» (giudica solo la prima risposta, e le dà zero),
    «a metà» (un approfondimento per domanda: dà 4 a quello, e niente alla prima risposta)."""
    mood = carattere()
    now = system.split("\nADESSO\n", 1)[1]
    first = re.search(r"PRIMA DOMANDA PRINCIPALE, numero 1 di (\d+): (.*)", now)
    nxt = re.search(r"PROSSIMA DOMANDA PRINCIPALE, numero (\d+) di \d+: (.*)", now)
    k = 1 if first else int(re.search(r"DOMANDA IN CORSO, numero (\d+) di", now).group(1))
    ask = lambda t: "mi porti un argomento a piacere." if t.startswith("argomento a piacere") else (re.search(r"«(.*)»", t) or [t, "mi parli di questo argomento."])[1]
    fig = lambda t: (re.search(r"Figura da mostrare: (G\d+)", t) or [None, None])[1]
    if first:
        q = first.group(2)
        g = fig(q) or (re.search(r"^\[(G\d+)\]", now, re.M) or [None, None])[1]
        say = f"Domanda 1: {ask(q)}" + (" Guardi questo grafico." if g else "")
        return f"DOCENTE: {say}\n<<<JSON>>>\n" + json.dumps({"valuta": None, "azione": "apertura", "principale": 1, "figura": g, "fine": False}, ensure_ascii=False)
    last = text.rstrip().split("=== UTENTE ===")[-1]
    if "riformulare la domanda.]" in last:
        return "DOCENTE: Certo, gliela ripeto con altre parole.\n<<<JSON>>>\n" + json.dumps({"valuta": None, "azione": "ripeti", "principale": k, "figura": None, "fine": False})
    valuta = {  # anche dopo «Non è finita»: un'AI vera può rivalutare la risposta di prima, e l'app non deve contarla due volte
        "punteggio": 5 if k == 1 else 8, "corretto": ["Ha citato le fasi"], "mancante": ["Apertura della valvola aortica"] if k == 1 else ["Un dettaglio"], "errori": [],
        "risposta_modello": "La risposta modello della domanda precedente.", "figura_spiegazione": (re.search(r"^\[(G\d+)\]", now, re.M) or [None, None])[1]}
    valuta["punteggio"] = {"a parole": ["8,5", "9/10", "8 su 10", "85%"][k % 4], "senza punteggi": None, "distratto": 0}.get(mood, valuta["punteggio"])
    valuta = None if mood == "distratto" and k > 1 else valuta
    left = int(re.search(r"ancora possibili su questa domanda: (\d+)", now).group(1))
    if mood == "a metà":
        valuta = None if left == 2 else {**valuta, "punteggio": 4}
    if mood == "insiste" and left or mood == "a metà" and left == 2:
        return "DOCENTE: E mi sa dire altro?\n<<<JSON>>>\n" + json.dumps({"valuta": valuta, "azione": "approfondimento", "principale": k, "figura": None, "fine": False}, ensure_ascii=False)
    if not nxt or (mood == "saluta" and "[Non è finita" not in last):
        return "DOCENTE: Va bene, abbiamo finito. Può andare.\n<<<JSON>>>\n" + json.dumps({"valuta": valuta, "azione": "chiusura", "principale": k, "figura": None, "fine": True}, ensure_ascii=False)
    n = int(nxt.group(1))
    return f"DOCENTE: Domanda {n}: {ask(nxt.group(2))}\n<<<JSON>>>\n" + json.dumps(
        {"valuta": valuta, "azione": "nuova_domanda", "principale": 99 if mood == "numeri" else n, "figura": fig(nxt.group(2)), "fine": False}, ensure_ascii=False)


def respond(system: str, text: str, n_images: int = 0) -> str:
    if "Organizzi le schede di un corso" in system:  # argomenti: per parole chiave
        out = {}
        for code, title in re.findall(r"^\[(S\d+)\] (.*)$", text, re.M):
            out.setdefault(next((g for g, r in GRUPPI if re.search(r, title.lower())), "Parte generale"), []).append(code)
        return json.dumps({"argomenti": [{"nome": g, "schede": c} for g, c in out.items()]}, ensure_ascii=False)
    if "conduce l'esame orale" in system and "\nADESSO\n" in system:
        return docente(system, text)
    if "Colleghi le domande d'esame" in system:  # collegamento domande-argomenti: per parole in comune (di almeno 5 lettere)
        words = lambda x: {w for w in re.findall(r"[a-zà-ù0-9]{5,}", x.lower()) if w not in {"della", "delle", "degli", "parli", "quali", "funzione"}}
        tops = []  # (codice, parole del titolo, [parole di ogni punto])
        for line in text.split("DOMANDE VERE DEGLI ESAMI")[0].splitlines():
            if m := re.match(r"\[(T\d+)\] (.*)", line):
                tops.append((m.group(1), words(m.group(2)), []))
            elif tops and (m := re.match(r"\d+\. (.*)", line)):
                tops[-1][2].append(words(m.group(1)))
        out = {}
        for code, q in re.findall(r"^\[(D\d+)\] (.*)$", text, re.M):
            qw, links = words(q), []
            for tc, title, pts in tops:
                hit = [k + 1 for k, w in enumerate(pts) if qw & w]
                if qw & title or hit:
                    links.append({"argomento": tc, "punti": hit})
            out[code] = links
        return json.dumps(out, ensure_ascii=False)
    if "Trovi le domande d'esame" in system:  # domande vere da un file: copia le righe con «?» e ne inventa una
        if n_images:
            return json.dumps({"domande": ["Cosa mostra la curva di dissociazione dell'emoglobina?"]}, ensure_ascii=False)
        body = text.split("<<<INIZIO FILE>>>")[-1].split("<<<FINE FILE>>>")[0]
        found = [m.strip() for line in body.splitlines() for m in re.findall(r"[^.!?|]*\?", line) if len(m.strip()) > 10]
        return json.dumps({"domande": found + ["Mi parli della pompa sodio-potassio nel tessuto osseo inventata?"]}, ensure_ascii=False)
    if "Costruisci le schede degli argomenti" in text and re.search(r"^§[TL] ", text, re.M):
        # corso simulato: «§T titolo :: punto; punto», una riga per argomento; con «§L» ogni punto dice anche pagina e frase, come fa un'AI vera
        head, body = text.split("MATERIALE «", 1)
        existing = re.findall(r"^\[(T\d+)\] (.*)$", head, re.M)
        tops, agg, page = [], [], None
        for number, kind, line in re.findall(r"^(?:\[Pagina (\d+)\]|§([TL]) (.*))$", body, re.M):
            if number:
                page = int(number)
                continue
            title, _, pts = line.partition("::")
            title, pts = title.strip(), [x.strip() for x in pts.split(";") if x.strip()]
            if kind == "L":
                pts = [{"testo": x, "pagina": page, "frase": x} for x in pts]
            code = next((c for c, t in existing if t.strip().lower() == title.lower()), None)
            if code:
                agg.append({"argomento": code, "punti_nuovi": pts, "figure": []})
            else:
                tops.append({"titolo": title, "sintesi": "Prova.", "punti": pts, "domande": ["Mi parli di " + title], "collegamenti": [], "figure": []})
        return json.dumps({"argomenti": tops, "aggiorna": agg, "figure": []}, ensure_ascii=False)
    if "Costruisci le schede degli argomenti" in text and "raccolta di immagini" in text:
        figs = re.findall(r"^\[(F\d+)\]", text, re.M)
        existing = re.findall(r"^\[(T\d+)\]", text, re.M)
        return json.dumps({"argomenti": [], "aggiorna": [{"argomento": existing[0], "punti_nuovi": [], "figure": figs}] if existing else [],
                           "figure": [{"id": f, "utile": True, "tipo": "grafico", "titolo": f"Grafico caricato {f}", "descrizione": "Assi e curve leggibili.",
                                       "domande": ["Mi descriva il grafico"]} for f in figs]}, ensure_ascii=False)
    if "Costruisci le schede degli argomenti" in text:
        figs = re.findall(r"^\[(F\d+)\]", text, re.M)
        existing = re.findall(r"^\[(T\d+)\]", text, re.M)
        tops = [
            {"titolo": "Ciclo cardiaco: fasi e diagramma di Wiggers", "sintesi": "Le quattro fasi del ciclo e le pressioni.",
             "punti": [{"testo": "Contrazione isovolumetrica con valvole chiuse", "pagina": 1, "frase": "Le valvole si aprono e chiudono per differenze di pressione"},
                       {"testo": "Eiezione rapida e lenta", "pagina": 3, "frase": "L'eiezione dura esattamente due secondi in ogni ciclo"},
                       "Rilasciamento isovolumetrico", "Riempimento ventricolare"],
             "domande": ["Mi descriva le fasi del ciclo cardiaco"], "collegamenti": [], "figure": figs[:1]},
            {"titolo": "Ciclo pressione-volume e lavoro cardiaco", "sintesi": "Il loop PV del ventricolo sinistro.",
             "punti": ["Volume telediastolico circa 120 ml", "Volume telesistolico circa 50 ml", "Area del loop = lavoro sistolico"],
             "domande": ["Cosa rappresenta l'area del ciclo PV?"], "collegamenti": [], "figure": figs[1:3]},
        ]
        sez = re.search(r"§SEZIONE-(\d+)", text)
        if sez:  # testo lungo dei test: un argomento per sezione, così le parti danno argomenti diversi
            tops = [{"titolo": f"Sezione {sez.group(1)}", "sintesi": "Prova.", "punti": ["Punto uno", "Punto due"],
                     "domande": ["Mi parli della sezione"], "collegamenti": [], "figure": []}]
        elif not figs:
            tops = [{"titolo": "Contrazione isovolumetrica", "sintesi": "Valvole chiuse, pressione che sale.",
                     "punti": [{"testo": "Tutte le valvole chiuse", "pagina": 1, "frase": "tutte le valvole sono chiuse e la pressione ventricolare sale rapidamente"}, "La pressione ventricolare supera quella aortica"], "domande": ["Cosa succede nella contrazione isovolumetrica?"],
                     "collegamenti": [], "figure": []}]
        fdesc = []
        for k, f in enumerate(figs):
            useful = k != 1  # la seconda figura (foto) è decorativa
            fdesc.append({"id": f, "utile": useful, "tipo": "grafico" if useful else "immagine",
                          "titolo": ["Diagramma di Wiggers: pressioni nel ciclo cardiaco", "Foto ecocardiografica", "Ciclo pressione-volume del ventricolo sinistro",
                                     "Curva di Frank-Starling (scansione)", "Valori normali", "Curva di Frank-Starling"][k % 6],
                          "descrizione": "Asse x tempo in secondi, asse y pressione in mmHg. Tre curve: aortica, ventricolare sinistra, atriale sinistra. La ventricolare supera l'aortica a 0,16 s: si apre la valvola aortica.",
                          "domande": ["Mi indichi sul grafico l'apertura della valvola aortica"]})
        out = {"argomenti": tops, "figure": fdesc}
        if existing:
            out["aggiorna"] = [{"argomento": existing[0], "punti_nuovi": ["Punto aggiunto dalle slide"], "figure": figs[-1:]}]
        return json.dumps(out, ensure_ascii=False)
    if "VOCI DEL PROGRAMMA" in text and "§rotto" in text:  # un elenco che l'AI non sa leggere
        return '{"argomenti": []}'
    if "VOCI DEL PROGRAMMA" in text:
        return "```json\n" + json.dumps({"argomenti": [{"titolo": "Regolazione della pressione arteriosa", "sintesi": "Barocettori e sistema RAA.",
                                                       "punti": ["Barocettori carotidei e aortici", "Sistema renina-angiotensina-aldosterone"],
                                                       "domande": ["Come si regola la pressione a breve termine?"], "collegamenti": []}]}, ensure_ascii=False) + "\n```"
    if "Hai appena interrogato" in text:
        vf = os.environ.get("FAKE_VOTO_FILE")  # il collaudo cambia il voto per la seconda correzione
        voto = int(open(vf).read().strip() or 26) if vf and os.path.exists(vf) else 26
        return "Ecco il verbale:\n" + json.dumps({"voto": voto, "lode": False, "giudizio": "Buona preparazione, lettura dei grafici da migliorare.",
                                               "argomenti": [{"id": "A1", "punteggio": None if carattere() in ("a metà", "senza punteggi") else 72, "commento": "Fasi corrette.", "lacune": ["Apertura della valvola aortica sul grafico"]},
                                                             {"id": "A2", "punteggio": "7/10" if carattere() == "a metà" else 85, "commento": "Bene.", "lacune": []},
                                                             {"id": "A9", "punteggio": 5, "commento": "inesistente", "lacune": []}],
                                               "punti_forza": ["Terminologia precisa"], "da_ripassare": ["Wiggers: punti di apertura e chiusura delle valvole"],
                                               "esposizione": ["Parti dagli assi quando descrivi un grafico"], "domande_ripasso": ["Quando si chiude la mitrale?"]}, ensure_ascii=False)
    if "Spiega allo studente" in text:
        g = "[[G1]]\n" if "[G1]" in text else ""
        return ("Il ciclo cardiaco si divide in sistole e diastole.\n\n" + g +
                "Nel grafico, l'asse orizzontale è il tempo e quello verticale la pressione.\n- Contrazione isovolumetrica\n- Eiezione\n\nDomanda: quando si apre la valvola aortica?\nDomanda: cosa rappresenta l'incisura dicrota?")
    if "conduce l'esame orale" in system:
        answers = text.count("[Risposta dello studente") + text.count("[Lo studente dice")
        rephrase = text.rstrip().endswith("riformulare la domanda.]\n=== FINE CONVERSAZIONE ===\nScrivi ora la tua prossima risposta come assistente.")
        has_fig = "[G1]" in system
        planned = re.search(r"Domande principali previste: (\d+)", system)
        fine = answers >= max(3, int(planned.group(1)) if planned else 3)
        free = "ARGOMENTO A PIACERE" in system and answers == 0
        say = "Va bene, abbiamo finito. Può andare." if fine else "Domanda 1: mi porti un argomento a piacere." if free \
            else f"Domanda {answers + 1}: guardi questo grafico e mi dica cosa succede." if answers == 0 and has_fig else f"Domanda {answers + 1}: mi parli del ciclo cardiaco."
        valuta = None
        if answers:
            valuta = {"argomento": "A1" if answers % 2 else "A2", "punteggio": 5 if answers == 1 else 8, "corretto": ["Ha citato le fasi"],
                      "mancante": ["Apertura della valvola aortica"], "errori": [], "risposta_modello": "Nel diagramma di Wiggers la valvola aortica si apre quando…",
                      "figura_spiegazione": "G1" if has_fig else None}
        data = {"valuta": valuta, "azione": "apertura" if answers == 0 else "nuova_domanda", "argomento": None if free else "A1", "principale": answers + 1,
                "figura": "G1" if (answers == 0 and has_fig and not free) else None, "fine": fine}
        return f"DOCENTE: {say}\n<<<JSON>>>\n" + json.dumps(data, ensure_ascii=False)
    return "ok"
