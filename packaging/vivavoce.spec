# -*- mode: python ; coding: utf-8 -*-
# Eseguibile di Viva voce con Python e librerie dentro: chi lo usa non installa nulla.
# Costruzione (dalla cartella del progetto, sul sistema di destinazione):
#   python -m PyInstaller packaging/vivavoce.spec --noconfirm --distpath dist --workpath build
# Risultato: dist/VivaVoce/ (Windows e Linux) oppure «dist/<nome>.app» (Mac). Il nome sta in vv/nome.py.
import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
sys.path.insert(0, str(ROOT))
from vv.nome import NOME

if sys.version_info < (3, 14):
    raise SystemExit("Serve Python 3.14: quello che costruisce l'app ci finisce dentro, e i rami più vecchi non ricevono più correzioni pronte.")
VERSION = re.search(r'VERSION = "([^"]+)"', (ROOT / "vv" / "server.py").read_text("utf-8")).group(1)
ICON = ROOT / "packaging" / {"win32": "icona.ico", "darwin": "icona.icns"}.get(sys.platform, "icona.png")

a = Analysis(
    [str(ROOT / "vivavoce.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "web"), "web"), *((str(ROOT / "sito" / "ingresso" / n), f"sito/ingresso/{n}") for n in ("privacy", "condizioni", "licenze")),  # le pagine legali: le stesse del sito
           (str(ROOT / "sito" / "ingresso" / "ingresso.css"), "sito/ingresso"), (str(ROOT / "sito" / "icone" / "icona-192.png"), "sito/icone"),
           (str(ROOT / "LICENSE"), "."), (str(ROOT / "LICENZE-TERZE.md"), ".")],
    hiddenimports=["vv", "vv.server", "vv.store", "vv.ai", "vv.gratuite", "vv.chatgpt", "vv.azure", "vv.browser", "vv.edge", "vv.domande", "vv.ingest", "vv.voce", "docx"],
    excludes=["tkinter", "matplotlib", "numpy", "PIL", "IPython", "pytest", "playwright"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VivaVoce",
    console=False,  # niente finestra nera: si chiude da solo quando chiudi la finestra dell'app
    icon=str(ICON),
    upx=False,  # UPX fa scattare gli antivirus
)
coll = COLLECT(exe, a.binaries, a.datas, name="VivaVoce", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{NOME}.app",
        icon=str(ICON),
        bundle_identifier="it.vivavoce.app",
        version=VERSION,
        info_plist={
            "CFBundleName": NOME,
            "CFBundleDisplayName": NOME,
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "LSUIElement": True,  # nessuna icona nel Dock: l'interfaccia è la finestra del browser
            "LSMinimumSystemVersion": "11.0",
            "NSHighResolutionCapable": True,
        },
    )
