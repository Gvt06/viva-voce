# CardioFisio → materia pronta per Viva voce

Trasforma l'app CardioFisio (un unico file HTML) in `Fisiologia cardiovascolare - CardioFisio.vivavoce`, da aprire in Viva voce con «Importa materia».
Ogni grafico diventa un argomento d'esame: i suoi passi sono i punti attesi, poi ci sono «Da ricordare», le domande con le risposte e l'immagine del grafico. Si aggiungono i valori di riferimento e le formule.

Il materiale del corso non va nel repository: `CardioFisio.html` e tutto ciò che viene generato sono esclusi da git.

1. Copia `CardioFisio.html` in questa cartella.
2. `node estrai_dati.js CardioFisio.html dati.json`: legge scene, passi, domande, valori e formule dal codice della pagina.
3. `uv run --with playwright python fotografa_grafici.py`: fotografa ogni grafico al passo più completo, in `img2/`. Ci vogliono circa 10 minuti. La prima volta esegui `uv run --with playwright playwright install chromium`.
4. `python crea_pacchetto.py`: crea il file `.vivavoce`.
