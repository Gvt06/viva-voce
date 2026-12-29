"""Domande vere degli esami da un file o da un link Google: si legge il testo, mai lo si conserva.

Qui c'è solo la lettura (PDF, Word, testo, CSV, Excel, immagini, Google Documenti e Fogli), il riconoscimento
di un elenco già pronto e la pulizia dei nomi. L'estrazione con l'AI e il controllo che ogni domanda sia davvero
nel file stanno nel server (`App.real_from_file`), che ha già il confronto del testo usato per le fonti.
"""
from __future__ import annotations

import csv
import http.client
import io
import os
import re
import shutil
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

from . import ingest
from .store import unzip

MAX_FILE = 20 * 1024 * 1024        # un elenco di domande non pesa di più
MAX_TEXT = 400_000                 # caratteri letti al massimo da un file
MAX_ROWS = 20_000
SCAN_MAX = 8                       # pagine scansionate mandate all'AI
# Excel: un .xlsx è uno zip di XML. Limiti contro gli zip bomb e niente DOCTYPE (entità XML annidate).
XLSX_MAX_PARTS = 500
XLSX_MAX_PART = 30 * 1024 * 1024
XLSX_MAX_TOTAL = 80 * 1024 * 1024
XLSX_MAX_RATIO = 150

TEXTS = ("txt", "md", "markdown", "csv")
IMAGES = ("png", "jpg", "jpeg")
OLD = {"doc": "Word", "xls": "Excel"}
TOO_BIG = "Il file Google è troppo grande: tieni solo le domande."
PRIVATE = ("Il file Google non è condiviso con «Chiunque abbia il link». Aprilo, poi File > Scarica > Word o Excel, "
           "e trascinalo qui.")

# Le parole con cui comincia una domanda d'esame, anche senza punto interrogativo («Mi parli del…»).
_ASK = re.compile(r"^(mi\s+(parli|dica|descriva|spieghi|illustri|disegni|elenchi|definisca)|parli|descriva|spieghi|illustri|"
                  r"definisca|disegni|elenchi|esponga|confronti|cos['’]?\s*[eè]|cosa|come|quali?|quale|qual|che|chi|perch[eé]|"
                  r"dove|quando|quanti?|quante?|in\s+che|a\s+cosa|di\s+cosa|da\s+cosa|per\s+quale|parlami|descrivi|spiega)\b", re.I)
# segni d'elenco seguiti da uno spazio; lettere solo «a)», così «E. coli» e «H. pylori» restano
_MARK = re.compile(r"^\s*(?:[-•*·▪●–]|#{1,6}|\d{1,3}[.)]|[a-z]\))\s+")
_TITLE = r"(?i:prof(?:\.|essor(?:e|essa)?\b)|dott(?:\.ssa\b|\.|ssa\b|or(?:e|essa)?\b)|dr\.)"
_CAP = r"[A-ZÀ-Ý][a-zà-ÿ'’]+"
# Un nome di persona si riconosce dal nome proprio: «Mario Rossi:» sì, «Nodo Senoatriale:» o «Frank Starling:» no.
FIRST_NAMES = set("""anna mario alessandro alessandra alessia alberto alice andrea angela angelo anna antonio antonella arianna aurora
beatrice benedetta bianca carlo carla carolina caterina cecilia chiara claudia claudio cristina cristian daniele daniela
davide denise diego dario edoardo elena eleonora elisa elisabetta emanuele emma enrico erica federico federica fabio
fabrizio filippo francesco francesca gabriele gabriella gaetano giacomo gianluca giada giorgia giorgio giovanni giovanna
giulia giulio giuseppe giuseppina greta ilaria irene jacopo laura leonardo letizia lorenzo luca lucia ludovica luigi
manuel marco marta martina massimo matilde matteo mattia michele michela mirko monica nicola nicolò noemi paola paolo
pietro rachele raffaele riccardo roberto roberta rosa salvatore samuele sara serena silvia simone sofia stefano stefania
teresa tommaso valentina valerio vanessa veronica vincenzo viola vittoria""".split())
_DATE = r"\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?|\d{4}"
_ABBR = re.compile(r"\b(?:vs|ecc|es|etc|cfr|dott|dr|prof|sig|pag|fig|tab|ca|max|min|vol|n|p|[A-Za-z])\.", re.I)
CELL_MAX = 2000


class Read:
    """Cosa c'è in un file: righe di tabella o testo libero, e le immagini da far leggere all'AI."""

    def __init__(self, text: str = "", rows: list[list[str]] | None = None, images: list[Path] | None = None, tmp: Path | None = None):
        self.text, self.rows, self.images, self.tmp = text, rows or [], images or [], tmp
        self.warn: list[str] = []
        self.fixed: set[str] = set()  # parole riparate (legature rotte del PDF)
        self.doubt: set[str] = set()  # riparate a intuito: da ricontrollare


def is_question(s: str) -> bool:
    s = s.strip()
    # più frasi: è un testo, non una domanda per riga (le abbreviazioni «vs.», «ecc.», «E. coli» non contano)
    if not 8 <= len(s) <= 300 or re.search(r"[.!]\s+\S", _ABBR.sub("", s)):
        return False
    return s.endswith("?") or bool(_ASK.match(s))


def _person(words: str) -> bool:
    """«Prof. Bianchi», «Mario Rossi», «Giulia»: un titolo o un nome proprio davanti. Non «Nodo Senoatriale»."""
    w = words.strip()
    if re.match(rf"^{_TITLE}\s*{_CAP}", w):
        return True
    parts = w.split()
    return 1 <= len(parts) <= 3 and all(re.fullmatch(_CAP, x) for x in parts) and parts[0].lower() in FIRST_NAMES


def strip_names(q: str) -> str:
    """Toglie chi ha fatto o ricevuto la domanda: «Mario Rossi: …», «Prof. Bianchi - …», «… ? (prof. Verdi, 2024)»."""
    q = " ".join(str(q).split())[:CELL_MAX]
    m = re.match(r"^([^:?()]{2,40}?)\s*(?::|[-–—]|\s(?:chiede|ha chiesto)\s*:?)\s+(.+)$", q, flags=re.I)
    if m and _person(m.group(1)):
        q = m.group(2)
    q = re.sub(rf"\s*[(\[]\s*(?:{_TITLE}[^)\]]*|{_DATE}[^)\]]*|{_CAP}(?:\s+{_CAP})?(?:,\s*(?:{_DATE}))?)\s*[)\]]\s*$",
               lambda x: "" if re.search(rf"{_TITLE}|{_DATE}", x.group(0)) or _person(x.group(0).strip(" ()[]").split(",")[0]) else x.group(0), q)
    q = re.sub(rf"\s*[(\[]\s*{_TITLE}[^)\]]*[)\]]", "", q)  # «(prof. Rossi)» anche in mezzo
    m = re.match(rf"^(.*\S)\s+[-–—]\s+((?:{_TITLE}\s*)?{_CAP}(?:\s+{_CAP})?|{_DATE})\s*$", q)
    if m and (re.match(_DATE, m.group(2)) or _person(m.group(2))):
        q = m.group(1)
    q = re.sub(rf"\?\s+(?:{_DATE})\s*$", "?", q)
    return q.rstrip(" -–—:;,").lstrip(" :;,")  # all'inizio un «-» può essere un segno: «-70 mV»


def clean_line(s: str) -> str:
    return strip_names(_MARK.sub("", str(s)[:CELL_MAX]).strip())


_HEADER = re.compile(r"^(domand[ae]|data|nome|cognome|studente|studentessa|docente|professore|appello|esame|voto|note|n\.?|#)\b", re.I)


def _open_end(s: str) -> bool:
    """Una riga che può continuare in quella sotto: non finisce con un punto, e non è già lunghissima."""
    return len(s) < CELL_MAX and not s.endswith(("?", ".", "!", ":", ";"))


def _unwrap(lines: list[str]) -> list[str]:
    """Una domanda lunga va a capo nei PDF e nei Word: la riga che continua comincia in minuscolo."""
    out = []
    for x in lines:
        if out and x[:1].islower() and _open_end(out[-1]) and not _MARK.match(x):
            out[-1] += " " + x
        else:
            out.append(x)
    return out


_PAGE = re.compile(r"\[Pagina \d+\]")
# «12. Shigella», «12) Shigella», «12 Shigella», o «12» da solo con il testo nella riga sotto. Non «2,3-DPG».
_NUM = re.compile(r"^\s*(\d{1,3})(?:[.)]\s*|\s+|$)(.*)$")
_UNSURE = re.compile(r"\s*\(\s*\?\s*\)\s*")
_UNKNOWN = re.compile(r"^[xX]+$|^[?]+$|^[-–—]+$")
_WORD = r"A-Za-zÀ-ÖØ-öø-ÿ"


def _repair_token(tok: str, kind: str) -> str | None:
    """«An/bio/ci» → «Antibiotici», «Meningi/» → «Meningiti», «ba:erica» → «batterica». None se non è un difetto."""
    lead = re.match(r"^(?:.*['’])?", tok).group(0)  # «dell'an/biogramma»: l'apostrofo e ciò che precede restano
    if lead:
        rest = _repair_token(tok[len(lead):], kind) if tok[len(lead):] else None
        return lead + rest if rest else None
    core = tok.rstrip(",.;)]")
    if kind == "/":
        parts = core.split("/")
        if len(parts) < 2 or not all(re.fullmatch(f"[{_WORD}]+", x) for x in parts[:-1]) or not re.fullmatch(f"[{_WORD}]*", parts[-1]):
            return None
        if parts[-1] == "" and len(parts) == 2 and len(parts[0]) < 3:
            return None
        if len(parts) == 2 and parts[-1] and (all(len(x) <= 3 for x in parts) or min(len(x) for x in parts) > 3):
            return None  # «e/o», «mg/dl» e «ventilazione/perfusione» sono barre vere; «an/biogramma» no
        return "ti".join(parts) + tok[len(core):]
    if not re.fullmatch(f"[{_WORD}]+:[{_WORD}:]*[{_WORD}]", core) or not core.split(":")[1][:1].islower():
        return None
    return core.replace(":", "tt") + tok[len(core):]


LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})
_TOK = r"[^\s\-–()?]+"
_REAL_END = {"gram", "virus", "bus", "test", "input", "output", "stress", "shock", "bypass", "sport", "film", "pool"}  # una parola, senza trattini e parentesi: «eucario/-procario/», «Zigomice/(?)», «(micoba:erio)»


def _guess(tok: str) -> str | None:
    """«iden/ficazione», «intes/nali»: due pezzi lunghi, il primo finisce in consonante (una parola italiana no).
    Solo in un file con legature rotte provate, e da ricontrollare."""
    parts = tok.rstrip(",.;]").split("/")
    if (len(parts) != 2 or not all(re.fullmatch(f"[{_WORD}]{{3,}}", x) for x in parts) or parts[0][-1].lower() in "aeiouàèéìòù"
            or parts[0].lower() in _REAL_END):  # «Gram/negativi», «virus/batteri»: barre vere
        return None
    return "ti".join(parts) + tok[len(tok.rstrip(",.;]")):]


def repair(text: str) -> tuple[str, set[str], set[str]]:
    """Legature rotte di alcuni PDF: «/» al posto di «ti», «:» al posto di «tt». Si riparano solo se il difetto
    è provato nel file (almeno due parole sicure), così una barra o due punti veri isolati restano com'erano.
    Restituisce il testo, le parole riparate e quelle riparate a intuito (da ricontrollare)."""
    fixed: set[str] = set()
    doubt: set[str] = set()
    def slash_before(m):  # «pre/-post», «vitamine/(minerali)»: la barra in fondo può essere vera
        return m.group(0).rstrip(",.;]").endswith("/") and m.string[m.end():m.end() + 1] in ("-", "–", "(")

    # prove certe: due barre («An/bio/ci»), barra in fondo («Meningi/»), due punti dentro la parola («ba:erica»)
    sure = [m for m in re.finditer(_TOK, text) if ("/" in (t := m.group(0)) and _repair_token(t, "/") and not slash_before(m)
            and (t.count("/") >= 2 or t.rstrip(",.;]").endswith("/"))) or (":" in t and _repair_token(t, ":"))]
    if len(sure) < 2:
        return text, fixed, doubt

    def fix(m):
        t = m.group(0)
        for kind in "/:":
            if kind in t and (new := _repair_token(t, kind)):
                (doubt if kind == "/" and slash_before(m) else fixed).add(new.rstrip(",.;]"))
                return new
        if "/" in t and (new := _guess(t)):
            doubt.add(new.rstrip(",.;]"))
            return new
        return t
    return re.sub(_TOK, fix, text), fixed, doubt


def _marks(q: str, r: Read) -> list[str]:
    words = {w.strip(",.;:()]?!«»\"") for w in re.split(r"[\s\-–]+", q)}
    return (["riparata"] if r.fixed & words else []) + (["da ricontrollare"] if r.doubt & words else [])


_TAIL = re.compile(r"\b(?:di|del|della|dello|dei|delle|degli|e|a|ad|al|alla|in|nel|nella|per|con|tra|fra|su|sul|sulla|che|il|lo|la|le|gli|i|un|una|uno)$", re.I)


def _title(x: str) -> bool:
    """Titolo di sezione: «BATTERI», «Parte 2:»."""
    letters = re.sub(f"[^{_WORD}]", "", x)
    return x.rstrip().endswith(":") or (len(letters) > 1 and letters == letters.upper())


_LEGEND = re.compile(r"^legenda\b", re.I)
_SIGN = re.compile(r"^(?:\(.{1,3}\)|\S{1,3})\s*[=:]\s*\S")  # «(?) = non sicuro», «x = non si sa»: righe della legenda


def _numbered(lines: list[str]) -> tuple[list[str], list[dict]] | None:
    """Un elenco numerato (anche di argomenti di una parola): le voci, con il numero tolto, e le righe scartate.
    Numero e testo possono stare su righe diverse; le righe senza numero sono titoli di sezione, la legenda
    o il seguito della voce di sopra."""
    nums = [_NUM.match(x) for x in lines]
    # coperte: le righe numerate e il testo sotto un numero da solo («12» / «Shigella»)
    covered = sum(1 for i, m in enumerate(nums) if m or (i and nums[i - 1] and not nums[i - 1].group(2).strip()))
    if sum(1 for m in nums if m) < 3 or covered * 2 < len(lines):
        return None
    items, gone, pending, legend = [], [], False, False
    for x, m in zip(lines, nums):
        if m:
            legend = False
            if m.group(2).strip():
                items.append(m.group(2).strip())
                pending = False
            else:
                pending = True  # «12» da solo: il testo è nella riga sotto
        elif pending:
            items.append(x)
            pending = False
        elif _LEGEND.match(x) or (legend and _SIGN.match(x)):
            legend = True
            gone.append({"q": x, "why": "legenda dei segni, non una domanda"})
        elif items and x.startswith("(") and len(items[-1]) < CELL_MAX:
            items[-1] += " " + x  # «(epidermidis)» da solo: completa la voce di sopra
        elif items and _open_end(items[-1]) and (x[:1].islower() or _TAIL.search(items[-1][-12:])):
            items[-1] += " " + x  # la voce di sopra è andata a capo («Descriva la legge di» / «Frank Starling»)
        elif _title(x) and not is_question(clean_line(x)):
            gone.append({"q": x, "why": "sembra un titolo di sezione"})  # si vede tra le scartate, recuperabile
        else:
            items.append(x)  # una voce senza numero in mezzo all'elenco: non la perdo
    return items, gone


def parse_list(r: Read, typed: bool = False) -> tuple[list[tuple[str, list[str]]], list[dict]] | None:
    """Le voci di un elenco già pronto, lette senza AI: [(testo, segni)] e le voci scartate. None se non è un elenco.
    Segni: «riparata» (legature rotte del PDF), «incerta» (lo studente ha scritto «(?)»)."""
    if r.images:
        return None
    if r.rows:
        out, first = [], True
        for row in r.rows:
            cells = [c for c in (clean_line(x) for x in row) if c]
            if not cells:
                continue
            qs = [c for c in cells if is_question(c)]
            if not qs:  # solo la prima riga può essere un'intestazione («Data», «Studente», «Domanda»)
                if first and all(_HEADER.match(c) for c in cells):
                    first = False
                    continue
                return None
            first = False
            out.extend((q, []) for q in qs)  # le altre celle (nomi, date) restano fuori
        return (out, []) if out else None
    raw = [x.strip()[:CELL_MAX] for x in r.text.splitlines() if x.strip() and not _PAGE.fullmatch(x.strip())]
    if typed:  # scritto dallo studente: una voce per riga, così com'è (tolti solo numero e segno d'elenco)
        got = ([m.group(2) if (m := _NUM.match(x)) else x for x in raw], [])
        got = ([x for x in got[0] if x.strip()], [])
    else:
        got = _numbered(raw)
    if got is None:  # elenco di domande senza numeri, una per riga
        lines = [x for x in (clean_line(x) for x in _unwrap(raw)) if x]
        if lines and not is_question(lines[0]) and re.match(r"^domande\b", lines[0], re.I):
            lines = lines[1:]  # il titolo in cima («Domande di Fisiologia 2024»)
        if not lines or not all(is_question(x) for x in lines):
            return None
        return [(x, _marks(x, r)) for x in lines], []
    entries, discarded = got
    items = []
    for e in entries:
        unsure = bool(_UNSURE.search(e))
        e = _UNSURE.sub(" ", e).strip()
        e = re.sub(r"\s+[xX]$", "", e)  # «Shigella x»: la x è un segno, non una parola
        if not e or _UNKNOWN.fullmatch(e):
            discarded.append({"q": e or "(vuota)", "why": "segnata con «x»: domanda non ricordata"})
            continue
        q = clean_line(e)
        if q:
            items.append((q, _marks(q, r) + (["incerta"] if unsure else [])))
    return (items, discarded) if items else None


def as_list(r: Read) -> list[str] | None:
    """Le domande, se il file è già un elenco (una per riga, o numerato); altrimenti None."""
    p = parse_list(r)
    return [q for q, _ in p[0]] if p else None


def file_lines(r: Read) -> list[str]:
    """Le righe del file, normalizzate dal chiamante: con esse si controllano le voci proposte dall'AI."""
    raw = [x.strip() for x in (r.text or "\n".join(" | ".join(row) for row in r.rows)).splitlines()]
    return [x for x in raw if x and not _PAGE.fullmatch(x)]


# ------------------------------------------------------------------ lettura dei file
def read_file(name: str, data: bytes) -> Read:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext in OLD:
        raise ValueError(f"«{name}» è un vecchio file {OLD[ext]}: aprilo e salvalo come .{ext}x, poi riprova.")
    if len(data) > MAX_FILE:
        raise ValueError(f"«{name}» è troppo grande (più di {MAX_FILE // 1024 // 1024} MB): per le domande basta un file più piccolo.")
    if not data.strip():
        raise ValueError(f"«{name}» è vuoto.")
    if ext == "xlsx":
        return Read(rows=read_xlsx(data))
    if ext == "docx":
        _zip_guard(data, "Word")  # python-docx non ha limiti: controllo io lo zip prima di passarglielo
    if ext == "csv":
        return Read(rows=read_csv(data))
    if ext in IMAGES:
        tmp = Path(tempfile.mkdtemp(prefix="vv-domande-"))
        p = tmp / f"domande.{'jpg' if ext == 'jpeg' else ext}"
        p.write_bytes(data)
        return Read(images=[p], tmp=tmp)
    if ext in ("pdf", "docx") or ext in TEXTS or data[:5] == b"%PDF-":
        tmp = Path(tempfile.mkdtemp(prefix="vv-domande-"))
        try:
            ex = ingest.read_any(name, data, tmp, "d")
        except ValueError:
            done(Read(tmp=tmp))
            raise
        except Exception:  # file rovinato: un messaggio chiaro, non l'errore interno
            done(Read(tmp=tmp))
            raise ValueError(f"«{name}» non si apre: è rovinato o non è davvero un file {ext.upper() or 'di testo'}. Salvalo di nuovo e riprova.") from None
        text = ex.text.strip()
        scans = [tmp / f.file for f in ex.figures if f.kind == "pagina"]
        if len(text) < 40 and scans:  # PDF scansionato: lo legge l'AI dalle immagini
            rd = Read(images=scans[:SCAN_MAX], tmp=tmp)
            if len(scans) > SCAN_MAX:
                rd.warn.append(f"Del PDF scansionato ho letto solo le prime {SCAN_MAX} pagine.")
            return rd
        rd = Read(text=text[:MAX_TEXT].translate(LIGATURES), tmp=tmp)  # «ﬁ» e «ﬂ» in lettere normali
        rd.text, rd.fixed, rd.doubt = repair(rd.text)
        if len(text) > MAX_TEXT:
            rd.warn.append("Il file è molto lungo: ho letto solo la prima parte.")
        return rd
    raise ValueError(f"«{name}»: formato non supportato. Usa PDF, Word (.docx), testo, CSV, Excel (.xlsx) o un'immagine PNG o JPG.")


def done(r: Read) -> None:
    """Il file non resta: via la cartella temporanea (immagini e grafici ritagliati)."""
    if r.tmp:
        shutil.rmtree(r.tmp, ignore_errors=True)


def read_csv(data: bytes) -> list[list[str]]:
    t = ingest.read_text(data, "csv").text
    # il separatore è quello che torna lo stesso numero di volte in più righe
    lines = t[:4000].splitlines()
    mark = max(",;", key=lambda d: max((k for n, k in Counter(x.count(d) for x in lines).items() if n), default=0))
    rows, total = [], 0
    try:
        for row in csv.reader(io.StringIO(t[:MAX_TEXT]), delimiter=mark, skipinitialspace=True):
            rows.append([c[:CELL_MAX] for c in row[:50]])
            total += sum(len(c) for c in rows[-1])
            if len(rows) >= MAX_ROWS or total >= MAX_TEXT:
                break
    except csv.Error:
        raise ValueError("Il file CSV non si apre: salvalo di nuovo e riprova.") from None
    return rows


def _part(z: zipfile.ZipFile, name: str) -> bytes:
    """Una parte dello zip, mai più grande di quanto dichiara."""
    i = z.getinfo(name)
    if i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise ValueError("Il file usa una compressione insolita: salvalo di nuovo da Excel, Word o Google.")
    if i.file_size > XLSX_MAX_PART:
        raise ValueError("Il file è troppo grande una volta aperto: tieni solo le domande.")
    return unzip(z, name)


def _zip_guard(data: bytes, kind: str) -> None:
    """Contro gli zip bomb: numero di parti, dimensione vera di ognuna (letta a pezzi) e del totale."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            if len(infos) > XLSX_MAX_PARTS:
                raise ValueError(f"Il file {kind} ha troppe parti: salvalo di nuovo e riprova.")
            total = 0
            for i in infos:
                if i.file_size > XLSX_MAX_PART or (i.file_size > 1_000_000 and i.file_size > XLSX_MAX_RATIO * max(i.compress_size, 1)):
                    raise ValueError(f"Il file {kind} è troppo grande una volta aperto: tieni solo le domande.")
                total += len(_part(z, i.filename)) if not i.is_dir() else 0
                if total > XLSX_MAX_TOTAL:
                    raise ValueError(f"Il file {kind} è troppo grande una volta aperto: tieni solo le domande.")
    except Exception as e:  # zip rovinato, cifrato o con dati sbagliati
        if type(e) is ValueError:  # già spiegato qui sopra
            raise
        raise ValueError(f"Il file {kind} non si apre: salvalo di nuovo e riprova.") from None


def _xml(z: zipfile.ZipFile, name: str) -> ET.Element:
    raw = _part(z, name)
    # niente DTD né entità; e niente UTF-16, dove il controllo sui byte non vedrebbe «<!DOCTYPE» (Excel scrive in UTF-8)
    if b"\0" in raw or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Il file Excel contiene costrutti XML non ammessi: salvalo di nuovo da Excel o da Fogli Google.")
    return ET.fromstring(raw)


def read_xlsx(data: bytes) -> list[list[str]]:
    """Excel con la sola libreria standard: zip + XML, con limiti di dimensione e rapporto di compressione."""
    _zip_guard(data, "Excel")
    try:
        return _xlsx_rows(zipfile.ZipFile(io.BytesIO(data)))
    except ValueError:
        raise
    except Exception:  # XML rovinato, parti mancanti
        raise ValueError("Il file Excel non si apre: salvalo di nuovo come .xlsx.") from None


def _xlsx_rows(z: zipfile.ZipFile) -> list[list[str]]:
    with z:
        names = set(z.namelist())
        ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in _xml(z, "xl/sharedStrings.xml").findall(ns + "si"):
                shared.append("".join(t.text or "" for t in si.iter(ns + "t"))[:CELL_MAX])
        sheets = sorted((n for n in names if re.match(r"^xl/worksheets/sheet\d+\.xml$", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
        if not sheets:
            raise ValueError("Nel file Excel non trovo fogli: salvalo di nuovo come .xlsx.")
        rows, total = [], 0
        for sh in sheets:
            for row in _xml(z, sh).findall(f"{ns}sheetData/{ns}row"):
                cells = []
                for c in row.findall(ns + "c"):
                    t, v = c.get("t"), c.find(ns + "v")
                    if t == "s" and v is not None and (v.text or "").isdigit() and int(v.text) < len(shared):
                        cells.append(shared[int(v.text)])
                    elif t == "inlineStr":
                        cells.append("".join(x.text or "" for x in c.iter(ns + "t")))
                    elif v is not None and v.text:
                        cells.append(v.text)
                rows.append([c[:CELL_MAX] for c in cells[:50]])
                total += sum(len(c) for c in rows[-1])  # le stringhe condivise si ripetono: conto il testo vero
                if len(rows) >= MAX_ROWS or total >= MAX_TEXT:
                    return rows
        return rows


# ------------------------------------------------------------------ Google Documenti e Fogli
GOOGLE_BASE = os.environ.get("VIVAVOCE_GOOGLE_BASE", "")  # nei collaudi: un Google finto, solo su 127.0.0.1
if not GOOGLE_BASE.startswith("http://127.0.0.1:"):
    GOOGLE_BASE = "https://docs.google.com"
GOOGLE_TIMEOUT = 20
_LINK = re.compile(r"^https://docs\.google\.com/(document|spreadsheets)/(?:u/\d/)?d/([A-Za-z0-9_-]{20,100})(?:[/?#].*)?$")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None  # ogni reindirizzamento lo controllo io


_open = urllib.request.build_opener(_NoRedirect).open


def google_export(link: str) -> tuple[str, str]:
    """Dal link incollato all'indirizzo di esportazione, costruito qui: si usa solo l'id del file."""
    m = _LINK.match(str(link or "").strip())
    if not m:
        raise ValueError("Incolla un link di Google Documenti o Fogli (https://docs.google.com/document/… o /spreadsheets/…).")
    kind, fid = m.groups()
    fmt = "txt" if kind == "document" else "xlsx"
    return f"{GOOGLE_BASE}/{kind}/d/{fid}/export?format={fmt}", fmt


def _host_ok(url: str) -> bool:
    u = urllib.parse.urlparse(url)
    if GOOGLE_BASE != "https://docs.google.com" and url.startswith(GOOGLE_BASE + "/"):
        return True  # collaudi: il Google finto
    if u.scheme != "https" or not re.fullmatch(r"[a-z0-9.-]+(?::443)?", u.netloc.lower()):
        return False  # niente utente@, %, barre rovesciate o porte strane
    h = (u.hostname or "").lower()
    return h == "docs.google.com" or h.endswith(".googleusercontent.com")


class Cancelled(Exception):
    """Lo studente ha premuto «Annulla»."""


def fetch_google(link: str, cancel=None, on_pct=None) -> tuple[str, bytes]:
    """Scarica un file condiviso con «Chiunque abbia il link», senza accedere a Google. Ritorna (nome, dati).
    cancel (threading.Event) ferma lo scaricamento tra un pezzo e l'altro; on_pct riceve la percentuale, se Google dice la lunghezza."""
    url, fmt = google_export(link)
    for _ in range(5):
        req = urllib.request.Request(url, headers={"User-Agent": "VivaVoce"})
        try:
            r = _open(req, timeout=GOOGLE_TIMEOUT)
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308):
                nxt = urllib.parse.urljoin(url, e.headers.get("Location", ""))
                host = (urllib.parse.urlparse(nxt).hostname or "").lower()
                if host == "accounts.google.com" or host.endswith(".accounts.google.com"):
                    raise ValueError(PRIVATE) from None
                if not _host_ok(nxt):
                    raise ValueError("Il link porta fuori da Google: per sicurezza non lo apro. " + PRIVATE.split(". ", 1)[1]) from None
                url = nxt
                continue
            if e.code in (401, 403, 404):
                raise ValueError(PRIVATE) from None
            raise ValueError(f"Google ha risposto con un errore ({e.code}): riprova tra poco.") from None
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:
            raise ValueError(f"Non riesco a raggiungere Google: {getattr(e, 'reason', e)}") from None
        try:
            with r:
                if "text/html" in (r.headers.get("Content-Type") or ""):
                    raise ValueError(PRIVATE)  # pagina d'accesso al posto del file
                total = int(r.headers.get("Content-Length") or 0)
                buf = bytearray()
                while len(buf) <= MAX_FILE:
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    piece = r.read(min(64 << 10, MAX_FILE + 1 - len(buf)))
                    if not piece:
                        break
                    buf += piece
                    if on_pct and total:
                        on_pct(min(100, len(buf) * 100 // total))
                data = bytes(buf)
        except (TimeoutError, OSError, http.client.HTTPException):
            raise ValueError("Google non ha finito di mandare il file: riprova tra poco.") from None
        if len(data) > MAX_FILE:
            raise ValueError(TOO_BIG)
        return f"google.{fmt}", data
    raise ValueError("Troppi reindirizzamenti da Google: scarica il file e trascinalo qui.")
