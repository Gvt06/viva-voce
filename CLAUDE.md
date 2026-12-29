# Viva voce: note per Claude Code

Simulatore d'esame orale per studenti di Medicina. Legge PDF, immagini, Word e testo, ed estrae testo e grafici. Poi un'AI ricava gli argomenti d'esame e descrive i grafici. Infine un docente AI interroga a voce, mostra i grafici e, in Esame con almeno 4 risposte, dà una fascia di voto in trentesimi.

È un programma locale: un server Python con stdlib + PyMuPDF + python-docx, e un'interfaccia web senza build, aperta in una finestra di Chrome (Edge se Chrome manca: la sua dettatura in Italia dal 2026 spesso non trascrive). I testi dell'interfaccia e i prompt sono in italiano.

Lo stesso codice (`vv/` e `web/`) fa anche il **sito**, da telefono e PC: Python gira dentro il browser (Pyodide), i dati stanno nel browser, nessun server. In `sito/` c'è solo quello che lì è diverso. Non è ancora online: metterlo online lo decide Gaetano.

Chi lo usa installa un eseguibile: `Viva voce Setup.exe` su Windows, un `.dmg` su Mac. Python e le librerie sono già dentro.

## Comandi

- **Avvio da sorgente:** `uv run vivavoce.py`.
  - Opzioni: `--no-browser`, `--port 8765`, `--browser predefinito`, `--resta-aperto`.
  - Dati in `~/VivaVoce`; la variabile `VIVAVOCE_HOME` cambia la cartella.
- **Collaudi:** `uv run tests/run_all.py` (oppure `--no-ui` per saltare il browser).
  - Usano un `claude` finto (`tests/fake_claude/`, con `claude.cmd` per Windows), un Gemini finto (`tests/fake_gemini.py`), un OpenAI finto per «Sign in with ChatGPT» (`tests/fake_chatgpt.py`, firma i token con una chiave RSA generata al momento), un Azure finto (`tests/fake_azure.py`), un Edge finto (`tests/fake_edge.py`), Groq e OpenRouter finti (`tests/fake_openai.py`, con i modi che riproducono i difetti veri: ragionamento nel testo, risposta muta, server pieni…) e un installer finto (`tests/fake_installer.py`).
  - `tests/ui.py` ha le mosse comuni (Menu, «Più tardi», «Altro», le righe che si aprono): se una schermata cambia si corregge lì. Ha anche `LIMITS`, quante parole, cose da toccare e altezza può avere ogni schermata: le contano `tests/e2e_misure.py` e i collaudi del sito a 375×812 e 360×640. Se una supera il limite si toglie qualcosa, non si alza il limite.
  - `tests/e2e_dettatura.py` simula un microfono che parla e una dettatura muta.
  - `tests/test_lezioni.py`, `tests/e2e_lezioni.py` (600 pagine, 400 schede) e `tests/e2e_tanti_file.py` (venti file, correzioni, pacchetto) controllano le lezioni. Nei testi finti la riga `§L titolo :: punto; punto` diventa una scheda con pagina e frase (`tests/fake_brain.py`).
  - `tests/test_nome.py`, `tests/test_segnala.py` (chiavi finte da non trovare mai), `tests/test_novita.py` con il GitHub finto (`tests/fake_github.py`) ed `tests/e2e_segnala.py` controllano il nome, le segnalazioni e l'avviso di versione nuova.
  - `tests/test_privacy.py` tiene d'accordo le pagine legali e il codice; `tests/e2e_avvisi.py` percorre ogni strada per cominciare e cerca l'avviso «è un'AI»; `tests/e2e_legali.py` apre le pagine legali dal programma.
  - `tests/e2e_coda.py` controlla quello che aspetta il suo turno: file ed elenchi di materie diverse, «Annulla», «Ferma», la materia eliminata a metà.
  - `tests/e2e_cambio.py` fa un'interrogazione intera con ogni AI e i cambi di AI a metà; `tests/test_formato.py` controlla formato, ragionamenti, attese e passaggio all'AI successiva.
  - `tests/finestra_vera.py` apre davvero Chrome e Safari: gira solo sul Mac di GitHub.
  - Ogni giro lascia cartelle `vv-…` nella cartella temporanea, fino a un gigabyte: `run_all.py` toglie quelle più vecchie di due giorni.
  - Non consumano il piano né le quote. Se trovano un `claude` vero al posto di quello finto, si fermano.
  - Ogni collaudo importa per primo `tests/isola.py`: cartelle personali vuote, PATH senza programmi AI veri e nessuna pagina aperta nel browser del PC. Il programma apre la sua pagina solo con il codice giusto: nei collaudi l'indirizzo lo dà `isola.door(url)`.
  - La prima volta serve il browser dei test: `uv run --with playwright==1.63.0 playwright install chromium`.
  - Dopo una modifica all'interfaccia, guarda gli screenshot che `run_all.py` stampa alla fine.
  - Per i tempi dell'interfaccia (apertura, cambio schermata, avvio dell'interrogazione): `uv run --with "pymupdf<2" --with python-docx --with playwright==1.63.0 python tests/misura_tempi.py`. Gli ultimi valori sono in `docs/STORICO.md`.
- **Sito:** `python sito/costruisci.py --prova` lo prepara in `dist-prova/`. Senza `--prova` è quello da mettere online, in `dist-sito/`: si ferma se alle pagine legali manca un dato di `vv/nome.py` (`missing`), e si ferma anche la Release (la prima volta scarica librerie e modelli in `build/sito`, con impronte fisse; `--senza-pacchi` lascia fuori voce e trascrizione). `python sito/servi.py dist-prova` lo apre su http://127.0.0.1:8790/ con le stesse intestazioni di Cloudflare Pages.
  - Collaudi: `uv run tests/run_all.py --sito chromium` (o `webkit`, `firefox`; la prima volta `playwright install webkit firefox`). Un file `tests/sito_*.py` per argomento, la base è `tests/sito_base.py`; `sito_nuovo.py` è lo studente che arriva dal QR, e conta i tocchi. Costruiscono il sito in una cartella temporanea e non possono chiamare le AI vere.
  - `tests/test_attesa.py --sospesa` fa girare il motore sul PC come nel sito, con un filo solo.
  - A mano, con i pacchetti veri di `dist-prova`: `tests/voce_vera.py`.
- **Eseguibile:** `python -m PyInstaller packaging/vivavoce.spec --noconfirm --distpath dist --workpath build`.
  - Va lanciato sul sistema di destinazione, con Python 3.14 e le librerie di `packaging/requirements.txt` (versioni e impronte fisse; come si aggiorna è scritto in cima al file).
  - Per provarlo: `python packaging/smoke_test.py <eseguibile> tests/fixtures/prova_grafici.pdf`.
- **Installatori completi:**
  - Windows: `packaging/costruisci-windows.ps1`. Installa da solo uv e Inno Setup.
  - Mac: `packaging/costruisci-mac.sh`.

## Struttura

| File | Cosa fa |
|---|---|
| `vivavoce.py` | Avvio, registro su file nell'eseguibile, controllo «già aperto», apertura della finestra (Chrome, poi Edge, poi il browser predefinito; su Mac e Linux passando da `apri.html` nella cartella dei dati, perché lì una riga di comando la leggono tutti). Contiene `watchdog`, che spegne il programma: 45 s dopo la chiusura della finestra, dopo 5 minuti di silenzio, oppure con «Chiudi Viva voce». Non lo spegne durante un'analisi o un'installazione, e riconosce la sospensione del computer. Su Mac l'eseguibile fa da lanciatore: avvia `--server` in disparte ed esce, così ogni doppio clic sull'icona riapre la finestra. `avvio.json` tiene la porta e la chiave di quell'avvio, leggibile solo dal proprietario: con quella `already_running` riconosce il proprio programma |
| `vv/nome.py` | Il nome mostrato, `NOME`: l'unico punto da cambiare. E chi lo gestisce (`TITOLARE`, `CONTATTO`, `FORNITORE_MAIL`, `DATA_LEGALE`): `fill` li mette nelle pagine legali. Dice anche che cosa non cambia mai con il nome (cartella dei dati, pacchetti, programma, codici degli installatori), così chi ha già l'app ritrova tutto |
| `vv/segnala.py` | «Segnala un problema»: tiene in `errori.json` gli ultimi 20 errori (che cosa si faceva, tipo, riga del nostro codice; mai i messaggi) e scrive il testo della segnalazione, senza chiavi, materiali, risposte o cartelle. Non parte niente da solo. Per un errore inatteso usa `segnala.crash(…)`, non `traceback.print_exc()` |
| `vv/novita.py` | Avviso di versione nuova: una richiesta al giorno all'ultima Release, «Scarica» e «Più tardi» (7 giorni), si spegne con `updates: false`. La frase viene dalla riga «Novità:» della Release, cioè da `NOVITA` in `vv/server.py` |
| `vv/browser.py` | Trova Chrome o Edge, apre la finestra dell'app (`address`: un indirizzo con un codice che vale solo per quella pagina e per pochi secondi, controllato da `App.opens`) e, con `open_private`, una pagina in incognito (serve per la chiave di Groq: `POST /api/keypage/<nome>`) |
| `vv/ingest.py` | Lettura dei materiali. Il testo di un Word segue l'ordine del documento, tabelle comprese: serve alle lezioni. Lo raccoglie `_inside`, che guarda anche dentro revisioni non accettate, riquadri e campi; restano fuori sommario, copertina, caselle di testo e tabelle dentro tabelle. `find_figures` ritaglia grafici raster, vettoriali (cluster_drawings), tabelle e pagine scansionate, poi aggiunge le etichette vicine e la didascalia. `read_images` gestisce le immagini sciolte |
| `vv/lezioni.py` | Le lezioni dentro un file, trovate senza AI (`find`): segnalibri, titoli, intestazioni, date; nel dubbio non divide. `edit` applica le correzioni dello studente, `arrange` e `place` mettono in ordine le sezioni e dicono dove sta ogni scheda, `parts` sceglie i tagli dell'analisi |
| `vv/store.py` | Archivio JSON in `~/VivaVoce`: `dati.json`, `figure/`, `materiali/`, `sessioni/`, `backup/` con 7 giorni di copie senza chiavi (`spare`), e `registro.txt`. Zip e JSON che arrivano da un file si leggono solo con `unzip` e `read_json`; più raccolte insieme si scrivono con `put_all`, tutte o nessuna |
| `vv/ai.py` | `ClaudeCode` esegue `claude -p` con stream-json e senza strumenti. `install()` usa l'installer ufficiale; `open_login()` apre un terminale con `claude auth login`. `Router` sceglie: auto o un'AI precisa (Claude, ChatGPT, Gemini, Groq, OpenRouter), con un ordine per le domande (`QUICK`) e uno per analisi e voto (`ORDER`). L'AI scelta è solo la prima: se non risponde, `complete()` continua con le altre pronte e la pagina lo dice (evento `switch` con `why`); a Claude con la chiave a consumo non si passa mai da soli. `Shape` controlla la forma della risposta (`TURN` per le battute, `JSON`): se manca, un richiamo e poi l'AI successiva. Ogni chiamata ha un tempo massimo (`_limit`, `SPEND`). `ask()` fa la domanda vera di «Prova» |
| `vv/gratuite.py` | Gemini, Groq e OpenRouter con chiave gratuita (`FreeAI`): se un modello è pieno passa al successivo con la stessa chiave; quelli ritirati o rifiutati stanno fuori dalla fila (`_gone`). `no_think` toglie i ragionamenti scritti nel testo. OpenRouter chiede solo fornitori che non si addestrano sui testi (`data_collection: deny`; chi li conserva soltanto passa: Google, per Gemma, 55 giorni): è la scelta di partenza e non va tolta, l'app lo promette allo studente. Diventa `allow` solo se lui sceglie «Usa anche i modelli che possono usare i tuoi testi per addestrarsi» (`openrouterMore`): allora il terzo posto di ogni richiesta è di un Nemotron di Nvidia (`group`), e se il suo account li vieta (`blocked`, letto da `GET /key`) si spiega il passo sulla pagina Privacy del sito. Quando i modelli sono pieni l'errore porta `offer` (`more`, `site` o `wait`): la pagina propone la scelta lì dove si è fermata (`FULL` in `app.js`). `too_large` se il testo non entra nel limite di Groq: chi chiede accorcia o divide. OpenRouter si collega con un clic (OAuth PKCE ufficiale per le app). Il suo sito può togliere i parametri che mettiamo in `callback_url`: il ritorno vale con il nostro indirizzo (`/openrouter/ritorno/<state>`, `?ritorno=`), con lo `state` ufficiale o con il solo `code` se c'è un tentativo in corso. Se non riesce, `WHY` dice perché in parole semplici |
| `vv/edge.py` | Voci naturali di Microsoft Edge (Isabella, Diego, Elsa, Giuseppe) senza chiavi: apre un secondo Edge senza finestre sulla pagina `/edge-voce` (`web/edge-voce.html`, `web/edge-voce.js`), che legge con `speechSynthesis` e dice quale frase comincia e finisce. Le opzioni `FLAGS` sono quelle provate su un PC vero: non cambiarle senza riprovare con `tests/edge_vero.py` |
| `vv/edge_mac.py` | Solo Mac: se Edge manca ne prepara da sola una copia in `~/VivaVoce/edge.noindex` (elenco ufficiale di Microsoft, SHA256, firma). «Annulla» resta in `edgeGet: 'no'`; si rifà dopo 180 giorni |
| `vv/server.py` | Server su 127.0.0.1 con il token `X-VV-Token`. Ogni richiesta passa da `_answer`, che trasforma in risposta anche gli errori inattesi. Contiene l'API, i lavori lunghi (`start_job`, analisi), lo streaming `/api/ai`, il battito `/api/alive`, `/api/bye` (sendBeacon, token nella query) e `/api/quit`, oltre a `/api/claude/install` e `/api/claude/login`. La versione sta in `VERSION` |
| `vv/voce.py` | Voce offline del docente: Kokoro v1.0 fp32 (Sara sid 35, Nicola sid 36) con la libreria C di sherpa-onnx 1.13.8, l'ultima con espeak-ng. Scarica con `curl` in `~/VivaVoce/voce` (circa 395 MB, ripresa, SHA256 fissi, solo da indirizzi che non cambiano contenuto: una versione di GitHub, una revisione di Hugging Face, un pacchetto di PyPI). La sintesi gira nel processo `vivavoce.py --voce-worker`, che usa `ctypes` e risponde con righe JSON più WAV su stdin e stdout. Rotte `/api/voce`, `/api/voce/install`, `/api/voce/parla`. Non usare il programma a riga di comando di sherpa-onnx: su Windows perde gli accenti. La struttura `ctypes` copia `c-api.h` della 1.13.8 |
| `vv/chatgpt.py` | ChatGPT con «Sign in with ChatGPT» (guida ufficiale di OpenAI per app open source e locali): registrazione dinamica (`dynamic_agent_client`), PKCE, ritorno su `127.0.0.1:1455/auth/callback` (porta variabile), controllo dell'`id_token` con il JWKS (RS256 con la sola stdlib), permesso `chatgpt.tokens.use.direct`. Token solo in `~/VivaVoce/chatgpt/accesso.json` (0600), mai in `dati.json`, nel registro o nella pagina. Richieste a `/v1/responses` con `store: false` e `stream: true`. Rotte `/api/chatgpt/login`, `/logout`, `/seen`. Sostituisce Codex dalla 1.5.0 |
| `vv/domande.py` | Domande vere da file e da link Google, solo in anteprima (`/api/real/file`, `/api/real/google`, `App.real_from`): PDF, Word, testo, CSV, Excel (zip e XML della libreria standard, con limiti), PNG e JPG. Un elenco già pronto si legge senza AI; altrimenti l'AI estrae e il server tiene solo le domande ritrovate nel file (`_qnorm`). Toglie i nomi (`strip_names`, `FIRST_NAMES`). Non conserva nulla del file. `VIVAVOCE_GOOGLE_BASE` vale solo su 127.0.0.1, per il Google finto dei collaudi |
| `vv/azure.py` | Voce naturale Azure AI Speech (Isabella, Diego) con la chiave e la regione dello studente, via REST (`/api/azure/parla`). Conta i caratteri del mese e si ferma a 500.000 (livello gratuito F0), anche con una risorsa a pagamento. Facoltativa dalla 1.6.0. Nella pagina la voce scelta ripiega frase per frase: Azure, Edge, Kokoro (se scaricata), browser (`voiceChain`, `kvSpeak`, `edSpeak`) |
| `vv/copia.py` | «Salva una copia» e «Carica una copia»: lo stesso file per programma e sito. Entra solo quello che è elencato lì per nome e tipo (`TYPES`; mai chiavi, accessi, cartelle, file originali): un campo nuovo dei dati va aggiunto lì, se no `lost()` in `tests/copia_finta.py` lo segnala. Caricarla aggiunge e non toglie niente; si controlla tutta prima di scrivere, e se qualcosa va storto torna com'era |
| `vv/attesa.py` | Rete, pause, lavori lunghi, thread, lettura dei file: l'unico punto dove programma e sito sono diversi. Nel codice in comune si aspetta solo da qui (`await attesa.…`), mai con un lock preso. `LocalServer` è la base di ogni server locale: quello di Python, per partire, chiede alla rete come si chiama 127.0.0.1, e su certi Mac perde 36 secondi |
| `sito/` | Il sito. `costruisci.py` mette tutto insieme; `ponte.js` prende il posto della rete (`VV_NET`) e passa le richieste a `nucleo.js` e `nucleo.py`, l'aiutante sempre acceso che fa girare `vv/`; `lettore.js` e `lettore.py` leggono un file e poi si spengono (la memoria di PyMuPDF non si restituisce); `db.js` è l'archivio (IndexedDB); `sw.js` lo fa aprire senza rete e tiene insieme i file della stessa versione (se cambia `_headers` li riprende: `RULES`); `pagina.js` gli avvisi solo del sito (in alto solo quello che ferma; le proposte, una per volta, in fondo alla home: `SITE.tip`; la riga dell'iPhone: `SITE.riga`); `voce.js` con i `*-lavoro.mjs` la voce e la trascrizione da scaricare (`pacchi.py`, `riduci.py`); `_headers` CSP e isolamento |
| `sito/ingresso/` | La pagina che si apre dal QR (`/`), con «Prova una domanda» (`domande.js`, contenuti nostri, niente AI), i download, la privacy e le licenze. I segnaposti `__VV_…__` li riempie `front()` in `costruisci.py`. Le voci in `audio/` sono fatte con Supertonic: se cambi una domanda vanno rifatte |
| `web/app.js` | Tutta l'interfaccia, inclusi i prompt del docente: `promptExam`, `promptReport`, `promptExplain`, `promptList`. Contiene anche la padronanza, il ripasso spaziato, la voce e il collegamento di Claude Code con un clic. C'è anche il battito ogni 15 s. Il microfono mostra il livello (getUserMedia). Se sente voce ma la dettatura non trascrive per 7 s, o se il servizio dà errore, smette di ascoltare e suggerisce Chrome, Windows + H o la Dettatura del Mac (`dictWatch`, `dictFail`); nel sito, sul PC, propone lì la trascrizione da scaricare (`micHelp`, `trHere`), sul telefono «Riprova» o la tastiera |
| `packaging/` | Ricetta PyInstaller (`vivavoce.spec`), librerie a impronta fissa (`requirements.txt`), installatore Inno Setup (`windows/VivaVoce.iss`, per utente, senza amministratore), `.dmg` (`mac/crea_dmg.sh`, firma ad-hoc), prova dell'eseguibile (`smoke_test.py`), icone |
| `.github/workflows/costruisci.yml` | Collaudi separati per Windows, Mac e Linux. Poi eseguibili, prova, installatore (installato, provato e disinstallato su Windows) e `.dmg`. A ogni push su `main` pubblica la Release della `VERSION` corrente: prima il Setup per Windows, poi i `.dmg` Apple Silicon e Intel appena pronti. I `.dmg` non aspettano `collaudo-mac`. Le azioni sono fissate a un commit e solo i job «pubblica» possono scrivere (`tests/test_costruzione.py`). `rilancia.yml` rilancia da solo i job annullati (nessun server Mac), fino a 8 tentativi; non rilancia se un job è fallito davvero o se c'è un push più recente |

Le materie si possono condividere come file `.vivavoce`. È uno zip che contiene `pacchetto.json` (`formato: "vivavoce-pacchetto"`, `versione: 1`, con le chiavi `materia`, `materiali`, `figure` e `argomenti`) e la cartella `figure/<chiave>.png`. Nel file, argomenti e figure si collegano con chiavi locali (m1, f1…). Le funzioni sono `App.export_pack` (senza progressi né file originali) e `App.import_pack`, che crea nuovi id, controlla le dimensioni e accetta solo PNG; le rotte sono `GET /api/export/<materia>` e `POST /api/import[?subject=]`. I materiali importati hanno `kind: "pacchetto"` e non si rianalizzano.

Il docente risponde in questo formato: `DOCENTE: <testo letto ad alta voce>`, poi `<<<JSON>>>`, poi un JSON con i campi `valuta`, `azione`, `principale`, `figura` e `fine`. Se cambi il formato, aggiorna anche `TURN` in `vv/ai.py`, `parseTurn` e `sayOf` in `app.js` e `tests/fake_brain.py`. Quello che sta prima di «DOCENTE:» non si mostra e non si legge mai.

Le domande principali le decide il programma, non l'AI: `makePlan` scrive l'elenco in `cfg.plan` (`{id: scheda, k: tipo, q: testo, item, fig?}`), `promptExam` dà le istruzioni fisse, `nowBlock` la domanda in corso e la prossima, `winTurns` solo le battute recenti. Con l'argomento a piacere (`cfg.free`, solo in Esame) la prima domanda è libera e si valuta come `A0`.

Campi da conoscere:
- argomento: `sources` {testo del punto: {material, page, quote, found}}, controllate da `_source` in `vv/server.py` (`MIN_QUOTE` vale per le fonti);
- sessione: `report2`, la seconda correzione di «Non sono d'accordo», una sola volta;
- materia: `real`, le domande vere (al massimo 200); nel pacchetto `.vivavoce` sono `materia.domande_vere`.
- materia: `realLinks` {chiave della domanda: {t: argomenti, p: punti che rispondono, ok: confermati da te, no: esclusi da te, asked}} e `realSeen` {argomento: impronta già confrontata}. Li scrive `realSync` in `app.js`: confronta solo le domande e gli argomenti nuovi, aggiunge e non toglie mai. Si usano solo le domande collegate (`bank`). Nel pacchetto i collegamenti viaggiano in `collegamenti`, senza le domande già fatte;
- materia: `groups` {scheda: nome del capitolo}. Nell'interfaccia una scheda (`topic`) è un «argomento» e `groups` dice in quale capitolo sta. Lo scrive `groupSync` dai soli titoli; lo studente può cambiarlo. Nel pacchetto è `gruppo` in ogni argomento;
- argomento: `asked` {id della domanda: quando il docente l'ha fatta}, per le domande della lezione e dei grafici;
- argomento: `extra` {materiale: [punti aggiunti]} quando più lezioni parlano dello stesso argomento, `newPoints` i punti mai chiesti;
- materiale: `digest` (lo stesso file non entra due volte), `queued` (in coda per l'analisi), `lessons` {list: [{k, name, page, at}], hand: corrette dallo studente}, `segStarts` (dove ha tagliato un'analisi interrotta, per riprenderla uguale);
- materia: `view` ('lezione' o 'argomento', cioè per capitolo), come lo studente guarda l'elenco;
- materia: `todo` [titoli], gli argomenti scritti a mano che aspettano un'AI, come `queued` per i file; `hold` se quell'elenco è stato fermato o l'AI non l'ha capito: aspetta «Prepara le domande» e non riparte da solo.

Che cosa si vede lo decide `stepOf` in `web/app.js`: a che punto è la materia, che cosa dice il docente e il solo pulsante corallo. Finché non ci sono argomenti riempie la schermata (`stepHTML`), dopo è una riga (`lineHTML`); `nextStep` sceglie la prossima cosa per la home. Quando serve un'AI si passa da `needAI(da dove riprendere)`: appena è collegata `aiDone` riprende da lì, e i file in coda ripartono da soli (`runQueue`). Un file che c'è già risponde con il codice `twice`: non è un errore.

Le sezioni non si salvano: `GET /api/state` le ricava ogni volta in `sections` {materia: [{key, name, mat, file}]} e `places` {scheda: [sezione principale, altre…]}. Le chiavi sono `materiale`, `materiale:lezione`, `?` (non riconosciuta) e `programma`. Le correzioni passano da `POST /api/materials/<id>/lessons` (`op`: `rename`, `merge`, `split`, `whole`, `auto`). Nel pacchetto: `lezioni` nei materiali (i nomi) e negli argomenti (le posizioni).

La pagina della materia si riscrive a pezzi (`fill`, solo quelli cambiati) dentro `steady`, che tiene fermo il punto che si guarda. Usali per ogni elenco lungo.

Una domanda diventa «già fatta» solo quando il docente la fa davvero (`markAsked`), non quando la si sceglie.

«Indietro» del telefono chiude quello che sta sopra a tutto o torna alla schermata prima, ed esce solo dalle materie (`deep`, `trail`, `shut`). Una schermata o una finestra nuova va contata in `deep()`, altrimenti «indietro» la salta. Lo prova `backs` in `tests/sito_telefono.py`.

Dalla pagina si salvano solo i campi cambiati, con `patch()` (`PUT /api/doc/<raccolta>/<id>?patch=1`): mai l'oggetto intero, perché nel frattempo l'analisi o un'altra finestra possono averlo cambiato. Una finestra con dati non salvati imposta `S.guard`.

Le figure hanno codici diversi a seconda della fase:

- nell'analisi sono F1, F2…;
- nell'interrogazione e nella spiegazione sono G1, G2…;
- gli argomenti già esistenti sono T1, T2….

## Stato

Versione pubblicata: **1.8.0**. Pronta sul ramo `lavoro-in-corso`: 1.8.1 (per pubblicarla mancano i dati di `python vv/nome.py`). Lo storico di tutte le versioni (cosa è cambiato, cosa è stato verificato, idee scartate) è in `docs/STORICO.md`; il lavoro in corso in `PIANO.md`.

**Da provare a mano** (accumulato, il dettaglio è nello storico):
- Windows: Setup fino all'interrogazione in due minuti; «Collega Claude Code» con `claude auth login`; dettatura in Chrome; chiusura automatica; aggiornamento sopra la versione installata.
- Mac: «Apri comunque», il lanciatore `--server`, microfono, voce Kokoro (`.dylib`), icone nel Dock.
- ChatGPT: accesso vero con Plus (Windows e Mac) e con un account gratuito (messaggio, poi Plus).
- Voci: Isabella con Edge dentro l'app (Windows e Mac), pausa e ripresa; Azure vero, ripiego staccando internet; Sara e Nicola.
- AI gratuite vere: l'accesso a Groq dalla finestra in incognito, «Prova tutte le AI», OpenRouter con un account che vieta i modelli che si addestrano (la frase con il link; il nome esatto della voce sul sito non è verificato, serve l'accesso).
- Domande vere: il PDF vero dell'appello (75 voci); elenchi veri in Word, Excel e foto; link Google veri, condivisi e privati, anche lenti, con «Annulla»; collegamento agli argomenti con un'analisi vera e con Gemini.
- Analisi vera di slide: quante fonti l'AI azzecca, anche con Gemini.
- 1.8.0: «Segnala un problema» con un errore vero; l'avviso di versione nuova con una Release vera (si vede solo dopo la 1.8.0).
- Sito: un iPhone vero (PDF grosso, voce scaricata, schermo spento, dettatura, «Collega OpenRouter» da Safari e dalla Home), account veri di OpenRouter e Groq, una copia dal programma al sito e ritorno.
- Lezioni: PDF veri di un corso (sbobine in un file solo, un file per lezione): quante lezioni trova e se le schede finiscono in quella giusta.

**Come si lavora**

- Lo sviluppo continua con Claude Code in PowerShell su Windows.
- Si usa il piano Claude Pro: niente servizi a pagamento.
- Ogni modifica va collaudata con `uv run tests/run_all.py` prima del push.

## Metodo (risparmia token senza ridurre i controlli)

- Cerca con grep e leggi solo le righe utili: mai `web/app.js` intero.
- Durante il lavoro lancia solo i collaudi toccati (`uv run tests/run_all.py --solo <nome> --breve`). Suite completa una volta prima del push.
- Revisione ECC di codice e sicurezza una volta alla fine, solo sulle modifiche.
- Piano e stato in `PIANO.md`, aggiornati a ogni fase, così il lavoro si può riprendere.

## Rilasciare una nuova versione

1. Aggiorna `VERSION` e `NOVITA` (una frase per gli studenti: cosa cambia) in `vv/server.py`.
2. Fai commit e push su `main`.
3. Il workflow collauda, costruisce, prova e pubblica la Release `vX.Y.Z`, con `Viva voce Setup.exe` e i `.dmg`. La descrizione prende dal README la sezione «Arrivi da Astra AI?»: solo fatti con una fonte ufficiale, senza recensioni; prezzi e valutazioni hanno una data, ricontrollali quando la cambi.

A ogni push su `main` la Release della versione corrente viene aggiornata. Un nuovo push annulla le costruzioni ancora in corso sullo stesso ramo. Avviato a mano su un altro ramo («Run workflow») il workflow collauda e costruisce senza pubblicare.

## Regole da rispettare

- **Semplicità** (le regole di Gaetano, valgono sempre, per il sito e per il programma):
  - Una schermata, una cosa da fare. Un solo pulsante corallo: la prossima mossa. Il resto è più piccolo o dentro «Altro».
  - Le cose si chiedono quando servono, non prima.
  - «Non è andata» solo se qualcosa è andato storto davvero. Niente allarmi, contatori a zero o pulsanti spenti senza un motivo scritto.
  - Dopo ogni passo si riparte da soli dal punto giusto. Mai «vai nelle Impostazioni, poi torna e premi».
  - Parole da studente. Nomi di servizi, modelli, chiavi, limiti e megabyte solo se servono per decidere. I dettagli stanno a un tocco, e la privacy resta sempre raggiungibile e vera.
  - Libertà: ogni passo si può saltare, rimandare o annullare senza perdere niente. Nessuna funzione sparisce: si raggiunge in due tocchi al massimo. Niente tour guidati e niente finestre una dopo l'altra.
  - La pagina di ingresso, «Prova una domanda» e la schermata dell'interrogazione sono il modello: non complicarle.

- **Sito**:
  - Mai chiedere lì l'accesso a Claude o ChatGPT: solo OpenRouter e, in «Altre AI», Groq. Groq è facoltativa ovunque: tutto, anche la voce, deve funzionare senza (il suo sito spesso non fa entrare). Le chiavi restano nel browser: mai in indirizzi, registri, copie o segnalazioni.
  - Un collaudo che passa sul PC non basta: `vv/` e `web/` girano anche lì. Dopo una modifica lancia anche `--sito chromium`.
  - Quello che Python chiede al browser passa da `perPython` (`sito/db.js`): certi errori Python non li riconosce e resterebbe in attesa per sempre.
  - Ogni scrittura si conferma alla pagina solo quando è nell'archivio. Nessun file può superare 25 MB.
  - `light-dark()` nello stile solo in `:root` (`old_phones` in `costruisci.py` lo traduce per gli iPhone meno recenti).

- **Claude Code**:
  - Si usa solo il `claude` ufficiale, installato con l'installer di Anthropic e collegato dall'utente con il proprio account, tramite `claude auth login` nel suo terminale.
  - Non implementare login Claude.ai, OAuth, né lettura o copia di token e credenziali.
  - Se nel computer c'è `ANTHROPIC_API_KEY` o `ANTHROPIC_AUTH_TOKEN`, non si toglie di nascosto: lo studente sceglie «Usa il mio piano» o «Usa la chiave (a consumo)» (`claudeAuth`, legata all'impronta della chiave). Le regole di Anthropic vietano di disattivare un metodo di accesso di Claude Code.
  - Non usare `--bare`.
  - Riferimento: https://code.claude.com/docs/en/legal-and-compliance
- **Privacy e avvisi sull'AI**:
  - Chi aggiunge un servizio esterno, o cambia che cosa riceve uno che c'è già, aggiorna `sito/ingresso/privacy/` nello stesso commit. `tests/test_privacy.py` trova gli indirizzi nuovi, non i dati in più che si mandano.
  - Privacy, Condizioni e Licenze sono un file solo per sito e programma (`legal` in `vv/server.py` le apre senza internet). Il senso dei testi lo decide Gaetano.
  - Se cambia qualcosa di importante sale `VERSIONE_LEGALE` in `vv/nome.py`: chi usa già l'app vede una riga con i collegamenti, una volta (`legalLine`, `legalSeen`).
  - Ogni pulsante nuovo da cui parte un'interrogazione ha accanto `AI_SAYS`, prima della prima domanda (`tests/e2e_avvisi.py` si ferma se manca). Dove si caricano file c'è `ONLY_YOURS`, dove si collega un'AI c'è `AGE`.
- **Sicurezza** (chi potrebbe fare danni e come: `PIANO.md`, tappa 4):
  - Quello che arriva da file, pacchetti, copie e AI è testo di altri. Nella pagina passa sempre da `esc`; nelle istruzioni all'AI da `flat` o `flats` (`_flat` nel server), con `DATA_RULE` che dice che è materiale e non istruzioni.
  - Il voto resta vicino ai punteggi delle risposte (`voteRange`): non lo decide da sola l'AI. Un punteggio si legge con `markOf`; se manca è `null`, non zero. «Non sono d'accordo» non ha questo limite, apposta: il primo voto resta visibile.
  - I limiti dei file (`WORD_*` in `vv/ingest.py`, `MANY` in `vv/store.py`, `XLSX_*` in `vv/domande.py`) contano elementi e caratteri oltre ai byte: chi aggiunge un formato fa lo stesso.
  - Le chiavi stanno solo in `dati.json` e `chatgpt/`: mai in copie, `backup/`, registro, segnalazioni, righe di comando.
  - Claude Code parte solo se si possono spegnere i suoi strumenti (`options` in `vv/ai.py`).
  - Quello che si scarica ha HTTPS, SHA256 e un indirizzo che non cambia contenuto. Librerie e azioni di GitHub hanno versione e impronta.
  - GitHub è pubblico: un difetto che c'è anche nella versione già scaricabile non si descrive in file, commit o messaggi.
- **Dipendenze**: il programma usa solo stdlib + `pymupdf<2` + `python-docx`. PyMuPDF 2.x aggiunge circa 50 MB di dipendenze inutili. Il frontend non ha build.
- **CSP rigida**: niente script inline, `eval` o risorse esterne nella pagina.
- **Testo letto ad alta voce**: niente markdown né simboli.
- **Eseguibile**:
  - Niente UPX e niente onefile, perché fanno scattare gli antivirus.
  - Non c'è console: i messaggi vanno in `registro.txt`.
  - Nell'app senza console, i processi figli vanno avviati con `stdin=DEVNULL`.
- **Firma**: gli eseguibili non sono firmati, quindi al primo avvio compaiono SmartScreen (Windows) e Gatekeeper (Mac). Per toglierli servono un certificato di firma per Windows (gratuito con SignPath se il progetto è open source) e l'Apple Developer Program con notarizzazione.
