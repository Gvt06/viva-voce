# Viva voce

Simulatore d'esame orale. Carichi slide e sbobine, Viva voce ritaglia i grafici e ricava gli argomenti d'esame. Poi un docente AI ti interroga a voce: ti mostra i grafici e ti chiede di interpretarli, incalza sui punti mancanti e alla fine ti lascia il verbale di cosa ripassare; in modalità Esame, con almeno 4 risposte, anche una fascia di voto in trentesimi (per esempio 24-27).

Gira sul tuo computer, che conserva materie, progressi e voti. Per leggere il materiale e valutare le risposte, però, i testi e le immagini vanno all'AI che scegli: vedi «Cosa esce dal computer».

C'è anche una versione che funziona nel browser, da telefono e computer, senza installare niente: vedi «Il sito». È pronta, ma non ancora online.

## Installazione

Non serve installare altro: Python e le librerie sono già dentro.

**Windows 10 o 11**

1. Apri `Viva voce Setup.exe`.
2. Se compare «Windows ha protetto il PC», premi «Ulteriori informazioni» e poi «Esegui comunque».
3. Premi «Avanti» e poi «Fine».

Viva voce si apre da solo, e trovi la sua icona sul desktop e nel menu Start. Non servono permessi di amministratore.

**Mac**

Scegli il file giusto: `Viva voce Mac Apple Silicon.dmg` per i Mac con chip M1 o successivi, `Viva voce Mac Intel.dmg` per quelli più vecchi.

1. Apri il `.dmg` e trascina «Viva voce» nella cartella Applicazioni.
2. Apri l'app. La prima volta macOS la blocca, perché non è firmata da Apple.
3. Vai in Impostazioni di Sistema, poi Privacy e sicurezza, scorri in basso e premi «Apri comunque». Serve solo la prima volta.

Se macOS dice che l'app è «danneggiata», apri il Terminale e scrivi:
`xattr -dr com.apple.quarantine "/Applications/Viva voce.app"`

**Su tutti i sistemi**

Viva voce si apre in una finestra di Google Chrome; se Chrome manca usa Edge, e sul Mac anche Safari. Consigliamo Chrome, perché la dettatura di Edge in Italia spesso non trascrive. Quando chiudi la finestra, il programma si chiude da solo dopo pochi secondi.

## Collegare l'AI

Prima scegli le tue slide: quando le ha lette, Viva voce ti chiede l'AI che fa le domande. Collegata quella, riparte da solo. Se vuoi farlo prima: Menu, Impostazioni, «AI che ti interroga».

**Claude Code** (piano Pro, Max, Ultra, Team o Enterprise)

1. Premi «Collega Claude». Viva voce scarica e installa il programma ufficiale di Anthropic.
2. Si apre la pagina di accesso: entra con il tuo account Claude.
3. Torna su Viva voce, che diventa verde da solo.

Viva voce non vede né salva le tue credenziali. Le interrogazioni consumano i limiti d'uso del tuo piano.

Se sul computer c'è una chiave API di Anthropic (`ANTHROPIC_API_KEY`), Claude Code la userebbe al posto del piano, e la chiave si paga a consumo. Viva voce te lo chiede una volta: «Usa il mio piano» oppure «Usa la chiave». Puoi cambiare idea nelle Impostazioni.

**ChatGPT** (piano Plus o Pro)

1. Premi «Continue with ChatGPT».
2. Nella pagina di OpenAI accedi con il tuo account e conferma l'uso del tuo piano.
3. Torna su Viva voce, che diventa verde da solo.

Viva voce non vede la tua password. Il collegamento resta salvato solo sul tuo computer, e con «Esci» lo cancelli. Con Plus il limite delle 5 ore vale anche per le altre app che usano il tuo piano; l'uso si controlla in «Gestisci l'uso».

Con un account ChatGPT gratuito OpenAI rifiuta il collegamento: Viva voce te lo dice e ti propone un'AI gratuita.

**Senza abbonamento** (gratis)

Ne basta una, ma conviene averne due: se una è piena o non risponde, Viva voce continua da sola con l'altra, dallo stesso punto dell'interrogazione, e te lo dice in una riga.

- **OpenRouter:** premi «Collega gratis». Il suo sito è in inglese: premi la G di Google per entrare con il tuo account, poi «Authorize» per dare il permesso. Non si paga niente: lascia il resto com'è. Nessuna chiave da copiare. Dà 50 richieste gratis al giorno: circa quattro interrogazioni da 4 domande, oppure una o due da 10. I suoi modelli gratuiti sono spesso pieni. Se succede Viva voce te lo dice lì, senza perdere niente, e scegli tu: aspettare, oppure usare anche i modelli che possono conservare i tuoi testi e usarli per addestrarsi. Questa seconda strada è spenta finché non la scegli, e si cambia idea dalle Impostazioni.
- **Groq** (facoltativa, in «Altre AI»): premi «Prendi la chiave gratis», crea la chiave sul sito di Groq e copiala, poi premi «Incolla e prova». È la più veloce, senza carta di credito: 100 richieste al giorno per ogni modello, di solito tre o quattro interrogazioni di 10 domande. La sua pagina si apre in una finestra in incognito, per evitare vecchi accessi rimasti a metà. Il suo sito a volte non fa entrare: se succede usa OpenRouter, Viva voce funziona tutta anche senza Groq.

I limiti di OpenRouter e Groq sono quelli pubblicati sui loro siti, controllati il 25 dicembre 2026: possono cambiare.

**Gemini gratuito non si propone più.** Dal 23 marzo 2026 le [condizioni di Google](https://ai.google.dev/gemini-api/terms) chiedono alle app offerte in Europa di usare solo i servizi a pagamento. Chi l'aveva già collegato per ora può continuare.

Con «Prova tutte le AI» ognuna riceve una domanda vera, e vedi chi risponde e in quanto tempo.

## Come si usa

1. **Scegli le tue slide.** Vanno bene PDF di slide e sbobine, immagini di grafici (PNG o JPG), file Word e testo. La materia prende il nome dal file. Non hai file? Con «Non ho i file» scrivi gli argomenti o incolli un testo.
2. **Viva voce prepara le domande.** L'AI divide il materiale in argomenti d'esame, con quello che c'è da dire, poi descrive ogni grafico e lo collega all'argomento giusto. Sotto ogni punto vedi da quale pagina viene e la frase esatta del materiale. Viva voce controlla che quella frase ci sia davvero; se non la trova scrive «da verificare», e conviene controllare il punto sulle slide.
3. **Cominciamo.** La prima volta sono due domande di prova, senza voto. Rispondi a voce con il microfono grande al centro; se preferisci, premi «Scrivi invece».
4. **Leggi il verbale.** Contiene le lacune di ogni argomento e cosa ripassare. In Esame, con almeno 4 risposte, c'è anche una fascia di voto (per esempio 24-27). Se non sei d'accordo, premi «Non sono d'accordo»: il verbale viene corretto di nuovo da capo, una volta sola, e se le due correzioni sono lontane le vedi entrambe.

**Tutti i giorni.** «Interrogami» fa 4 domande, da quello che sai meno e dai ripassi di oggi. Con «Scegli tu le domande» decidi tutto: Esame, Allenamento, Ripasso lacune o Domande flash; una domanda a caso per lezione, per capitolo o per argomento, tutte, solo quelle di una lezione, oppure scelte a mano; il docente e il ritmo.

Il resto sta in «Altro», nella pagina della materia.

- **File e lezioni.** Se un file contiene più lezioni, Viva voce le riconosce da sola: qui puoi cambiare i nomi, unirle, dividerle a una pagina o scegliere «Non dividere».
- **Domande d'esame.** Sono quelle che il professore ha fatto davvero: Viva voce le collega da sola agli argomenti e il docente le usa per prime. Le scrivi una per riga, oppure le prendi da un PDF, un Word, un Excel, un file di testo, una foto, o da un link di Google Documenti o Fogli condiviso con «Chiunque abbia il link». Prima di aggiungerle vedi l'anteprima. Il file non viene conservato, ma il suo testo va all'AI che hai collegato. Con «Copia le domande» le mandi agli amici, anche senza le slide.
- **Tutti gli argomenti**, con la tua padronanza, la ricerca, e la scelta «Per lezione» o «Per capitolo».
- **Nome, esame e docente.** La data dell'esame, e come interroga il tuo professore: se lo scrivi, il docente lo imita.

Su ogni argomento trovi anche «Spiegamelo con i grafici».

**Grafici da altri programmi**, come pagine web o app interattive: fai gli screenshot e caricali come immagini. Se li scegli insieme diventano un solo materiale. In alternativa apri la pagina, premi Ctrl+P e salvala come PDF.

## Arrivi da Astra AI?

Astra AI è un'app di studio molto apprezzata: 4,6 su 5, con circa 20.000 valutazioni sull'App Store italiano. Qui sotto ci sono alcuni limiti segnalati, ognuno con la sua fonte, e come funziona invece Viva voce.

| Con Astra AI | Con Viva voce |
|---|---|
| **Il costo.** Il piano Plus è a 24 € al mese o 119,99 € all'anno, i crediti in più da 15 a 52 € ([App Store](https://apps.apple.com/it/app/astra-ai-studio-esami/id6751030141)). | Gratis e open source, senza account e senza acquisti. Usi il piano Claude o ChatGPT che hai già, oppure un'AI gratuita. |
| **Il limite che ti ferma prima dell'esame.** Un utente racconta che quello gratuito è finito il giorno prima di un test ([App Store USA](https://apps.apple.com/us/app/astra-ai-study-exam-prep/id6751030141)); un altro, abbonato, che il limite del mese si scopre solo quando è finito ([App Store](https://apps.apple.com/it/app/astra-ai-studio-esami/id6751030141)). | Viva voce non mette limiti. Quelli delle AI gratuite li leggi prima di collegarle. Se un'AI finisce le richieste e ne hai collegata un'altra, l'interrogazione continua con quella, dallo stesso punto. |
| **La voce si paga.** Secondo il [sito di Astra](https://astra-ai.co/it/) la modalità vocale fa parte del piano Plus. | L'interrogazione a voce è gratis per tutti: il docente parla, tu rispondi a voce, e alla fine hai il verbale e, in Esame, una fascia di voto in trentesimi. |
| **Domande troppo facili o fuori programma.** È un rischio segnalato da una [recensione](https://aiera.blog/astra-ai/). | Puoi dare al docente le domande degli appelli veri: le fa per prime. Sotto ogni punto da sapere vedi la pagina e la frase delle tue slide da cui viene. |

Anche in Viva voce risponde un'AI, e può sbagliare: i punti importanti controllali sulle slide. Il programma funziona su Windows e Mac; per il telefono c'è il sito, non ancora online.

Prezzi, valutazioni e recensioni sono stati letti il 25 dicembre 2026 e possono cambiare. Viva voce non ha legami con Astra AI.

## La voce del docente

Isabella, Diego, Elsa e Giuseppe sono voci naturali di Microsoft. Le legge Microsoft Edge, che su Windows c'è già: Viva voce lo usa di nascosto, senza aprire finestre, senza account e senza chiavi. La dettatura resta in Chrome. Sul Mac, se Edge non c'è, Viva voce ne prepara da sola una copia che serve solo per la voce (circa 450 MB, da macOS 13): intanto parla la voce del browser, e se non la vuoi premi «Annulla». Negli altri casi le Impostazioni dicono come averlo.

In alternativa ci sono Sara e Nicola, che si scaricano e parlano anche senza internet, oppure la voce del browser. Chi ha un account Azure può usare la propria chiave.

## Materie pronte da condividere

Una materia già preparata, con i suoi argomenti, si può passare agli amici.

- **Per mandarla:** apri la materia, premi «Altro» e poi «Esporta per gli amici». Nella cartella Download trovi un file `.vivavoce` da mandare a chi vuoi. Contiene gli argomenti, le domande, le domande vere degli esami, le tue note sul docente e i nomi dei tuoi file; i tuoi progressi e i tuoi voti no. I grafici, ritagliati dalle slide del corso, entrano solo se spunti «Includi anche i grafici»: fallo solo se hai il permesso di condividere le slide.
- **Per riceverla:** nel Menu premi «Carica una copia o una materia» e scegli il file. Ci si può far interrogare subito, senza aspettare l'analisi e senza consumare l'AI.

## Il sito

Fa la stessa interrogazione del programma, ma dentro il browser: materie, PDF, lezioni, scelta delle domande, voce, grafici, voto e verbale.

- **I dati restano nel browser.** Non c'è un nostro server. Per passare dal telefono al computer, o dal sito al programma, nelle Impostazioni apri «I tuoi dati» e premi «Salva una copia»; poi, dall'altra parte, «Carica una copia». Nella copia le chiavi delle AI non ci sono.
- **Le AI sono quelle gratuite**, OpenRouter e Groq. Claude e ChatGPT in abbonamento si usano solo con il programma per PC.
- **Su iPhone** serve iOS 16.4 o successivo. Aggiungi il sito alla schermata Home: altrimenti Safari può cancellare i dati dopo sette giorni senza usarlo.
- **La voce del docente** è quella naturale di Edge, oppure una da scaricare (circa 100 MB), oppure quella del dispositivo.

## Dove sono i dati

I dati sono nella cartella `VivaVoce`, dentro la tua cartella utente. Per un backup, o per cambiare computer, premi «Salva una copia» nelle Impostazioni, in «I tuoi dati»; se vuoi tenere anche le chiavi e i file originali, copia quella cartella. Il file `registro.txt` lì dentro serve se qualcosa non funziona.

## Cosa esce dal computer

- **Alle AI che hai collegato** (Anthropic, OpenAI, Google, Groq oppure OpenRouter; se la prima non risponde si continua con le altre): i testi del materiale, le immagini dei grafici, le domande, quello che scrivi sulla materia, i file con le domande d'esame che le dai da leggere (con i nomi che ci sono scritti) e le tue risposte. Ognuna li tratta secondo le sue condizioni. In ogni caso non caricare dati di pazienti. A OpenRouter Viva voce chiede solo fornitori che non usano i testi per addestrare l'AI. Qualcuno può conservarli per un po': Google, per i modelli Gemma, fino a 55 giorni ([pagina di OpenRouter](https://openrouter.ai/google/gemma-4-31b-it:free), letta il 25 dicembre 2026). Se accendi tu «Usa anche i modelli che possono usare i tuoi testi per addestrarsi», alcuni fornitori possono conservarli e usarli per addestrare l'AI.
- **Al servizio di dettatura del browser**: l'audio della tua voce, che Google (Chrome), Microsoft (Edge) o Apple (Safari) trascrivono.
- **Il testo che il docente legge ad alta voce**: a Microsoft con le voci naturali (Edge o Azure); con la voce del browser, spesso al servizio di sintesi di Google, Microsoft o Apple. Resta sul computer solo con la voce offline (Sara e Nicola).
- **Agli amici**, solo se esporti una materia: argomenti, domande, le tue note sul docente e i nomi dei tuoi file. I grafici delle slide entrano solo se lo scegli.

Una volta al giorno il programma guarda su GitHub se c'è una versione nuova: si può spegnere nelle Impostazioni.

Il programma scarica la voce offline (da GitHub, Hugging Face e PyPI) solo quando la chiedi, e il programma di Claude quando lo colleghi. Su un Mac senza Microsoft Edge ne scarica da solo una copia da Microsoft, solo per la voce del docente: puoi annullare. Come per ogni pagina che apri, questi siti vedono il tuo indirizzo IP, e nient'altro di te.

## Segnala un problema

«Segnala un problema» è nel menu e accanto agli errori. Scrivi che cosa è successo: il programma aggiunge versione, sistema, AI in uso e ultimi errori, e ti mostra tutto il testo. Poi lo copi o lo salvi, e lo mandi tu. Non parte niente da solo, e dentro non ci sono chiavi, accessi, testi dei materiali, risposte o nomi delle tue cartelle.

## Aggiornamenti

Quando esce una versione nuova, nella pagina delle materie compare una riga con cosa cambia, «Scarica» e «Più tardi». Il programma non installa niente da solo: scarica il file e aprilo come la prima volta. Materie e progressi restano.

## Problemi frequenti

- **Il microfono non funziona.** Quando il browser chiede l'accesso al microfono, premi «Consenti». Sul Mac controlla anche Impostazioni di Sistema, poi Privacy e sicurezza, poi Microfono.
- **La barra del volume si muove ma non compare il testo.** La dettatura del browser non risponde; capita spesso con Edge. Installa Google Chrome e riapri Viva voce. Nel frattempo clicca nella casella della risposta e detta con il sistema:
  - Windows: tasto Windows + H;
  - Mac: premi due volte il tasto fn.
- **Compare «Viva voce non risponde».** Il programma si è chiuso: riaprilo dalla sua icona.
- **Un'AI gratuita è piena, o le richieste di oggi sono finite.** Collegane un'altra: Viva voce passa da sola a quella libera, anche se ne avevi scelta una a mano.
- **Groq scrive «Invalid session token» o «signup_blocked».** È un problema del suo sito, non tuo. Groq è facoltativa: usa OpenRouter.
- **OpenRouter non si collega.** Viva voce ti dice perché. Premi «Riprova», oppure «Incolla una chiave»: la crei sul sito di OpenRouter e la copi.
- **Il docente non si sente.** Nel mixer del volume di Windows controlla che Microsoft Edge non sia silenziato, poi nelle Impostazioni scegli di nuovo la voce.
- **Mancano le immagini o le caselle di testo di un file Word.** Viva voce non le legge: esporta il file in PDF e carica quello.

## Per chi sviluppa

- **Avvio da sorgente:** `uv run vivavoce.py`. In alternativa usa i file «Avvia Viva voce», che scaricano da soli uv e Python.
- **Collaudi:** `uv run tests/run_all.py`; per il sito aggiungi `--sito chromium`, `webkit` o `firefox`.
- **Sito:** `python sito/costruisci.py --prova` lo prepara in `dist-prova`, `python sito/servi.py dist-prova` lo apre su questo computer.
- **Installatori:** si costruiscono con `.github/workflows/costruisci.yml` oppure con `packaging/costruisci-windows.ps1` e `packaging/costruisci-mac.sh`.

Tutti i dettagli sono in `CLAUDE.md`.

## Licenza

Viva voce è software libero, con la licenza GNU AGPL 3.0 (file `LICENSE`). Il software di altri che contiene o scarica, con le sue licenze, è elencato in `LICENZE-TERZE.md`.
