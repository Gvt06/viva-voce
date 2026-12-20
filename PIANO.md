# Piano: Viva voce prodotto completo

Obiettivo: uno studente scarica l'app, la apre e in due minuti sta già facendo un'interrogazione orale, senza leggere istruzioni. Semplice ma completa: caricare i materiali, simulazione d'esame a voce, valutazione e correzione delle risposte, grafici, ripasso degli errori, progressi. Niente funzioni inutili, niente menu complicati.

Vincoli (da CLAUDE.md): nessun costo per l'utente; AI tramite il Claude Code dell'utente, Gemini gratuito come riserva; Windows e Mac; solo stdlib + `pymupdf<2` + `python-docx`; frontend senza build; CSP rigida. Non si riscrive ciò che funziona e ha i collaudi: si migliora sopra.

## 1. Com'è oggi (versione 1.2.1)

Cosa c'è già, ed è solido:

- **Materiali**: PDF (testo e grafici ritagliati da soli), immagini, Word, testo incollato, elenco del programma.
- **Analisi AI**: argomenti da una domanda con i punti attesi, descrizione dei grafici, collegamento tra materiali diversi senza doppioni.
- **Interrogazione a voce**: quattro modalità (esame, allenamento, ripasso lacune, domande flash), tre stili di docente, grafici mostrati con la domanda, dettatura con controllo del livello del microfono.
- **Valutazione**: punteggio e correzione a ogni risposta (allenamento), voto in trentesimi con verbale, lacune, punti di forza, consigli di esposizione.
- **Progressi**: padronanza per argomento, ripasso spaziato, storico con andamento dei voti, ripresa di un'interrogazione interrotta.
- **Altro**: spiegazione di un argomento con i grafici, materie condivisibili (`.vivavoce`), collegamento di Claude Code con un clic.

### Il percorso di uno studente alle prime armi (AI già collegata)

1. Home vuota: «Crea la prima materia» con cinque pulsanti. Tre sono materie specifiche (Microbiologia, Anatomia, Fisiologia): chi studia Patologia non sa quale premere.
2. Prima finestra: nome, «come interroga il docente», stile. Tre decisioni prima di aver visto qualcosa.
3. Seconda finestra: caricamento dei file.
4. Attesa dell'analisi di **tutto** il materiale: circa un minuto ogni 28.000 caratteri. Un PDF di 100 pagine può volerci 5-10 minuti, e «Interrogami» resta spento fino alla fine.
5. Pagina della materia con sei pulsanti nella fascia in alto.

Risultato: con un PDF vero i due minuti non si rispettano, per due motivi. I passaggi prima del caricamento sono troppi, e l'analisi blocca tutto fino alla fine.

### Il percorso di uno studente esperto

Trova tutto, ma la pagina della materia mette sullo stesso piano azioni frequenti (Interrogami, Aggiungi materiale) e rare (Esporta, Modifica, Argomenti dal programma). La pagina «Interroga» è completa e chiara.

## 2. Confronto con Astra AI

Astra AI (Astra AI d.o.o., Slovenia) è un tutor generico per scuola e università: foto dell'esercizio e soluzione passo passo, modalità socratica, piano di ripasso verso l'esame, lezioni, quiz, flashcard, esame simulato scritto, calendario e serie di giorni di studio. Iscrizione con account, piano gratuito con un limite giornaliero di domande, abbonamenti a pagamento (circa 10 € a settimana o 120 € l'anno). Le recensioni lamentano soprattutto il prezzo. Nelle fonti lette non c'è una simulazione d'esame orale.

| | Astra AI | Viva voce |
|---|---|---|
| Costo | Gratis con limiti, poi abbonamento | Gratis: usa il piano Claude dell'utente o Gemini gratuito |
| Account | Obbligatorio | Nessuno; dati sul computer |
| Materiale | Foto, file, testo | PDF con grafici ritagliati, immagini, Word, testo |
| Esame orale a voce | No | Sì, con docente, incalzi e voto in trentesimi |
| Grafici all'esame | No | Sì, mostrati con la domanda e descritti all'AI |
| Quiz e flashcard | Sì | Domande flash a voce |
| Piano verso l'esame | Sì | Ripasso spaziato, senza data d'esame |
| Primo avvio | Questionario e iscrizione | Nessuna iscrizione, ma troppi passaggi prima di caricare |

Cosa imparare da Astra: si comincia subito da quello che hai in mano (una foto, un file), e l'app ti dice cosa fare oggi. Cosa non copiare: account, abbonamenti, quiz scritti e funzioni generiche lontane dall'orale.

## 3. Idee e critica

Ogni idea è stata criticata da un agente separato (architetto di ECC), che ha letto il codice, dal punto di vista dello studente: serve davvero? complica l'uso? è fragile? è costosa?

### Tenute

| Idea | Perché serve | Modifiche chieste dalla critica |
|---|---|---|
| **A. Home = zona di trascinamento** | Accorcia di più il primo avvio: dal file all'analisi in un passo | Un solo campo «Nome materia», precompilato dal nome del file. Note e stile in «Modifica». I preset di materie escono dalla home e restano come esempi di note. File misti trascinati insieme vanno in una sola materia. «Importa una materia pronta» resta come link piccolo |
| **B. Interrogazione appena pronta la prima parte** | Oggi un PDF di 100 pagine vuol dire 10 minuti di attesa | Non chiamare `_apply` a ogni parte, perché cancellerebbe i progressi degli argomenti delle parti successive. Due passi: `_apply_part` solo aggiunge o aggiorna, `_finalize` toglie gli orfani solo a fine analisi riuscita. Se l'analisi è annullata o fallisce, gli argomenti già pronti restano e il materiale si può riprendere. Prima parte piccola (circa 8.000 caratteri) per avere i primi argomenti in circa 20 s |
| **C. Prova del microfono** | `dictWatch`/`dictFail` intervengono solo quando lo studente sta già rispondendo | Facoltativa, mai obbligatoria; proposta solo prima della prima interrogazione; riusa il codice del livello e della dettatura |
| **D. Pagina materia con «Altro»** | Sei pulsanti sullo stesso piano confondono chi comincia | `<details>` senza JS: Personalizza, Argomenti dal programma, Modifica, Esporta |
| **E. Via «Interroga» dal menu in alto** | Quattro voci per un solo flusso sono troppe | Verificare prima che ogni opzione resti raggiungibile da «Personalizza» |
| **G. Data dell'esame** | Lo studente pensa in giorni all'esame: «cosa faccio oggi?» | Campo facoltativo; home: argomenti non padroneggiati diviso giorni rimasti; ripasso spaziato limitato al giorno prima dell'esame; date come giorni locali |
| **K. Lacune in home** | Dopo il verbale le lacune si perdono | Non una sezione nuova: una riga sulla scheda della materia, «3 lacune aperte: ripassale», con la modalità esistente |
| **L. Cosa fare dopo** | Chiude il cerchio dopo il primo voto | Una frase nel verbale: «Prossimo ripasso: N argomenti tra X giorni». Il dato c'è già |
| **Ripetere a voce** («Può ripetere?») | All'orale vero si chiede | Riconoscimento locale solo se la risposta intera è breve e coincide: nessuna chiamata all'AI |
| **Argomento a piacere** («Mi porti un argomento») | Abitudine reale degli orali di Medicina | Un'opzione nel prompt e una scelta nella preparazione |

### Scartate

| Idea | Perché |
|---|---|
| **F. Materia di esempio inclusa** | Servirebbero contenuti medici scritti da noi e rivisti da un medico prima di ogni rilascio: senza revisione, un errore in un'app per Medicina fa danni. Per cominciare senza file esiste già «Argomenti dal programma» (incolli l'elenco, schede in circa 30 s), che diventa la seconda strada nella home |
| **H. Esportazione in Anki** | Porta fuori dall'obiettivo (l'orale); il formato `.apkg` è fragile; un TSV sarebbe una seconda app da imparare |
| **I. Quiz scritti e flashcard come Astra** | Diluisce il prodotto, consuma il piano, altri lo fanno già. Le domande flash a voce coprono il ripasso rapido |
| **J. Dettatura integrata (Whisper o audio a Gemini)** | Whisper: centinaia di MB e lento sui portatili, contro il vincolo sulle dipendenze. Gemini: consuma quota e va spesso in sovraccarico. Chrome, Windows + H e la Dettatura del Mac coprono il caso |
| **Pausa troppo lunga segnalata nel verbale** | Poco utile, e fragile: la dettatura introduce ritardi che non dipendono dallo studente |

## 4. Fasi

Ogni fase: realizzazione, collaudi nuovi, `uv run tests/run_all.py`, revisione del codice e della sicurezza con ECC, correzioni, commit e push solo se tutto passa. Le novità escono come versione 1.3.0, così la Release 1.2.1 resta intatta.

| Fase | Contenuto | Stato |
|---|---|---|
| 1 | D + E: pagina materia con «Altro», menu in alto a tre voci, versione 1.3.0 | fatta. La revisione ha aggiunto: Escape e uscita del focus chiudono «Altro»; etichetta «Torna all'interrogazione» nel menu in alto da ogni pagina; nessun ridisegno della materia con «Altro» aperto. Corretto anche un difetto: «Personalizza» dopo «Li scelgo io» lasciava «Inizia» spento |
| 2 | B nel server: analisi che salva parte per parte, annullamento che conserva, ripresa | fatta. `_apply_part` aggiunge o aggiorna per titolo, `_finalize` toglie gli orfani solo a fine analisi riuscita, `?resume=1` riparte da `doneParts`. La revisione ha aggiunto: impronta delle parti (`segKey`, altrimenti si riparte da capo), eliminazione del materiale che ferma l'analisi senza lasciare orfani, scritture sotto il lock dello store, titoli ripetuti che uniscono i punti. Resta come prima: se una rianalisi rinomina un argomento, quello vecchio sparisce con i suoi progressi |
| 3 | B nell'interfaccia: «Interrogami sui primi N» durante l'analisi, prima parte piccola | fatta. Gli argomenti compaiono a ogni parte finita, la riga del materiale ha «Interrogami già» e «Ferma», i materiali interrotti hanno «Riprendi l'analisi». La revisione ha aggiunto: durante l'analisi si ricaricano solo i dati (non l'interrogazione né le impostazioni), niente doppie analisi con due clic, il polling si arrende dopo 10 errori, il focus resta sul pulsante a ogni ridisegno |
| 4 | A: home con zona di trascinamento e programma incollato, nome automatico | fatta. Home vuota: «Trascina qui slide e sbobine», «Non ho i file: scrivo gli argomenti», «Importa una materia pronta». Un solo campo per il nome (proposto dal file), poi caricamento e analisi da soli. Nuova materia: solo il nome, note e stile facoltativi. La revisione ha aggiunto: file lasciati cadere fuori dalla zona fermati (il browser non apre il PDF al posto dell'app), niente materia vuota se nessun file si legge, finestra che non si chiude durante il caricamento, nome che tiene i propri numeri («Anatomia 2»). Corretto anche un difetto vecchio: un PDF danneggiato lasciava la richiesta senza risposta |
| 5 | C + L + ripetere a voce | fatta. Prima della prima interrogazione: «Proviamo il microfono» (facoltativa, livello e testo dettato per 8 s, consigli se non sente o non scrive). Verbale: «Prossimo ripasso: N argomenti tra X giorni», solo nel verbale appena scritto. «Può ripetere?», «come scusi?», «non ho capito» detti come risposta intera: rilettura o riformulazione senza valutare la risposta. La revisione ha aggiunto: nessun microfono lasciato aperto (doppio clic, chiusura durante il permesso), Escape annulla e ripropone la prova, più varianti parlate |
| 6 | K + G: lacune in home, data dell'esame | fatta. Data dell'esame facoltativa nella materia; scheda in home: «Esame tra N giorni: M argomenti al giorno» e «N argomenti con lacune aperte: ripassali» con un clic. Il ripasso spaziato non va oltre il giorno prima dell'esame, anche per le date già fissate. La revisione ha aggiunto: date impossibili o passate rifiutate, esame domani o oggi gestito. La data non entra nei pacchetti `.vivavoce` (dato personale) |
| 7 | Argomento a piacere | fatta. In modalità esame la preparazione ha «Prima domanda: la sceglie il docente / argomento a piacere». Il docente apre chiedendo un argomento a piacere; se non è nell'elenco lo valuta come A0, e il verbale ne tiene conto nel voto |

Dopo la fase 4 va fatta a mano la prova cronometrata dei due minuti su un PC Windows vero.
