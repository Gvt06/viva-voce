"""Lettura dei materiali: testo per pagina e grafici dai PDF, testo da Word e file di testo.

I grafici dei PDF si trovano in due modi:
- immagini raster inserite nella pagina (foto, grafici esportati come immagine);
- disegni vettoriali (assi, curve, tabelle disegnate) raggruppati con cluster_drawings.
Ogni riquadro viene allargato per includere le etichette vicine (assi, legende) e
salvato come PNG. Le pagine senza testo che sono una sola immagine (scansioni)
diventano una figura intera: l'AI le legge dall'immagine.
"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path

from .store import unzip

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24
except ImportError:  # pragma: no cover
    import fitz  # type: ignore

SIDE_MAX = 5000              # punti: il lato più lungo di un grafico salvato
PIXELS_MAX = 120_000_000     # punti di un'immagine: le foto dei telefoni ne hanno fino a 100 milioni o poco più
TITLES_MAX = 20_000          # titoli o segnalibri di un file: un libro ne ha centinaia
# Un Word una volta aperto: byte di XML, elementi e attributi, pezzi di testo e celle, caratteri. Quattrocento pagine con ogni parola in un pezzo suo ci stanno.
WORD_MAX, WORD_MARKS, WORD_PIECES, WORD_TEXT = 80_000_000, 3_000_000, 500_000, 10_000_000
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
# Involucri con del testo dentro: collegamenti, revisioni (aggiunto, spostato), campi, riquadri, le misure («5 cm») dei Word di una volta. python-docx vede solo i primi.
WORD_WRAPS = {W + x for x in "hyperlink ins moveTo fldSimple sdt sdtContent smartTag customXml".split()}
WORD_SIGNS = {W + "tab": "\t", W + "ptab": "\t", W + "br": "\n", W + "cr": "\n", W + "noBreakHyphen": "-"}
WORD_COUNT = " + ".join(f"count(//w:{x})" for x in "p r tbl tr tc hyperlink ins moveTo fldSimple sdt smartTag customXml".split())
WORD_BIG = "Questo Word è troppo grande: dividilo in due, o esportalo in PDF."
CAPTION_RE = re.compile(r"^\s*(fig\.?|figura|grafico|tabella|schema|immagine|tab\.)\s*\d*", re.I)


@dataclass
class Figure:
    page: int                 # numero di pagina, da 1
    rect: tuple               # x0, y0, x1, y1 in punti
    kind: str                 # "raster", "vettoriale", "tabella", "misto", "pagina", "immagine"
    file: str = ""            # nome del PNG salvato
    width: int = 0
    height: int = 0
    caption: str = ""         # didascalia trovata vicino al grafico
    context: str = ""         # titolo della pagina / testo vicino


@dataclass
class Extracted:
    pages: list[str] = field(default_factory=list)   # testo di ogni pagina
    figures: list[Figure] = field(default_factory=list)
    kind: str = "testo"                               # "pdf", "docx", "testo"
    warnings: list[str] = field(default_factory=list)
    marks: list = field(default_factory=list)         # segnalibri o titoli: (livello, testo, pagina da 1)

    @property
    def text(self) -> str:
        if self.kind == "pdf":
            return "\n\n".join(f"[Pagina {i + 1}]\n{t.strip()}" for i, t in enumerate(self.pages) if t.strip())
        return "\n\n".join(self.pages)


def clean(t: str) -> str:
    t = t.replace("\r", "").replace(" ", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" ?\n ?", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# ---------------------------------------------------------------- rettangoli

def _merge(rects: list, gap: float) -> list:
    """Unisce i rettangoli che si toccano o distano meno di gap."""
    rects = [fitz.Rect(r) for r in rects]
    changed = True
    while changed:
        changed = False
        out: list = []
        for r in rects:
            for i, o in enumerate(out):
                grown = fitz.Rect(o.x0 - gap, o.y0 - gap, o.x1 + gap, o.y1 + gap)
                if grown.intersects(r):
                    out[i] = o | r
                    changed = True
                    break
            else:
                out.append(fitz.Rect(r))
        rects = out
    return rects


def _expand_with_labels(r, words, page_rect, margin: float = 18):
    """Allarga il riquadro alle parole brevi appena fuori dal bordo (assi, unità, legende)."""
    r = fitz.Rect(r)
    for _ in range(2):
        zone = fitz.Rect(r.x0 - margin, r.y0 - margin, r.x1 + margin, r.y1 + margin)
        for w in words:
            wr = fitz.Rect(w[:4])
            if wr.intersects(zone) and not wr in r and len(w[4]) <= 24:
                r |= wr
    return (r + (-4, -4, 4, 4)) & page_rect


def _page_title(page) -> str:
    """Il testo con il carattere più grande nella metà alta della pagina."""
    best, size = "", 0.0
    try:
        d = page.get_text("dict")
    except Exception:
        return ""
    h = page.rect.height
    for b in d.get("blocks", []):
        for line in b.get("lines", []):
            spans = line.get("spans", [])
            txt = "".join(s.get("text", "") for s in spans).strip()
            if not txt or len(txt) < 3:
                continue
            sz = max((s.get("size", 0) for s in spans), default=0)
            if line["bbox"][1] < h * 0.45 and sz > size + 0.5:
                best, size = txt, sz
    return best[:160]


def _caption(r, words) -> str:
    """Didascalia sotto o sopra il grafico (riga che inizia con Fig., Figura, Grafico…)."""
    lines: dict = {}
    for w in words:
        wr = fitz.Rect(w[:4])
        below = 0 <= wr.y0 - r.y1 <= 40
        above = 0 <= r.y0 - wr.y1 <= 30
        if (below or above) and wr.x1 > r.x0 - 20 and wr.x0 < r.x1 + 20:
            key = (w[5], w[6])  # blocco, riga
            lines.setdefault(key, []).append(w)
    for key in sorted(lines):
        txt = " ".join(w[4] for w in sorted(lines[key], key=lambda w: w[0]))
        if CAPTION_RE.match(txt):
            return txt[:200]
    return ""


def find_figures(page, min_frac: float = 0.02):
    """Restituisce una lista di (Rect, tipo) dei grafici della pagina."""
    pr = page.rect
    parea = pr.width * pr.height
    words = page.get_text("words")
    text_len = sum(len(w[4]) for w in words)
    cands = []

    images = []
    try:
        infos = page.get_image_info(xrefs=True)
    except Exception:
        infos = []
    for info in infos:
        r = fitz.Rect(info["bbox"]) & pr
        if r.is_empty or r.width < 36 or r.height < 36:
            continue
        images.append(r)

    # pagina scansionata: quasi niente testo e un'immagine che copre la pagina
    if text_len < 40 and any(r.get_area() > 0.6 * parea for r in images):
        return [(fitz.Rect(pr), fitz.Rect(pr), "pagina")]

    for r in images:
        if min_frac * parea <= r.get_area() <= 0.95 * parea:
            cands.append((r, "raster"))

    try:
        drawings = page.get_drawings()
    except Exception:
        drawings = []
    # gli sfondi a pagina intera unirebbero tutto in un solo blocco: li tolgo
    drawings = [d for d in drawings if fitz.Rect(d["rect"]).get_area() < 0.85 * parea]
    if drawings:
        try:
            clusters = page.cluster_drawings(drawings=drawings, x_tolerance=10, y_tolerance=10)
        except Exception:
            clusters = [fitz.Rect(d["rect"]) for d in drawings]
        for c in clusters:
            r = fitz.Rect(c) & pr
            if r.is_empty or r.width < 60 or r.height < 40:
                continue
            area = r.get_area()
            if area < min_frac * parea or area > 0.9 * parea:
                continue
            inside = [d for d in drawings if fitz.Rect(d["rect"]).intersects(r)]
            paths = len(inside)
            items = sum(len(d.get("items", [])) for d in inside)
            kinds = {it[0] for d in inside for it in d.get("items", [])}
            txt_area = sum(fitz.Rect(w[:4]).get_area() for w in words if fitz.Rect(w[:4]) in r)
            if paths <= 2 and items < 30:
                continue  # una cornice, una barra o una forma decorativa
            if paths <= 4 and txt_area > 0.08 * area:
                continue  # un riquadro che contiene testo
            if kinds <= {"re", "qu"} and paths < 6:
                continue  # pochi rettangoli: non è una tabella
            cands.append((r, "tabella" if kinds <= {"re", "qu", "l"} and paths >= 6 and "c" not in kinds and txt_area > 0.05 * area else "vettoriale"))

    if not cands:
        return []
    merged = _merge([r for r, _ in cands], gap=10)
    out = []
    for m in merged:
        ks = {k for r, k in cands if fitz.Rect(r).intersects(m)}
        kind = "misto" if len(ks) > 1 else (ks.pop() if ks else "vettoriale")
        if m.get_area() > 0.92 * parea:
            m = fitz.Rect(pr)
        out.append((m, _expand_with_labels(m, words, pr), kind))
    return out


def _render(page, rect, path: Path, max_px: int = 1400) -> tuple[int, int]:
    longest = max(rect.width, rect.height) / 72.0
    dpi = max(72, min(220, int(max_px / max(longest, 0.1))))
    zoom = min(dpi / 72, SIDE_MAX / max(rect.width, rect.height, 1))  # anche un poster diventa un'immagine di misura normale
    pix = page.get_pixmap(clip=rect, matrix=fitz.Matrix(zoom, zoom), alpha=False)
    pix.save(str(path))
    return pix.width, pix.height


# ---------------------------------------------------------------- lettori

def open_pdf(data: bytes | Path, fig_dir: Path):
    """(documento, risultato da riempire con read_page una pagina per volta). Un Path si legge a pezzi, senza tenerlo tutto in memoria."""
    fig_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(data, filetype="pdf") if isinstance(data, Path) else fitz.open(stream=data, filetype="pdf")
    return doc, Extracted(kind="pdf", marks=_pdf_marks(doc))


def read_page(doc, ex: Extracted, fig_dir: Path, prefix: str) -> None:
    """La pagina dopo l'ultima letta: testo, grafici (salvati in fig_dir) e avvisi. Il sito legge così i PDF grossi, a pezzi."""
    pno = len(ex.pages)
    page = doc[pno]
    ex.pages.append(clean(page.get_text("text")))
    try:
        found = find_figures(page)
    except Exception as e:  # una pagina strana non blocca tutto
        ex.warnings.append(f"pagina {pno + 1}: {e}")
        found = []
    if found:
        words = page.get_text("words")
        title = _page_title(page)
        for k, (core, r, kind) in enumerate(found):
            name = f"{prefix}-p{pno + 1}-{k + 1}.png"
            try:
                w, h = _render(page, r, fig_dir / name)
            except Exception as e:
                ex.warnings.append(f"pagina {pno + 1}: {e}")
                continue
            ex.figures.append(Figure(page=pno + 1, rect=tuple(round(v, 1) for v in r), kind=kind, file=name,
                                     width=w, height=h, caption=_caption(core, words), context=title))
    if pno + 1 == doc.page_count and sum(len(p) for p in ex.pages) < 50 * doc.page_count and not ex.figures:
        ex.warnings.append("Il PDF contiene pochissimo testo leggibile.")


def read_pdf(data: bytes, fig_dir: Path, prefix: str) -> Extracted:
    doc, ex = open_pdf(data, fig_dir)
    for _ in range(doc.page_count):
        read_page(doc, ex, fig_dir, prefix)
    return ex


def _pdf_marks(doc) -> list:
    try:
        return [(lv, t, p) for lv, t, p in doc.get_toc() if p > 0][:TITLES_MAX]
    except Exception:  # segnalibri rovinati: il PDF si legge lo stesso
        return []


def _docx_marks(d) -> list:
    level = {s.styleId: int(m[1]) for s in d.styles.element.xpath("w:style") if s.styleId and (m := re.match(r"(?:heading|titolo)\s*(\d)", s.name_val or "", re.I))}
    return list(islice(((level[p.style], t, 1) for p in _inside(d.element.body, W + "p") if p.style in level and (t := clean(_said(p)))), TITLES_MAX))


def _md_marks(text: str) -> list:
    return [(len(m[1]), m[0], 1) for m in islice(re.finditer(r"^(#{1,6}) .+$", text, re.M), TITLES_MAX)]


def read_marks(ext: str, data: bytes) -> list:
    """Solo i segnalibri o i titoli di un file già caricato: serve ai materiali delle versioni precedenti."""
    if ext == "pdf":
        with fitz.open(stream=data, filetype="pdf") as doc:
            return _pdf_marks(doc)
    if ext == "docx":
        return _docx_marks(_open_word(data))
    return read_text(data, ext).marks if ext in ("md", "markdown") else []


def _open_word(data: bytes):
    """Il documento, solo con le parti che si leggono: niente immagini e allegati."""
    import docx  # python-docx
    out, left, marks = io.BytesIO(), WORD_MAX, WORD_MARKS
    with zipfile.ZipFile(io.BytesIO(data)) as z, zipfile.ZipFile(out, "w") as w:
        for name in dict.fromkeys(z.namelist()):
            text = name.lower().endswith((".xml", ".rels"))
            left -= z.getinfo(name).file_size if text else 0
            raw = unzip(z, name) if text and left >= 0 else b""
            marks -= raw.count(b"<") + raw.count(b"=")
            if min(left, marks) < 0:
                raise ValueError(WORD_BIG)
            w.writestr(name, raw)
    d = docx.Document(out)
    if d.element.xpath(WORD_COUNT) > WORD_PIECES:
        raise ValueError(WORD_BIG)
    return d


def _inside(el, *tags):
    """Gli elementi di questi tipi, nell'ordine del documento, anche dentro gli involucri. Il sommario (docPartObj) resta fuori."""
    for x in el:
        if x.tag in tags:
            yield x
        elif x.tag in WORD_WRAPS and x.find(f"{W}sdtPr/{W}docPartObj") is None:
            yield from _inside(x, *tags)


def _said(p) -> str:
    """Il testo di un paragrafo."""
    return "".join((x.text or "") if x.tag == W + "t" else WORD_SIGNS.get(x.tag, "") for r in _inside(p, W + "r") for x in r)


def _table_rows(t):
    """Le righe di una tabella. Una cella unita in largo si legge una volta sola; unita in lungo, si ripete a ogni riga, così la riga si capisce."""
    above = {}
    for tr in _inside(t, W + "tr"):
        at, row = tr.grid_before, {}
        for tc in _inside(tr, W + "tc"):
            row[at] = above.get(at, "") if tc.vMerge == "continue" else "\n".join(map(_said, _inside(tc, W + "p"))).strip()
            at += max(tc.grid_span, 1)
        above = row
        yield list(row.values())


def read_docx(data: bytes) -> Extracted:
    d = _open_word(data)
    parts, left = [], WORD_TEXT
    for x in _inside(d.element.body, W + "p", W + "tbl"):  # nell'ordine del documento: una tabella resta nella sua lezione
        for r in _table_rows(x) if x.tag == W + "tbl" else [[_said(x)]]:
            left -= sum(map(len, r))
            if left < 0:  # una cella unita in lungo si ripete a ogni riga
                raise ValueError(WORD_BIG)
            parts += [" | ".join(r)] if any(c.strip() for c in r) else []
    ex = Extracted(kind="docx", pages=[clean("\n".join(parts))], marks=_docx_marks(d))
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if any(n.startswith("word/media/") for n in z.namelist()):
                ex.warnings.append("Le immagini dei file Word non vengono lette: per i grafici esporta il documento in PDF.")
    except Exception:
        pass
    return ex


def read_text(data: bytes, ext: str) -> Extracted:
    for enc in ("utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            t = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if ext in ("html", "htm"):
        t = re.sub(r"<(script|style)\b[^<>]*>.*?(?:</\1>|\Z)", " ", t, flags=re.S | re.I)
        t = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</h\d>", "\n", t, flags=re.I)
        t = re.sub(r"<[^<>]+>", " ", t)
        import html as _h
        t = _h.unescape(t)
    t = clean(t)
    return Extracted(kind="testo", pages=[t], marks=_md_marks(t) if ext in ("md", "markdown") else [])


SUPPORTED = ("pdf", "docx", "txt", "md", "markdown", "html", "htm", "srt", "vtt", "csv", "rtf")
IMAGES = ("png", "jpg", "jpeg", "gif", "bmp", "tif", "tiff", "webp")


def read_images(files: list, data: bytes, fig_dir: Path, prefix: str) -> Extracted:
    """Immagini sciolte (screenshot, grafici esportati): una «pagina» per immagine, titolo dal nome del file.
    files: [nome, quanti byte], nell'ordine in cui stanno in data."""
    fig_dir.mkdir(parents=True, exist_ok=True)
    ex, every, at = Extracted(kind="immagini"), data, 0
    for k, (name, size) in enumerate(files, 1):
        data, at = every[at:at + size], at + size
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else "png"
        title = re.sub(r"[_\-]+", " ", Path(name).stem).strip() or f"Immagine {k}"
        try:
            src = fitz.open(stream=data, filetype="jpg" if ext == "jpeg" else ext)
            if any(i["width"] * i["height"] > PIXELS_MAX for i in src[0].get_image_info()):
                raise ValueError
            r = src[0].rect
            doc = fitz.open()
            page = doc.new_page(width=r.width, height=r.height)
            page.insert_image(page.rect, stream=data)
            z = min(2.0, 1400 / max(r.width, r.height, 1))
            pix = page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False)  # le trasparenze diventano bianco
        except Exception:
            ex.warnings.append(f"«{name}»: immagine non leggibile o troppo grande, salvala in PNG o JPG.")
            continue
        fname = f"{prefix}-p{k}-1.png"
        pix.save(str(fig_dir / fname))
        ex.pages.append(f"Immagine: {title}")
        ex.figures.append(Figure(page=len(ex.pages), rect=(0, 0, round(r.width, 1), round(r.height, 1)), kind="immagine",
                                 file=fname, width=pix.width, height=pix.height, caption=title))
    if not ex.figures:
        raise ValueError("Nessuna immagine leggibile: usa PNG o JPG.")
    return ex


def read_any(name: str, data: bytes, fig_dir: Path, prefix: str) -> Extracted:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext == "pdf" or data[:5] == b"%PDF-":
        return read_pdf(data, fig_dir, prefix)
    if ext == "docx":
        return read_docx(data)
    if ext in SUPPORTED or not ext:
        return read_text(data, ext)
    if ext in IMAGES:
        return read_images([[name, len(data)]], data, fig_dir, prefix)
    if ext in ("ppt", "pptx", "key", "odp"):
        raise ValueError(f"«{name}»: esporta le slide in PDF e caricale così (i grafici vengono estratti dal PDF).")
    raise ValueError(f"«{name}»: formato non supportato. Usa PDF, immagini (PNG, JPG), Word (.docx) o testo.")
