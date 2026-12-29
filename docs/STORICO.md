# Storico di Viva voce

Qui c'è tutto quello che non serve più tutti i giorni: le versioni passate, le idee tenute e scartate, le verifiche fatte. Le regole valide sono in `CLAUDE.md`; il lavoro in corso in `PIANO.md`.

## Versione 1.8.1 (29 dicembre 2026, da pubblicare)

- Pagine Privacy e Condizioni d'uso. Chi gestisce il sito, l'indirizzo e la data stanno solo in `vv/nome.py`: finché ne manca uno il sito e la Release non si pubblicano.
- Le stesse pagine si aprono dal programma, senza internet: «Aiuto» e «I tuoi dati». Quando cambia la loro versione, l'app lo dice una volta con una riga.
- «Il docente è un'AI e può sbagliare.» accanto a ogni pulsante da cui parte un'interrogazione; «Docente AI» durante; «Voto dato da un'AI: è indicativo.» nel verbale; «Scritta da un'AI.» nella spiegazione. Lo dicono anche il verbale copiato, la materia esportata (`generatoConAI` in `pacchetto.json`: 1.5.0, 1.6.1, 1.7.0 e 1.8.0 la aprono come prima) e le voci d'esempio (etichetta ID3, suono identico).
- Che cosa si può caricare, dove si carica; l'età, dove si collega l'AI; a chi mandare una segnalazione.
- Confronto con Astra AI: solo costo e voce, con la fonte ufficiale letta il 29 dicembre. Tolte le recensioni singole.
- `tests/test_privacy.py`: se il codice contatta un servizio che la Privacy non nomina, il collaudo si ferma.

## Versione 1.8.0 (pubblicata il 29 dicembre 2026)

- Il nome mostrato sta solo in `vv/nome.py`: pagina, testi, installatori, Release. Cartella dei dati, pacchetti, nome del programma e codici degli installatori non lo seguono: se cambia, l'aggiornamento si installa sopra e materie e progressi restano (`test_nome.py` prova con un nome diverso).
- «Segnala un problema», nel menu e accanto agli errori (`vv/segnala.py`). Tutto il testo si vede prima, poi «Copia» o «Salva file». Collaudato con chiavi finte di ogni AI, percorsi di Windows e Mac, cognomi nelle cartelle ed e-mail dell'account.
- Avviso di versione nuova (`vv/novita.py`): una volta al giorno, una riga con cosa cambia, «Scarica» e «Più tardi». Mai durante un'interrogazione, si spegne nelle Impostazioni, non installa.
- Gemini gratuito non si propone più: [condizioni di Google](https://ai.google.dev/gemini-api/terms) in vigore dal 23 marzo 2026, «You may use only Paid Services when making API Clients available to users in the European Economic Area, Switzerland, or the United Kingdom». Chi l'aveva collegato continua a usarlo. Corretta la frase sui testi: in Europa Google non li usa per migliorare i suoi prodotti neanche con la chiave gratuita.
- Un errore di rete dice solo «controlla la connessione»: il dettaglio tecnico sta nel registro.
- Ogni richiesta alla pagina passa da `_answer`: prima un errore inatteso in alcuni punti chiudeva il collegamento senza risposta.
- Revisione ECC di codice e sicurezza: niente di grave; corretti sette difetti piccoli, ognuno con il suo collaudo.

### Il sito e la pagina di ingresso (28 dicembre 2026, pronti e non ancora online)

- Lo stesso codice dell'app gira nel browser, da telefono e PC, senza installare e senza un nostro server (`sito/`). Scelto dopo un prototipo: Python nel browser legge testo, grafici e lezioni identici al PC; con pdf.js si sarebbe dovuto riscrivere mezzo programma. Numeri e scelte in `PIANO.md`, T2.
- «Salva una copia» e «Carica una copia» (`vv/copia.py`), nel sito e nel programma: materie, progressi e verbali passano da uno all'altro, senza chiavi. Caricarla aggiunge e non toglie.
- Solo nel sito: voce naturale da scaricare, risposta registrata e trascritta quando la dettatura tace, ripresa di letture e analisi, una scheda per volta, apertura senza rete.
- Pagina di ingresso per il QR (`sito/ingresso/`): «Prova una domanda» senza account e senza AI, download dell'ultima versione, confronto con Astra AI con fonti e date, privacy e licenze. Passi per metterla online in `PIANO.md`, T3.
- Nel programma: se una richiesta viene rifiutata, quello che resta del file inviato si legge e si butta. Prima poteva sporcare la richiesta dopo, o far perdere il messaggio «File troppo grande».
- Un'analisi interrotta dalla rete riprende da sola anche sul PC. Quando un'analisi finisce o si ferma, accanto al file non compare più per un attimo la frase sbagliata.
- «Usa un'AI gratuita»: la sezione non si riapre più da sola se chiudi la finestra mentre le AI rispondono.
- Un'AI scelta a mano resta scelta anche se una domanda di prima, ancora in viaggio, scade dopo: in quel caso rispondeva un'altra.
- Sito: se alla prima visita un file si perde, l'uso senza rete si prepara lo stesso poco dopo, da solo. L'avviso dello spazio finito resta finché un salvataggio non riesce.
- Sito, spazio del browser finito davvero: lo dice subito, si riapre con le materie, lascia salvare una copia ed eliminare per fare spazio. Prima restava fermo, e dopo una ricarica non si apriva più.
- Sito, prima apertura con poca rete: se si perde un file riprova da solo, e il messaggio finale parla della connessione, non della memoria.
- Il programma si apre, e «Continue with ChatGPT» parte, senza chiedere niente alla rete: su certi Mac la risposta arrivava dopo 36 secondi, e l'app sembrava ferma.
- Verbale: nel timbro la fascia di voto era fuori centro (dalla 1.5.0), perché prendeva i margini delle fasce colorate della pagina.
- In app e sito: tendine e data dell'esame disegnate da noi (Safari sul Mac ignora altezza e margini), collegamenti nel viola dell'app, testo d'esempio più leggibile.
- Accessibilità, in app e sito: titolo della pagina durante l'interrogazione, nomi dei pulsanti uguali a quello che c'è scritto, verde più scuro. Controllato con axe su tutte le schermate, chiare e scure.

### Tutto più semplice (28 dicembre 2026)

Richiesta di Gaetano, dopo aver provato il sito come uno studente che arriva dal QR: si bloccava e spaventava. Regole, numeri prima e dopo e scelte in `PIANO.md`; le regole valgono sempre e stanno anche in `CLAUDE.md`, «Semplicità».

- «Collega OpenRouter» si collega davvero, provato con l'account vero: il loro sito toglie i parametri che mettiamo nell'indirizzo di ritorno. Se non riesce dice perché, con «Riprova» e «Incolla una chiave».
- Modelli gratuiti pieni: la scelta compare lì dove ci si è fermati (aspettare, oppure anche i modelli che possono usare i testi). Groq è facoltativa, in «Altre AI».
- Dal sito vuoto alla prima domanda in quattro tocchi, senza Impostazioni e senza «Non è andata». Il file caricato aspetta l'AI, e appena c'è le domande si preparano da sole.
- Ogni schermata ha una cosa da fare e un solo pulsante corallo. Menu, «Altro», e righe che si aprono: niente è sparito. «Scegli le domande» parte da 4 domande e non da 14.
- Le parole «argomento» e «sottoargomento» sono diventate «capitolo» e «argomento». I dati salvati sono gli stessi.
- Trovato con un clic vero, e non dai collaudi: dopo aver scelto il file la pagina restava ferma, perché il cursore restava sul campo del file.
- Le schermate sono misurate (`tests/e2e_misure.py`): se una ricresce il collaudo lo dice.
- Provato da chi non conosce il progetto e vede solo le schermate, sul telefono e sul PC, finché è arrivato in fondo da solo. Che cosa lo faceva esitare e com'è adesso: `PIANO.md`, «Tappa 3, com'è andata».
- Quello che aspetta il suo turno (file ed elenchi di materie diverse) si può annullare, fermare e riprendere senza perderlo: `tests/e2e_coda.py`.
- L'orologio dell'interrogazione conta solo il tempo passato lì: chi esce e torna, anche il giorno dopo, ritrova i minuti veri nel verbale.
- «Interrogami su questa», con una domanda d'esame sola, è un allenamento: con una risposta il voto non ci sarebbe.
- Se la domanda del docente arriva mentre è aperto il Menu o una finestra, restano aperti e il cursore non si sposta.
- Quello che si salva mentre la pagina rilegge i dati resta sullo schermo: se intanto è partito un salvataggio, la lettura si rifà.
- Una copia con un'interrogazione a metà danneggiata si rifiuta prima di scrivere qualunque cosa (`HALF` in `vv/copia.py`).

### Revisione di sicurezza di tutto il progetto (29 dicembre 2026)

Richiesta di Gaetano: programma, file, AI, sito, scaricamenti, GitHub e privacy. Chi potrebbe fare danni e come, e che cosa lo ferma: `PIANO.md`, «Tappa 4».

- La finestra del programma si apre con un codice che dura pochi secondi; un secondo avvio riconosce solo il proprio programma.
- File, pacchetti e copie si leggono con le stesse regole e gli stessi limiti. Un pacchetto o una copia entra tutto o niente.
- Appunti, schede e risposte arrivano all'AI come materiale. Il voto finale segue i punteggi delle risposte, comunque l'AI li scriva; quelli che mancano non contano come zero.
- Nei Word si legge anche il testo aggiunto o spostato con le revisioni, quello nei riquadri e nei campi: prima mancava, senza avviso. La lettura è un passaggio solo, più veloce con i documenti lunghi. Provata su 400 Word a caso: stesso testo di prima, tranne un salto di pagina dentro un paragrafo, che ora va a capo.
- Un Word si misura per elementi e caratteri: quattrocento pagine si leggono anche se una conversione da PDF ha messo ogni parola in un pezzo suo.
- Sito: «Cancella tutto» in «I tuoi dati», per chi usa un computer non suo.
- La voce di Sara e Nicola è la stessa, presa da indirizzi che non cambiano contenuto (395 MB invece di 375): stessi modello e voci, stessi dati di pronuncia dell'italiano, controllati file per file.
- Installatori con Python 3.14 (prima 3.12) e librerie a impronta fissa. Le azioni di GitHub sono fissate a un commit.
- La pagina Privacy e l'app dicono chi trascrive la voce, da dove si scarica e che cosa resta.

## Versione 1.7.0 (25 dicembre 2026)

Richiesta di Gaetano: tanti PDF, o uno molto grosso, per ogni materia, senza un elenco infinito da scorrere.

- Vista «Per lezione», nella materia e in «Scegli le domande», accanto a quella «Per argomento». È la prima scelta se ci sono almeno due sezioni; ogni materia ricorda la sua (`view`).
  - Una sezione è una lezione, oppure il file intero. Sempre due livelli, in ordine naturale; i file vanno in fila per il numero della loro prima lezione. In fondo «Lezione non riconosciuta» e «Dal programma».
  - Con tante schede le sezioni partono chiuse: nome, quante schede, padronanza, quante da ripassare. «Apri tutte / Chiudi tutte», ricerca, «Interrogami su questa lezione», «Una per lezione».
  - Aprendo, chiudendo o durante un'analisi la pagina non salta: si riscrivono solo i pezzi cambiati (`fill`) e resta fermo quello che si guarda (`steady`).
  - Con più di quattro file l'elenco «Materiale» si raccoglie in una riga.
- Lezioni dentro un file (`vv/lezioni.py`), trovate sul computer e senza AI: segnalibri, titoli, intestazioni che cambiano numero, date. Indice, citazioni, data di stampa, date di studi, casi clinici e appelli d'esame non contano. I titoli scritti in modo insolito valgono solo con i numeri in fila (`_in_a_row`). Nel dubbio il file non si divide.
  - Dopo il caricamento una riga: «Ho trovato 12 lezioni», con «Controlla». Lì si rinomina, si unisce, si divide a una pagina o si sceglie «Non dividere». Le correzioni restano dopo «Rianalizza».
- La lezione di una scheda viene dalle fonti dei suoi punti. Le materie già caricate si dividono da sole, senza rianalizzare e senza AI: progressi, lacune, domande collegate e argomenti spostati a mano non cambiano.
- L'analisi taglia al confine tra le lezioni quando conviene, con al massimo un quarto di richieste in più. Un'analisi interrotta con la 1.6.1 riprende con i tagli di allora.
- Pacchetto `.vivavoce`: le lezioni viaggiano in campi facoltativi. La 1.6.1 vera apre un pacchetto nuovo, e i pacchetti vecchi si aprono come prima.
- Revisione ECC di motore, interfaccia e sicurezza: undici difetti corretti, ognuno con il suo collaudo (elenco in `PIANO.md`, parte M). I più seri: un nome di file strano, anche dentro un pacchetto di un amico, impediva di aprire i dati; testi fatti apposta bloccavano l'app per minuti.
- Word: il testo segue l'ordine del documento (`read_docx`). Prima le tabelle finivano tutte in fondo, e le loro schede nell'ultima lezione; i Word già caricati si rileggono una volta alla prima apertura. I titoli dei Word si leggono quattro volte più in fretta (`_docx_marks`).
- A finestra stretta il menu «Altro» della materia resta tutto dentro: dalla 1.3.0 usciva dal bordo destro e le voci si tagliavano.
- Con un salvataggio lento il cursore di chi è già passato ad altro resta dov'è (`realRelink`); in «Controlla», mentre due lezioni si uniscono o si dividono, l'elenco aspetta e un nome appena scritto non si perde (`lessonOp`).
- Collaudi nuovi: `test_lezioni.py`, `e2e_lezioni.py` (600 pagine, 25 lezioni, 400 schede), `e2e_tanti_file.py` (venti file, correzioni, Word, materia della 1.6.1, pacchetto). Suite completa: 30 su 30 sul PC e verde su GitHub su Windows, Mac e Linux (run 51850678458). Solo AI finte: resta da provare con i PDF veri di un corso.

## Versione 1.6.1 (25 dicembre 2026)

- OpenRouter, «Più modelli gratuiti» (`openrouterMore`): un interruttore nella sua scheda, spento all'inizio, con la riga «alcuni fornitori possono conservare i testi o usarli per addestrare l'AI».
  - Spento non cambia niente: `data_collection: deny`. Acceso diventa `allow` e il terzo posto di ogni richiesta è di un Nemotron di Nvidia: se gli altri sono pieni risponde lui, senza un secondo giro. L'ordine degli altri modelli non cambia.
  - Se l'account su OpenRouter vieta quei modelli (`GET /key`, `data_policy.free_model_training_disabled`) la scheda lo dice, con il link alla pagina Privacy e «Ricontrolla».
  - Se la scelta non si salva, la pagina mostra quella ancora valida. «Scollega» la riporta su spento.
- Corretta la frase sulla privacy di OpenRouter. La 1.6.0 diceva «solo fornitori che non conservano i testi», ma il filtro `deny` esclude solo chi si addestra: Google, per i modelli Gemma, conserva i testi 55 giorni (`retentionDays` nella pagina pubblica del modello, 25 dicembre 2026). Con il filtro rispondono solo Gemma (Google) e GLM (Decart, che non li conserva); Nemotron, Intellect e Particle gratuiti si addestrano. Nessuno dei gratuiti può pubblicarli (`canPublish`).
- Impostazioni: un messaggio d'errore non sparisce più quando la finestra si ridisegna da sola (`rerender`).
- Prove vere con OpenRouter, 10 domande, con una materia inventata: a interruttore acceso, con Gemma e GLM pieni, un'interrogazione fino al verbale. Domande in 2-7 secondi, verbale in 40. L'ultima con il codice definitivo: risposta al primo giro. Il contatore ufficiale segnava 10 richieste dopo almeno 15 fatte nella giornata: quelle rifiutate perché i server sono pieni non consumano il limite.
- Collaudi: nuove parti in `test_formato.py` ed `e2e_gratis.py`. Suite completa: 27 su 27 sul PC e, su GitHub, su Windows, Mac e Linux (run 51804833052). Un rosso casuale di `test_edge` veniva dall'Edge finto: due fili scrivevano insieme nel suo registro e su Windows si coprivano (134 righe rotte su 22.515 in una prova apposta, zero dopo la correzione).

## Versione 1.6.0 (25 dicembre 2026)

- Scelta delle domande:
  - schede raccolte in argomenti (`groups`, li propone l'AI dai soli titoli, si rinominano e si spostano); domande da scegliere per argomento, per sottoargomento, tutte o a mano, con ricerca e «Solo domande d'esame»;
  - le domande principali le decide il programma (`makePlan`, `cfg.plan`), non l'AI: escono tutte, una volta sola, anche sessanta. A ogni battuta l'AI riceve la domanda in corso e la prossima (`nowBlock`) e solo le ultime battute (`winTurns`).
- AI gratuite (`vv/gratuite.py`): se un modello è pieno si passa a un altro con la stessa chiave, poi a un'altra AI; testi divisi o accorciati per Groq; OpenRouter con un clic; «Prova» fa una domanda vera.
- Voci naturali di Microsoft Edge (`vv/edge.py`): Isabella, Diego, Elsa e Giuseppe senza chiavi né account. Su Mac, se Edge manca, l'app ne prepara una copia sua (`vv/edge_mac.py`).
- Mac: certificati HTTPS di sistema nell'app costruita; cartella dei dati chiusa agli altri utenti del computer.
- Corretto dopo la prova di Gaetano (25 dicembre):
  - scelta delle domande: ogni modo spunta tutto da solo, una casella «Tutti» al posto di «Spunta tutto» e «Togli tutto», riquadro con la regola del modo scelto, argomenti con fascia piena ed etichetta, sottoargomenti rientrati su sfondo diverso;
  - OpenRouter mostrava e leggeva il suo ragionamento, o restava muto: ragionamento escluso, si legge solo quello che sta dopo «DOCENTE:», un richiamo se il formato manca, poi il modello o l'AI successiva;
  - ogni attesa ha un tempo massimo e un avviso; se l'AI scelta non risponde continua la prossima pronta, dallo stesso punto, e una riga lo dice;
  - Groq facoltativa, con la pagina della chiave in incognito; limiti gratuiti presi dai siti ufficiali;
  - README e Release: sezione «Arrivi da Astra AI?», con fonti e date.
- Revisione finale di codice e sicurezza: nessun difetto grave, sette corretti (elenco in `PIANO.md`, parte G).
- Verificato: suite completa su Windows; voce di Edge vera sentita sul PC di Gaetano, poi anche nelle interrogazioni («la voce va bene»); copia di Edge preparata e usata su un Mac di GitHub, senza che nessuno la ascoltasse.
- Prove vere con OpenRouter (15 richieste, 25 dicembre): con il filtro sulla privacy tutti i modelli gratuiti erano pieni in tre momenti diversi; dopo circa 6 secondi l'app è passata a Claude e l'interrogazione è andata avanti. Senza filtro, una sola prova: Nemotron ha risposto nel formato giusto dopo 20 secondi. Idea scartata: togliere il filtro a tutti per avere più modelli, perché i testi dello studente potrebbero essere conservati (dalla 1.6.1 lo sceglie lo studente).
- Prova generale su GitHub riuscita con Windows, Mac e Linux e con i due installatori (25 dicembre, commit 1b9d676).
- Da provare a mano: una risposta vera di OpenRouter quando non è pieno, l'accesso a Groq, «Prova tutte le AI», voce su un Mac con le casse.
- Collaudi nuovi: `test_formato.py`, `e2e_cambio.py`, `test_rotazione.py`, `test_edge.py`, `test_edge_mac.py`, `e2e_scelta.py`, `e2e_gratis.py`, `e2e_edge.py`; con Edge vero, fuori dalla suite, `edge_vero.py`.

## Versione 1.5.4 (23 dicembre 2026)

Corretta dopo aver simulato un semestre intero: domande d'esame all'inizio, lezioni una alla volta, azioni in ordine sparso.

- Domande e lezioni:
  - le domande si ricollegano da sole a ogni lezione, anche se intanto si guarda un'altra pagina, dopo un'importazione e quando si collega un'AI (`realSyncAll`);
  - il confronto riguarda solo gli argomenti nuovi o cambiati (`realSeen`): con 300 argomenti e 200 domande si passa da 1,75 milioni di caratteri a meno di 10.000 per lezione;
  - «Non c'entra» esclude quell'argomento, non la domanda; i collegamenti fatti a mano restano dopo «Rianalizza», una correzione di battitura e la condivisione della materia.
- Lezioni:
  - una lezione che riprende un argomento lo arricchisce (`extra`), «Rianalizza» ed «Elimina» non toccano quello che hanno portato le altre;
  - un argomento già studiato torna da ripassare, con i punti nuovi segnati (`newPoints`);
  - coda di analisi, analisi seguita anche dopo aver ricaricato la pagina, stesso file rifiutato.
- Interrogazione: domande vere divise tra gli argomenti scelti; «già fatta» solo se il docente l'ha fatta davvero (`vera`); avviso prima di sostituirne una a metà.
- Esame passato: ripassi in pausa e data modificabile; spostando la data i ripassi si ricalcolano.
- Salvataggi: solo i campi cambiati (`patch`), così due finestre non si cancellano i dati; conferma prima di perdere modifiche o domande lette.
- Legenda su più righe non più attaccata all'ultima domanda.
- Collaudi: `test_sequenze.py`, `e2e_sequenze.py`.

## Versione 1.5.3 (23 dicembre 2026)

- Impostazioni: la prova del microfono si salva subito; alla chiusura della pagina le impostazioni in sospeso partono con `keepalive` (`flushSettings`). Era la causa dei fallimenti di `e2e_collegate`: la prova ricompariva e il collaudo rileggeva il prompt del primo esame. Tolte le attese di 8bce064 e 587ddcc.
- PDF vero dell'appello letto senza AI:
  - `_numbered` conta come coperte anche le righe di testo sotto un numero da solo;
  - legature: «ﬁ» e «ﬂ» in lettere normali; riparate anche «eucario/-procario/», «Zigomice/(?)», «(micoba:erio)»; «iden/ficazione» e «intes/nali» solo se il difetto è provato nel file, segnate «da ricontrollare»;
  - la legenda va tra le scartate, «(epidermidis)» da sola si unisce alla voce sopra; i doppioni li toglie già il server («c'è già»).
- Server: porta esclusiva su Windows (`_Server`). Con SO_REUSEADDR due programmi aprivano la stessa porta e si dividevano le richieste. Era l'«errore diverso» di `e2e_domande` (1 su 6): due suite in parallelo sulla porta 8824, risposta «Richiesta non autorizzata».

## Versione 1.5.2 (23 dicembre 2026)

- Lettura delle domande:
  - elenchi numerati di argomenti senza AI, anche di una parola, con «x» e «(?)»;
  - legature rotte riparate solo con una prova certa («An/bio/ci», «Meningi/»), barre vere intatte;
  - mai scarti in silenzio: lette, tenute e scartate, con «Recupera».
- Interfaccia: «Domande d'esame» nell'intestazione, finestra con tre modi, sezione compatta sopra gli argomenti.
- Barra di caricamento condivisa con passi, percentuale vera e «Annulla» che ferma davvero.
- Avvisi:
  - errori in una finestra al centro o dentro quella aperta, conferme fisse in basso;
  - file Google privato con due strade.
- Domande collegate agli argomenti dall'AI (`realLinks`), correggibili; in Esame e Allenamento tutte le pertinenti, prima le mai fatte.
- Collaudi: `REAL_PDF` in `test_domande.py`, `e2e_collegate.py`, Google finto lento e annullato.
- Una volta su sei `e2e_domande` ha mostrato un errore diverso al posto di quello del file privato: spiegato e corretto nella 1.5.3.

## Stato delle versioni (da CLAUDE.md, 23 dicembre 2026)


**Versione 1.5.1** (vedi `PIANO.md`, parte «Versione 1.5.1»):
- ChatGPT con un account gratuito: OpenAI risponde `invalid_grant`. Il programma conserva il `client_id`, spiega che serve Plus o Pro e propone un'AI gratuita. Il codice esce dalla barra dell'indirizzo con un 303 verso `/auth/fatto`.
- Domande vere da file e da link Google con anteprima (`vv/domande.py`). Gemini usa la chiave gratuita di AI Studio, non l'abbonamento.

**Da provare a mano sulla 1.5.1**: l'accesso con un account ChatGPT gratuito vero (messaggio, poi un secondo tentativo con Plus); un elenco vero di domande in Word, Excel, PDF e una foto; un link vero di Google Documenti e Fogli, condiviso e privato.


**Versione 1.5.0** (vedi `PIANO.md`, parte «Versione 1.5.0», con le regole di Anthropic e OpenAI lette e i link):
- Claude chiede «piano o chiave» se nel computer c'è una chiave API; licenza AGPL-3.0 (`LICENSE`, `LICENZE-TERZE.md`); i grafici escono dall'esportazione solo se scelti.
- ChatGPT con «Sign in with ChatGPT» (`vv/chatgpt.py`) al posto di Codex. Primo avvio: ChatGPT, Claude, «Non ho abbonamenti»; le altre in «Altre AI».
- Interrogazione a voce: microfono grande, «Scrivi invece». Voto come fascia (`graded`, `bandOf`) solo in Esame con almeno 4 risposte.
- Fonti dei punti: l'argomento ha `sources` {testo del punto: {material, page, quote, found}}, controllate da `_source` in `vv/server.py`. «Non sono d'accordo»: `report2` nella sessione, una volta sola.
- Domande vere: `real` nella materia (al massimo 200), nel pacchetto come `materia.domande_vere`; nel prompt al massimo metà delle domande principali (`realBlock`).
- Icone nei colori Vivace, disegnate da `packaging/icone.py` (`uv run --with pillow packaging/icone.py`).

**Da provare a mano sulla 1.5.0**: l'accesso vero con ChatGPT Plus (Windows e Mac) e un'interrogazione; un'analisi vera di slide per vedere quante fonti l'AI azzecca, anche con Gemini; il microfono grande con Chrome vero; le icone nuove nell'installatore e nel Dock.


**Versione 1.4.2** (vedi `PIANO.md`, parte «Versione 1.4.2»): la voce si ferma uscendo dal punto in cui è partita (`V.own`, `stopVoice` in `go`, `closeModal`, `openModal`, `pagehide`); «Pausa», «Riprendi» e «Ferma» ovunque si ascolta (`vctl`, `pauseVoice`, `resumeVoice`). Collaudo `tests/e2e_stop.py` con le tre voci. **Da provare a mano**: pausa e ripresa con Chrome vero, Isabella e Sara vere.

**Versione 1.4.1** (vedi `PIANO.md`, parte «Versione 1.4.1»):
- Scelta dell'AI in vista nelle Impostazioni («AI in uso»), con lo stato di ognuna.
- Voce naturale Azure (Isabella predefinita, Diego) con la chiave dello studente e procedura guidata «Attiva la voce naturale»; caratteri gratuiti del mese nelle Impostazioni; ripiego frase per frase su Sara/Nicola e poi sul browser. Kokoro non si scarica più da sola.
- Palcoscenico dell'interrogazione (cerchio che segue la voce, stato in grande), microinterazioni, scheletri di caricamento. Tempi invariati (`tests/misura_tempi.py`).
- I collaudi importano `tests/isola.py` per non usare mai un Codex vero.

**Da provare a mano sulla 1.4.1**: la procedura guidata con un account Azure vero (Azure for Students, risorsa Free F0, chiave e regione), Isabella e Diego in un'interrogazione vera, il ripiego staccando internet a metà, il palcoscenico con il microfono vero, il tutto su Windows e su Mac.

**Versione 1.4.0** (vedi `PIANO.md`, parte «Versione 1.4.0»):
- AI gratuite con ripiego (Gemini, Groq, OpenRouter), ChatGPT con Codex sperimentale, schermata «Quale AI hai già?».
- Voce offline del docente (Kokoro: Sara predefinita, Nicola), scaricata da sola alla prima interrogazione, con anteprima nelle Impostazioni. Se il computer è troppo lento o la voce non risponde, parla quella del browser.
- Grafica «Vivace» (corallo e viola, Bricolage Grotesque in `web/font/`), giorni di studio in home, docente che parla in modo più naturale.
- Collaudi nuovi: `tests/test_free.py`, `tests/test_voce.py` e `tests/e2e_voce.py`, con finti (`fake_openai.py`, `fake_codex/`, `fake_voce.py`). Nei collaudi `VIVAVOCE_VOCE_BASE` punta a un indirizzo locale morto, così non si scarica nulla.

**Da provare a mano sulla 1.4.0**: la voce vera su Mac (librerie `.dylib` con `ctypes`), il download vero della voce dall'app installata su Windows, l'ascolto di Sara e Nicola in un'interrogazione vera.


**Versione 1.3.0**: le 7 fasi di `PIANO.md` sono fatte e pubblicate (obiettivo: dall'installazione all'interrogazione in due minuti). Lì ci sono le idee tenute e scartate, con il motivo, e lo stato di ogni fase. Leggilo prima di continuare. In breve:
- Home vuota con una zona di trascinamento: il nome della materia viene dal file, poi caricamento e analisi partono da soli. «Non ho i file: scrivo gli argomenti» per il programma.
- L'analisi salva parte per parte (`_apply_part`, `_finalize`, ripresa con `segKey`): ci si interroga mentre continua.
- Pagina della materia con due pulsanti e «Altro»; «Interroga» tolto dal menu in alto.
- Prova del microfono prima della prima interrogazione; «Può ripetere?» riconosciuto senza AI; «Prossimo ripasso» nel verbale.
- Data dell'esame facoltativa (`exam` nella materia, non esportata): ripassi fino al giorno prima, argomenti al giorno in home; lacune aperte sulla scheda.
- Argomento a piacere in modalità esame.

**Da provare a mano sulla 1.3.0**: la prova cronometrata dei due minuti su un PC Windows vero (dal Setup all'interrogazione), il trascinamento dei file nella home, la prova del microfono in Chrome.

**Versione 1.2.1**
- Pubblicate su GitHub (Releases): `Viva.voce.Setup.exe`, `Viva.voce.Mac.Apple.Silicon.dmg` e `Viva.voce.Mac.Intel.dmg`.
- Con `macos-latest` GitHub non trovava un server Mac e annullava il job `collaudo-mac` dopo 15 minuti. Dal 20 dicembre 2026 `collaudo-mac` e `mac` usano `macos-15`. Dal 23 dicembre 2026 il rilancio è automatico (`rilancia.yml`); se dopo 3 tentativi manca ancora un `.dmg`, usa «Re-run failed jobs».

**Verificato da GitHub**
- Collaudi su Windows, Mac e Linux.
- Eseguibili veri: avvio, grafici da PDF, chiusura.
- Installazione, avvio e disinstallazione del Setup su Windows.

**Verificato su un PC Windows vero**
- Installazione e interfaccia.
- Gemini gratuito risponde, ma spesso dà errori di sovraccarico: meglio Claude Code.
- La dettatura di Edge non trascriveva: dalla 1.2.1 si apre Chrome, e compare un avviso con il livello del microfono.

**Ancora da provare su Windows**
- «Collega Claude Code»: installazione, e finestra `claude auth login` aperta con `os.startfile`.
- Interrogazione con Haiku e analisi con Sonnet tramite Claude Code.
- Dettatura in Chrome.
- Chiusura automatica.
- Aggiornamento sopra la versione installata.

**Ancora da provare su un Mac**
- «Apri comunque».
- Il lanciatore `--server`.
- Safari o Chrome.
- Il microfono.

**Prossimi lavori proposti**
- Revisione di sicurezza: server locale e token, importazione dei `.vivavoce`, comandi eseguiti, CSP.
- Dettatura integrata, indipendente dal browser.
- OCR.
- Esportazione in Anki.

## Prossimi passi proposti allora


- **CardioFisio**: già convertito in materia pronta con `strumenti/cardiofisio/` (vedi il LEGGIMI). Se CardioFisio cambia, rigenera il pacchetto con quegli script.
- **Dettatura integrata**, indipendente dal browser: Whisper locale, oppure Gemini con l'audio per chi usa Gemini.
- **OCR** per i PDF scansionati.
- **Esportazione in Anki** delle domande e delle lacune.


---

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

---

# Versione 1.4.0

Obiettivo: più AI gratuite pronte all'uso, collegamento con un clic delle AI che lo studente ha già, una voce del docente naturale e offline, una grafica nuova. Sempre senza costi e con la prima domanda in due minuti.

## A. Verifica (21 dicembre 2026, solo fonti ufficiali)

| Cosa | Cosa dicono le fonti ufficiali | Decisione |
|---|---|---|
| **Codex CLI con account ChatGPT** | Codex è incluso nei piani ChatGPT, anche Free e Go, con limiti diversi per piano ([OpenAI Help](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)). `codex exec` è la modalità non interattiva ufficiale ([Developer commands](https://developers.openai.com/codex/developer-commands)). Login con «Sign in with ChatGPT» o `codex login --device-auth`; `codex login status` dice se si è collegati; le credenziali restano in `~/.codex/auth.json` ([Authentication](https://developers.openai.com/codex/auth)). Installer ufficiale: `irm https://chatgpt.com/codex/install.ps1 \| iex` su Windows, oppure `npm i -g @openai/codex` ([openai/codex](https://github.com/openai/codex)). Nessun divieto di lanciare il CLI ufficiale da un'altra app; per l'automazione OpenAI consiglia le chiavi API | **Tenuto**, come Claude Code: CLI ufficiale, login dell'utente nel suo terminale, Viva voce non legge `auth.json`. Gli strumenti di `codex exec` non si spengono del tutto: si lancia con `--sandbox read-only` in una cartella vuota |
| **Gemini CLI con account Google** | La documentazione ufficiale ([tos-privacy](https://github.com/google-gemini/gemini-cli/blob/main/docs/resources/tos-privacy.md), [FAQ](https://github.com/google-gemini/gemini-cli/blob/main/docs/resources/faq.md)) dice che usare l'OAuth di Gemini CLI da software di terzi viola i termini e può portare alla sospensione dell'account; ci sono stati blocchi reali ([discussione ufficiale](https://github.com/google-gemini/gemini-cli/discussions/20632)). In modalità non interattiva serve un accesso già fatto o una chiave ([Authentication](https://geminicli.com/docs/get-started/authentication/)) | **Scartato**: lo studente rischierebbe il blocco del suo account Google. La strada supportata è la chiave API gratuita, che Viva voce usa già |
| **Chiave gratuita Gemini** | Livello gratuito con limiti per modello che cambiano spesso ([Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)); nel livello gratuito i testi «sono usati per migliorare i prodotti» Google ([Pricing](https://ai.google.dev/gemini-api/docs/pricing)) | **Tenuto**, con la riga sulla privacy: «Google può usare i testi per addestrare i suoi modelli» |
| **Chiave gratuita Groq** | Piano gratuito con limiti per minuto e per giorno, per organizzazione ([Rate limits](https://console.groq.com/docs/rate-limits)); non conserva i dati delle richieste per default e non addestra sui dati dei clienti ([Your data](https://console.groq.com/docs/your-data), [Trust Center](https://trust.groq.com/faq)). API compatibile con OpenAI | **Tenuto**: veloce, nessun addestramento |
| **Chiave gratuita OpenRouter** | Modelli `:free`: 20 richieste al minuto, 50 al giorno senza crediti (1.000 dopo un acquisto di crediti) ([Limits](https://openrouter.ai/docs/api_reference/limits), [Pricing](https://openrouter.ai/pricing)). OpenRouter non addestra; i fornitori che conservano o addestrano si escludono con le impostazioni di privacy ([FAQ](https://openrouter.ai/docs/faq)) | **Tenuto come ultimo ripiego**: 50 richieste al giorno bastano per un'interrogazione, non per un'analisi lunga. Le richieste chiedono `data_collection: deny`, salvo «Più modelli gratuiti» (1.6.1) |
| **Kokoro (if_sara, im_nicola)** | Modello Kokoro-82M con licenza Apache-2.0 ([hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M)); voci italiane da circa 0,5 MB ciascuna; modello ONNX da circa 90 MB quantizzato. Per l'italiano i fonemi vengono da espeak-ng ([hexgrad/kokoro](https://github.com/hexgrad/kokoro)) | **Candidato**, solo con un motore che includa già espeak-ng (vedi sherpa-onnx) |
| **Piper italiano** | Voce `it_IT-paola-medium` con licenza CC0 ([model card](https://huggingface.co/rhasspy/piper-voices/blob/main/it/it_IT/paola/medium/MODEL_CARD)), circa 60 MB. I binari autonomi ufficiali di Piper sono fermi al 2023 e quello per Mac Apple Silicon è in realtà x86; le versioni nuove escono solo come pacchetti Python ([piper1-gpl #221](https://github.com/OHF-Voice/piper1-gpl/issues/221)) | **Candidato per il confronto**, ma con sherpa-onnx come motore, non con l'eseguibile di Piper |
| **sherpa-onnx** (motore) | Progetto Apache-2.0 con binari precompilati per Windows e macOS (x64 e arm64) che fa girare offline sia Kokoro sia le voci Piper, con espeak-ng incluso ([k2-fsa/sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)) | **Motore scelto** per la voce offline: un solo eseguibile scaricato alla prima interrogazione, nessuna dipendenza Python nuova |
| **Gemini TTS con chiave gratuita** | Modelli TTS in anteprima; il livello gratuito ha pochissime richieste al giorno (segnalate 10, [modello](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash-tts)) | **Scartato come voce premium**: un'interrogazione ha 15–30 battute, la quota finirebbe alla prima |
| **Voci Natural di Microsoft** | Elsa e Cosimo per l'italiano, offline, ma solo nell'Assistente vocale di Windows ([Narrator, appendice A](https://support.microsoft.com/en-us/accessibility/windows/narrator/appendix-a-supported-languages-and-voices)); nessuna via ufficiale per usarle da un'altra app. In Edge le voci «Online (Natural)» arrivano già alla pagina tramite `speechSynthesis` | **Restano come oggi**: se il browser le offre, Viva voce le usa (è la voce attuale, ripiego di tutte le altre). Niente vie non ufficiali |

## Idee della 1.4.0 e critica

Ogni idea è stata criticata da un agente separato (architetto di ECC) che ha letto `vv/ai.py`, `web/app.js` e questo piano.

### Tenute

| Idea | Modifiche chieste dalla critica |
|---|---|
| **B1. Fornitori gratuiti con ripiego automatico** (Gemini, Groq, OpenRouter) | Groq e OpenRouter con una sola classe compatibile OpenAI. Il ripiego scatta solo per limite raggiunto o fornitore non raggiungibile, e solo prima del primo pezzo di testo (dopo, il turno riparte intero dal successivo). Le richieste con immagini saltano chi non le legge. OpenRouter: modelli `:free` letti da `/models`, sempre `data_collection: deny`. Avviso discreto «Continuo con Groq». Va detto che le quote gratuite bastano per interrogare, non per analizzare 100 pagine |
| **B2. «Prendi la chiave gratis» e «Prova collegamento»** | Indirizzi fissi nel codice, non dal client. Chiave mascherata, mai nel registro. La prova fa una sola chiamata leggera |
| **B3. Riga sulla privacy per fornitore** | Con la data della verifica. Per Gemini gratuito anche «non incollare dati di pazienti» |
| **C1. Codex (ChatGPT) con un clic** | Etichetta «sperimentale». Installer ufficiale senza npm (lo studente non ha Node.js). Login nel terminale dell'utente. `codex exec --sandbox read-only --skip-git-repo-check` in una cartella vuota, senza `OPENAI_API_KEY` nell'ambiente. Rischio scritto qui: in sola lettura Codex può comunque leggere i file del computer, e un PDF con istruzioni nascoste potrebbe fargliene riportare uno nella risposta (resta sul computer, la rete è chiusa dalla sandbox) |
| **C3. Schermata unica «Quale AI hai già?»** | Sostituisce la parte AI delle Impostazioni, non si aggiunge. Il rilevamento non fa chiamate AI; la prova parte solo con un clic |
| **C4. Aggiornamento dalla 1.3.0 senza perdite** | Campi nuovi aggiunti, mai rinominati (`geminiKey`, `provider` restano validi). Collaudo con un `dati.json` della 1.3.0 |
| **F1. Voce offline predefinita** | Scaricata alla prima interrogazione con barra di avanzamento, SHA256 verificato. Il download non blocca mai: la prima domanda parte con la voce attuale e la nuova subentra quando è pronta. Motore: sherpa-onnx, che fa girare sia Kokoro sia Piper (la critica scartava Kokoro per onnxruntime ed espeak-ng nativi: sherpa-onnx li ha già dentro). Le voci italiane di Kokoro sono valutate «C» dal progetto: decide l'ascolto delle prove |
| **F3. Docente che parla come una persona** | Il formato `DOCENTE:` / `<<<JSON>>>` non cambia. Collaudo che `sayOf` tolga elenchi e simboli |
| **E1. Grafica nuova** | Animazioni solo CSS che rispettano «riduci movimento». Font woff2 con licenza OFL inclusi, sotto 150 KB. Niente librerie di coriandoli, nessun suono di default. Anelli di padronanza dai dati che ci sono già. La voce animata segue il livello vero con la voce offline, è generica con quella del browser |
| **E2. Giorni di studio** | Gentile: «4 giorni su 7 questa settimana», non una serie che si azzera. Niente messaggi di perdita né notifiche; si può nascondere |

### Scartate

| Idea | Perché |
|---|---|
| **Gemini CLI con account Google** | I termini lo vietano in modo esplicito e ci sono stati blocchi di account: lo studente rischierebbe Gmail e posta dell'università. Nemmeno come «sperimentale» |
| **Gemini TTS come voce premium** | Circa 10 richieste al giorno nel livello gratuito: non basta per una sola interrogazione. E nel livello gratuito i testi servono ad addestrare |
| **Codex via npm** | Richiede Node.js 22, che uno studente non ha |
| **Eseguibile autonomo di Piper** | Fermo al 2023, quello per Mac Apple Silicon è in realtà x86; sherpa-onnx fa girare le stesse voci |

## Fasi della 1.4.0

| Fase | Contenuto | Stato |
|---|---|---|
| A | Verifica sulle fonti ufficiali | fatta (tabella sopra) |
| B + C | AI gratuite con ripiego, Codex sperimentale, schermata «Quale AI hai già?», aggiornamento dalla 1.3.0 | fatta |
| D | Prove della voce in `prove-voce/` | fatta: 5 voci × 3 frasi, vedi `prove-voce/LEGGIMI.txt` |
| E | Prove della grafica in `prove-grafica/` (3 direzioni, chiaro e scuro) | fatta: Aula, Clinica, Vivace, vedi `prove-grafica/LEGGIMI.txt` |
| — | **Stop: lo studente sceglie voce e grafica** | scelte il 22 dicembre 2026: Kokoro con Sara (predefinita) e Nicola, grafica Vivace |
| F | Voce scelta, docente più parlato, grafica scelta ovunque | fatta (vedi sotto) |
| G | Versione 1.4.0 e Release | fatta: `VERSION` 1.4.0, unione in `main` e Release dal workflow |

### Fase B + C: come è andata

Fatto:
- `vv/ai.py`. `OpenAICompat` serve sia Groq sia OpenRouter (solo modelli `:free`, con `data_collection: deny`). `Codex` esegue `codex exec` in sola lettura, in una cartella vuota, con `--ephemeral` e senza `OPENAI_API_KEY`. `Router` prova le AI in ordine (Claude, ChatGPT, Gemini, Groq, OpenRouter) e passa alla successiva solo per limiti, chiavi sbagliate o AI che non rispondono. Il controllo è pigro: la prima pronta risponde senza aspettare le altre.
- Interrogazione: se un'AI si ferma a metà, il server manda l'evento `switch` e la pagina mostra una nota discreta. La domanda ricomincia con la nuova AI.
- Analisi: passa anch'essa dal ripiego. Le AI che non leggono le immagini lavorano sul testo invece di fermarsi. Se un modello gratuito rifiuta il formato JSON (errore 400), si riprova senza.
- Impostazioni: una sola schermata «Quale AI hai già?», con «Con il tuo abbonamento» (Claude, ChatGPT sperimentale) e «Gratis, con una chiave» (Gemini, Groq, OpenRouter). Ogni scheda ha lo stato (✓ Pronto, Da installare, Da collegare), «Prova collegamento», «Prendi la chiave gratis» (pagina ufficiale fissa nel server) e una riga sulla privacy. La scelta manuale sta in una sezione chiusa.
- Home senza AI: tre schede (Claude, ChatGPT, AI gratuite).
- Chiavi: validate (niente a capo, massimo 300 caratteri) e mai rimandate alla pagina, che vede solo le ultime 4 cifre.

Collaudi: `tests/test_free.py`, con i finti `tests/fake_openai.py` e `tests/fake_codex/`. Coprono l'aggiornamento da un `dati.json` della 1.3.0 (materie, progressi, verbali e chiave Gemini intatti), le chiavi, il ripiego Gemini → Groq → OpenRouter, l'errore chiaro quando sono tutte ferme, l'assenza di ripieghi con una scelta precisa, Codex in sola lettura e senza chiave API, e l'analisi con ripiego senza formato JSON. L'e2e controlla la nuova schermata.

Revisioni ECC (codice e sicurezza), correzioni applicate:
- Tolti `claudePath` e `codexPath` dalle impostazioni scrivibili dalla pagina: un client con il token poteva far eseguire un programma qualsiasi.
- `open_terminal` rifiuta percorsi con caratteri speciali e usa `shlex.quote` su Mac e Linux.
- Codex: un thread di guardia applica timeout e «Annulla» anche se il processo resta muto. Le immagini vanno subito dopo `exec`, perché `-i` accetta più valori. `shell_environment_policy.inherit=none`. L'elenco delle opzioni non si memorizza se è vuoto.
- Gli indirizzi di prova (`VIVAVOCE_*_BASE`) valgono solo verso 127.0.0.1 o localhost, così la chiave non parte altrove.

Scartato o rimandato:
- Selettore dei modelli Gemini nell'interfaccia: tolto per semplicità. Un modello già scelto resta valido.
- Chiave sbagliata riconosciuta senza chiamata: oggi una chiave scaduta costa una richiesta fallita prima del ripiego. È accettabile, perché il ripiego è immediato.
- Prompt injection verso Codex: mitigata (sola lettura, cartella vuota, ambiente vuoto, istruzioni di non usare strumenti), ma non eliminata. Per questo Codex resta «sperimentale».

### Fase F: come è andata

Scelte dello studente: voce Kokoro con Sara (predefinita) e Nicola, scelta nelle Impostazioni con l'anteprima; grafica «Vivace».

Misure su un portatile da studente (Intel i3-1115G4, 2 core):
- Kokoro int8 è più lento del parlato (2,2 volte); il modello fp32 è il doppio più veloce (0,7 volte). Si usa l'fp32: 375 MB da scaricare una volta, contro 155.
- Il programma a riga di comando di sherpa-onnx su Windows riceve il testo nella codifica ANSI e lo legge come UTF-8: «perché», «è», «più» perdono gli accenti. Per questo si usa la libreria C di sherpa-onnx con `ctypes` (stdlib): il testo arriva in UTF-8 e il modello resta caricato tra una frase e l'altra («Bene.» in 0,5 s, una frase di 2 s in 1,7 s).
- GitHub interrompe spesso i download lunghi: si scarica con `curl` del sistema, riprendendo da dove si era fermato.

Fatto:
- `vv/voce.py`. Scarica il motore (sherpa-onnx 1.13.8, l'ultima con espeak-ng) e il modello in `~/VivaVoce/voce`, con SHA256 uguale al digest di GitHub. Estrae solo le librerie e i file per l'italiano, saltando i percorsi che escono dalla cartella. La sintesi gira in un processo a parte (`vivavoce.py --voce-worker`), così un blocco della libreria nativa non ferma Viva voce. Una frase di prova misura la velocità del computer: se è troppo lento (più di 1,5 volte il parlato), resta la voce del browser, salvo scelta esplicita.
- Pagina. Alla prima interrogazione la voce si scarica da sola, e intanto parla quella del browser; in alto compare «Preparo la voce del docente: N%». Il docente parla una frase alla volta: la successiva si prepara mentre suona questa. La voce parte appena il testo del docente è completo, mentre l'AI scrive ancora la valutazione. Le barre del docente seguono il volume vero, tranne con «riduci movimento». Se la voce offline non risponde, si continua con quella del browser.
- Docente più parlato: brevi agganci («Bene.», «Mh, non del tutto.»), numeri, unità e sigle scritti come si dicono. `cleanSay` toglie anche i segni di elenco e simboli come frecce e «≈».
- Grafica Vivace ovunque: corallo e viola, bordi spessi e ombre piene, titoli in Bricolage Grotesque (OFL, 44 KB, in `web/font/`). Sul corallo il testo è scuro, e il corallo per il testo è più scuro (`--hot-t`), per il contrasto.
- Giorni di studio in home: «Negli ultimi 7 giorni hai studiato N giorni», con sette quadratini e «Nascondi». Nessuna serie che si azzera, nessuna notifica.

Collaudi: `tests/test_voce.py`, con archivi e motore finti (`tests/fake_voce.py`). Copre il download interrotto e ripreso, lo SHA256 sbagliato, un file irraggiungibile (errore chiaro in circa 15 s), l'annullamento, i percorsi pericolosi negli archivi, il testo accentato intatto, un motore che si blocca e le rotte. `tests/e2e_voce.py` controlla nel browser, con la CSP attiva: Sara predefinita, anteprima di Nicola, WAV decodificato, voce del docente frase per frase, testo letto senza elenchi né simboli, giorni di studio nascondibili. La prova dell'eseguibile (`packaging/smoke_test.py`) controlla che il processo della voce risponda anche nell'app senza console.

Non provato: la voce vera su Mac (librerie `.dylib` caricate con `ctypes`) e il download vero dentro l'app installata. Sono da provare a mano.


# Versione 1.5.1

Sul ramo `lavoro-in-corso`. Su `main` solo quando i due `.dmg` della 1.5.0 sono pubblicati o falliti definitivamente; la 1.5.1 porta con sé la correzione di `crea_dmg.sh` («Resource busy», già nel ramo).

| Parte | Cosa | Stato |
|---|---|---|
| A | ChatGPT: account gratuito rifiutato, client conservato, messaggio chiaro, codice tolto dalla barra | fatta |
| B | Domande vere da file e da link Google, con anteprima | fatta |
| C | Collaudi: OpenAI finto, un file per formato, Google finto, interfaccia | fatta |
| D | Suite completa e pubblicazione | da fare |
| E | Gemini: la chiave gratuita di AI Studio, non l'abbonamento | fatta |

## Piano

**A. ChatGPT** (prova vera con un account gratuito: `invalid_grant` allo scambio del codice; il piano nelle altre app richiede Plus o Pro, help.openai.com/articles/20001542)
1. In `vv/chatgpt.py`, se lo scambio del codice risponde `invalid_grant`, si salva il `client_id` ricevuto (`oaiapp_…`, mai `dynamic_agent_client`) senza token. Il tentativo dopo lo riusa senza `agent_name_hint`, con state, nonce e PKCE nuovi. Lo stato resta «non collegato».
2. Il messaggio è «ChatGPT non ha autorizzato l'uso del tuo piano. Di solito succede con un account gratuito: serve ChatGPT Plus o Pro.» Lo stesso testo vale quando manca il permesso del piano. Nella scheda compare «Usa un'AI gratuita».
3. Prima del clic, accanto a «Continue with ChatGPT», c'è scritto «Serve ChatGPT Plus o Pro». Al primo avvio la prima scelta è quella gratuita; nelle Impostazioni le AI gratuite vengono prima.
4. Il ritorno su 127.0.0.1 risponde con un reindirizzamento 303 a `/auth/fatto`, così il codice sparisce dalla barra dell'indirizzo senza script e la CSP resta `default-src 'none'`.

**B. Domande vere da file** (nuovo `vv/domande.py`; il server non salva né il file né il testo)
1. «Aggiungi da file» (anche trascinando, più file insieme) accetta PDF, .docx, .txt, .md, .csv, .xlsx, PNG e JPG.
   - PDF, Word e testo si leggono con `vv/ingest.py`, in una cartella temporanea che poi si cancella.
   - `.xlsx` si legge con `zipfile` e `xml.etree`. Ci sono limiti su numero di parti, dimensione dichiarata e rapporto di compressione, e si rifiuta qualsiasi `<!DOCTYPE`/`<!ENTITY`.
2. «Incolla un link Google» accetta solo `https://docs.google.com/document/d/<id>` e `/spreadsheets/d/<id>`.
   - L'indirizzo di esportazione lo costruisce il programma: `export?format=txt` per i documenti, `format=xlsx` per i fogli.
   - Ogni reindirizzamento viene controllato: solo `https`, e solo host `docs.google.com` o `*.googleusercontent.com`. Ci sono limiti di tempo e di dimensione, e nessun accesso a Google.
   - Se il file è privato o il link porta altrove: «File > Scarica > Word o Excel, poi trascinalo qui».
3. Per `.doc` e `.xls` compare un messaggio che dice di salvarli come `.docx` o `.xlsx`.
4. Elenco o AI.
   - Se ogni riga è una domanda, il file si legge senza AI.
   - Altrimenti l'AI collegata estrae le domande; il programma tiene solo quelle che ritrova parola per parola nel testo del file (stesso confronto delle fonti).
   - Per le immagini e i PDF scansionati il confronto non è possibile: le domande arrivano segnate «da ricontrollare».
5. Il testo del file va all'AI tra delimitatori, come materiale da leggere. Le istruzioni dicono di ignorare qualsiasi ordine contenuto nel file.
6. Prima di salvare c'è un'anteprima.
   - Mostra caselle, testo modificabile, doppioni (anche con le domande già salvate) già tolti, e il pulsante «Aggiungi N domande».
   - Le domande si aggiungono, non sostituiscono. Se si supera il limite di 200, lo dice prima.
7. Non si conserva il file originale, non diventa materiale e non crea argomenti.
8. I nomi accanto alle domande si tolgono: «Rossi:», «(prof. Bianchi)», «— Mario Rossi», «prof./dott. X». L'AI riceve anche l'istruzione di toglierli.

**C. Collaudi**
- `tests/test_chatgpt.py`: account gratuito (`invalid_grant`), client conservato, secondo tentativo riuscito, codice tolto dalla barra.
- `tests/test_domande.py` prova:
  - un file per formato;
  - l'elenco semplice senza AI;
  - la domanda inventata scartata;
  - doppioni, nomi, file vuoto, file troppo grande, `.doc` e `.xls`;
  - `.xlsx` con zip bomb ed entità;
  - link Google valido, privato, con reindirizzamento fuori da Google, e non Google (con `tests/fake_google.py`).
- `tests/e2e_domande.py`: file scelti e trascinati, anteprima, modifica, «Aggiungi N domande», link Google, screenshot.

**Come è andata**

- **A.** Fatto come da piano.
  - Il finto OpenAI ha la modalità `free` (`invalid_grant`), e `/test/mode` serve ai collaudi nel browser.
  - L'avviso «Usa un'AI gratuita» compare solo se il rifiuto arriva all'accesso, non se arriva più tardi a metà uso (`loginCode`).
- **B.** Fatto con `vv/domande.py` e le rotte `/api/real/file` e `/api/real/google`. Le revisioni ECC (codice e sicurezza) hanno trovato problemi, tutti corretti.
  - Uno zip con dimensioni dichiarate false si leggeva tutto in memoria. Ora ogni parte si legge a pezzi, anche nei `.docx`, prima di passarli a python-docx.
  - Un XML in UTF-16 sfuggiva al controllo sul DOCTYPE: ora si rifiuta.
  - Le stringhe condivise di Excel potevano moltiplicare il testo: ora ci sono limiti per cella e per file.
  - La pulizia dei nomi toglieva termini come «Nodo Senoatriale:» e sigle come «E. coli».
    - Ora un nome si toglie solo con un titolo (Prof., Dott.ssa) o con un nome proprio italiano davanti.
    - Dopo il «?» si toglie solo un'aggiunta tra parentesi, con un trattino e un nome, o una data.
  - Con Groq o OpenRouter le foto finivano a un'AI che non vede le immagini, e le domande erano inventate. Ora si usa solo un'AI che vede le immagini, altrimenti c'è un messaggio chiaro.
  - Abbreviazioni («vs.», «ecc.») e domande andate a capo nei PDF non rompono più l'elenco.
  - Il limite di 200 tiene conto anche delle righe non ancora salvate del riquadro.
- **Limiti noti.**
  - All'AI vanno al massimo 60.000 caratteri del file e 8 pagine scansionate; l'anteprima lo dice.
  - Il testo del file, nomi compresi, arriva all'AI collegata prima della pulizia.
- **C.** Collaudi nuovi: `tests/test_domande.py` e `tests/e2e_domande.py`, più i casi nuovi in `test_chatgpt.py` ed `e2e_chatgpt.py`. Suite completa: TUTTO OK.
- **D.** Il `.dmg` Apple Silicon della 1.5.0 è stato annullato ai 3 tentativi automatici per mancanza di server Mac. Poi è stato rilanciato a mano una volta.

**E. Gemini**
- Nella scheda c'è scritto: «Si usa la chiave gratuita di Google AI Studio. L'abbonamento Google AI Plus o Pro qui non aumenta i limiti: Google non permette di usarlo in altre app.»
- Nessun accesso con l'abbonamento Google, né con Gemini CLI o Antigravity.

# Versione 1.5.0

| Fase | Cosa | Stato |
|---|---|---|
| 1 | Regole: Claude, ChatGPT, licenza, dati, esportazione | fatta |
| 2 | ChatGPT ufficiale con «Sign in with ChatGPT» | fatta |
| 3 | Interrogazione a voce: microfono al centro, voto come fascia | fatta |
| 4 | Fiducia: fonte esatta di ogni punto, «Non sono d'accordo» | fatta |
| 5 | Domande vere della materia; icone nei colori dell'app | fatta |

## Fase 1: cosa è permesso (letto il 23 dicembre 2026)

### Claude Code (Anthropic)

Fonti: https://code.claude.com/docs/en/legal-and-compliance e https://code.claude.com/docs/en/authentication

- L'accesso con l'account Claude (OAuth) serve a chi ha un piano Free, Pro, Max, Ultra, Team o Enterprise, «for ordinary use of Claude Code and other native Anthropic applications».
- È vietato offrire il login di Claude.ai dentro un'altra app, e anche «collect, store, or intermediate Claude.ai credentials or session tokens». Inoltre l'accesso deve passare dal flusso di Anthropic.
- È permesso che l'utente finale acceda con il proprio abbonamento al programma `claude` originale, non modificato. È il caso di Viva voce: lo studente installa il `claude` ufficiale e accede con `claude auth login` nel suo terminale. Viva voce non vede credenziali.
- Il programma va usato come pubblicato, e non si può «remove, disable, or restrict any authentication method built into it (including … the user's own API key)».
- Precedenza: `ANTHROPIC_API_KEY` vince sull'accesso con l'abbonamento, e in modalità `-p` «the key is always used when present».
- Il nome: si può dire che il programma «usa Claude Code», ma non si possono usare il nome o il logo come nome del prodotto.
- Ogni utente paga con il proprio account. Viva voce non paga né rivende l'uso di Claude.

Conseguenza: Viva voce non toglie più la chiave di nascosto. Se trova `ANTHROPIC_API_KEY` o `ANTHROPIC_AUTH_TOKEN`, chiede allo studente «Usa il mio piano» o «Usa la chiave (a consumo)», e lo chiede prima della prima richiesta. Finché non sceglie, Claude non parte (codice `claude_billing`). La scelta sta in `claudeAuth` e si cambia nelle Impostazioni.

### ChatGPT (OpenAI)

Fonti:
- https://developers.openai.com/siwc/token-sharing-open-source (panoramica);
- https://developers.openai.com/siwc/token-sharing-open-source/sign-in (registrazione e accesso);
- https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations (limiti);
- https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference (modelli e richieste);
- https://developers.openai.com/siwc/token-sharing-open-source/errors-and-recovery (errori);
- https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions (account e sessioni);
- https://developers.openai.com/siwc/ui-ux-guidelines (testi e pulsanti);
- https://developers.openai.com/siwc/request-client-id (client registrati);
- https://learn.chatgpt.com/codex/non-interactive-mode e https://learn.chatgpt.com/docs/auth (Codex).

Cosa dicono le pagine:
- **Uso del piano ChatGPT per app open source e locali.** Le pagine sono dedicate a questo caso: «These docs explain ChatGPT plan usage for open-source and locally hosted apps». Le app a pagamento o ospitate su un server devono invece compilare un modulo d'interesse.
- **Registrazione dinamica.** Al primo accesso si usa `client_id=dynamic_agent_client`, con `ext_agent_host_id` (un identificativo anonimo e stabile del computer) e `agent_name_hint` (il nome dell'app). OpenAI restituisce un `client_id` proprio (`oaiapp_…`), che va salvato. Serve PKCE S256. Il ritorno arriva su `http://127.0.0.1:<porta>/auth/callback`. Non servono né un segreto del client né una chiave API del partner: «needs neither a client secret nor a partner API key».
- **Permesso dell'utente.** Lo studente concede `chatgpt.tokens.use.direct`. Senza quel permesso non si usa il piano, e un token d'identità da solo non basta.
- **Richieste.** Si fanno a `POST https://api.openai.com/v1/responses` con `Authorization: Bearer`, `store: false` e `stream: true`. Niente messaggi `system`: si usa `instructions`. I modelli disponibili si leggono da `GET /v1/models` (quelli con `visibility == "list"`).
- **Token.** Il token di accesso dura un'ora; il token di rinnovo dura 30 giorni e si rinnova a ogni uso. I token vanno salvati sul computer con permessi del solo proprietario, mai nei registri, mai negli URL e mai nel browser.
- **Testi richiesti.** Il pulsante deve dire «Continue with ChatGPT»; al primo accesso c'è l'avviso «You're using your ChatGPT plan»; serve il collegamento «Manage usage» a https://chatgpt.com/settings/usage.
- **Limiti.** Con Plus, il limite delle 5 ore è condiviso con le altre app; con Pro non c'è.
- **Codex CLI.** La documentazione indica le chiavi API come strada giusta per l'automazione, e per `codex exec` con l'account dice: «Use this path only if you specifically need to run as your Codex account». La nuova via ufficiale è quindi più adatta del Codex sperimentale.

Cosa le pagine non dicono, e resta da confermare con OpenAI:
- se la registrazione dinamica richiede un'approvazione;
- se un'app gratuita distribuita come installatore rientra esplicitamente nel caso «locally hosted».

Le pagine non chiedono approvazioni né dati dello sviluppatore. Viva voce è open source e gira sul computer dello studente.

Conseguenza: la fase 2 sostituisce Codex con «Sign in with ChatGPT» a registrazione dinamica, senza dati dell'autore.

### Licenza, dati, esportazione

- Viva voce contiene PyMuPDF, che è AGPL 3.0: Viva voce adotta la stessa licenza. Il testo è in `LICENSE`, l'elenco del software di terzi in `LICENZE-TERZE.md`, la licenza del font in `web/font/OFL.txt`. Tutti e tre entrano nell'installatore.
- Il README diceva «i dati restano lì», ma i testi e le immagini vanno all'AI scelta. Ora una parte «Cosa esce dal computer» li elenca.
- «Esporta per gli amici» lascia fuori i grafici delle slide, salvo la casella «Includi anche i grafici» (`/api/export/<id>?figure=1`). Accanto c'è l'avviso sul permesso di condividere le slide. Un pacchetto senza grafici si importa normalmente.
- Chi aggiorna non perde nulla: i dati restano dove sono, e `claudeAuth` vale solo se c'è una chiave nel computer.

## Fase 2: come è andata

- **Codex tolto.** Al suo posto c'è `vv/chatgpt.py`, che segue la guida ufficiale passo per passo:
  - registrazione dinamica (`dynamic_agent_client`, `agent_name_hint` «Viva voce», `ext_agent_host_id` di tipo `urn:uuid` salvato in `chatgpt/computer.txt`);
  - PKCE S256, con state e nonce nuovi a ogni tentativo;
  - ritorno su `http://127.0.0.1:1455/auth/callback`; se la porta è occupata se ne usa un'altra, perché la guida permette di cambiare solo la porta. Il socket non si condivide (niente `SO_REUSEADDR`, che su Windows permetterebbe a un altro programma di prendersi la porta).
- **Controlli all'accesso.**
  - Un ritorno con un altro `state` viene ignorato.
  - Un `client_id` diverso da quello registrato viene rifiutato.
  - L'`id_token` si controlla con il JWKS di OpenAI: la firma RS256 si verifica con la sola libreria standard (PKCS#1 v1.5), e poi emittente, destinatario, scadenza e nonce.
  - Senza `chatgpt.tokens.use.direct` non si collega, e lo studente vede il motivo.
- **Token.** Stanno solo in `~/VivaVoce/chatgpt/accesso.json`, scritto in modo atomico e leggibile solo dal proprietario. Non sono in `dati.json`, quindi nemmeno nei backup, nel registro (il server di ritorno non scrive nulla) o nella pagina. Il rinnovo avviene uno alla volta, perché il token di rinnovo cambia a ogni uso. Se il rinnovo è rifiutato, si riaccede. «Esci» revoca il token da OpenAI e lo cancella; resta il `client_id` registrato, da riusare.
- **Richieste.** Vanno a `/v1/responses` con `store: false`, `stream: true` e `instructions` al posto del messaggio di sistema. Una risposta vale solo con `response.completed`. Gli errori `subscription_sharing_*` diventano messaggi in italiano; il limite d'uso fa passare all'AI successiva, con «Automatica».
- **Interfaccia.**
  - Al primo avvio ci sono tre schede: «Hai ChatGPT?» (pulsante principale «Continue with ChatGPT»), «Hai Claude?» e «Non ho abbonamenti».
  - Nelle Impostazioni gli abbonamenti sono in vista; Gemini, Groq e OpenRouter sono in «Altre AI», aperta solo se una di loro è in uso o pronta.
  - Dopo il primo accesso c'è l'avviso «Stai usando il tuo piano ChatGPT», con «Gestisci l'uso» e «Ho capito».
  - Il pulsante resta in inglese, «Continue with ChatGPT», come chiede la guida; la guida non dice se si può tradurre.
- **Chi aggiorna.** Chi aveva scelto ChatGPT con Codex lo ritrova scelto (`provider` da `codex` a `chatgpt`); deve solo accedere una volta con il nuovo pulsante.
- **Collaudi.**
  - `tests/fake_chatgpt.py` è un finto OpenAI completo, che firma con una chiave RSA generata al momento.
  - `tests/test_chatgpt.py` prova il rifiuto, il permesso mancante, una firma falsa, un ritorno estraneo, l'accesso, i token mai nella pagina, le risposte, il rinnovo con rotazione, il limite, il rinnovo rifiutato, il riaccesso con lo stesso client, un client diverso e l'uscita con revoca.
  - `tests/e2e_chatgpt.py` prova primo avvio, accesso, avviso e uscita nel browser.
- **Da provare a mano.** L'accesso vero con un account ChatGPT Plus su Windows e su Mac, e un'interrogazione vera.

## Fase 3: come è andata

- **Risposta a voce prima di tutto.**
  - Al centro della colonna dello studente c'è il microfono grande. Sotto c'è scritto «Tocca per rispondere» oppure «Ti ascolto. Tocca per finire».
  - La trascrizione sta sotto, piccola e tratteggiata, e si può correggere prima di inviare.
  - «Scrivi invece» ingrandisce il riquadro e porta il cursore lì; «Usa il microfono» torna indietro.
  - Se il browser non ha la dettatura si scrive e basta.
  - Il conteggio delle parole non è più sullo schermo; resta nel testo che riceve l'AI.
- **Voto come fascia.**
  - Le fasce sono 18-20, 21-23, 24-27 e 28-30, più «30 e lode» e «Non superato».
  - Si vedono solo in Esame e con almeno 4 risposte; «Può riformulare?» non conta come risposta.
  - Con meno risposte il verbale dice «Esame senza voto» e quante risposte servono.
  - Nelle altre modalità il titolo è «Allenamento: fatto» (o il nome della modalità), senza timbro e mai «Esame superato».
  - La stessa regola vale per storico, home, scheda della materia, andamento e «Copia il verbale».
  - Il numero preciso resta salvato, per la padronanza e per l'altezza delle barre dell'andamento.
- **Giudizio coerente.** In Esame il docente non scrive il voto in numeri nel giudizio; nelle altre modalità non parla di voto né di esame superato.
- **Chi aggiorna.** I verbali vecchi seguono la nuova regola: le vecchie interrogazioni d'allenamento diventano «senza voto».
- **Collaudi.**
  - `tests/e2e.py` controlla il microfono grande, «Scrivi invece», l'allenamento senza voto e la fascia «24-27» con 4 risposte.
  - Il docente finto ora segue il numero di domande previsto.

## Fase 4: come è andata

- **Fonte di ogni punto.**
  - L'analisi chiede, per ogni punto, `testo`, `pagina` e `frase`: la frase va copiata parola per parola dal materiale.
  - Il programma cerca la frase nel testo del materiale (`_source` in `vv/server.py`) e salva `sources` nell'argomento: materiale, pagina, frase e `found`.
  - Nella pagina della materia, sotto ogni punto, compare «nome del materiale», pagina N: “frase”. Se la frase non c'è compare «fonte non trovata», con una riga che spiega di controllare il punto sulle slide.
- **Come si confronta la frase.**
  - Non contano maiuscole, punteggiatura e spazi.
  - Le legature dei PDF (ﬁ, ﬂ), il trattino morbido e le parole spezzate a fine riga vengono riunite.
  - Restano i simboli `< > = + − %`: «pO2 < 60» e «pO2 > 60» non sono la stessa frase.
  - Si confrontano parole intere, quindi «tensione» non si trova dentro «ipotensione».
  - Si trova anche una frase a cavallo di due pagine.
  - Una frase sotto i 12 caratteri non vale come fonte.
  - Se la frase è a un'altra pagina, la pagina viene corretta.
  - I file Word e il testo incollato non hanno pagine, quindi la pagina non si mostra.
- **Punti senza fonte.**
  - Un punto senza frase (viene da una figura) o tratto da immagini sciolte non ha fonte: non c'è niente da controllare.
  - Lo stesso punto in un secondo materiale non sostituisce una fonte già verificata con una non trovata.
  - Le fonti non vanno nei pacchetti `.vivavoce`.
- **«Non sono d'accordo».**
  - Il pulsante è nel verbale con voto e si può usare una volta sola.
  - Rifà la correzione da capo, con lo stesso messaggio di sistema e la stessa richiesta della prima. All'AI non arrivano il ricorso, il primo voto, né le valutazioni parziali date durante l'interrogazione.
  - Se le due correzioni cambiano fascia o distano almeno 3 punti, il verbale le mostra entrambe. Altrimenti dice «in linea con la prima».
  - La padronanza resta quella della prima correzione.
  - Il pulsante non c'è se gli argomenti di quell'interrogazione sono stati cancellati o rianalizzati.
  - Un verbale eliminato durante la seconda correzione non ricompare.
- **Collaudi.**
  - `tests/test_backend.py` prova le fonti vere, quelle inventate, le legature, le parole spezzate, i simboli, le parole intere, le due pagine e il Word.
  - `tests/e2e.py` prova le fonti nella pagina e la seconda correzione lontana (24-27 contro 18-20). Controlla anche, sul testo vero mandato all'AI, che la seconda richiesta sia uguale alla prima.
- **Da provare a mano.**
  - Un'analisi vera su un PDF di slide: quante fonti l'AI azzecca.
  - Con Gemini e le AI gratuite, se la risposta più lunga (una frase per punto) supera i loro limiti.

## Fase 5: come è andata

- **Domande vere.**
  - Nella pagina della materia c'è il riquadro «Domande vere degli esami»: una domanda per riga, al massimo 200 da 300 caratteri.
  - Al salvataggio si tolgono i segni d'elenco seguiti da uno spazio («- », «2) »), ma restano «-70 mV» e «2,3-DPG». I doppioni si tolgono senza badare alle maiuscole.
  - Se una domanda viene accorciata o scartata, il messaggio lo dice.
  - Se il salvataggio non riesce, la bozza resta. Le bozze non salvate restano anche durante i ridisegni dell'analisi, una per materia.
- **Al massimo metà.**
  - In Esame e in Allenamento il docente riceve al massimo metà delle domande principali (per difetto), scelte a caso e senza preferenze, e le usa una volta sola.
  - Il programma non si fida dell'AI per rispettare il limite: le altre domande vere non gliele manda proprio.
  - La scelta resta nella sessione, quindi «Riprendi» non la cambia.
  - In Domande flash e in Ripasso lacune le domande vere non si usano.
- **Condividere senza slide.**
  - «Copia le domande» le copia come testo, da incollare dove si vuole.
  - Nel pacchetto `.vivavoce` viaggiano come `materia.domande_vere`, anche senza grafici. La finestra d'esportazione lo dice.
  - Importandole in una materia esistente si uniscono senza doppioni.
  - Nel server ogni domanda diventa una riga sola, così un pacchetto non può aprire sezioni nuove nel prompt.
- **Icone.**
  - `packaging/icone.py` disegna le icone come il logo della pagina: quadrato corallo, barre della voce in inchiostro, ombra piena viola.
  - Scrive `icona.png`, `icona.ico` e `icona.icns`. Si rilancia con `uv run --with pillow packaging/icone.py`.
- **Collaudi.**
  - `tests/test_backend.py` prova esportazione, importazione, unione e domande su più righe.
  - `tests/e2e.py` prova il salvataggio, i segni d'elenco e il limite di metà, controllato sul prompt di sistema che riceve l'AI.
  - Il `claude` finto ora registra anche il testo e il prompt di sistema, così i collaudi controllano cosa arriva davvero all'AI.

# Versione 1.4.2

Correzione della voce in tutta l'app.

**Stop quando esco.** La voce appartiene al punto in cui è partita (spiegazione, interrogazione, finestra). Si ferma se si cambia schermata (anche con «Indietro» o con il menu in alto), se si chiude o si apre un'altra finestra, se si apre un'altra spiegazione o si preme «Rigenera», se si ricarica o si chiude l'app (`pagehide`). Due casi in cui non si ferma:
- quando si ridisegna la stessa schermata;
- nel passaggio automatico dall'interrogazione al verbale.

Se lo studente esce mentre l'AI risponde, il docente non parla in un'altra schermata. Al ritorno, «Ripeti la domanda» la rilegge.

**Pausa.** «Leggimela», «Ripeti la domanda» e «Ascolta» diventano «Pausa», poi «Riprendi», con accanto «Ferma». A fine lettura tornano come prima.
- Con Azure e Kokoro, la pausa ferma l'audio della frase senza concluderla: prima `onpause` la chiudeva e si saltava alla successiva. In pausa non si chiedono altre frasi; al massimo resta quella già in preparazione.
- Con la voce del browser, `pause()` e `resume()` di Chrome sono inaffidabili: la pausa cancella e la ripresa riparte dall'inizio della frase in corso.
- La dettatura e la prova del microfono zittiscono il docente.

**Controllo generale.** Cosa avvia voce, microfono o animazioni, e come si ferma:

| Cosa | Si ferma con |
|---|---|
| Voce del docente nell'interrogazione | uscita dalla schermata, «Ferma», dettatura, Escape, chiusura |
| «Leggimela» nella spiegazione | uscita, altra spiegazione, «Rigenera», «Ferma» |
| «Ascolta» e anteprime nelle Impostazioni, «Prova voce» di Azure | chiusura della finestra, «Ferma» |
| Dettatura e livello del microfono | uscita dall'interrogazione (`micStop`) |
| Prova del microfono | chiusura della finestra (`modalEnd`) |
| Animazione della voce (cerchio) | fine o pausa dell'audio; con la pausa il livello torna a zero |

Collaudo: `tests/e2e_stop.py`, ripetuto con Azure finto, Kokoro finto e voce del browser simulata.

# Versione 1.4.1

Principi: leggera (gira bene su un portatile economico, i3 a 2 core; niente modelli grandi scaricati di default), procedure guidate passo passo con un solo pulsante principale, nessuna chiave dell'autore nell'app, nessun costo, Windows e Mac.

| Fase | Cosa | Stato |
|---|---|---|
| 1 | Scelta dell'AI visibile | fatta |
| 2 | Voce naturale Azure (Isabella, Diego) con ripiego; Kokoro facoltativa | fatta |
| 3 | Esperienza fluida: microinterazioni, stato dell'interrogazione, scheletri | fatta |
| 4 | Versione 1.4.1 e Release | fatta: `VERSION` 1.4.1, unione in `main` e Release dal workflow |

### Fase 1: come è andata

Nelle Impostazioni, subito sotto «Quale AI hai già?», c'è «AI in uso»: Automatica e le cinque AI, ognuna con il suo stato (✓ Pronto, Da collegare, Da installare). Quella in uso è evidenziata e si cambia con un clic. Un clic su un'AI non pronta non la sceglie: porta al suo riquadro e dice «Prima collega…». Il ridisegno automatico delle Impostazioni ora tiene il focus della tastiera.

Trovato durante i collaudi: su questo PC c'è ora un Codex vero, e i collaudi lo trovavano e lo usavano come ripiego (avrebbero consumato il piano ChatGPT). `tests/isola.py`, importato per primo da ogni collaudo, dà cartelle personali vuote e un PATH senza codex; `VIVAVOCE_ISOLATO` fa saltare a `vv/ai.py` le cartelle di sistema.

### Fase 2: verifica sulle fonti ufficiali (22 dicembre 2026)

| Cosa | Fonte | Esito |
|---|---|---|
| Livello gratuito F0 | azure.microsoft.com, prezzi di Speech | 0,5 milioni di caratteri di voce neurale al mese |
| Limiti F0 della sintesi | learn.microsoft.com, «Speech service quotas and limits» | 20 richieste ogni 60 secondi, non modificabile; audio massimo 10 minuti per richiesta; oltre il limite risponde 429 |
| Azure for Students | azure.microsoft.com/free/students | 100 dollari di credito per 12 mesi, senza carta di credito, solo studenti universitari a tempo pieno; Speech gratuito compreso |
| Voci | learn.microsoft.com, «Language support» | `it-IT-IsabellaNeural` (femminile) e `it-IT-DiegoNeural` (maschile) |
| REST | learn.microsoft.com, «Text to speech REST API» | `https://<regione>.tts.speech.microsoft.com/cognitiveservices/v1`, intestazioni `Ocp-Apim-Subscription-Key`, `Content-Type: application/ssml+xml`, `X-Microsoft-OutputFormat` (`riff-24khz-16bit-mono-pcm`), `User-Agent` |
| Termini | Transparency note di Azure TTS | Le voci predefinite non richiedono approvazione. Chi usa il servizio deve dire che le voci sono sintetiche: lo dicono le Impostazioni. La nota non parla di app distribuite con la chiave dell'utente: ogni studente è il cliente della propria sottoscrizione, e Viva voce non contiene chiavi. Product Terms e Acceptable Use Policy non sono stati letti per intero |

### Fase 2: come è andata

- **Voci**: Isabella (predefinita quando Azure è attivo) e Diego; Sara e Nicola (Kokoro) diventano facoltative, nel riquadro «Voce anche senza internet», con le dimensioni scritte. Non si scaricano più da sole.
- **Procedura guidata** «Attiva la voce naturale», tre passi con un solo pulsante principale: account (prima Azure for Students), risorsa Voce sul piano Free F0 in West Europe, chiave e regione da «Chiavi ed endpoint» con «Prova voce». «West Europe» e «westeurope» valgono uguale.
- **Caratteri gratuiti** usati nel mese nel riquadro della voce naturale. Il conteggio di questo computer (`vv/azure.py`) prenota i caratteri prima di ogni richiesta e si ferma a 500.000, così chi crea per sbaglio una risorsa a pagamento non spende con Viva voce. Limiti: un altro computer o un'altra app sulla stessa risorsa non sono contati, e il conteggio approssima quello di Azure (stessi caratteri del testo letto, mese del computer). Per questo la guida insiste sul piano Free F0.
- **Ripiego** frase per frase, senza fermare l'interrogazione: se Azure risponde con un errore (quota, rete, chiave), la stessa frase passa a Sara o Nicola se scaricate, altrimenti alla voce del browser. Dopo un intoppo (rete, 429 per le 20 frasi al minuto) Azure resta in pausa un minuto; con la chiave sbagliata o il mese finito fino alla prossima apertura. Le Impostazioni dicono perché, e scegliere di nuovo Isabella o Diego la riprova subito. Verso Azure le frasi arrivano a gruppi fino a 220 caratteri, per fare meno richieste.
- **Stima**: 500.000 caratteri sono circa un centinaio di interrogazioni (un'interrogazione di 20 domande ne usa 3.000-5.000). È una stima, non una misura.
- **Revisione di sicurezza**: la chiave non segue i rinvii verso altri server, i caratteri di controllo escono dal testo, la chiave deve essere ASCII. Resta come per le altre chiavi: dopo «Rimuovi» la chiave rimane nelle copie di `backup/` per 7 giorni.
- **Difetto trovato e corretto**: `saveSettings` rimanda il salvataggio di 400 ms, e due modifiche ravvicinate perdevano la prima. Ora si sommano.

Collaudi: `tests/test_azure.py` con un Azure finto (`tests/fake_azure.py`): chiave nascosta, regione nel nome del server controllata, SSML con il testo protetto, intestazioni, conteggio e limite gratuito, mese nuovo, chiave sbagliata, 429, 500, Azure irraggiungibile. `tests/e2e_voce.py` segue la procedura guidata nel browser, l'interrogazione con Isabella e il ripiego su Sara con Azure guasto.

Non provato: Azure vero (serve una chiave). Con una chiave si possono generare in `prove-voce/` i tre audio di prova con Isabella e Diego.

### Fase 3: come è andata

Con la skill frontend-design. Palette e caratteri restano quelli Vivace. L'audacia sta in un punto solo: il **palcoscenico** dell'interrogazione, che prende il posto delle barre della voce. È un cerchio con il bordo pieno del tema, con il cerchio interno che si gonfia con il volume vero:
- corallo quando parla il docente;
- viola quando parla lo studente (il livello del microfono);
- tratteggio che gira mentre valuta o prepara il verbale.

Accanto, in grande, c'è lo stato: «Parla il docente», «Tocca a te», «Ti ascolto», «Sto valutando la risposta», «Preparo il verbale». Con la voce del browser, che non dà il volume, il cerchio pulsa da solo.

Il resto è sobrio:
- pulsanti che si schiacciano al tocco;
- un solo ingresso quando cambi schermata, con le schede della home una dopo l'altra;
- l'ultima valutazione che entra con la barra del punteggio che si riempie;
- scheletri al posto di «Carico le tue materie…» e «Controllo le AI disponibili…», con le misure del contenuto vero.

Animazioni solo con `transform` e `opacity`; con «riduci movimento» non si muove nulla. Scartato: dissolvenze su ogni sezione ed effetti al passaggio del mouse su ogni scheda, che sono il default generico e costano su un i3.

Tempi (`tests/misura_tempi.py`: server vero, Claude Code finto, Chromium senza grafica, mediana di 7 prove su questo i3; il clic arriva 0,6 s dopo che la schermata è comparsa, come per una persona):

| Momento | Prima (1.4.1 fase 2) | Dopo |
|---|---|---|
| Apertura dell'app (fino alle materie) | 62 ms | 62 ms |
| Cambio schermata (Storico) | 29 ms | 33 ms |
| Avvio dell'interrogazione (schermata) | 59 ms | 52 ms |
| Avvio dell'interrogazione (prima domanda, AI finta) | 260 ms | 259 ms |

Le differenze stanno dentro il rumore della misura. Un clic dato mentre una scheda sta ancora entrando (nei primi 0,3 s) aspetta la fine dell'ingresso solo nei collaudi automatici: una persona non clicca così presto.

# Piani delle versioni finite

## Versione 1.5.3 (solo correzioni)

| Fase | Cosa | Stato |
|---|---|---|
| A | Impostazioni perse uscendo subito (micChecked) | fatta: `saveSettings(..., true)` in micCheck, `flushSettings(true)` su pagehide, collaudo in `e2e_collegate` |
| B | PDF vero non riconosciuto | fatta: `_numbered`, `repair`/`_guess`, `LIGATURES`, legenda, «(…)» unita alla voce sopra; `REAL_PDF` rifatto |
| C | Errore diverso sul file Google privato | fatta: due server sulla stessa porta (SO_REUSEADDR su Windows); `_Server` con porta esclusiva |
| D | Suite completa, revisione ECC, push su main, build | suite verde; revisione: corrette due MEDIUM (barre vere prima di «-»/«(», «Gram/negativi») e keepalive sempre |

## Versione 1.5.2

| Fase | Cosa | Stato |
|---|---|---|
| 0 | Sviluppo più leggero: CLAUDE.md corto, storico a parte, `run_all.py --solo/--breve` | fatta |
| 1 | Lettura delle domande: voci brevi, elenchi di argomenti, legature rotte, niente scarti in silenzio | fatta |
| 2 | Interfaccia: «Domande d'esame» nell'intestazione, finestra con tre modi, sezione compatta | fatta |
| 3 | Barra di caricamento condivisa, passi, «Annulla» vero | fatta |
| 4 | Avvisi sempre visibili: finestra per gli errori, messaggio fisso in basso | fatta |
| 5 | Domande vere collegate agli argomenti | fatta |
| C | Collaudi, suite completa, revisione ECC, pubblicazione | fatta: suite completa verde, revisione corretta, pubblicata 1.5.2 |

## Fase 0
- `CLAUDE.md` sotto 120 righe, con il metodo per risparmiare token; storico in `docs/STORICO.md`.
- `tests/run_all.py --solo <nome>` (uno o più collaudi, per parte del nome del file) e `--breve` (solo esito, errori e percorso del registro completo).

## Fase 1. Lettura delle domande (prova vera: PDF con 75 voci valide, ne teneva 51)
1. Domande: niente minimo di 12 caratteri (via `MIN_QUOTE` solo per le fonti). La voce dell'AI vale se è una riga intera del file, confrontata a parole intere (`_qnorm`).
2. Elenco numerato di argomenti, anche di una parola, letto senza AI. Va gestito anche quando:
   - numero e testo sono su righe diverse;
   - ci sono titoli di sezione;
   - c'è «x» (= non si sa) o «(?)» (= non sicuro).
3. Legature rotte dei PDF: «/» per «ti», «:» per «tt» (An/bio/ci, ba:erica, Meningi/).
   - Si riparano solo se il difetto si ripete nel file e solo dentro le parole; «Meningi/» diventa «Meningiti».
   - Le voci riparate sono segnate nell'anteprima.
4. Mai scarti in silenzio: lette, tenute e scartate, con l'elenco delle scartate e «Recupera».

**Fase 1 fatta.**
- `vv/domande.py`: `parse_list` (elenchi numerati, «x», «(?)») e `repair` (legature, almeno due parole difettose).
- `real_from` restituisce `marks`, `discarded` e `read`. Le voci dell'AI si confrontano con le righe intere, in `_real_ai`.
- Collaudo: `REAL_PDF` in `tests/test_domande.py`.

## Fase 2. Interfaccia delle domande
1. Nell'intestazione della materia, accanto ad «Aggiungi materiale», c'è «Domande d'esame (N)».
2. La finestra ha tre modi: «Carica file» (pulsante e trascinamento), «Incolla un link Google», «Scrivi o incolla il testo». L'anteprima resta la stessa.
3. Nella pagina la sezione sta sopra gli argomenti ed è compatta: quante sono, «Aggiungi», «Vedi e modifica».
4. Nel caricamento del materiale c'è scritto: «Slide e sbobine creano gli argomenti. Le domande degli esami passati vanno in Domande d'esame», con il collegamento.

**Fase 2 fatta.**
- Codice: `realBox` (sezione compatta sopra gli argomenti), `modalRealAdd` (tre modi), `modalRealEdit` («Vedi e modifica»), `#rq-head` nell'intestazione.
- Il testo scritto passa da `/api/real/file` come `testo.txt`.
- Corretto anche un difetto di prima: `strip_names` toglieva il «-» di «-70 mV».

## Fase 3. Barra di caricamento
- È lo stesso componente del caricamento di slide e sbobine.
- Compare dove si è cliccato, e il pulsante si disattiva.
- Mostra il nome del file e il passo in corso, che arriva dal server con un lavoro (`start_job`).
- La percentuale si vede solo se è vera. Rispetta «riduci animazioni». Dopo 20 s dice «Ci sta mettendo più del solito».
- «Annulla» ferma davvero la lettura e il link resta nel campo; alla fine si apre l'anteprima.

**Fase 3 fatta.**
- `?job=1` su `/api/real/file` e `/api/real/google` restituisce un lavoro (`App.real_job`) con i passi in `message` e `pct` vera durante lo scaricamento da Google.
- `domande.Cancelled` ferma lo scaricamento tra un pezzo da 64 kB e l'altro; il `cancel` arriva fino all'AI.
- Nella pagina: `progBox` (condiviso con «Aggiungi materiale»), `realJob`, `realStop`.
- Il messaggio dopo 20 s non ha un collaudo automatico (servirebbe aspettare 20 s).

## Fase 4. Avvisi
- Gli errori che chiedono un'azione aprono una finestra al centro, oppure entrano nella finestra già aperta. Si chiude con Esc e il focus torna dov'era; è letta dai lettori di schermo (`role=alertdialog`).
- Per il file Google privato: «Questo file è privato», con due strade:
  - «Condividilo» e «Riprova», con l'avviso che chiunque abbia il link potrà aprirlo;
  - «Scaricalo» e «Carica il file».
- Conferme e informazioni: un messaggio fisso in basso che sparisce da solo, senza coprire i pulsanti.
- Durante l'interrogazione gli avvisi non fermano la voce.

**Fase 4 fatta.**
- `note(msg, true)` passa a `fail()`: finestra `#alert` al centro, oppure `.errbox` dentro la finestra già aperta. Durante l'interrogazione invece va in `toast` con `role=alert`.
- `note(msg)` diventa un messaggio fisso in basso. Esc e `closeErr` riportano il cursore dov'era.
- File Google privato: `realFail` con «Riprova» e «Carica il file».
- Attenzione: `data-go` serve già alla navigazione. Le azioni degli errori usano `data-then`.

## Fase 5. Domande vere collegate agli argomenti
1. L'AI collega ogni domanda a uno o più argomenti, una volta sola, e il risultato si salva nella materia. Poi ricollega solo le domande nuove o gli argomenti cambiati. Lo studente può correggere.
2. In ogni argomento c'è «Domande vere collegate (N)». Per ognuna si vedono i punti che rispondono, con pagina e frase, oppure «Non coperta dal tuo materiale».
3. Prima dell'interrogazione si vede quante domande vere ci sono sugli argomenti scelti.
4. In Esame e Allenamento si usano tutte quelle pertinenti, fino al numero di domande scelto. Prima quelle mai fatte; se mancano, si completa con gli argomenti.
5. Una voce come «Shigella» è un tema: il docente la trasforma in una domanda da orale.
6. Le domande senza argomento restano «Da collegare» e non si usano in Esame. Le domande e i pacchetti vecchi continuano a funzionare.

## Prossimi lavori scritti dopo la 1.5.2
- Revisione di sicurezza generale: server locale e token, importazione dei `.vivavoce`, comandi eseguiti, CSP.
- Dettatura integrata, indipendente dal browser (Whisper locale, o Gemini con l'audio).
- OCR per i PDF scansionati.
- Esportazione in Anki delle domande e delle lacune.
- CardioFisio: se cambia, rigenera il pacchetto con `strumenti/cardiofisio/`.

**Fase 5 fatta.**
- `realLinks` nella materia, scritto da `realSync` (a gruppi di 40, solo le domande nuove o con argomenti cambiati, `topicSig`).
- Correzioni: «Collega a…» e «Non c'entra» (`by: 'tu'`).
- `realFor` sceglie le domande mai fatte per prime. `cfg.realPick` va nel prompt (`realBlock`). In «Nuova interrogazione» c'è `#su-real`.
- Il testo scritto a mano (`typed=1`) si legge una voce per riga, senza AI.
- Collaudo: `tests/e2e_collegate.py`.
