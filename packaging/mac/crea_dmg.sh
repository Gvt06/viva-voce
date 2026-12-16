#!/bin/bash
# Crea "dist/Viva voce Mac <Apple Silicon|Intel>.dmg" dall'app costruita da PyInstaller (va eseguito su un Mac).
set -euo pipefail
cd "$(dirname "$0")/../.."
APP="dist/Viva voce.app"
[ -d "$APP" ] || { echo "Manca $APP: esegui prima PyInstaller"; exit 1; }
# Firma ad-hoc di tutto il pacchetto: senza certificato Apple, ma coerente (evita l'avviso «danneggiata»).
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"
if [ "$(uname -m)" = "arm64" ]; then KIND="Apple Silicon"; else KIND="Intel"; fi
STAGE="$(mktemp -d)"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applicazioni"
OUT="dist/Viva voce Mac ${KIND}.dmg"
rm -f "$OUT"
hdiutil create -volname "Viva voce" -srcfolder "$STAGE" -ov -format UDZO "$OUT"
rm -rf "$STAGE"
echo "Pronto: $OUT"
