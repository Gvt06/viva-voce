# Piano: versione 1.8.1, pagine legali e avvisi sull'AI

La 1.8.0 è pubblicata (29 dicembre). Questo lavoro sta sul ramo `lavoro-in-corso`. **Non toccare `main`, non pubblicare la Release, non mettere online il sito**: serve un sì nuovo di Gaetano. Il push del solo ramo di lavoro, a collaudi verdi, è autorizzato.

| Tappa | Che cosa | Stato |
|---|---|---|
| 1 | Chi gestisce il sito, in un punto solo (`vv/nome.py`) | fatta |
| 2 | Privacy e Condizioni d'uso nel sito | fatta |
| 3 | Si capisce subito che è un'AI | fatta |
| 4 | Verbale copiato, materia esportata, voci d'esempio | fatta |
| 5 | Caricamento, età, aiuto; le pagine anche nel programma | fatta |
| 6 | «Arrivi da Astra AI?» solo con fatti verificabili; `SECURITY.md` | fatta |
| 7 | Un collaudo tiene d'accordo Privacy e codice | fatta |
| 8 | Suite completa, schermate, rilettura di un agente, prova su GitHub | sul PC fatta: 44 collaudi e il sito in tre browser; su GitHub verde (giro 52635230975: Windows, Mac Apple Silicon, Linux). Il .dmg Intel si costruisce solo su main |

**Da vedere con Gaetano**

1. In `vv/nome.py` mancano `CONTATTO`, `FORNITORE_MAIL` e `DATA_LEGALE`. Con l'indirizzo va aggiunta anche la riga «Per e-mail» in `SECURITY.md` (lo ricorda `tests/test_privacy.py`).
2. Su GitHub va accesa «Private vulnerability reporting», se no il pulsante «Report a vulnerability» non c'è.
3. Dove Privacy e codice non dicono la stessa cosa (il testo non è stato toccato):
   - La tabella dice che Groq, per la trascrizione nel sito, riceve «La registrazione della tua risposta». Riceve anche l'ultima domanda del docente, fino a 400 caratteri (`wordsOf` in `web/app.js`, `_listen` in `vv/gratuite.py`).
   - Con «Collega Claude» il programma scarica l'installatore da `claude.ai` (`vv/ai.py`): la riga dei download non nomina Anthropic.
   - «Con la voce e la trascrizione che scarichi il suono resta sul tuo dispositivo»: per la trascrizione non è sempre così. Se nel sito c'è anche Groq, la registrazione va prima a Groq (`recWays` in `web/app.js`); e la dettatura del browser, se funziona, resta la prima scelta anche dopo averla scaricata (`dictOn`).
   - «Una materia sola: se la elimini, i testi restano nelle copie automatiche»: restano anche i verbali nello storico, con domande e risposte (`delSubj` in `web/app.js`), nel programma e nel sito.
   - «Te lo diciamo nell'app, prima che valga»: la riga compare quando si apre la versione nuova e dice da quando valgono. È vero solo se `DATA_LEGALE` è qualche giorno dopo la pubblicazione.

# Versione 1.8.0 (pubblicata il 29 dicembre): tutto semplice

Sul ramo `lavoro-in-corso`. Lo storico delle versioni passate è in `docs/STORICO.md`.
Per riprendere: leggi la tabella delle tappe, poi la sezione della prima tappa non fatta.

**Regola di Gaetano: niente push su GitHub, nemmeno su un ramo di prova, senza un suo sì.** Il sì vale solo per quello che ha approvato. Per questo lavoro (28 dicembre) c'è il sì per la prova su GitHub del **solo** ramo `lavoro-in-corso`, dopo la suite completa. **Non toccare `main`, non pubblicare, non mettere online, non creare account, nessun costo.**

Le chiavi e gli accessi dello studente (in `~/VivaVoce`: `dati.json`, `chatgpt/`) non si leggono e non si mostrano. «La voce va bene: non toccarla» vale per l'app.

Come vuole che si lavori: da solo e nell'ordine; i dettagli si decidono e si annotano qui; quello che chiede una sua scelta va in «Da vedere con Gaetano» e si continua con il resto. Un commit per tappa. Alla fine un messaggio breve.

## La richiesta (28 dicembre 2026, parole sue)

Resta la versione 1.8.0, sul ramo lavoro-in-corso. Lavora da solo e nell'ordine, un commit per tappa, stato in PIANO.md. Vale per il sito e per il programma per PC.

Il sito, provato come uno studente che arriva dal QR, si blocca e spaventa. Guarda schermate/4-primo-percorso.png e schermate/5-tutti-i-giorni.png: sopra le schermate vere di adesso, sotto come devono diventare. I disegni dicono quante cose si vedono e in che ordine, non i pixel: se trovi un modo ancora più semplice, usalo. Non metterli nel commit e alla fine cancellali.

**TAPPA 1. L'AI si collega davvero**

1. «Collega OpenRouter» nel sito, con il mio account vero: autorizzo, torno nella stessa scheda, ma l'AI non risulta collegata. Con la chiave incollata a mano funziona. I collaudi passano perché usano un OpenRouter finto. Già verificato dal browser su questo PC: /api/v1/auth/keys accetta le chiamate dalla pagina (codice finto: 400 «Invalid code»). Con ?ritorno=...&code=finto esce «Non è andata». Con ?code=...&state=... senza «ritorno» non succede niente e il codice resta nell'indirizzo. Sospetto, da confermare: OpenRouter cambia o toglie i parametri di callback_url.
   Leggi la documentazione ufficiale di oggi (https://openrouter.ai/docs/guides/overview/auth/oauth) e rendi il ritorno robusto: valgono «ritorno», lo «state» ufficiale, o il solo «code» se in questo browser c'è un tentativo non scaduto. Controlla anche il passaggio tra localhost e 127.0.0.1. Mai silenzio: se non si collega, spiega perché in parole semplici, con «Riprova» e «Incolla una chiave». Il codice esce sempre dall'indirizzo.
   Quando è pronto chiedimi di premere «Autorizza» una volta. Registra solo nomi dei parametri, host, stato HTTP e messaggio d'errore: mai codici, verifier o chiavi. Se non rispondo vai avanti e chiedimelo alla fine. È chiuso solo quando riesce con il mio account vero.
2. I modelli gratuiti che non usano i dati sono spesso pieni. Quando succede, proponi nello stesso punto e senza perdere niente: «Aspetta e riprova» oppure «Usa anche i modelli che possono usare i tuoi testi per addestrarsi». Resta spenta finché non la sceglie lo studente. Una riga ricorda di non caricare dati di pazienti o personali. Se serve un passo sul sito di OpenRouter, guidalo e riprova da solo quando torna.
3. Groq a volte non fa entrare le persone («Invalid session token», «signup_blocked»), ed è un problema del loro sito. Mettilo in «Altre AI», facoltativo, con «Non riesci a entrare? Usa OpenRouter». Chi ha già una chiave continua come prima. Tutto deve funzionare senza Groq, anche la voce: se la dettatura si blocca, sul PC Whisper nel browser, sul telefono «Riprova» o il microfono della tastiera.
4. Con massimo 12 richieste vere, il PDF di prova e l'AI già collegata nel programma, senza leggere le chiavi, misura quante volte OpenRouter risponde con quella scelta spenta e accesa, e in quanti secondi. Dimmi quante interrogazioni al giorno regge uno studente con il solo OpenRouter gratuito e se basta per i miei compagni.

**TAPPA 2. Tutto semplice. È la più importante**

Regole, da scrivere anche in CLAUDE.md perché valgano sempre:
- Una schermata, una cosa da fare. Un solo pulsante corallo: la prossima mossa. Il resto è più piccolo o dentro «Altro».
- Le cose si chiedono quando servono, non prima.
- «Non è andata» solo se qualcosa è andato storto davvero. Niente allarmi, contatori a zero o pulsanti spenti senza un motivo scritto.
- Dopo ogni passo si riparte da soli dal punto giusto. Mai «vai nelle Impostazioni, poi torna e premi».
- Parole da studente. Nomi di servizi, modelli, chiavi, limiti e megabyte solo se servono per decidere. I dettagli stanno a un tocco, e la privacy resta sempre raggiungibile e vera.
- Libertà: ogni passo si può saltare, rimandare o annullare senza perdere niente. Nessuna funzione sparisce: si raggiunge in due tocchi al massimo. Niente tour guidati e niente finestre una dopo l'altra.

Il primo percorso:
1. Prima apertura: solo quello che si vede nel disegno. Storico, Impostazioni, importazione e segnalazioni vanno nel Menu. Via da qui le AI, i tre passi e «AI non collegata».
2. File caricato senza AI: oggi esce «Non è andata» anche se il file è stato letto. Deve dire che è andata bene e proporre «Collega gratis», con «Altre AI» e «Più tardi». Nel programma per PC qui si sceglie tra ChatGPT, Claude e gratis.
3. Tornato con l'AI collegata: oggi la home dice «Aggiungi materiale per iniziare» e non parte niente. Deve riconoscere il file che aspetta e preparare le domande da solo, dicendo a che punto è. Vale con ogni AI e anche se lo studente ha scelto «Più tardi».
4. La voce da scaricare e le altre proposte: una sola per volta, dopo la prima interrogazione finita, mai in cima alla pagina. L'icona sulla Home dell'iPhone ha senso prima di caricare, perché lì i dati sono separati: una riga piccola, che si può ignorare.

Le altre schermate (telefono 375×812, con 14 argomenti):
- Prima apertura: da 241 parole e 10 cose da toccare a circa 35 parole e 3 cose, senza scorrere.
- Materia: da 42 cose e 4 schermate a una decina, con la parte utile in una schermata. Anello, contatori, filtri, ricerca, domande d'esame e programma stanno in «Altro» o compaiono quando servono.
- Scegli le domande: oggi 72 cose, 5 schermate, e parte da 14 domande e 42 minuti. Deve chiedere la modalità, partire da 4 domande e avere «Inizia» sempre visibile. Argomenti, singole domande, docente, ritmo e argomento a piacere mostrano la scelta attuale e si aprono con un tocco.
- Impostazioni: da 492 parole e 4 schermate a cinque righe con lo stato. Ognuna si apre.
- Home con più materie: in alto la prossima cosa da fare, poi le materie. Statistiche e storico un passo indietro.
- Errori: una frase su cosa è successo, un pulsante per risolvere, dettagli tecnici chiusi.
- Prova del microfono: con i colori scuri il riquadro vuoto è bianco e sembra un campo da riempire.

Su PC stessa semplicità, usando bene la larghezza. La pagina di ingresso, «Prova una domanda» e la schermata dell'interrogazione vanno già bene: sono il modello, non complicarle.

**TAPPA 3. Controlli**

1. Un collaudo che conta parole, cose da toccare e altezza delle schermate principali a 375×812 e 360×640, così non ricrescono. Tabella prima e dopo in PIANO.md.
2. Un collaudo «studente nuovo», PC e telefono: dal sito vuoto alla prima domanda senza aprire le Impostazioni, senza nessun «Non è andata», ripartendo da solo dopo il ritorno da OpenRouter. Conta i tocchi.
3. Fai provare il percorso a un agente che non conosce il progetto e vede solo le schermate: deve dire cosa farebbe e dove si ferma. Correggi e ripeti finché arriva in fondo senza aiuto.
4. Chi usa già l'app ritrova tutto: materie, voti, domande scelte, impostazioni. Contrasto, tasti grandi, tastiera e lettore di schermo restano a posto.
5. Suite completa, sito nei tre browser, revisione di codice e sicurezza. Poi la prova su GitHub del solo ramo lavoro-in-corso: per questa hai il mio sì.

Alla fine: app e sito aperti sul PC, una pagina con le schermate prima e dopo, e un messaggio breve con cosa è pronto, cosa devo provare passo passo e cosa decidiamo insieme. Non toccare main, non pubblicare, non mettere online, non creare account, nessun costo. Non leggere e non mostrare le mie chiavi.

**TAPPA 4. Revisione di sicurezza di TUTTO il progetto** (richiesta del 29 dicembre 2026, di notte: «Finisci prima la tappa 3. Poi, stanotte, fai la TAPPA 4: revisione di sicurezza di TUTTO il progetto, non solo delle modifiche. Io dormo: lavora da solo, decidi tu i dettagli e scrivi lo stato in PIANO.md.»)

Prova tutto solo su copie locali, con dati e chiavi finti. Non attaccare siti di altri. Non leggere e non mostrare le mie chiavi, i miei accessi e ~/VivaVoce.

1. Scrivi chi potrebbe fare danni e come: un sito aperto nello stesso browser, un file caricato, un pacchetto .vivavoce o una copia di un compagno, un'altra persona sullo stesso PC o sulla stessa rete, un fornitore di AI, una libreria compromessa.
2. Programma per PC: token e server locale (Origin, Host, DNS rebinding, CSRF), percorsi dei file, comandi eseguiti, permessi della cartella dati, chiavi nei registri e nelle segnalazioni, chiusura e aggiornamenti.
3. File: PDF, Word, immagini, link Google, .vivavoce e copie. Prova zip bomb, percorsi che escono dalla cartella, file enormi o rotti, XML malevolo, HTML e script nei nomi e nei testi.
4. AI: istruzioni nascoste nelle slide che provano a cambiare il voto, far uscire dati o inserire codice nella pagina. Tutto quello che arriva dall'AI va trattato come testo non fidato.
5. Sito: XSS, CSP e intestazioni, service worker, chiave di OpenRouter nel browser, ritorno PKCE, clickjacking, link esterni, dati che restano su un PC condiviso.
6. Scaricamenti e GitHub: HTTPS e SHA256 di voci e modelli, dipendenze con falle note, versioni fissate, permessi e segreti dei workflow, azioni fissate al commit, segreti finiti per sbaglio in tutta la storia di git.
7. Privacy: controlla che la pagina dica il vero su cosa esce, verso chi e cosa resta, compresa la voce mandata a Google dalla dettatura di Chrome.

Usa le skill e gli agenti già presenti, come ecc:security-reviewer. Puoi usare strumenti gratuiti e noti (per esempio pip-audit, bandit, gitleaks) solo dalla fonte ufficiale, in un ambiente temporaneo, senza account e senza mandare fuori codice o dati. Una skill nuova solo se è indispensabile, con le regole già scritte in PIANO.md.

Per ogni difetto: gravità, prova che è reale, collaudo che prima fallisce, correzione, collaudo verde. Correggi tutti i gravi e i medi. Fai rivedere il risultato a un agente che non ha scritto le correzioni. Non complicare l'interfaccia, non togliere funzioni e non rompere i dati di chi usa già l'app.

GitHub è pubblico: se un difetto riguarda anche la 1.7.0 già scaricabile, non descriverlo in file, commit o messaggi pubblici. Mettilo in un file locale fuori da git e dimmelo alla fine. Se trovi una chiave vera nella storia, non mostrarla: dimmi solo dove e che va annullata.

Un commit per gruppo di correzioni. Alla fine suite completa, sito nei tre browser e prova su GitHub del solo ramo lavoro-in-corso: per questa hai il mio sì. Non toccare main, non pubblicare, non mettere online, non creare account, nessun costo.

Se finisce il piano, salva lo stato in PIANO.md. Alla fine un messaggio breve: cosa era grave, cosa hai corretto, cosa resta, cosa devo decidere io.

| Tappa | Cosa | Stato |
|---|---|---|
| 1 | L'AI si collega davvero | fatta (28 dicembre): riuscita con l'account vero di Gaetano |
| 2 | Tutto semplice | fatta (28 dicembre) |
| 3 | Controlli, revisione, prova su GitHub | fatta (29 dicembre) |
| 4 | Revisione di sicurezza di tutto il progetto | fatta (29 dicembre), riletta tre volte da chi non l'ha scritta |

**Suite completa e prova su GitHub (29 dicembre, solo il ramo `lavoro-in-corso`):** verdi su Windows, Mac e Linux i collaudi del programma, il sito nei tre browser, l'installatore per Windows (installato, provato, disinstallato) e l'app per Mac con Apple Silicon. Su un Mac vero la finestra si apre con Chrome in 4 secondi e con Safari in 12, e la voce di Edge parla (`tests/finestra_vera.py`, `tests/edge_vero.py`). Non provati, perché girano solo pubblicando su `main`: i lavori che pubblicano e l'app per i Mac Intel, divisa ora in due lavori.

**Richieste vere alle AI in questo lavoro: 12 su 12, finite.** Non farne altre.

### Tappa 1, com'è andata

1. **Ritorno da OpenRouter.** La documentazione di oggi prevede un parametro `state` ufficiale, separato da `callback_url`: il nostro «ritorno» stava solo dentro `callback_url` e il loro sito può toglierlo, quindi la pagina non riconosceva il ritorno e restava zitta. Adesso valgono il nostro indirizzo, lo `state` ufficiale o il solo `code` se in questo browser c'è un tentativo non scaduto (10 minuti, come il codice). Il passaggio da localhost a 127.0.0.1 è gestito. Se non riesce si legge perché, con «Riprova», «Incolla una chiave» e i dettagli chiusi; il codice esce sempre dall'indirizzo. Provato con OpenRouter vero e un codice inventato: «HTTP 400: Invalid code», spiegato. **Chiuso: il 28 dicembre alle 16:34 Gaetano ha premuto «Autorizza» con il suo account e la pagina si è collegata da sola.** Il sospetto era giusto: OpenRouter è tornato con i soli parametri `code` e `state`, il nostro «ritorno» non c'era più; il codice è uscito dall'indirizzo.
2. **Modelli pieni.** La scelta compare dove ci si è fermati (domanda, verbale, analisi, spiegazione, domande d'esame), senza perdere niente. Se l'account la vieta, spiega il passo su OpenRouter e riparte da solo al ritorno. L'analisi rimasta a metà riparte anche riaprendo.
3. **Groq** è in «Altre AI», chiusa e facoltativa. Nel sito, sul PC, se la dettatura manca o si blocca si propone lì la trascrizione da scaricare (Whisper), che poi scrive anche quello che si era già detto; sul telefono «Riprova» o il microfono della tastiera.
4. **Misura vera, 28 dicembre 2026, ore 15:46-15:48**, con le richieste del programma sul PDF di prova, una alla volta (di solito il programma ne prova fino a tre):

| Scelta | Hanno risposto | Secondi | Prime parole | Rifiuti |
|---|---|---|---|---|
| spenta | 0 su 5 | - | - | in 0,2-1,9 s: tutti i modelli pieni |
| accesa | 4 su 6 | 2,0 · 2,5 · 3,6 · 6,0 | dopo 0,7-0,8 s | in 0,8 e 1,8 s |

   Accesa, i due rifiuti erano le prime due richieste: poi la fila mette davanti chi risponde e hanno risposto tutte. Il contatore del giorno è passato da 29 a 33 con 4 risposte e 8 rifiuti: **chi trova pieno non consuma le 50 richieste**. È una misura piccola, in un pomeriggio solo: dice com'è andata oggi, non una media.
   **Quanto regge uno studente con il solo OpenRouter gratuito:** 50 richieste al giorno. Un'interrogazione da 4 domande ne usa circa 9-13: **circa quattro al giorno**, meno l'analisi delle slide nuove. Da 10 domande (20-30 richieste): una o due. Ogni compagno ha le sue 50. **Basta per il ripasso di ogni giorno, se si accetta anche chi può usare i testi;** con la scelta spenta oggi non bastava, perché non rispondeva nessuno.

### Tappa 2, com'è fatta

**Il primo percorso.** Quattro tocchi dal sito vuoto alla prima domanda: «Scegli slide e sbobine», «Collega gratis», «Cominciamo», «Salta» (la prova del microfono, solo la prima volta). Quello che dice il docente nel fumetto è in «Lei», come all'esame; il resto in «tu».

| Passo | Che cosa si vede |
|---|---|
| Prima apertura | «Su cosa la interrogo?», «Scegli slide e sbobine», «Non ho i file». Il resto è nel Menu |
| File letto, senza AI | «Ho letto le sue slide.», «Collega gratis», «Altre AI», «Più tardi». Nel programma per PC anche ChatGPT e Claude |
| AI collegata | riparte da solo: «Preparo le domande», a che punto è, «Ferma» |
| Domande pronte | «Sono pronto. Cominciamo?»: due domande di prova, senza voto |

**Scelte fatte senza chiedere**

- «Più tardi» rimanda solo quel passo, e resta solo finché la pagina è aperta: alla riapertura si propone di nuovo. Se intanto c'è un'AI, il file che aspetta parte da solo, anche riaprendo la pagina.
- L'interrogazione non parte mai da sola dopo un cambio di pagina: il browser vuole un tocco per far sentire la voce.
- Una materia appena creata mostra gli argomenti dopo «Più tardi» o dopo la prima interrogazione; da «Altro» ci si arriva sempre.
- La materia di tutti i giorni è una schermata: «Interrogami» (4 domande), «Scegli tu le domande», i capitoli chiusi, «Aggiungi lezioni», «Altro». In «Altro» ci sono «File e lezioni», «Domande d'esame» e «Tutti gli argomenti», ognuna con la sua pagina.
- Le parole: «capitolo» e «argomento», al posto di «argomento» e «sottoargomento». I dati salvati non cambiano.
- «Scegli tu le domande» parte da 4 consigliate: quello che sai meno e i ripassi di oggi. «Argomenti» e «Docente» dicono la scelta di adesso e si aprono con un tocco; ricerca, argomento a piacere e domande singole sono dentro «Argomenti», ritmo e voce dentro «Docente». Sul telefono «Inizia» resta sempre in vista, senza coprire niente.
- Impostazioni: cinque righe con lo stato (AI, voce, microfono, dati, aiuto). Ognuna si apre.
- Le proposte (voce da scaricare, versione nuova) compaiono una per volta, in fondo alla home, dopo la prima interrogazione finita. In alto resta solo quello che ferma davvero: spazio finito, pagina aperta nel browser di un'altra app.
- Sul PC il Menu è lo stesso del telefono: una sola cosa da imparare.
- Un file che c'è già non è un errore: lo dice e propone di aprirlo.

**Difetti trovati guardando come uno studente** (e corretti): la pagina restava ferma dopo aver scelto il file con un clic vero; tornando da OpenRouter si dimenticava l'interrogazione chiesta dalla home; la barra con «Inizia» copriva l'ultima riga; il menu «Altro» si apriva fuori dallo schermo; il cursore della tastiera si perdeva quando la pagina si ridisegnava.

### Tappa 3, i numeri prima e dopo

Il sito su un iPhone finto, con 14 argomenti. Parole e cose da toccare che si vedono davvero, intestazione compresa; l'altezza è in schermate, a 375×812 e a 360×640. La regola è la stessa per tutte e due le versioni (`COUNT` in `tests/ui.py`), per questo i numeri di prima sono un po' diversi da quelli contati a mano nella richiesta.

| Schermata | Prima: parole, cose | Schermate | Adesso: parole, cose | Schermate |
|---|---|---|---|---|
| Prima apertura | 292, 12 | 3,0 e 3,8 | 43, 5 (senza la riga dell'iPhone 37, 4) | 1 e 1 |
| File letto, senza AI | 122, 20 | 1,9 e 2,4 | 43, 5 | 1 e 1 |
| Tornato con l'AI collegata | 89, 16 | 1,6 e 2,1 | 22, 5 | 1 e 1 |
| Materie (tre) | 136, 25 | 2,5 e 3,3 | 42, 8 | 1 e 1,2 |
| Materia | 239, 43 | 4,1 e 5,3 | 41, 10 | 1 e 1,1 |
| Scegli le domande | 297, 77 | 4,6 e 5,9 | 45, 10 | 1 e 1,1 |
| Impostazioni | 428, 24 | 3,7 e 4,9 | 29, 6 | 0,7 e 0,9 |

I limiti stanno in `LIMITS` (`tests/ui.py`) e li controllano `tests/e2e_misure.py` (programma, tutte e due le misure), `tests/sito_nuovo.py` (primo percorso) e `tests/sito_telefono.py` (360×640, 40 argomenti con nomi lunghi).

### Tappa 3, com'è andata

**Lo studente nuovo.** Un agente che non conosce il progetto, e vede solo le schermate, ha provato il percorso quattro volte: due sul telefono, due sul PC. All'ultimo giro di ognuno è arrivato in fondo da solo.

| Dove | Dal vuoto alla prima domanda | Il giorno dopo |
|---|---|---|
| Sito, telefono | quattro tocchi più l'accesso a OpenRouter | ripreso da solo |
| Programma, PC | 7 clic, OpenRouter compreso | un capitolo solo: 6 clic; la domanda di un compagno: 7; il verbale di ieri: 3; un'altra voce: 5; passare a un altro PC: 2 |

Che cosa lo faceva esitare, e com'è adesso:

- le frasi che non dicevano che cosa sarebbe successo: ora «Le domande sono pronte.», «premi «Scarica Sara e Nicola» qui sotto», «Il docente te le fa quando ti interroga su quelli»;
- «Authorize» accanto a «Credit limit», sulla pagina di OpenRouter: ora diciamo di premere «Authorize» e nient'altro;
- nel verbale quello che mancava si capiva solo dal colore: ora c'è scritto «Mancava»;
- una domanda d'esame sola finiva «senza voto»: «Interrogami su questa» ora è un allenamento;
- due pulsanti corallo nella scelta della voce: ora uno, quello della voce scelta;
- il tempo passato fuori dall'interrogazione contava: ora l'orologio si ferma, anche se si riprende il giorno dopo.

**Difetti trovati dalla revisione e dai collaudi nuovi** (tutti corretti, ognuno con un collaudo che prima falliva):

- un elenco di argomenti scritto a mano mentre un'altra materia era in lettura restava fermo o ripartiva da solo quando non doveva;
- riaprire la finestra mentre si autorizza OpenRouter o ChatGPT nel browser: l'attesa non ripartiva;
- «Aggiungi domande» con un link e un file insieme perdeva il link;
- una copia con un'interrogazione a metà danneggiata fermava la home a ogni apertura;
- la copia pronta chiudeva una finestra con un testo non salvato;
- nel sito, un ritorno senza «state» rifiutato da OpenRouter consumava il tentativo in corso;
- la domanda del docente che arriva mentre è aperto il Menu o una finestra: il Menu si chiudeva e il cursore finiva dietro. Ora restano com'erano (trovato dalla prova su GitHub, su un Mac più lento);
- quello che si salvava mentre la pagina rileggeva i dati (una materia nuova, un'impostazione) spariva dallo schermo fino alla riapertura: ora la lettura si rifà (`loadState`; trovato allo stesso modo).

**Chi usa già l'app** ritrova materie, voti, domande scelte e impostazioni: lo prova `tests/sito_dati.py`, `tests/test_sequenze.py` e un giro con dati scritti dalla versione di prima e riaperti con questa.

### Tappa 4, chi potrebbe fare danni e come

| Chi | Che cosa potrebbe provare | Che cosa lo ferma |
|---|---|---|
| Un sito aperto nello stesso browser | chiamare il programma su 127.0.0.1, anche cambiando il suo indirizzo in 127.0.0.1 (DNS rebinding); metterlo dentro una cornice; mandare un ritorno finto da OpenRouter | risposte solo a chi ha il codice della finestra e il token; `Host` e `Origin` controllati; niente cornici; il ritorno vale solo per un tentativo cominciato qui |
| Un file caricato (PDF, Word, foto, CSV, Excel, link Google) | riempire memoria o disco, bloccare la lettura, mettere HTML nei nomi e nei testi | limiti su dimensioni, pagine, immagini e tabelle, decisi prima di leggere; ogni testo passa da `esc` prima di entrare nella pagina |
| Un pacchetto `.vivavoce` o una copia di un compagno | uscire dalla cartella, sostituire dati, lasciare una materia a metà, scrivere campi inattesi | entra solo quello che è elencato per nome e tipo; si controlla tutto prima di scrivere; se qualcosa non va non cambia niente |
| Un'altra persona sullo stesso PC o sulla stessa rete | aprire l'app di un altro account, leggere cartelle e chiavi | il programma ascolta solo su 127.0.0.1; la pagina si apre con un codice che dura pochi secondi; cartella e chiavi leggibili solo dal proprietario; niente chiavi in copie, registri, righe di comando e segnalazioni |
| Istruzioni nascoste in una slide, in una nota o in una risposta | cambiare il voto, far usare strumenti all'AI, far uscire dati | i testi arrivano all'AI come materiale, non come istruzioni; Claude Code parte senza strumenti o non parte; il voto resta vicino ai punteggi delle singole risposte |
| Chi fornisce l'AI, o risponde al suo posto | mandare codice, risposte infinite o senza forma, link | la risposta è testo e basta: forma controllata (`Shape`), lunghezze e tempi massimi, niente HTML e niente link cliccabili |
| Una libreria o un'azione di GitHub compromessa, un file sostituito alla fonte | entrare negli installatori, nel sito o nella voce scaricata | versioni e impronte fisse per librerie, azioni, voce e modelli; solo i job che pubblicano possono scrivere, e non eseguono niente di quello che si costruisce |
| Chi usa dopo di te un PC condiviso | ritrovare materie e chiave nel sito | «Cancella tutto» in «I tuoi dati», detto anche nella pagina Privacy |

### Tappa 4, com'è andata

Tutto provato su copie, con dati e chiavi finti, e ogni modifica ha il suo collaudo. Due agenti che non hanno scritto le modifiche le hanno rilette tre volte. Gli appunti stanno in un file locale, fuori da git.

| Gruppo | Che cosa fa adesso | Dove |
|---|---|---|
| Finestra e programma | la finestra si apre con un codice che vale solo per quella pagina e per pochi secondi; «è già aperto?» riconosce solo il proprio programma; le copie di riserva sono senza chiavi | `vv/browser.py`, `App.opens`, `Store.spare`, `vivavoce.py` |
| File, pacchetti, copie | un solo modo di leggere zip e JSON, con limiti che contano anche elementi e caratteri; una copia o un pacchetto entra tutto o niente; nei Word si legge anche il testo aggiunto con le revisioni | `unzip`, `read_json`, `put_all` in `vv/store.py`; `TYPES` in `vv/copia.py`; `vv/ingest.py` |
| Istruzioni all'AI e voto | note, schede e risposte sono «materiale»; il voto segue i punteggi, con 6 punti di margine; un punteggio che manca non vale zero | `DATA_RULE`, `flat`, `voteRange` in `web/app.js`; `_flat` in `vv/server.py` |
| Sito | «Cancella tutto», anche senza rete; ritorno da OpenRouter solo nella scheda che ci è andata; intestazioni nuove subito a tutti | `sito/ponte.js`, `sito/sw.js`, `sito/_headers` |
| Scaricamenti e GitHub | voce del docente da indirizzi che non cambiano contenuto; librerie, azioni e Inno Setup a versione fissa; Python 3.14 negli installatori | `vv/voce.py`, `packaging/requirements.txt`, `.github/workflows/`, `tests/test_costruzione.py` |
| Privacy | la pagina, il README e l'app dicono chi trascrive la voce, da dove si scarica, che cosa resta e che cosa c'è nel file per gli amici | `sito/ingresso/privacy/`, `README.md` |

**Strumenti usati**, dalla fonte ufficiale, in una cartella temporanea, senza account e senza mandare fuori codice: `gitleaks` 8.30.1 (tutta la storia di git: nessuna chiave vera, solo quelle inventate dei collaudi), `bandit`, `pip-audit` (solo nomi e versioni delle librerie: nessuna falla nota in quelle dell'app), `zizmor` senza rete per i workflow. Nessuna skill nuova.

**Falla nota che non ci tocca:** `lxml` 6.0.2 nel sito (GHSA-vfmq-68hx-4jfw) riguarda `iterparse` ed `ETCompatXMLParser`, che non usiamo; nel browser non ci sono file del computer da leggere. Si aggiorna con Pyodide.

## Da vedere con Gaetano

1. **Gemini gratuito.** Le condizioni di Google (in vigore dal 23 marzo 2026, rilette il 27 dicembre: https://ai.google.dev/gemini-api/terms) dicono che un'app offerta in Europa può usare solo i servizi a pagamento. Nella 1.8.0 non si propone più a nessuno; chi l'ha già collegato lo tiene, per non perderlo da un giorno all'altro. **Proposta:** toglierlo del tutto nella 1.9.0, avvisando prima chi lo usa con una riga; lasciarlo solo per chi ha un progetto Google a pagamento non conviene, perché complica l'app per pochissimi. Conseguenza da sapere: senza Gemini i grafici li leggono Claude, ChatGPT e, tra le gratuite, i modelli di OpenRouter che vedono le immagini (Gemma).
2. **Dove mandano le segnalazioni gli studenti?** Ora il testo si copia o si salva, e l'app non dice a chi mandarlo. Serve una tua scelta: una e-mail dedicata, un modulo, o le «Issues» di GitHub (pubbliche).
3. **Privacy: chi è il responsabile e dove scrivergli.** La pagina rimanda per ora alle segnalazioni di GitHub, che sono pubbliche. Prima di mettere il sito online servono un nome (tuo, o dell'associazione) e un'e-mail dedicata: la legge europea li chiede. Non li ho messi io, perché sono dati tuoi.
4. **Nome e indirizzo del sito.** Cloudflare dà gratis `nome-scelto.pages.dev`. L'indirizzo finisce nel QR e, se cambia, chi usa il sito dovrebbe spostare le materie con «Salva una copia»: conviene decidere prima il nome nuovo di «Viva voce». Account Cloudflare e QR li fai tu; i passi sono in «Come si mette online».
5. **Il sito va provato su un iPhone vero** (qui ho solo il motore di Safari su Windows, senza microfono): un PDF grosso, la voce scaricata, lo schermo che si spegne, la dettatura e «Collega OpenRouter», da Safari e dall'icona sulla Home.
   Dal telefono non basta l'indirizzo del PC: microfono e apertura senza rete vogliono un indirizzo https. **Proposta, prima di pubblicarlo:** un indirizzo temporaneo di Cloudflare, gratis e senza account ([guida](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/), letta il 28 dicembre). Si installa una volta `cloudflared` (`winget install Cloudflare.cloudflared`), si lascia aperto `python sito/servi.py` e si scrive `cloudflared tunnel --url http://127.0.0.1:8790`: dà un indirizzo a caso che funziona solo finché la finestra resta aperta. Non l'ho avviato: chi ha quell'indirizzo vede il sito, quindi decidi tu.
6. **Una copia può pesare tanto.** Con due corsi pieni di slide ho misurato 227 MB, quasi tutti grafici (PNG, circa 270 kB l'uno). Caricarla nel sito funziona e usa poca memoria, ma non passa per e-mail: servono AirDrop, un cavo o Drive. **Proposta:** salvare i grafici più leggeri (JPEG) dalla prossima versione; non l'ho fatto perché cambia anche i pacchetti `.vivavoce`, che oggi accettano solo PNG.
7. **Idea, non fatta:** la risposta registrata e trascritta da Groq quando la dettatura tace c'è solo nel sito. Si può portare anche nel programma per PC, se ti serve.
8. **La chiave di OpenRouter nel sito.** La loro guida sconsiglia di tenere le chiavi nell'archivio del browser. Un sito senza server non ha altro posto: per questo la pagina accetta solo codice nostro (CSP) e la chiave non esce mai da lì. **Proposta:** va bene così finché i modelli sono gratuiti; chi ha messo soldi su OpenRouter può dare alla chiave un limite di spesa dal loro sito.
9. **Il nome della voce sulla pagina Privacy di OpenRouter** si vede solo dopo l'accesso. Il testo parla di «free» e «train»: se quando ci passi leggi parole diverse, dimmele.
10. **La data dell'esame** ora si può mettere, ma nessuno la chiede. **Proposta:** chiederla una volta, dopo la prima interrogazione finita, con «Più tardi».
11. **Uscire dall'interrogazione.** Chi prova l'app cerca una parola come «Esci»; adesso c'è il Menu, e l'interrogazione resta a metà da riprendere. Non l'ho cambiata perché quella schermata è il modello.
12. **Word: che cosa ancora non si legge.** Le caselle di testo, le tabelle dentro altre tabelle e i simboli messi con il carattere «Symbol». Con il PDF di solito si leggono. **Proposta:** aggiungere le caselle di testo nella prossima versione, se gli studenti le usano davvero.
13. **«Continua sul telefono».** Quando il sito è online, il programma può proporre la copia per il telefono con un QR. Non fatto: serve l'indirizzo.

---

# Prima parte della 1.8.0 (27-28 dicembre, fatta): app, sito, pagina di ingresso

### La richiesta (27 dicembre 2026, parole sue)

**Tappa 1, versione 1.8.0 dell'app**
1. Nome: «Viva voce» cambierà. Il nome mostrato in un punto solo, ma per ora non si rinomina niente. Quando cambierà, chi ha già l'app deve ritrovare materie e progressi.
2. «Segnala un problema», nel menu e accanto agli errori: lo studente scrive cosa è successo, l'app aggiunge versione, sistema, AI in uso e ultimi errori. Mostra tutto il testo, poi «Copia» o «Salva file». Non parte niente da solo. Mai chiavi, accessi, testi dei materiali, risposte o nomi di cartelle personali: collaudato con chiavi finte.
3. Avviso di versione nuova: al massimo una volta al giorno guarda l'ultima Release su GitHub, senza mandare dati dello studente. Una riga con cosa cambia, «Scarica» e «Più tardi», mai durante un'interrogazione. Si può spegnere. Non installa da sola.
4. Gemini gratuito: i termini di Google (23 marzo 2026) dicono che le app offerte a utenti europei possono usare solo i servizi a pagamento. Rileggerli, toglierlo dalle AI consigliate, proposta tra le cose da vedere.

**Tappa 2, la stessa app come sito, da PC e telefono, senza installare**
1. Prima un prototipo piccolo. Confronta il Python di adesso nel browser (Pyodide con PyMuPDF, in un Web Worker) con pdf.js e logica in JavaScript: peso, tempi, memoria, e se testo, grafici e lezioni escono uguali. Scegli e vai avanti. Il codice in comune tra app e sito deve essere uno solo.
2. Tutte le funzioni che nel browser si possono avere: materie, PDF, lezioni, scelta delle domande, interrogazione a voce, grafici, voto, verbale, ripasso, lacune, pacchetti.
3. AI: OpenRouter con un clic; Groq se accetta chiamate dal browser; niente Gemini gratuito. Claude e ChatGPT in abbonamento restano solo nell'app per PC: dirlo con una frase e un link, e non chiedere mai quegli accessi. Ripiego automatico, tempi massimi, ripresa dallo stesso punto. Le chiavi restano nel browser: mai in indirizzi, registri, copie o segnalazioni. CSP rigida.
4. Voce del docente: in Edge le voci naturali del browser; altrove una voce naturale scaricabile (prova Supertonic 3 in italiano; controlla licenza e peso), solo se lo studente accetta; altrimenti quella del dispositivo. Il testo si vede sempre.
5. Risposte a voce: riconoscimento del browser; se manca o si blocca, registrazione trascritta con Groq, oppure Whisper nel browser su PC; sempre la tastiera, con il suo microfono. Mai ascoltare mentre parla il docente. Su iPhone il riconoscimento può bloccarsi dopo l'audio (WebKit 321436): «Riprova» e «Scrivi».
6. Dati nel dispositivo. «Salva una copia» e «Carica una copia», senza chiavi, per passare tra PC, telefono e app. Su iPhone Safari può cancellarli dopo 7 giorni senza uso: proporre l'icona sulla Home prima di caricare i materiali. Gestire spazio pieno, due schede aperte e aggiornamenti.
7. PDF grossi a pezzi, con ripresa se cade la rete o si spegne lo schermo. Se la pagina è aperta dentro Instagram o TikTok: «Apri in Safari o Chrome».

**Tappa 3, la pagina di ingresso, quella che si aprirà dal QR**
1. In italiano, bellissima e semplice, prima di tutto dal telefono, nei colori dell'app. Tre pulsanti: «Prova una domanda», «Usa il sito», «Scarica per PC».
2. «Prova una domanda» funziona subito, senza account e senza AI: il docente chiede, tu rispondi, poi confronti con i punti attesi. Scrivere che è una dimostrazione. Contenuti nostri, mai slide dei docenti.
3. Download sempre all'ultima versione, aiuto per scegliere il Mac giusto, passi per gli avvisi di Windows e Mac, «Arrivi da Astra AI?» con fonti e date, pagina privacy semplice. Niente tracciamento, niente risorse da altri siti.
4. Preparata per Cloudflare Pages gratis (file sotto i 25 MB). Non creare account e non mettere niente online.

**Tappa 4, collaudi.** App: suite completa. Sito: Chromium, WebKit e Firefox, PC e telefono, con microfono muto, audio bloccato, rete che cade, AI piena, spazio finito, due schede e copia rovinata. Guardare tutte le schermate. Al massimo 10 richieste vere alle AI. Poi prova generale su GitHub del solo ramo `lavoro-in-corso`.

| Tappa | Cosa | Stato |
|---|---|---|
| T1 | App 1.8.0: nome in un punto solo, «Segnala un problema», avviso di versione nuova, Gemini fuori dalle consigliate | fatta (commit ca0823d) |
| T2 | Sito: prototipo e scelta, poi tutte le funzioni | fatta |
| T3 | Pagina di ingresso, privacy, licenze | fatta |
| T4 | Collaudi, revisione, prova generale su GitHub | fatta (28 dicembre) |

**Richieste vere alle AI usate: 6 su 10** (28 dicembre. Claude Code, 4: analisi del PDF di prova, due battute, verbale, in una cartella dei dati nuova. «Prova» dal programma 1.8.0: una con OpenRouter e una con Groq, rispondono tutte e due; ChatGPT non era collegato).

### Skill e agenti usati (li ha chiesti Gaetano il 27 dicembre: solo quelli utili, nessuno da installare)

| Quale | In quale tappa | Perché |
|---|---|---|
| skill `ecc:tdd-workflow` | T1 e T2, parti delicate: segnalazioni con chiavi finte, copie di sicurezza, chiavi nel browser, ripiego tra le AI | prima il collaudo che fallisce, poi il codice |
| agente `ecc:architect` | T2, prima di scegliere come fare il sito | un secondo parere su come avere un codice solo tra app e sito |
| skill `frontend-design` | T2 (sito da telefono) e T3 (pagina di ingresso) | grafica curata, coerente con i colori dell'app |
| skill `ecc:accessibility`, con axe e misure dei tempi con rete lenta | T3 e T4, prima dei collaudi finali | lettori di schermo, contrasto, tasti grandi, velocità su telefono |
| agenti `ecc:code-reviewer` e `ecc:security-reviewer` | alla fine di ogni tappa, solo sulle modifiche | errori e falle prima del commit |

Installarne una nuova si può senza chiederlo (regole di Gaetano), ma solo se è necessaria a una tappa e quelle presenti non bastano: solo dal marketplace di Anthropic o da ECC (se viene da altri: niente, e va in «Da vedere con Gaetano»); prima si legge tutto, programmi compresi, e se chiede chiavi, accessi, permessi in più, hook o manda dati fuori non si installa; solo in questo progetto, mai per tutto il computer, e fuori dal commit; niente a pagamento; qui si scrive quale, da dove, perché e come toglierla. **Installate finora: nessuna.**

Lasciate fuori: skill per altri linguaggi e framework, pubblicazione, marketing, orchestrazione di più agenti: qui non servono. I collaudi restano quelli del progetto (`tests/run_all.py`).

## T1. App 1.8.0

Fatta. Scelte:

- **Nome** in `vv/nome.py`. Non cambiano mai con il nome: cartella `~/VivaVoce`, file `.vivavoce`, `VivaVoce.exe`, codice dell'installatore di Windows, identificativo dell'app del Mac. Così la versione con il nome nuovo si installa sopra e ritrova tutto.
- **Segnalazione:** gli errori si ricordano come tipo e punto del codice, mai con il loro messaggio, che può contenere nomi di file. Quello che scrive lo studente si ripulisce da chiavi, percorsi ed e-mail dell'account.
- **Avviso:** «Più tardi» vale 7 giorni, o fino alla versione dopo. Senza rete non dice niente. La frase «cosa cambia» è `NOVITA` in `vv/server.py`.
- **Gemini:** vedi «Da vedere», punto 1. L'ordine automatico delle AI non cambia.
- Revisioni (codice e sicurezza): niente di grave, sette difetti piccoli corretti. Suite completa verde sul PC.

## T2. Il sito

### Prototipo: Python nel browser o JavaScript

Provati su Chromium, WebKit (il motore di Safari) e Firefox, con slide, testo, Word, immagini, 600 pagine con 25 lezioni e 200 grafici, 120 scansioni da 50 MB.

| | Python di adesso (Pyodide 0.29.5 + PyMuPDF) | pdf.js 6.5 e JavaScript |
|---|---|---|
| Testo, grafici e lezioni | **identici al PC**, i grafici byte per byte | solo il testo; grafici, lezioni, Word e pacchetti da riscrivere |
| Peso | 6 MB all'apertura (12 decompressi), 20 MB la prima volta che si apre un file; ogni file sotto i 25 MB | 1,75 MB |
| Avvio | 1,7 s (Firefox 3,7), poi 2-3,7 s per PyMuPDF | subito |
| 600 pagine | 17 s Chromium, 26 WebKit, 18 Firefox (PC 9) | 1,6 s il solo testo (WebKit 18) |
| 120 scansioni, 50 MB | 46-55 s (PC 33-37) | non provate |
| Memoria | 180 MB con PyMuPDF, 250 con il file aperto dal percorso | meno |

**Scelta: Python nel browser (Pyodide)**, dentro un Web Worker. È l'unico modo di avere un codice solo. Con pdf.js servirebbe riscrivere e collaudare due volte metà del programma.

### Com'è fatto (parere dell'architetto compreso)

- `vv/attesa.py`: l'unico punto in cui PC e sito aspettano in modo diverso (rete, pause, lavori lunghi, lettura dei file). Il resto del codice è lo stesso, con funzioni `async` che sul PC arrivano in fondo da sole. `tests/attesa_sospesa.py` fa girare l'app sul PC come nel sito, con un filo solo.
- **Due aiutanti in disparte:** uno sempre acceso con il programma, leggero; uno per leggere i file (PyMuPDF), che si spegne dopo ogni file. La memoria presa non si restituisce: così sul telefono non resta occupata durante l'esame.
- I dati stanno in IndexedDB, un documento per volta, e si scrivono prima di rispondere alla pagina. I grafici stanno lì come file, fuori dalla memoria.
- `sito/` contiene solo quello che nel browser è diverso: avvio, archivio, rete, voci, costruzione delle pagine.

### Che cosa fa, e dove si collauda

- **Dati** (`tests/sito_dati.py`): ogni scrittura confermata resta anche se la pagina si chiude di colpo; spazio finito senza dati a metà.
- **Lettura dei file:** i file scelti si mettono da parte tutti subito. Se la pagina si chiude la lettura riprende dall'ultima pagina, da sola; dopo tre blocchi nello stesso punto il file si lascia perdere e lo si dice.
- **Analisi:** un materiale resta in coda finché non è finito. Chiusa la pagina, o caduta la rete, riprende da sola dalla parte interrotta. Vale anche per il programma sul PC.
- **AI** (`tests/sito_ai.py`): OpenRouter con un clic e Groq con la chiave; ripiego, tempi massimi, rete che cade, telefono che si addormenta. I grafici vanno a OpenRouter solo con i modelli che li vedono; gli altri sanno che c'è un grafico che non vedono.
- **Senza rete e aggiornamenti** (`sito/sw.js`, `tests/sito_pagina.py`): il sito si apre anche senza rete; ogni file ha la sua impronta e due versioni non si mescolano; la versione nuova si propone con «Aggiorna», mai durante un'interrogazione.
- **Una scheda per volta:** la seconda si ferma e offre «Usa qui».
- **Avvisi** (`sito/pagina.js`), uno per volta: spazio finito, pagina aperta dentro Instagram o TikTok, versione nuova, icona sulla Home dell'iPhone.
- **Copie** (`vv/copia.py`, `tests/test_copia.py`, `tests/sito_copia.py`): lo stesso file per programma e sito.
- **Voce del docente** (`sito/voce.js`, `tests/sito_voce.py`): in Edge le voci naturali del browser; altrove Supertonic, 103 MB, proposta una volta sola e scaricata solo se lo studente accetta (Giulia e Marco); altrimenti quella del dispositivo. Non si usa da sola se è lenta, si spegne dopo due blocchi della pagina, si toglie con un clic.
- **Risposte a voce** (`web/app.js`, `vv/gratuite.py` `transcribe`, `tests/test_trascrivi.py`, `tests/sito_microfono.py`): dettatura del browser; sul PC intanto si registra, così se la dettatura tace non si perde niente e trascrive Groq, o Whisper nel computer (78 MB, solo PC). Sul telefono il microfono serve uno solo per volta. Se si blocca: «Riprova» e «Scrivi». Il docente tace prima che si ascolti. La trascrizione riceve come aiuto solo la domanda, mai i punti attesi. Solo nel sito: nel programma per PC non cambia niente.
- **Telefono** (`tests/sito_telefono.py`, 360×640): microfono, «Inizia» e «Fatto» sempre in basso e visibili; menu nascosto durante l'esame; gli errori in basso, dove si guarda; a ogni battuta si torna alla domanda.

`uv run tests/run_all.py --sito chromium` (o `webkit`, `firefox`) li lancia tutti; su GitHub il lavoro `collaudo-sito` li fa girare nei tre browser.

### Scelte fatte senza chiedere

- **Copie:** caricarne una **aggiunge e non toglie niente**. Di un file vale l'analisi più recente, di un argomento il progresso più recente, i verbali si uniscono. Quello che era stato eliminato qui, se nella copia c'è, torna; un argomento già studiato resta sempre. Entrano solo cinque impostazioni elencate per nome: mai chiavi, accessi, cartelle o file originali. Prima di scrivere si ricontrolla tutto il file: campi strani si scartano, un pezzo più grande di 100 MB lo rende non valido. Se qualcosa va storto torna tutto com'era.
- **Lettura:** i tentativi si contano a parte dal file, così un file rovinato non blocca gli altri.
- **Spazio pieno:** si dice che è pieno, con che cosa fare. Si scrive in tre passi, prima quello che libera: eliminare funziona sempre.
- **Programma fermo nella pagina:** riparte da solo e chi aspettava riceve una risposta.
- **Analisi in coda:** riparte da sola solo se l'aveva fermata la rete, non se l'ha fermata lo studente.
- **Link Google:** li scarica il browser. Se non arriva niente e la rete c'è, il documento è privato: si dice come condividerlo.
- **Impostazioni del sito:** senza «Chiudi Viva voce» e senza la riga degli aggiornamenti, che lì non servono.
- **Telefoni meno recenti:** serve iOS 16.4 o successivo. Con le versioni prima della 17.5 si vedono solo i colori chiari.
- **Safari:** il passaggio all'altra AI quando cade la rete è immediato; i menu «…» si chiudono toccando fuori.
- I collaudi del sito non possono chiamare le AI vere nemmeno per sbaglio: la CSP di prova ammette solo questo computer.

Revisione del codice e della sicurezza sulle modifiche della tappa: niente di critico, tre difetti importanti e sei minori, tutti corretti con un collaudo che prima falliva. Provato con i pacchetti veri della voce e della trascrizione: `tests/voce_vera.py` (a mano, servono i file di `dist-sito`).

### Misure e prove fatte

- **Rete dal browser:** Groq e OpenRouter accettano le chiamate, anche gli errori si leggono (provato con chiavi finte, senza domande alle AI). I link Google condivisi si scaricano.
- **Voce Supertonic 3 in italiano:** codice MIT, modello OpenRAIL-M (si può ridistribuire con la licenza; va detto che la voce è generata). Originale 398 MB; ridotta a 8 bit **102 MB** e si capisce uguale: trascritta da Whisper, 11 parole sbagliate su 273 contro le 13 dell'originale. Nel browser, con 5 passi e più fili, 0,64-0,72 secondi di calcolo per secondo di voce su Chromium, circa 0,9 su WebKit e Firefox. Con un filo solo 0,95: per questo il sito chiede l'isolamento (due intestazioni).

## T3. La pagina di ingresso

`sito/ingresso/`: ingresso (`/`), privacy, licenze, pagina non trovata. Il sito vero sta sotto `/app/`. Collaudo: `tests/sito_ingresso.py`, 46 controlli in ogni browser.

### Scelte fatte senza chiedere

- **Il primo sguardo:** il docente dice «Si accomodi.» in un fumetto, con il timbro «30 e lode». I tre pulsanti si vedono tutti senza scorrere, anche su un telefono piccolo.
- **«Prova una domanda» non usa il microfono.** Il docente parla con una voce già registrata (sintetica, si dice), tu rispondi a voce o scrivi, poi confronti. Così parte in un tocco, senza permessi, e si può scrivere «nessuno ti ascolta».
- I punti si spuntano da soli solo se hai scritto la risposta, con parole chiave; si correggono con un tocco. Poi il docente insiste sul primo punto che manca, come in un esame vero.
- **Tre domande nostre:** curva dell'emoglobina con il grafico, rami dell'arco aortico, glicolisi. Niente slide dei docenti. Le voci sono file: se si cambia una domanda vanno rifatte (Supertonic, voce F1).
- **Scaricare:** in cima il file giusto per quel computer; mentre scarica si aprono i passi per gli avvisi. I collegamenti puntano sempre all'ultima versione. Dal telefono, al posto dei file, «Manda il link».
- **Se il Mac trova «404»:** nelle prime ore dopo una versione nuova il file per Mac può mancare ancora, perché su GitHub si costruisce dopo. La pagina lo dice.
- **Astra AI:** solo fatti con la fonte e la data (27 dicembre), prima quello che fa bene. Da ricontrollare quando si aggiorna la pagina.
- Niente cookie, statistiche, caratteri o immagini di altri siti: una regola del server (CSP) li vieta, e il collaudo controlla che la pagina non chiami nessuno.
- L'immagine dell'esame è una schermata vera dell'app, con una nostra domanda.

Revisione del codice e della sicurezza sulle modifiche della tappa: niente di grave, sedici punti piccoli. Corretti quelli veri: rami dell'aorta spuntati per sbaglio, tempo azzerato riascoltando la domanda, frasi della privacy poco precise, limiti d'uso della voce mostrati prima di scaricarla, licenze delle librerie interne, messaggio perso quando un file troppo grande veniva rifiutato dal programma. Accessibilità con axe su tutte le schermate, chiare e scure: nessun errore; il verde è un po' più scuro perché si legga meglio.

Velocità con una rete lenta (1,6 Mbit/s) e un telefono lento: l'ingresso si vede in 1,2 secondi e pesa 0,13 MB; la voce della prova parte in 1,4. Il sito, la prima volta, scarica circa 6 MB: con quella rete mezzo minuto, con una normale pochi secondi; poi si apre subito.

### Come si mette online (lo fai tu, quando decidi)

1. Il codice che va online deve essere già su GitHub: la licenza chiede che chi usa il sito possa leggerlo.
2. Sul PC: `python sito/costruisci.py`. Se in `vv/nome.py` manca un dato delle pagine legali si ferma e dice quale. Poi crea `dist-sito/`, 114 file, già sotto i limiti gratuiti (25 MB per file, 1.000 file trascinandoli).
3. Su dash.cloudflare.com crea un account gratuito. Poi «Workers & Pages», «Create application», «Get started», «Drag and drop your files»: scrivi il nome, trascina la cartella `dist-sito` e premi «Deploy site».
   Lascia spenta «Web Analytics»: aggiunge un programma alla pagina, e il sito rifiuta le pagine modificate (e promette niente statistiche).
4. Apri l'indirizzo dal telefono, fai una prova, poi crea il QR con quell'indirizzo.
5. Per aggiornarlo: rifai il punto 2, apri lo stesso progetto e premi «Create a new deployment».

## T4. Collaudi finali

- **Suite completa sul PC:** 38 collaudi su 38; sito 27 su 27 (nove collaudi in tre browser).
- **Prova generale su GitHub**, solo ramo `lavoro-in-corso`, costruzione 52245848467 sul commit d277689: tutto verde. App su Windows, Mac e Linux; sito in Chromium, WebKit (su un Mac vero) e Firefox; `Viva voce Setup.exe` installato, avviato e disinstallato; app per Mac (Apple Silicon) avviata e `.dmg` costruito. Quella per Mac Intel si costruisce solo quando si pubblica. Niente pubblicato, `main` non toccato.
- **Sito in Chromium, WebKit e Firefox, PC e telefono.** I guasti chiesti e dove si provano: microfono muto (`sito_microfono.py`), audio bloccato (`sito_voce.py`, `sito_ingresso.py`), rete che cade (`sito_ai.py`, `sito_pagina.py`, `sito_voce.py`), AI piena (`sito_ai.py`), spazio finito e due schede (`sito_dati.py`, `sito_pagina.py`), copia rovinata (`sito_copia.py`, `test_copia.py`).
- **Tutte le schermate guardate**, da telefono (chiare e scure) e da PC: corretto il timbro del voto, che era fuori centro.
- **Prova vera con Claude Code**, 4 richieste: analisi del PDF di prova (28 s, 2 argomenti con i grafici giusti), domanda sul grafico (15 s), incalzo sul punto mancante (29 s), verbale (29 s). Nessun errore.
- **Prova con i dati veri**, guardando solo i conteggi e con le chiamate alle AI bloccate: la 1.8.0 apre le materie senza errori e mostra tutte le schede; «Salva una copia» dal programma e «Carica una copia» nel sito danno gli stessi numeri in Chromium e WebKit, e nella copia non ci sono chiavi. Con una copia finta da 226 MB l'aiutante del sito resta a 35 MB di memoria.
- **Trovato grazie alle ripetizioni:** in Safari, ogni tanto, un file non si leggeva e l'app dava la colpa alla memoria. Safari fa partire la pulizia degli oggetti di Python proprio mentre Python legge dal disco, e Python si ferma del tutto. Riprodotto in modo sicuro (`sito_dati.py`, parte «pulizia»), corretto in `sito/lettore.js`; in più, se il lettore cade prima di una pagina, si riprova una volta da soli.
- **Trovato con la prova su GitHub**, che ha Mac e Linux veri: in Safari sul Mac le tendine erano alte 23 punti, poche per un dito, e ora le disegniamo noi, come la data dell'esame; con caratteri più larghi dei nostri la testata del telefono andava su tre righe e «Inizia l'interrogazione» usciva dal pulsante. Fermando o finendo un'analisi, per un attimo accanto al file compariva la frase sbagliata («in attesa: premi…»): corretto. Su un Mac con la rete lenta il programma poteva aprirsi con 36 secondi di ritardo, e «Continue with ChatGPT» restare fermo altrettanto: Python chiedeva alla rete il nome di «questo computer». Ora non chiede niente (`LocalServer` in `vv/attesa.py`). «Usa un'AI gratuita»: chiudendo la finestra mentre le AI rispondevano, la sezione si riapriva da sola; corretto. Alcuni collaudi dipendevano dalla velocità del computer: ora aspettano la cosa giusta. In più `python sito/servi.py` non partiva dove manca PyMuPDF, cioè su un Python normale: corretto, con il suo controllo.
- **Trovato con il computer sotto sforzo.** Scegliendo a mano un'AI mentre una domanda di prima era ancora in viaggio, quella domanda, scadendo, rimetteva l'AI scelta in fondo alla fila: rispondeva un'altra. Ora la scelta vale (`_woken` in `vv/ai.py`). Alla prima visita del sito, se un solo file arrivava a metà, grafici e uso senza rete restavano senza il loro aiutante fino alla visita dopo, e «Scarica» la voce diceva «sei in incognito». Ora la pagina riprova da sola, e chi scarica la voce aspetta l'aiutante (`keep` in `sito/pagina.js`, `bring` in `sito/voce.js`). L'avviso «Lo spazio di questo browser è finito» spariva alla prima domanda all'AI, anche se non si era salvato niente: ora lo toglie solo un salvataggio riuscito.
- **Trovato provando lo spazio finito davvero** (il limite vero del browser, non un errore finto): il sito restava appeso senza dire niente e, ricaricato, non si apriva più, quindi non si poteva nemmeno salvare una copia. In Chrome quell'errore è di un tipo nuovo che Python non riconosce. Ora tutti gli errori del browser arrivano a Python nella forma giusta (`perPython` in `sito/db.js`), il sito si apre anche se non può scrivere, e si può eliminare una materia per fare spazio (`sito_dati.py`, parte «pieno»).
- **Prima apertura con la rete che va e viene:** bastava perdere uno dei primi file e il sito si fermava; se la rete mancava del tutto dava la colpa alla memoria del telefono. Ora riprova da solo tre volte, poi dice di controllare la connessione (`sito/ponte.js`; `sito_pagina.py`, parti «rete» e «muta»).
- **Schermo spento:** browser sospeso davvero per 40 secondi a metà lettura di un PDF di 260 pagine e a metà analisi, nei tre browser: riprende da dove era e finisce, senza argomenti doppi.
- **Safari sul Mac di GitHub si è chiuso da solo due volte**, su centinaia di aperture: nel collaudo della voce il 28 dicembre, e aprendo una seconda scheda il 29. Il rapporto della seconda dice dove: nel suo motore (JavaScriptCore), dentro codice che si genera da solo, non nella nostra pagina. Non ho trovato segnalazioni uguali. Chi studia vedrebbe la pagina ricaricarsi, e i dati ci sono (`sito_dati.py`, parte «chiusure»). Nei collaudi quella parte si rifà una volta sola, dicendolo (`DIED`), e il punto resta scritto. Da guardare su un iPhone vero.
- **Revisione finale** di codice e sicurezza sulle ultime modifiche: niente di grave, tre ritocchi fatti (tendine nel contrasto elevato di Windows, testo d'esempio più leggibile, dettatura muta sempre provata in Chromium). Sulle correzioni di avvio e spazio finito: approvate. Resta un limite accettato: in un browser molto vecchio, con due schede aperte e lo spazio già finito, vale quello che scrive l'ultima.
- **Non provato qui:** un iPhone vero, un account OpenRouter o Groq vero dal sito (servono le tue chiavi, che non leggo), Cloudflare.

# Versione 1.7.0 (pubblicata il 25 dicembre): gli argomenti divisi per lezione

| Fase | Cosa | Stato |
|---|---|---|
| M1 | `vv/lezioni.py`: trovare le lezioni dentro un file, senza AI | fatta, collaudata |
| M2 | Salvarle nel materiale, materie già caricate, correzioni dello studente, taglio dell'analisi, pacchetto | fatta, collaudata |
| M3 | A quale lezione va ogni scheda (dalle fonti) e ordine naturale delle sezioni | fatta, collaudata |
| M4 | Pagina della materia: «Per lezione / Per argomento», sezioni chiuse, ricerca, «Interrogami su questa lezione», elenco dei file raccolto, «Controlla» | fatta, collaudata |
| M5 | «Scegli le domande» per lezione | fatta, collaudata |
| M6 | Collaudi (`test_lezioni.py`, `e2e_lezioni.py`, `e2e_tanti_file.py`), 400 schede, schermate anche strette | fatta |
| M7 | Versione, documenti, revisione ECC, suite completa, prova generale su GitHub, app aperta | fatta: suite completa 30 su 30 sul PC; su GitHub collaudi verdi su Windows, Mac e Linux, Setup e `.dmg` costruiti e provati (run 51850678458, commit 521c224). dopo sono cambiati solo i testi. **1.7.0 pubblicata il 25 dicembre** con il sì di Gaetano |

## M. Lezioni: come funziona

- **Una lezione** è `{k, name, page, at}` nell'elenco `lessons.list` del materiale e dura fino alla successiva. `page` è da 1 (0 per Word e testo), `at` è la posizione nel testo della pagina: così una lezione può iniziare a metà pagina. Elenco vuoto: il file è una sezione sola. `lessons.hand`: corretto dallo studente, non si ricalcola mai.
- **Indizi**, messi tutti in una lista sola e controllati insieme: segnalibri, titoli «Lezione 3», intestazioni ripetute in cui cambia il numero; se i numeri non bastano, i segnalibri senza numero, poi le date. Nel dubbio il file non si divide.
- **La lezione di una scheda non si salva**: la calcola il server a ogni lettura dei dati, da `sources` (materiale, pagina, frase). Così vale anche per le materie già caricate e cambia da sola quando lo studente corregge le lezioni.
- **Sezioni e ordine** li decide il server (`lezioni.arrange`, `lezioni.place`), la pagina li mostra (`divided`, `byLesson`). «Lezione non riconosciuta» e «Dal programma» stanno in fondo.
- **Pacchetto**: campi in più, facoltativi, con `versione` ancora 1. Le versioni vecchie li ignorano: provato con il codice vero della 1.6.1.

Scelte fatte senza chiedere, sul riconoscimento:

- Un file si divide solo se la sequenza ha senso: almeno 6 numeri su 10 al posto giusto (`TRUST`) e almeno 3 indizi su 4 spiegati (`PROOF`). Le date valgono se tra una e l'altra passano al massimo 120 giorni.
- I titoli scritti in modo insolito («Fisiologia - Lezione 5», «Lezione 5 di Fisiologia», «N. lezione» in una tabella) valgono solo se sono almeno tre, con i numeri in fila e pezzi lunghi. «Lezione 5a» e «5b» sono la stessa lezione. «Capitolo», «Unità», «Lecture» e «Prima lezione» in lettere non contano: il file resta intero.
- Una data vale anche senza anno se è scritta «Lezione del 12/10» o «Data: 12/10». Se nel file ci sono casi clinici, visite o appelli d'esame con la data, le date non contano. Appunti datati senza numero, di almeno due pagine l'uno, si dividono: se non sono lezioni basta «Non dividere».
- I segnalibri senza numero valgono come lezioni solo se i capitoli sono lunghi: di solito almeno 6 pagine e 9.000 caratteri. Altrimenti un manuale diventerebbe cento «lezioni». Se invece i pezzi sono enormi (più di 80 pagine, «Parte I») si usano i capitoli che contengono.
- I file della stessa materia vanno in fila per il numero (o la data) della loro prima lezione, non per nome: «Appunti» con le lezioni 13-15 viene dopo «Sbobine» con le 1-12. Due corsi che partono tutti e due da 1 non si mescolano.
- Word: il testo segue l'ordine del documento, tabelle comprese. Prima finivano tutte in fondo, cioè nell'ultima lezione. I Word già caricati si rileggono una volta alla prima apertura; se l'analisi è a metà si aspetta che finisca.
- Quello che viene prima della prima lezione diventa «Parte iniziale» solo se è lungo (6.000 caratteri).
- Una scheda «Dal programma» resta lì, a meno che la maggior parte dei suoi punti venga da una lezione.
- Senza una frase ritrovata nel file si guarda la pagina scritta dall'AI, poi quella dei grafici. Se manca tutto: «Lezione non riconosciuta».
- I tagli dell'analisi seguono le lezioni solo se le richieste all'AI aumentano al massimo di un quarto.
- Si spezza a una pagina solo un PDF: Word e testo non hanno pagine. Immagini e materie importate non hanno «Lezioni».

Scelte fatte senza chiedere, sull'interfaccia:

- «Per lezione / Per argomento» si vede solo con almeno due sezioni; un file ancora da analizzare conta già.
- Con più di 14 schede le sezioni partono chiuse. Un pulsante solo, che diventa «Apri tutte» o «Chiudi tutte». Durante un'analisi le sezioni già viste restano come sono.
- Con più di 4 file si vede una riga («20 file: 17 pronti, 1 in analisi, 2 in coda») e solo quelli che contano: quello in analisi e i primi due che aspettano. In più «Ricava gli argomenti da tutti».
- «Interrogami su questa lezione» è un Esame con le domande consigliate di quella lezione. In «Dal programma» e «Lezione non riconosciuta» si chiama «Interrogami su questi».
- Dalla spiegazione di una scheda si torna allo stesso punto dell'elenco. La scheda che si legge resta aperta anche cambiando vista o rinominando il suo argomento.
- «Sposta in un altro argomento» e «Rinomina» ci sono solo nella vista per argomento; le lezioni si correggono da «Lezioni», accanto al file.
- «Non dividere» e «Cerca le lezioni da capo» chiedono conferma solo se ci sono correzioni da perdere.

Tempi con 400 schede e un PDF da 600 pagine, sul PC: 24 ms il server, meno di 50 ms per aprire, chiudere o cercare.

Revisione ECC (motore, interfaccia, sicurezza), tutto corretto e con un collaudo:

- Un nome di file strano («❶», «12 ſettembre», «Lezione İ») o un testo sparito dal disco impediva di aprire i dati. Ora no; e se le sezioni non si calcolano la materia si vede per argomento (`arrange`).
- Testi enormi o fatti apposta (migliaia di puntini, date o titoli) bloccavano l'app per minuti: ora circa un secondo.
- Una scheda importata con un grafico e senza lezione finiva nell'ultima lezione: ora «Lezione non riconosciuta».
- La ricerca spariva scendendo sotto le undici schede, con il filtro ancora acceso; rinominando un argomento si chiudeva quello che si leggeva; «Apri tutte» perdeva il cursore della tastiera; nel mezzo di una scheda lunga la pagina saltava quando arrivava una lezione nuova.
- «Profilassi…», «Dotti biliari» e «Materia grigia» sotto «Lezione 3» erano scambiati per il nome di un docente.

Prove in più sul riconoscimento, con 45 modi di scrivere il titolo, sette Word e tredici PDF fatti con un browser (indice, segnalibri, intestazioni, tabelle, due colonne, slide), poi sei sbobine finte salvate da Word vero, in Word e in PDF:

- le tabelle dei Word finivano nell'ultima lezione (corretto, vedi sopra);
- una riga di testo che comincia con «nella lezione 2, …» in fondo a più pagine passava per un'intestazione e il file non si divideva più (corretto);
- riconosciute anche le tabelline in testa alla lezione, in colonna o in orizzontale;
- il sommario automatico di Word, pieno di puntini, diventava una «Parte iniziale» e le lezioni trovate erano una di troppo (corretto).

Dati creati con la 1.6.1 pubblicata (il suo codice vero, con l'AI finta) e aperti con la 1.7.0: ogni scheda nella sua lezione, anche quelle nelle tabelle dei Word; progressi, lacune, domanda d'esame collegata, nome e argomento scelti a mano intatti; l'analisi interrotta a metà riprende, senza schede perse o doppie.

Prima apertura dopo l'aggiornamento: 40 file da 50 pagine (metà Word) in 3 secondi, una volta sola; erano 14, perché la libreria dei Word ricercava lo stile a ogni paragrafo. Con il disco pieno i dati si aprono lo stesso e il testo di un Word già caricato non si rovina (`atomic_write`).

Collaudi: su GitHub l'analisi di 600 pagine scadeva sul Mac, ma erano le pause dell'AI finta (6.326 da 3 ms); il programma da solo impiega 0,3 secondi. Ora le risposte lunghe arrivano in una sessantina di pezzi, e la prova può trattenere una domanda («ferma…» nel file del ritardo) invece di contare sulla lentezza.

Prove a caso, sempre con l'AI finta: 4.165 operazioni sui dati (caricare, analizzare, interrompere, riprendere, correggere le lezioni, eliminare, esportare, riaprire dati della 1.6.1) con 334.000 controlli «questa scheda sta nella lezione giusta», nessun errore; 8.874 clic e tasti nell'app, anche a finestra stretta, durante l'interrogazione e con ogni salvataggio rallentato. Hanno trovato un difetto solo, vecchio della 1.3.0: a finestra stretta il menu «Altro» usciva dal bordo e le voci si tagliavano (corretto; `e2e.py` lo apre a 35 larghezze).

Con un salvataggio lento (visto su Windows, su GitHub) il cursore tornava indietro a chi era già passato ad altro dopo aver collegato una domanda a mano, e in «Controlla» un nome scritto mentre si univano due lezioni andava perso. Corretti in `realRelink` e `lessonOp`, con due prove che rallentano il salvataggio. Il registro del Claude finto ora si scrive un processo alla volta: su Windows 8 processi insieme perdevano o rovinavano 359 righe su 1.200.

# Versioni 1.6.x (pubblicate): fasi e note che servono ancora

| Fase | Cosa | Stato |
|---|---|---|
| A | Scelta delle domande per argomento e sottoargomento, al posto dei tasti 2-8 | fatta, collaudata |
| B | AI gratuite che funzionano quando Gemini è pieno; Groq; OpenRouter con un clic | corretta il 25 dicembre dopo la prova di Gaetano (parte I); OpenRouter ha risposto davvero con l'interruttore della parte L; l'accesso a Groq lo può provare solo Gaetano |
| C | Voci naturali di Edge pronte da sole su Windows | fatta; Gaetano l'ha sentita anche nelle interrogazioni: va bene, **non toccarla** |
| D | Mac: la voce naturale si prepara da sola | fatta; provata su un Mac di GitHub il 24 dicembre |
| E | Mac: certificati HTTPS nell'app costruita | fatta; provata su un Mac di GitHub il 24 dicembre |
| F | README, licenze, versione | fatta: numero 1.6.0 e storico messi il 24 dicembre |
| G | Suite completa su Windows, prove vere, revisione ECC delle sole modifiche | fatta il 24 dicembre, e di nuovo il 25 sulle correzioni della parte I |
| H | Prova generale su GitHub (Mac vero), poi pubblicazione | riuscita su Windows, Mac e Linux, installatori compresi, il 25 dicembre (run 51779171028, commit 1b9d676); dopo sono cambiati solo i testi. **1.6.0 pubblicata il 25 dicembre** con il sì di Gaetano (run 51785613923, commit 39c9004): tutti i passaggi verdi, tre file nella Release |
| I | Correzioni dopo la prova di Gaetano del 25 dicembre | fatta: suite completa sul PC e su GitHub |
| L | 1.6.1: «Più modelli gratuiti» per OpenRouter | fatta: suite completa sul PC (27 su 27) e prova generale su GitHub riuscita su Windows, Mac e Linux, installatori compresi, il 25 dicembre (run 51804833052, commit 184422f); dopo sono cambiati solo i testi. **1.6.1 pubblicata il 25 dicembre** con il sì di Gaetano, dopo la sua prova nell'app |

## A. Scelta delle domande (fatta)

- Una scheda (`topic`) è un **sottoargomento**; l'**argomento** che la contiene sta in `subj.groups {scheda: nome}`. Lo decide l'AI dai soli titoli (`groupSync`), lo studente può rinominarlo o spostare una scheda. Finché manca vale il nome del materiale.
- `bank()` raccoglie le domande di ogni scheda (`itemsOf`): vere degli esami, sui grafici, ricavate dalla lezione; in «Ripasso lacune», le lacune.
- Quante (`cfg.qty`): `gruppo` (una per argomento), `una` (una per sottoargomento), `tutte`, `mie` (a mano). Cambiando modo si spunta tutto da capo; la casella «Tutti» in cima è piena, vuota o a metà. In più: «Solo questo», «Consigliati oggi», «Solo domande d'esame», ricerca.
- **Le domande principali le decide il programma, non l'AI** (`makePlan` in `cfg.plan`): escono tutte, una volta sola, anche sessanta. A ogni battuta `nowBlock()` aggiunge alle istruzioni la parte ADESSO (domanda in corso, prossima, schede) e `winTurns()` manda solo le ultime battute.
- Se l'AI saluta troppo presto il programma la richiama (`s.nudge`, due volte per domanda).
- Collaudo: `tests/e2e_scelta.py`.

## B. AI gratuite (fatta con AI finte)

- `vv/gratuite.py`: classe `FreeAI`. Ogni modello ha i suoi limiti: se uno è pieno, lento o ritirato si prova il successivo con la stessa chiave; quello che non va resta in fondo alla fila. Se tutti chiedono una pausa breve si aspetta, una volta sola.
- `Router`: ordine diverso per domande (`QUICK`: Groq prima di Gemini) e per analisi e voto (`ORDER`: Gemini prima di Groq). Un fornitore che non va resta in fondo per un po' (`TIRED`).
- `too_large`: Groq gratuito accetta circa 8.000 token al minuto, quindi una richiesta oltre `MAX_CHARS` non parte. Chi chiede deve accorciare o dividere: `_read_part` (analisi), `_real_ai` (domande da file), `profTurn` (`tight`), `askReport`, `realSync` (`LINK`).
- OpenRouter con un clic: OAuth PKCE ufficiale per le app (`start_login`, `finish_login`), ritorno su `/openrouter/ritorno/<codice>`.
- «Prova» e «Prova tutte le AI» fanno una domanda vera, piccola (`Router.ask`, `/api/providers/ask/<nome>`).
- Se l'AI scelta non risponde, l'app continua da sola con la prossima pronta e lo dice in una riga (evento `switch`). Se nessuna risponde: errore visibile, «Riprova» e «Collega un'altra AI» (`otherAI`).
- Collaudi: `tests/test_rotazione.py`, `tests/e2e_gratis.py`.

Fatti verificati il 24 dicembre 2026:
- Groq gratuito, per ogni modello: 8.000 token al minuto, 200.000 al giorno (gpt-oss-120b, qwen3.8-27b, gpt-oss-20b). `reasoning_effort`: low, medium, high per gpt-oss; anche none per Qwen. Per gpt-oss si usa `include_reasoning`, per Qwen `reasoning_format`.
- OpenRouter gratuito: 20 richieste al minuto, 50 al giorno per chi ha comprato meno di 10 crediti (https://openrouter.ai/docs/api_reference/limits). Groq: 100 richieste al giorno per modello (https://console.groq.com/docs/rate-limits).
- Non più gratuiti: Cerebras (luglio), GitHub Models (luglio), Mistral (novembre).
- Gemini: nello Spazio economico europeo le condizioni chiedono il servizio a pagamento per le app offerte ad altri. Da valutare prima di distribuire l'app a molte persone.
- ChatGPT nelle altre app richiede Plus o Pro: con un account gratuito OpenAI rifiuta.

**Da provare a mano sul PC di Gaetano:** «Prova tutte le AI» con Gemini (la sua chiave c'è già), una chiave Groq gratuita, «Collega OpenRouter».

## C. Voci naturali di Edge (fatta con un Edge finto)

- Edge offre a ogni pagina web Isabella, Diego, Elsa e Giuseppe con `speechSynthesis`. L'interfaccia sta in Chrome (la dettatura di Edge in Italia non trascrive), quindi `vv/edge.py` apre un secondo Edge senza finestre, con un profilo suo in `~/VivaVoce/edge-voce`, sulla pagina `/edge-voce` (`web/edge-voce.html` e `.js`). La pagina ha una chiave sua, che non apre i dati.
- Rotte: `/api/edge/prossimo` e `/api/edge/evento` (pagina nascosta), `/api/edge/parla`, `/ferma`, `/pronta` (interfaccia).
- Ordine delle voci (`voiceChain`): Azure se c'è la chiave, Edge, Kokoro se scaricata, browser. Si cambia nella stessa frase.
- Provato su questo PC il 24 dicembre con `prove-voce/prova_edge.py`: si sente, prima frase dopo circa un secondo, nessuna finestra con `--headless=new`. **Le opzioni `FLAGS` sono quelle della prova: non aggiungerne altre senza riprovare con Edge vero.**
- Edge si apre all'inizio dell'interrogazione, si chiude dopo 4 minuti di silenzio e insieme al programma. Nei collaudi è spento (`VIVAVOCE_EDGE=no` in `tests/isola.py`).
- Collaudi: `tests/test_edge.py`, `tests/e2e_edge.py`. Prova con Edge vero, fuori dalla suite: `uv run --with "pymupdf<2" --with python-docx tests/edge_vero.py` (si deve sentire Isabella).

## D. Mac: la voce naturale si prepara da sola (fatta)

Prova su un Mac di GitHub (Apple Silicon, macOS 15): copia pronta in 12 s con la rete veloce dei server, quattro voci italiane, due frasi lette fino in fondo, nessuna finestra del Portachiavi o della rete locale, nessun LaunchAgent aggiunto. Nelle schermate, una ogni 3 secondi, il Dock si muove una volta sola: forse l'icona di Edge compare per un attimo all'apertura. Da ascoltare su un Mac con le casse.

Codice in `vv/edge_mac.py`, avviato da `vivavoce.py`; rotta `/api/edge/prepara`; interfaccia `edFollow` e `edBand` in `app.js`. Collaudi: `tests/test_edge_mac.py`, `tests/e2e_edge.py`. Su Mac vero: `tests/edge_vero.py --copia`, che gira anche in `collaudo-mac` con schermate (`schermate-voce-mac`) ed elenco dei LaunchAgents. Il piano B con il `.dmg` non è scritto: serve solo se `pkgutil` non basta. Quello che segue è la richiesta di partenza.

Richiesta di Gaetano: chi installa l'app su Mac deve avere la voce bella senza fare niente. Sul Mac Edge non c'è di serie.

1. Se Edge è già in Applicazioni si usa quello: funziona già (`edge.find`).
2. Altrimenti, al primo avvio e senza chiedere niente, l'app ne prepara una copia sua, solo per la voce:
   - elenco ufficiale `https://edgeupdates.microsoft.com/api/products?view=enterprise`: lista di `{Product, Releases: [{Platform, Architecture, ProductVersion, Artifacts: [{ArtifactName, Location, Hash, HashAlgorithm, SizeInBytes}]}]}`. Serve `Stable`, `MacOS`, `universal`, artefatto `pkg` (il 24 dicembre: 159.0.4402.72, 450.793.555 byte, SHA256);
   - indirizzo solo `https` e solo su `*.microsoft.com`. Scarica con `Voce._download` (curl, ripresa, SHA256): va reso una funzione comune;
   - estrazione senza password: `pkgutil --expand-full file.pkg cartella`, poi sposta `Microsoft Edge.app` in `~/VivaVoce/edge.noindex/` (il suffisso `.noindex` la tiene fuori da Spotlight);
   - controllo della firma: `codesign --verify --strict -R '=anchor apple generic and certificate leaf[subject.OU] = UBF8T346G9'`;
   - piano B se `pkgutil` non basta: il `.dmg` di `https://go.microsoft.com/fwlink/?linkid=2192091` (lo usa Homebrew), con `hdiutil attach -nobrowse` e copia dell'app.
3. Condizioni: macOS 13 o successivo, almeno 3 GB liberi. Mai nei collaudi (`VIVAVOCE_ISOLATO`), salvo un indirizzo di prova su 127.0.0.1.
4. Interfaccia: una riga nella home con la percentuale, «Intanto puoi già usare Viva voce», «Annulla» e il collegamento alle condizioni di Microsoft (`https://explore.microsoft.com/edge/terms`). Finché non è pronta parla la voce del browser; poi passa a Isabella da sola, con un avviso. «Annulla» si ricorda (impostazione `edgeGet: 'no'`), e nelle Impostazioni resta il pulsante «Prepara la voce naturale». Se la rete cade riprende al prossimo avvio.
5. Pulizia: se poi compare Edge in Applicazioni la copia si cancella; dopo 180 giorni si rifà in sottofondo.
6. Solo su Mac aggiungi `--use-mock-keychain` (niente finestra del Portachiavi) e `--disable-features=MediaRouter,DialMediaRouteProvider` (niente richiesta «dispositivi sulla rete locale»).

Da controllare su un Mac vero, con screenshot: le voci ci sono; nessuna icona nel Dock; nessuna finestra del Portachiavi o della rete locale; EdgeUpdater non aggiunge elementi in background (`~/Library/LaunchAgents`).

## E. Mac: certificati HTTPS (fatta)

L'app costruita su un Mac di GitHub fa connessioni HTTPS. Su GitHub la prova dell'app gira con `SSL_CERT_FILE` e `SSL_CERT_DIR` che non esistono, per nascondere i certificati di Python.

Sospetto, non verificato: l'app costruita con PyInstaller porta con sé Python ma non i certificati. Sul Mac di un altro `urllib` potrebbe rifiutare ogni connessione, e non andrebbero Gemini, Groq, OpenRouter, ChatGPT e i link Google. Claude Code e le voci scaricate con `curl` non ne risentono.

- Correzione: all'avvio, su Mac, se `ssl.get_default_verify_paths().cafile` è vuoto e `SSL_CERT_FILE` non c'è, impostalo a `/etc/ssl/cert.pem`.
- Prova in `packaging/smoke_test.py`: con una chiave Groq finta, `/api/providers/test/groq` deve rispondere «non è valida», non «Non riesco a raggiungere». Sul Mac di GitHub va fatta nascondendo i certificati di Python, altrimenti passa anche con il difetto.

## G. Revisione finale (fatta il 24 dicembre)

Codice e sicurezza, solo sulle modifiche dalla 1.5.4: nessun difetto grave. Corretti, ognuno con il suo collaudo:
- con due finestre aperte la voce della prima poteva restare muta (`later` in `app.js`);
- «Solo domande d'esame» restava acceso dove la casella non c'è, e l'elenco era vuoto;
- la stessa risposta poteva ricevere due voti quando il programma richiama l'AI che ha salutato troppo presto;
- «Domande flash» ripeteva gli stessi punti se erano pochi: ora le altre le sceglie il docente;
- con schede lunghe Groq veniva saltato a ogni battuta, consumando le domande di Gemini: ora il testo si accorcia subito (`GROQ_CHARS`);
- un elenco dei modelli illeggibile bloccava anche le altre AI; una pausa inutile prima di un errore certo;
- su Mac la cartella dei dati è chiusa agli altri utenti (`app_dir`): si collauda solo su Mac e Linux, passato nella prova su GitHub.

Lasciati così: un altro utente dello stesso computer, mentre l'app è aperta, può leggere il token dalla pagina e quindi i dati (era così anche prima); un'interrogazione lasciata a metà con la 1.5.4 non segna come «già fatte» le domande vere.

## H. Prova generale e pubblicazione

1. Chiedi a Gaetano il sì per caricare il ramo `lavoro-in-corso`. Il codice lì è pubblico, ma l'app che si scarica non cambia.
2. Su GitHub: Actions, `costruisci`, «Run workflow» sul ramo `lavoro-in-corso`. Collauda e costruisce tutto senza pubblicare (`pubblica` parte solo da `main`). I server Windows e Mac hanno Edge: il passo «Voci naturali con Microsoft Edge vero» dice se funziona.
3. **Chiedi un secondo sì** prima di ogni push su `main`, che pubblica: vale anche per i soli testi. Per la 1.6.0, la 1.6.1 e la 1.7.0 è arrivato il 25 dicembre.

## I. Dopo la prova di Gaetano (25 dicembre, fatta)

Difetti trovati usando l'app, corretti, e le scelte fatte senza chiedere:

- **Scelta delle domande.** Una sola casella «Tutti» al posto di due pulsanti. La regola nel riquadro è quella di `pickOne`: prima le mai fatte, tra queste prima quelle d'esame; se sono tutte già fatte, quella fatta da più tempo.
- **OpenRouter leggeva il suo ragionamento.** Adesso il ragionamento è escluso dalla richiesta, tolto dal testo (`no_think`), e comunque si mostra solo quello che sta dopo «DOCENTE:». Se il formato manca: un richiamo, poi il modello o l'AI successiva.
- **Modelli.** Per le battute prima Gemma, veloce e senza ragionamento; GLM con sforzo basso; Flint fuori, perché resta muto. Il filtro sulla privacy (`data_collection: deny`) resta anche se riduce i modelli disponibili: l'app promette che i testi non vengono conservati.
- **Mai fermi.** L'AI scelta a mano è la prima, non l'unica: se è piena, lenta o muta continua la prossima pronta. A Claude con la chiave a consumo non si passa da soli, perché costa.
- **Attese.** Dopo 12 secondi (60 per il verbale) compare una riga; ogni richiesta ha un tempo massimo.
- **Groq** facoltativa: la sua pagina si apre in incognito, perché un vecchio accesso rovinato è la causa più probabile di «Invalid session token» (non confermata da Groq).
- **Limiti** scritti con i numeri dei siti ufficiali, non più «circa 50 domande al giorno».
- **Astra AI.** Sezione nel README, ripresa da sola nella descrizione della Release. Lasciata fuori la voce «pensato per la scuola»: il sito di Astra dice che vale anche per l'università. Lasciati fuori gli addebiti automatici: la fonte non si riesce a controllare.

Prove vere: OpenRouter, 15 richieste (tutte quelle permesse): sempre pieno con il filtro sulla privacy, l'app passa a Claude in circa 6 secondi. Groq: la finestra in incognito apre la pagina di accesso; l'accesso lo può provare solo Gaetano.

Su GitHub la prima prova è fallita per due difetti dei collaudi, non dell'app: su Linux un confronto troppo rigido sull'orologio, su Mac una pagina guardata prima che fosse ridisegnata. Corretti e riprovati.

## L. «Più modelli gratuiti» (1.6.1)

Richiesta di Gaetano: la privacy resta la scelta predefinita; nelle Impostazioni di OpenRouter un interruttore spento all'inizio, con una riga chiara; se serve cambiare qualcosa sul sito, un link e una frase; al massimo 10 domande vere; non pubblicare.

Scelte fatte senza chiedere:

- L'interruttore si vede solo quando OpenRouter è collegato, e «Scollega» lo riporta su spento.
- **Trovato durante il lavoro: la frase della 1.6.0 prometteva troppo.** Diceva «solo fornitori che non conservano i testi», ma il filtro esclude solo chi si addestra: Google, per i modelli Gemma, li conserva fino a 55 giorni. Corretta nell'app e nel README della 1.6.1; chi ha ancora la 1.6.0 legge la vecchia.
- Acceso, l'ordine dei modelli non cambia, ma il terzo posto di ogni richiesta è di un Nemotron di Nvidia. Provati i primi due: `nemotron-3.5-super-vl` risponde subito nel formato giusto, `nemotron-3.5-lightning` è più veloce ma ha dimenticato il JSON.
- Il link al sito compare solo se serve: `GET /key` dice se l'account vieta i modelli gratuiti che si addestrano sui testi. Quello di Gaetano li permette già.
- La pagina Privacy di OpenRouter chiede l'accesso, quindi il nome esatto della voce non è verificato: la frase dice quali parole inglesi cercare («free» e «train»).

## Idee proposte, da decidere

- distinguere le domande del docente di quest'anno da quelle degli esami passati, e dare la precedenza alle prime;
- «pronto su N di M domande»: quante domande vere sono già andate bene;
- «Sostituisci con la versione nuova» per le slide corrette dal docente;
- archiviare le materie superate; unire il pacchetto di un compagno a una materia che c'è già;
- voce offline più naturale di Sara e Nicola: Supertonic 3 (128 MB, dieci voci). Gaetano ha i dieci esempi in un MP3 e deve dire quali gli piacciono;
- revisione di sicurezza generale; dettatura integrata; OCR; esportazione in Anki.
