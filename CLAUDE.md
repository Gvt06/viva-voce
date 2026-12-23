# Viva voce: note per Claude Code

Simulatore d'esame orale per studenti di Medicina. Legge PDF, immagini, Word e testo, ed estrae testo e grafici. Poi un'AI ricava gli argomenti d'esame e descrive i grafici. Infine un docente AI interroga a voce, mostra i grafici e, in Esame con almeno 4 risposte, dà una fascia di voto in trentesimi.

È un programma locale: un server Python con stdlib + PyMuPDF + python-docx, e un'interfaccia web senza build, aperta in una finestra di Chrome (Edge se Chrome manca: la sua dettatura in Italia dal 2026 spesso non trascrive). I testi dell'interfaccia e i prompt sono in italiano.

Chi lo usa installa un eseguibile: `Viva voce Setup.exe` su Windows, un `.dmg` su Mac. Python e le librerie sono già dentro.

## Comandi

- **Avvio da sorgente:** `uv run vivavoce.py`.
  - Opzioni: `--no-browser`, `--port 8765`, `--browser predefinito`, `--resta-aperto`.
  - Dati in `~/VivaVoce`; la variabile `VIVAVOCE_HOME` cambia la cartella.
- **Collaudi:** `uv run tests/run_all.py` (oppure `--no-ui` per saltare il browser).
  - Usano un `claude` finto (`tests/fake_claude/`, con `claude.cmd` per Windows), un Gemini finto (`tests/fake_gemini.py`), un OpenAI finto per «Sign in with ChatGPT» (`tests/fake_chatgpt.py`, firma i token con una chiave RSA generata al momento), un Azure finto (`tests/fake_azure.py`) e un installer finto (`tests/fake_installer.py`).
  - `tests/e2e_dettatura.py` simula un microfono che parla e una dettatura muta.
  - Non consumano il piano né le quote. Se trovano un `claude` vero al posto di quello finto, si fermano.
  - Ogni collaudo importa per primo `tests/isola.py`: cartelle personali vuote, PATH senza programmi AI veri e nessuna pagina aperta nel browser del PC.
  - La prima volta serve il browser dei test: `uv run --with playwright==1.63.0 playwright install chromium`.
  - Dopo una modifica all'interfaccia, guarda gli screenshot che `run_all.py` stampa alla fine.
  - Per i tempi dell'interfaccia (apertura, cambio schermata, avvio dell'interrogazione): `uv run --with "pymupdf<2" --with python-docx --with playwright==1.63.0 python tests/misura_tempi.py`. Gli ultimi valori sono in `PIANO.md`.
- **Eseguibile:** `python -m PyInstaller packaging/vivavoce.spec --noconfirm --distpath dist --workpath build`.
  - Va lanciato sul sistema di destinazione, con pyinstaller, `pymupdf<2` e python-docx installati.
  - Per provarlo: `python packaging/smoke_test.py <eseguibile> tests/fixtures/prova_grafici.pdf`.
- **Installatori completi:**
  - Windows: `packaging/costruisci-windows.ps1`. Installa da solo uv e Inno Setup.
  - Mac: `packaging/costruisci-mac.sh`.

## Struttura

| File | Cosa fa |
|---|---|
| `vivavoce.py` | Avvio, registro su file nell'eseguibile, controllo «già aperto», apertura della finestra (Chrome, poi Edge, poi il browser predefinito). Contiene `watchdog`, che spegne il programma: 45 s dopo la chiusura della finestra, dopo 5 minuti di silenzio, oppure con «Chiudi Viva voce». Non lo spegne durante un'analisi o un'installazione, e riconosce la sospensione del computer. Su Mac l'eseguibile fa da lanciatore: avvia `--server` in disparte ed esce, così ogni doppio clic sull'icona riapre la finestra |
| `vv/ingest.py` | Lettura dei materiali. `find_figures` ritaglia grafici raster, vettoriali (cluster_drawings), tabelle e pagine scansionate, poi aggiunge le etichette vicine e la didascalia. `read_images` gestisce le immagini sciolte |
| `vv/store.py` | Archivio JSON in `~/VivaVoce`: `dati.json`, `figure/`, `materiali/`, `sessioni/`, `backup/` con 7 giorni di copie, e `registro.txt` |
| `vv/ai.py` | `ClaudeCode` esegue `claude -p` con stream-json e senza strumenti. `install()` usa l'installer ufficiale; `open_login()` apre un terminale con `claude auth login`. `Gemini` usa la REST v1beta in SSE. `Router` sceglie: auto o un'AI precisa (Claude, ChatGPT, Gemini, Groq, OpenRouter) |
| `vv/server.py` | Server su 127.0.0.1 con il token `X-VV-Token`. Contiene l'API, i lavori lunghi (`start_job`, analisi), lo streaming `/api/ai`, il battito `/api/alive`, `/api/bye` (sendBeacon, token nella query) e `/api/quit`, oltre a `/api/claude/install` e `/api/claude/login`. La versione sta in `VERSION` |
| `vv/voce.py` | Voce offline del docente: Kokoro v1.0 fp32 (Sara sid 35, Nicola sid 36) con la libreria C di sherpa-onnx 1.13.8, l'ultima con espeak-ng. Scarica con `curl` in `~/VivaVoce/voce` (circa 375 MB, ripresa, SHA256 fissi). La sintesi gira nel processo `vivavoce.py --voce-worker`, che usa `ctypes` e risponde con righe JSON più WAV su stdin e stdout. Rotte `/api/voce`, `/api/voce/install`, `/api/voce/parla`. Non usare il programma a riga di comando di sherpa-onnx: su Windows perde gli accenti. La struttura `ctypes` copia `c-api.h` della 1.13.8 |
| `vv/chatgpt.py` | ChatGPT con «Sign in with ChatGPT» (guida ufficiale di OpenAI per app open source e locali): registrazione dinamica (`dynamic_agent_client`), PKCE, ritorno su `127.0.0.1:1455/auth/callback` (porta variabile), controllo dell'`id_token` con il JWKS (RS256 con la sola stdlib), permesso `chatgpt.tokens.use.direct`. Token solo in `~/VivaVoce/chatgpt/accesso.json` (0600), mai in `dati.json`, nel registro o nella pagina. Richieste a `/v1/responses` con `store: false` e `stream: true`. Rotte `/api/chatgpt/login`, `/logout`, `/seen`. Sostituisce Codex dalla 1.5.0 |
| `vv/domande.py` | Domande vere da file e da link Google, solo in anteprima (`/api/real/file`, `/api/real/google`, `App.real_from`): PDF, Word, testo, CSV, Excel (zip e XML della libreria standard, con limiti), PNG e JPG. Un elenco già pronto si legge senza AI; altrimenti l'AI estrae e il server tiene solo le domande ritrovate nel file (`_qnorm`). Toglie i nomi (`strip_names`, `FIRST_NAMES`). Non conserva nulla del file. `VIVAVOCE_GOOGLE_BASE` vale solo su 127.0.0.1, per il Google finto dei collaudi |
| `vv/azure.py` | Voce naturale Azure AI Speech (Isabella, Diego) con la chiave e la regione dello studente, via REST (`/api/azure/parla`). Conta i caratteri del mese e si ferma a 500.000 (livello gratuito F0), anche con una risorsa a pagamento. Nella pagina la voce scelta ripiega frase per frase su Kokoro (se scaricata) e poi sul browser (`voiceChain`, `kvSpeak`) |
| `web/app.js` | Tutta l'interfaccia, inclusi i prompt del docente: `promptExam`, `promptReport`, `promptExplain`, `promptList`. Contiene anche la padronanza, il ripasso spaziato, la voce e il collegamento di Claude Code con un clic. C'è anche il battito ogni 15 s. Il microfono mostra il livello (getUserMedia). Se sente voce ma la dettatura non trascrive per 7 s, o se il servizio dà errore, smette di ascoltare e suggerisce Chrome, Windows + H o la Dettatura del Mac (`dictWatch`, `dictFail`) |
| `packaging/` | Ricetta PyInstaller (`vivavoce.spec`), installatore Inno Setup (`windows/VivaVoce.iss`, per utente, senza amministratore), `.dmg` (`mac/crea_dmg.sh`, firma ad-hoc), prova dell'eseguibile (`smoke_test.py`), icone |
| `.github/workflows/costruisci.yml` | Collaudi separati per Windows, Mac e Linux. Poi eseguibili, prova, installatore (installato, provato e disinstallato su Windows) e `.dmg`. A ogni push su `main` pubblica la Release della `VERSION` corrente: prima il Setup per Windows, poi i `.dmg` Apple Silicon e Intel appena pronti. I `.dmg` non aspettano `collaudo-mac`. `rilancia.yml` rilancia da solo i job annullati (nessun server Mac), fino a 3 tentativi; non rilancia se un job è fallito davvero o se c'è un push più recente |

Le materie si possono condividere come file `.vivavoce`. È uno zip che contiene `pacchetto.json` (`formato: "vivavoce-pacchetto"`, `versione: 1`, con le chiavi `materia`, `materiali`, `figure` e `argomenti`) e la cartella `figure/<chiave>.png`. Nel file, argomenti e figure si collegano con chiavi locali (m1, f1…). Le funzioni sono `App.export_pack` (senza progressi né file originali) e `App.import_pack`, che crea nuovi id, controlla le dimensioni e accetta solo PNG; le rotte sono `GET /api/export/<materia>` e `POST /api/import[?subject=]`. I materiali importati hanno `kind: "pacchetto"` e non si rianalizzano.

Il docente risponde in questo formato: `DOCENTE: <testo letto ad alta voce>`, poi `<<<JSON>>>`, poi un JSON con i campi `valuta`, `azione`, `argomento`, `principale`, `figura` e `fine`. Con l'argomento a piacere (`cfg.free`, solo in modalità esame) la domanda di apertura ha `"argomento": null`, e un argomento scelto che non è nell'elenco si valuta come `A0`. Se cambi il formato, aggiorna anche `parseTurn` e `sayOf` in `app.js` e `tests/fake_brain.py`.

Le figure hanno codici diversi a seconda della fase:

- nell'analisi sono F1, F2…;
- nell'interrogazione e nella spiegazione sono G1, G2…;
- gli argomenti già esistenti sono T1, T2….

## Stato al 23 dicembre 2026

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

**Come si lavora**
- Lo sviluppo continua con Claude Code in PowerShell su Windows.
- Si usa il piano Claude Pro: niente servizi a pagamento.
- Ogni modifica va collaudata con `uv run tests/run_all.py` prima del push.

## Rilasciare una nuova versione

1. Aggiorna `VERSION` in `vv/server.py`, e il valore predefinito in `packaging/windows/VivaVoce.iss`.
2. Fai commit e push su `main`.
3. Il workflow collauda, costruisce, prova e pubblica la Release `vX.Y.Z`, con `Viva voce Setup.exe` e i `.dmg`.

A ogni push su `main` la Release della versione corrente viene aggiornata. Un nuovo push annulla le costruzioni ancora in corso sullo stesso ramo.

## Regole da rispettare

- **Claude Code**:
  - Si usa solo il `claude` ufficiale, installato con l'installer di Anthropic e collegato dall'utente con il proprio account, tramite `claude auth login` nel suo terminale.
  - Non implementare login Claude.ai, OAuth, né lettura o copia di token e credenziali.
  - Se nel computer c'è `ANTHROPIC_API_KEY` o `ANTHROPIC_AUTH_TOKEN`, non si toglie di nascosto: lo studente sceglie «Usa il mio piano» o «Usa la chiave (a consumo)» (`claudeAuth`, legata all'impronta della chiave). Le regole di Anthropic vietano di disattivare un metodo di accesso di Claude Code.
  - Non usare `--bare`.
  - Riferimento: https://code.claude.com/docs/en/legal-and-compliance
- **Dipendenze**: il programma usa solo stdlib + `pymupdf<2` + `python-docx`. PyMuPDF 2.x aggiunge circa 50 MB di dipendenze inutili. Il frontend non ha build.
- **CSP rigida**: niente script inline, `eval` o risorse esterne nella pagina.
- **Testo letto ad alta voce**: niente markdown né simboli.
- **Eseguibile**:
  - Niente UPX e niente onefile, perché fanno scattare gli antivirus.
  - Non c'è console: i messaggi vanno in `registro.txt`.
  - Nell'app senza console, i processi figli vanno avviati con `stdin=DEVNULL`.
- **Firma**: gli eseguibili non sono firmati, quindi al primo avvio compaiono SmartScreen (Windows) e Gatekeeper (Mac). Per toglierli servono un certificato di firma per Windows (gratuito con SignPath se il progetto è open source) e l'Apple Developer Program con notarizzazione.

## Prossimi passi possibili

- **CardioFisio**: già convertito in materia pronta con `strumenti/cardiofisio/` (vedi il LEGGIMI). Se CardioFisio cambia, rigenera il pacchetto con quegli script.
- **Dettatura integrata**, indipendente dal browser: Whisper locale, oppure Gemini con l'audio per chi usa Gemini.
- **OCR** per i PDF scansionati.
- **Esportazione in Anki** delle domande e delle lacune.
