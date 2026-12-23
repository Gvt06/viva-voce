# Piano: Viva voce 1.5.4

Sul ramo `lavoro-in-corso`, un commit per fase. Lo storico delle versioni passate è in `docs/STORICO.md`.
Per riprendere: leggi la tabella, poi la sezione della prima fase non fatta.

## Versione 1.5.4 (solo correzioni)

Fatta fuori da Claude Code, simulando un semestre: il dettaglio è in `docs/STORICO.md`. Suite completa verde.

Idee proposte, da decidere:
- distinguere le domande del docente di quest'anno da quelle degli esami passati, e dare la precedenza alle prime;
- «pronto su N di M domande»: quante domande vere sono già andate bene;
- «Sostituisci con la versione nuova» per le slide corrette dal docente;
- archiviare le materie superate; unire il pacchetto di un compagno a una materia che c'è già.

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

## Prossimi lavori (dopo la 1.5.2)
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
