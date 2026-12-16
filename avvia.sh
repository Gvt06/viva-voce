#!/bin/bash
# Viva voce: doppio clic su Mac (file .command) oppure ./avvia.sh su Linux.
cd "$(dirname "$0")" || exit 1

pausa() { echo; read -r -p "  Premi Invio per chiudere questa finestra. " _; }

if [ ! -f vivavoce.py ]; then
  echo "  Prima estrai lo zip, poi apri questo file dalla cartella estratta."
  pausa; exit 1
fi

if ! command -v uv >/dev/null 2>&1; then
  export PATH="$HOME/.local/bin:$PATH"
fi
if ! command -v uv >/dev/null 2>&1; then
  echo
  echo "  Prima installazione: scarico uv, che prepara Python e le librerie. Serve solo la prima volta."
  echo
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "  Non sono riuscito a installare uv: controlla la connessione e riprova."
  echo "  Istruzioni manuali: https://docs.astral.sh/uv/getting-started/installation/"
  pausa; exit 1
fi

echo
echo "  Avvio Viva voce. La prima volta scarica Python e le librerie: qualche minuto."
echo
if ! uv run --python 3.12 vivavoce.py "$@"; then
  echo
  echo "  Viva voce si è chiuso con un errore: leggi il messaggio qui sopra."
  pausa
fi
