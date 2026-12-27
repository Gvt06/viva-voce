#!/bin/bash
# Costruisce "dist/Viva voce Mac <tipo>.dmg" su un Mac: bash packaging/costruisci-mac.sh  (anche da Claude Code).
set -euo pipefail
cd "$(dirname "$0")/.."
NOME="$(sed -n 's/^NOME = "\(.*\)"$/\1/p' vv/nome.py)"
export PATH="$HOME/.local/bin:$PATH"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
DEPS=(--with "pyinstaller>=6.10,<8" --with "pymupdf>=1.24,<2" --with "python-docx>=1.1,<2")
uv run --no-project --python 3.12 "${DEPS[@]}" python -m PyInstaller packaging/vivavoce.spec --noconfirm --distpath dist --workpath build
uv run --no-project --python 3.12 packaging/smoke_test.py "dist/$NOME.app/Contents/MacOS/VivaVoce" tests/fixtures/prova_grafici.pdf
bash packaging/mac/crea_dmg.sh
