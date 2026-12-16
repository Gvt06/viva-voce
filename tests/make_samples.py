"""Crea PDF di prova realistici: slide di cardiofisiologia con grafici vettoriali,
immagini, una pagina scansionata, una tabella e riquadri di testo; più una sbobina di solo testo."""
import io
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pymupdf as fitz

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "samples")
OUT.mkdir(parents=True, exist_ok=True)
W, H = 960, 540


def chart_pdf(fn, size=(5, 3.4)) -> fitz.Document:
    fig, ax = plt.subplots(figsize=size)
    fn(ax)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf")
    plt.close(fig)
    return fitz.open(stream=buf.getvalue(), filetype="pdf")


def chart_png(fn, size=(6, 4), dpi=110) -> bytes:
    fig, ax = plt.subplots(figsize=size)
    fn(ax)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi)
    plt.close(fig)
    return buf.getvalue()


def wiggers(ax):
    t = np.linspace(0, 0.8, 400)
    lv = 8 + 112 * np.clip(np.sin(np.pi * (t - 0.12) / 0.32), 0, None) * (t > 0.12) * (t < 0.44)
    ao = 80 + 40 * np.clip(np.sin(np.pi * (t - 0.16) / 0.3), 0, None) * (t > 0.16) * (t < 0.46) + 10 * np.exp(-(t - 0.46).clip(0) * 4) * (t > 0.46)
    la = 6 + 4 * np.sin(2 * np.pi * t / 0.8)
    ax.plot(t, ao, label="Pressione aortica")
    ax.plot(t, lv, label="Pressione ventricolare sinistra")
    ax.plot(t, la, label="Pressione atriale sinistra")
    ax.set_xlabel("Tempo (s)")
    ax.set_ylabel("Pressione (mmHg)")
    ax.set_title("Ciclo cardiaco")
    ax.legend(fontsize=7)


def pv_loop(ax):
    v = np.array([120, 120, 50, 50, 120])
    p = np.array([8, 80, 120, 10, 8])
    ax.plot(v, p, "-o")
    ax.set_xlabel("Volume (ml)")
    ax.set_ylabel("Pressione (mmHg)")
    ax.set_title("Ciclo pressione-volume")


def starling(ax):
    x = np.linspace(0, 25, 100)
    ax.plot(x, 100 * (1 - np.exp(-x / 8)), label="Normale")
    ax.plot(x, 130 * (1 - np.exp(-x / 8)), label="Inotropismo +")
    ax.set_xlabel("Pressione telediastolica (mmHg)")
    ax.set_ylabel("Gittata sistolica (ml)")
    ax.legend(fontsize=7)


def slides(path: Path):
    doc = fitz.open()
    font = "helv"

    def new_page(title):
        p = doc.new_page(width=W, height=H)
        p.draw_rect(fitz.Rect(0, 0, W, 60), color=None, fill=(0.42, 0.07, 0.15))  # barra decorativa
        p.insert_text((40, 42), title, fontsize=26, fontname=font, color=(1, 1, 1))
        p.draw_line((40, H - 30), (W - 40, H - 30), color=(0.6, 0.6, 0.6), width=0.5)  # riga a piè di pagina
        p.insert_text((W - 90, H - 12), f"{doc.page_count}", fontsize=10, fontname=font)
        return p

    # 1 titolo con logo piccolo
    p = new_page("Fisiologia cardiovascolare")
    p.insert_text((60, 250), "Lezione 3: il ciclo cardiaco", fontsize=34, fontname=font)
    logo = np.zeros((40, 40, 3), dtype=np.uint8); logo[:, :, 0] = 200
    pix = fitz.Pixmap(fitz.csRGB, 40, 40, logo.tobytes(), False)
    p.insert_image(fitz.Rect(W - 90, 470, W - 50, 505), pixmap=pix)

    # 2 riquadro di testo (non è un grafico)
    p = new_page("Concetti chiave")
    p.draw_rect(fitz.Rect(60, 100, 900, 460), color=(0.42, 0.07, 0.15), width=1.5, radius=0.05)
    y = 140
    for line in ["Sistole: contrazione isovolumetrica ed eiezione", "Diastole: rilasciamento isovolumetrico e riempimento",
                 "Le valvole si aprono e chiudono per differenze di pressione", "La gittata sistolica dipende da precarico, postcarico e contrattilità",
                 "Legge di Frank-Starling: più riempimento, più forza di contrazione"]:
        p.insert_text((90, y), "• " + line, fontsize=18, fontname=font); y += 50

    # 3 Wiggers vettoriale con didascalia
    p = new_page("Il diagramma di Wiggers")
    for i, line in enumerate(["Fase 1: contrazione isovolumetrica", "Fase 2: eiezione rapida", "Fase 3: eiezione lenta", "Fase 4: rilasciamento"]):
        p.insert_text((40, 120 + i * 40), line, fontsize=16, fontname=font)
    src = chart_pdf(wiggers)
    p.show_pdf_page(fitz.Rect(420, 80, 930, 430), src, 0)
    p.insert_text((440, 450), "Figura 1 - Pressioni durante il ciclo cardiaco", fontsize=12, fontname=font)

    # 4 ciclo PV vettoriale + foto raster
    p = new_page("Ciclo pressione-volume")
    src = chart_pdf(pv_loop, size=(4.2, 3.2))
    p.show_pdf_page(fitz.Rect(30, 90, 470, 420), src, 0)
    yy, xx = np.mgrid[0:240, 0:320]
    img = np.stack([(xx * 0.8) % 255, (yy * 1.0) % 255, np.full_like(xx, 120)], -1).astype(np.uint8)
    pix = fitz.Pixmap(fitz.csRGB, 320, 240, img.tobytes(), False)
    p.insert_image(fitz.Rect(520, 110, 900, 395), pixmap=pix)
    p.insert_text((520, 420), "Ecocardiogramma (esempio)", fontsize=12, fontname=font)

    # 5 pagina scansionata: solo immagine, nessun testo
    p = doc.new_page(width=W, height=H)
    png = chart_png(starling, size=(9.6, 5.4), dpi=100)
    p.insert_image(fitz.Rect(0, 0, W, H), stream=png)

    # 6 grafico piccolo + tabella disegnata
    p = new_page("Frank-Starling e valori normali")
    src = chart_pdf(starling, size=(3.8, 2.8))
    p.show_pdf_page(fitz.Rect(30, 90, 430, 390), src, 0)
    x0, y0, cw, rh = 500, 110, 140, 36
    rows = [("Parametro", "Valore"), ("Gittata sistolica", "70 ml"), ("Frazione di eiezione", "55-70%"), ("Volume telediastolico", "120 ml"), ("Volume telesistolico", "50 ml"), ("Frequenza", "70 bpm")]
    for r, (a, b) in enumerate(rows):
        for c, txt in enumerate((a, b)):
            rect = fitz.Rect(x0 + c * cw * 1.4, y0 + r * rh, x0 + (c + 1) * cw * 1.4, y0 + (r + 1) * rh)
            p.draw_rect(rect, color=(0, 0, 0), width=0.6)
            p.insert_text((rect.x0 + 6, rect.y0 + 23), txt, fontsize=12, fontname=font)
    doc.save(str(path))


def sbobina(path: Path):
    doc = fitz.open()
    para = ("Il ciclo cardiaco comprende la sistole e la diastole. Durante la contrazione isovolumetrica tutte le valvole sono chiuse "
            "e la pressione ventricolare sale rapidamente fino a superare quella aortica, momento in cui si apre la valvola aortica. ")
    for k in range(3):
        p = doc.new_page(width=595, height=842)
        tb = fitz.Rect(50, 60, 545, 800)
        p.insert_textbox(tb, f"Sbobina lezione 3, parte {k + 1}\n\n" + para * 9, fontsize=11, fontname="helv")
    doc.save(str(path))


def images(out: Path):
    """Due grafici come immagini sciolte (come screenshot o grafici esportati): uno PNG trasparente, uno JPG."""
    fig, ax = plt.subplots(figsize=(6, 4))
    wiggers(ax)
    fig.tight_layout()
    fig.savefig(out / "grafico_wiggers.png", dpi=110, transparent=True)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 4))
    starling(ax)
    fig.tight_layout()
    fig.savefig(out / "curva_frank-starling.jpg", dpi=110)
    plt.close(fig)


def fixture(path: Path):
    """PDF piccolo per provare l'eseguibile costruito: un grafico vettoriale, un'immagine, una tabella."""
    doc = fitz.open()
    p = doc.new_page(width=W, height=H)
    p.insert_text((40, 50), "Ciclo pressione-volume", fontsize=26, fontname="helv")
    p.show_pdf_page(fitz.Rect(30, 80, 470, 420), chart_pdf(pv_loop, size=(4.2, 3.2)), 0)
    yy, xx = np.mgrid[0:60, 0:80]
    img = np.stack([(xx * 3) % 255, (yy * 4) % 255, np.full_like(xx, 120)], -1).astype(np.uint8)
    p.insert_image(fitz.Rect(540, 110, 880, 365), pixmap=fitz.Pixmap(fitz.csRGB, 80, 60, img.tobytes(), False))
    p = doc.new_page(width=W, height=H)
    p.insert_text((40, 50), "Valori normali", fontsize=26, fontname="helv")
    for r, (a, b) in enumerate([("Parametro", "Valore"), ("Gittata sistolica", "70 ml"), ("Frazione di eiezione", "55-70%"),
                                ("Volume telediastolico", "120 ml"), ("Volume telesistolico", "50 ml"), ("Frequenza", "70 bpm")]):
        for c, txt in enumerate((a, b)):
            rect = fitz.Rect(100 + c * 260, 100 + r * 40, 100 + (c + 1) * 260, 140 + r * 40)
            p.draw_rect(rect, color=(0, 0, 0), width=0.6)
            p.insert_text((rect.x0 + 8, rect.y0 + 26), txt, fontsize=13, fontname="helv")
    doc.save(str(path), garbage=4, deflate=True)


if __name__ == "__main__":
    slides(OUT / "slide_cardio.pdf")
    sbobina(OUT / "sbobina_cardio.pdf")
    images(OUT)
    print("ok", list(OUT.iterdir()))
