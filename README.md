# Viva voce

Simulatore d'esame orale. Carichi slide e sbobine, Viva voce ritaglia i grafici e ricava gli argomenti d'esame. Poi un docente AI ti interroga a voce: ti mostra i grafici e ti chiede di interpretarli, incalza sui punti mancanti e alla fine ti lascia il verbale di cosa ripassare; in modalità Esame, con almeno 4 risposte, anche una fascia di voto in trentesimi (per esempio 24-27).

Gira sul tuo computer, che conserva materie, progressi e voti. Per leggere il materiale e valutare le risposte, però, i testi e le immagini vanno all'AI che scegli: vedi «Cosa esce dal computer».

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

**Claude Code** (piano Pro, Max, Ultra, Team o Enterprise)

1. Nella schermata iniziale premi «Collega Claude Code». Viva voce scarica e installa il programma ufficiale di Anthropic.
2. Si apre la pagina di accesso: entra con il tuo account Claude.
3. Torna su Viva voce, che diventa verde da solo.

Viva voce non vede né salva le tue credenziali. Le interrogazioni consumano i limiti d'uso del tuo piano.

Se sul computer c'è una chiave API di Anthropic (`ANTHROPIC_API_KEY`), Claude Code la userebbe al posto del piano, e la chiave si paga a consumo. Viva voce te lo chiede una volta: «Usa il mio piano» oppure «Usa la chiave». Puoi cambiare idea nelle Impostazioni.

**ChatGPT** (piano Plus o Pro)

1. Nella schermata iniziale premi «Continue with ChatGPT».
2. Nella pagina di OpenAI accedi con il tuo account e conferma l'uso del tuo piano.
3. Torna su Viva voce, che diventa verde da solo.

Viva voce non vede la tua password. Il collegamento resta salvato solo sul tuo computer, e con «Esci» lo cancelli. Con Plus il limite delle 5 ore vale anche per le altre app che usano il tuo piano; l'uso si controlla in «Gestisci l'uso».

Con un account ChatGPT gratuito OpenAI rifiuta il collegamento: Viva voce te lo dice e ti propone un'AI gratuita.

**Senza abbonamento** (gratis)

Ne basta una, ma con due non resti mai fermo: se una è piena, Viva voce passa da sola all'altra.

- **OpenRouter:** premi «Collega OpenRouter», accedi e autorizza. Nessuna chiave da copiare. Circa 50 domande al giorno.
- **Groq:** in Impostazioni premi «Prendi la chiave gratis», crea la chiave e copiala, poi premi «Incolla e prova». È la più veloce, senza carta di credito.
- **Gemini:** come Groq, con la chiave gratuita di Google AI Studio. Va bene per analizzare slide con molti grafici. I server gratuiti sono spesso pieni: Viva voce prova da sola gli altri modelli Gemini. L'abbonamento Google AI Plus o Pro qui non aumenta i limiti, perché Google non permette di usarlo in altre app.

Con «Prova tutte le AI» ognuna riceve una domanda vera, e vedi chi risponde e in quanto tempo.

## Come si usa

1. **Crea una materia.** Se scrivi come interroga il tuo professore, il docente lo imita.
2. **Aggiungi il materiale.** Puoi caricare PDF di slide e sbobine, immagini di grafici (PNG o JPG), file Word e testo. I grafici dei PDF vengono ritagliati da soli.
3. **Ricava argomenti e grafici.** L'AI divide il materiale in argomenti d'esame, con i punti attesi. Poi descrive ogni grafico e lo collega all'argomento giusto. Sotto ogni punto vedi da quale pagina viene e la frase esatta del materiale. Viva voce controlla che quella frase ci sia davvero; se non la trova scrive «fonte non trovata», e conviene controllare il punto sulle slide.
4. **Interrogami.** Scegli tra Esame, Allenamento, Ripasso lacune e Domande flash. Con «Scegli le domande» le vedi tutte, divise per argomento e sottoargomento: puoi farne una a caso per argomento o per sottoargomento, tutte, solo quelle di un argomento, oppure sceglierle a mano. Rispondi a voce con il microfono grande al centro; se preferisci, premi «Scrivi invece».
5. **Leggi il verbale.** Contiene le lacune di ogni argomento e cosa ripassare. In Esame, con almeno 4 risposte, c'è anche una fascia di voto (per esempio 24-27). Se non sei d'accordo, premi «Non sono d'accordo»: il verbale viene corretto di nuovo da capo, una volta sola, e se le due correzioni sono lontane le vedi entrambe.

**Domande vere degli esami.** Nella pagina della materia c'è un riquadro dove scrivi, una per riga, le domande che il professore ha fatto davvero. Viva voce le collega da sola agli argomenti e il docente le usa per prime. Con «Copia le domande» le mandi agli amici, anche senza le slide. Con «Aggiungi da file» le prendi da un PDF, un Word, un Excel, un file di testo o una foto, oppure da un link di Google Documenti o Fogli condiviso con «Chiunque abbia il link». Prima di aggiungerle vedi l'anteprima. Il file non viene conservato, ma il suo testo va all'AI che hai collegato.

Su ogni argomento trovi anche «Spiegamelo con i grafici».

**Grafici da altri programmi**, come pagine web o app interattive: fai gli screenshot e caricali come immagini. Se li scegli insieme diventano un solo materiale. In alternativa apri la pagina, premi Ctrl+P e salvala come PDF.

## La voce del docente

Isabella, Diego, Elsa e Giuseppe sono voci naturali di Microsoft. Le legge Microsoft Edge, che su Windows c'è già: Viva voce lo usa di nascosto, senza aprire finestre, senza account e senza chiavi. La dettatura resta in Chrome. Sul Mac, se Edge non c'è, Viva voce ne prepara da sola una copia che serve solo per la voce (circa 450 MB, da macOS 13): intanto parla la voce del browser, e se non la vuoi premi «Annulla». Negli altri casi le Impostazioni dicono come averlo.

In alternativa ci sono Sara e Nicola, che si scaricano e parlano anche senza internet, oppure la voce del browser. Chi ha un account Azure può usare la propria chiave.

## Materie pronte da condividere

Una materia già preparata, con i suoi argomenti, si può passare agli amici.

- **Per mandarla:** apri la materia e premi «Esporta per gli amici». Nella cartella Download trovi un file `.vivavoce` da mandare a chi vuoi. Contiene gli argomenti, le domande e le domande vere degli esami; i tuoi progressi e i tuoi voti no. I grafici, ritagliati dalle slide del corso, entrano solo se spunti «Includi anche i grafici»: fallo solo se hai il permesso di condividere le slide.
- **Per riceverla:** nella schermata delle materie premi «Importa materia» e scegli il file. Ci si può far interrogare subito, senza aspettare l'analisi e senza consumare l'AI.

## Dove sono i dati

I dati sono nella cartella `VivaVoce`, dentro la tua cartella utente. Per un backup o per cambiare computer, copia quella cartella. Il file `registro.txt` lì dentro serve se qualcosa non funziona.

## Cosa esce dal computer

- **All'AI che hai scelto** (Anthropic, OpenAI, Google, Groq oppure OpenRouter): i testi del materiale, le immagini dei grafici, le domande e le tue risposte. Ognuna li tratta secondo le sue condizioni. Con i piani gratuiti, Google e altri possono usarli per migliorare i propri servizi.
- **Al servizio di dettatura del browser**: l'audio della tua voce, che Google (Chrome), Microsoft (Edge) o Apple (Safari) trascrivono.
- **Il testo che il docente legge ad alta voce**: a Microsoft con le voci naturali (Edge o Azure); con la voce del browser, spesso al servizio di sintesi di Google, Microsoft o Apple. Resta sul computer solo con la voce offline (Sara e Nicola).
- **Agli amici**, solo se esporti una materia: argomenti e domande. I grafici delle slide entrano solo se lo scegli.

Il programma scarica anche la voce offline (da GitHub e Hugging Face) solo quando la attivi, e i programmi ufficiali delle AI quando li colleghi.

## Problemi frequenti

- **Il microfono non funziona.** Quando il browser chiede l'accesso al microfono, premi «Consenti». Sul Mac controlla anche Impostazioni di Sistema, poi Privacy e sicurezza, poi Microfono.
- **La barra del volume si muove ma non compare il testo.** La dettatura del browser non risponde; capita spesso con Edge. Installa Google Chrome e riapri Viva voce. Nel frattempo clicca nella casella della risposta e detta con il sistema:
  - Windows: tasto Windows + H;
  - Mac: premi due volte il tasto fn.
- **Compare «Viva voce non risponde».** Il programma si è chiuso: riaprilo dalla sua icona.
- **I server gratuiti di Gemini sono pieni, o le domande di oggi sono finite.** Collega anche Groq o OpenRouter: Viva voce passa da sola a quella libera. Se avevi scelto Gemini a mano, premi «Continua con…» oppure rimetti «Automatica» nelle Impostazioni.
- **Il docente non si sente.** Nel mixer del volume di Windows controlla che Microsoft Edge non sia silenziato, poi nelle Impostazioni scegli di nuovo la voce.
- **Non vedi le immagini di un file Word o PowerPoint.** Viva voce non le legge: esporta il file in PDF e carica quello.

## Per chi sviluppa

- **Avvio da sorgente:** `uv run vivavoce.py`. In alternativa usa i file «Avvia Viva voce», che scaricano da soli uv e Python.
- **Collaudi:** `uv run tests/run_all.py`.
- **Installatori:** si costruiscono con `.github/workflows/costruisci.yml` oppure con `packaging/costruisci-windows.ps1` e `packaging/costruisci-mac.sh`.

Tutti i dettagli sono in `CLAUDE.md`.

## Licenza

Viva voce è software libero, con la licenza GNU AGPL 3.0 (file `LICENSE`). Il software di altri che contiene o scarica, con le sue licenze, è elencato in `LICENZE-TERZE.md`.
