"""Disegna le icone dell'app nei colori «Vivace», come il logo nella pagina (web/index.html): quadrato corallo con le
barre della voce in inchiostro e l'ombra piena viola dell'interfaccia. Scrive icona.png (1024), icona.ico e icona.icns.
Uso: uv run --with pillow packaging/icone.py"""
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
CORAL, INK, VIOLET = "#ff5a36", "#1d1030", "#7b3fe4"
S = 4096  # si disegna in grande e si riduce: bordi lisci


def draw() -> Image.Image:
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u = S / 32  # le misure del logo della pagina (viewBox 32)
    box, sh, r = (2.2 * u, 2.2 * u, 28.6 * u, 28.6 * u), 1.2 * u, 7.5 * u
    d.rounded_rectangle([c + sh for c in box], r, fill=VIOLET)  # ombra piena, come i pulsanti
    d.rounded_rectangle(box, r, fill=CORAL, outline=INK, width=int(0.9 * u))
    for x, y, h in ((8.2, 13.4, 5.6), (12.4, 9.8, 12.8), (16.6, 7.0, 18.4), (20.8, 11.6, 9.2)):  # barre: x, y, altezza
        d.rounded_rectangle((x * u, y * u, (x + 2.8) * u, (y + h) * u), 1.4 * u, fill=INK)
    return im


def main() -> None:
    big = draw().resize((1024, 1024), Image.LANCZOS)
    big.save(HERE / "icona.png")
    big.save(HERE / "icona.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    big.save(HERE / "icona.icns")
    print("icone scritte in", HERE)


if __name__ == "__main__":
    main()
