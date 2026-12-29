#!/bin/bash
# Costruisce "dist/Viva voce Mac <tipo>.dmg" su un Mac: bash packaging/costruisci-mac.sh  (anche da Claude Code).
set -euo pipefail
cd "$(dirname "$0")/.."
NOME="$(sed -n 's/^NOME = "\(.*\)"$/\1/p' vv/nome.py)"
export PATH="$HOME/.local/bin:$PATH"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
uv run --no-project --python 3.14 --with-requirements packaging/requirements.txt python -m PyInstaller packaging/vivavoce.spec --noconfirm --distpath dist --workpath build
uv run --no-project --python 3.14 packaging/smoke_test.py "dist/$NOME.app/Contents/MacOS/VivaVoce" tests/fixtures/prova_grafici.pdf
bash packaging/mac/crea_dmg.sh
