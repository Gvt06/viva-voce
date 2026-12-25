"""Le lezioni dentro un materiale, trovate sul computer e senza AI.

Un file può contenere tutto il corso. Gli indizi, dal più forte: segnalibri, titoli («Lezione 3»), intestazioni ripetute in
cui cambia il numero, date da sole in cima alla pagina. Si mettono in fila nell'ordine del testo, si tolgono indice e
citazioni, e resta la sequenza che ha senso. Nel dubbio il file non si divide.

Una lezione è {k, name, page, at} e dura fino alla successiva: page è da 1 (0 nei testi senza pagine), at è la posizione
nel testo della pagina, così una lezione può cominciare a metà. Stanno in `lessons.list` del materiale; elenco vuoto: il file
è una sezione sola. La sezione di una scheda non si salva: la ricava `arrange` dalle fonti dei punti, ogni volta.
"""
from __future__ import annotations

import datetime
import re
import unicodedata
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass, replace
from statistics import median

SHORT = 300        # caratteri: due titoli più vicini di così sono voci di un elenco, non lezioni
INTRO = 6000       # caratteri prima della prima lezione trovata: da qui in su hanno una sezione loro
ZONE = 3           # righe in cima e in fondo a una pagina dove stanno intestazioni e date
TRUST, PROOF = 0.6, 0.75  # quanto regolare dev'essere la sequenza, e quanti indizi deve spiegare
DAYS_APART = 120   # giorni al massimo tra una lezione e la successiva, vacanze comprese
BIG_PAGES, BIG_CHARS = 6, 9000  # un capitolo senza numero vale come lezione solo se è lungo così
HUGE = 80          # pagine: un pezzo più lungo («Parte I» di un manuale) si divide nei capitoli che contiene
MANY = 400         # con più indizi di così non sono le lezioni di un corso

MONTHS = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre")
_MONTH = "|".join(MONTHS) + r"|gen|feb|mar|apr|mag|giu|lug|ago|sett?|ott|nov|dic"
_WEEKDAY = r"(?:(?:luned|marted|mercoled|gioved|venerd)(?:ì|i['’]?)|sabato|domenica|lun|mar|mer|gio|ven|sab|dom)\.?,?\s+"
DATE_RE = re.compile(rf"(?:\b{_WEEKDAY})?(?<![\d/.-])(?:(?P<iso>20\d\d)[-/._ ](?P<im>\d\d)[-/._ ](?P<id>\d\d)|(?P<d>\d{{1,2}})(?:\s?[/.-]\s?(?P<m>\d{{1,2}})\s?[/.-]\s?"
                     rf"(?P<y>(?:20)?\d\d)|[°º]?\s+(?P<name>{_MONTH})\b\.?(?:\s+(?P<ny>20\d\d))?))(?![\d/])", re.I)
_KIND = r"lezion[ei]|lez\.?|sbobin[ae]|sbob\.?"
_NO = r"[\s:#|]*(?:n(?:um(?:ero|\.)?|r\.?|[.°º])?[\s.:°º|]*)?"  # «n.», «n°:», «numero», «#», la cella accanto
_NUM = r"\d{1,3}(?!\d)|[IVXLCivxlc]{1,7}(?!\w)"
TITLE_RE = re.compile(rf"^[\W_]*(?P<kind>{_KIND}){_NO}(?P<n>{_NUM})(?P<two>\s?(?:[-–/]|e)\s?(?P<m>{_NUM}))?(?P<rest>.*)$", re.I)
ORDINAL_RE = re.compile(r"^[\W_]*(?P<n>\d{1,3}(?=\s?[ªa^°º.])|[IVXL]{1,7}(?=\s))[\s.ªa^°º]*(?P<kind>lezione|sbobina)\b(?P<rest>.*)$", re.I)
HEAD_RE = re.compile(rf"(?<!\w)(?P<kind>{_KIND}){_NO}(?P<n>{_NUM})", re.I)
SHORT_DAY = re.compile(r"(\bdel(?:l['’])?\s*|\bdata\s*:?\s*)(\d{1,2})[/.-](0?[1-9]|1[0-2])(?![\d/.-])", re.I)  # «Lezione del 12/10»
NOT_A_LESSON = re.compile(r"\b(?:cas[oi]\s+(?:clinic[oi]|del|n?[.°º]?\s*\d+)|refert[oi]|ricover[oi]|visita\s+del|appell[oi]|(?:d|dell)['’]esame|sessione)\b", re.I)
QUOTED = re.compile(r"\b(?:ved(?:i|a|ere|remo|asi)|cfr|vist[aeio]|scors[aeo]|precedent[ei]|prossim[aeo]|successiv[aeo])\b", re.I)
CARRIES_ON = re.compile(r"(?:[,(]|\b(?:a|ad|e|ed|o|in|di|da|con|per|tra|fra|che|come|vedi|cfr\.?|la|le|una|al|del|(?:a|da|de|ne|su)ll[aeo]|"
                        r"quest[ae]|scors[ae]|precedent[ei]|prossim[ae]|successiv[ae]|ultim[ae]))$", re.I)
_PERSON = re.compile(r"(?:prof(?:\.|\b|ssa|essor)|dott(?:\.|\b|ssa|or(?:e|essa)?\b)|dr\.|docent[ei]\b|a\.\s?a\.|anno accademico|sbobinat|revisor|"
                     r"revisionat|(?:revisione|materia|data)\s*[:|])", re.I)  # ma non «Profilassi», «Dotti biliari», «Materia grigia»
_ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


@dataclass(frozen=True)
class Cue:
    """Un punto del testo dove potrebbe cominciare una lezione."""
    page: int       # indice della pagina, da 0
    at: int         # posizione nel testo della pagina
    key: int        # numero della lezione, oppure giorno
    rank: int       # 3 segnalibro o titolo in cima alla pagina, 2 titolo a metà, 1 intestazione ripetuta
    label: str      # «Lezione 3»
    sub: str = ""   # «Il rene»
    times: float = 1  # quante volte è nominata di fila


# ---------------------------------------------------------------- numeri, date e titoli
_kind = lambda m: "Sbobina" if m["kind"].lower().startswith("sbob") else "Lezione"


def _number(s: str) -> int:
    if s.isdecimal():
        return int(s)
    if not (s.isascii() and s.isupper()):  # «lezione mi piace»: i numeri romani si scrivono maiuscoli (re.I accetta anche «İ»)
        return 0
    vals = [_ROMAN[c] for c in s]
    n = sum(-v if v < max(vals[i:]) else v for i, v in enumerate(vals))
    return n if 0 < n < 90 and _roman(n) == s else 0


def _roman(n: int) -> str:
    out = ""
    for v, s in ((50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        out += s * (n // v)
        n %= v
    return out


def _day(m: re.Match) -> tuple[datetime.date, str] | None:
    """(giorno, data scritta per esteso). Senza anno conta solo l'ordine dentro l'anno accademico."""
    if m["iso"]:
        y, mo, d = int(m["iso"]), int(m["im"]), int(m["id"])
    else:
        d = int(m["d"])
        mo = int(m["m"]) if m["m"] else next((i + 1 for i, x in enumerate(MONTHS) if x.startswith(m["name"].lower()[:3])), 0)
        y = int(m["y"] or m["ny"] or 0)
        y += 2000 if 0 < y < 100 else 0
    try:
        day = datetime.date(y or (2000 if mo >= 8 else 2001), mo, d)
    except ValueError:
        return None
    said = f"{'1º' if d == 1 else d} {MONTHS[mo - 1]}" + (f" {y}" if y else "")
    return day, said


def _spell(s: str) -> str:
    return SHORT_DAY.sub(lambda m: f"{m[1]}{m[2]} {MONTHS[int(m[3]) - 1]}", s)


def day_line(s: str) -> tuple[datetime.date, str] | None:
    """Una riga che contiene solo una data («Lunedì 12 ottobre 2026», «Lezione del 12/10/2026», «Lezione del 12/10»)."""
    if len(s) >= 60:
        return None
    s = _spell(s)
    m = DATE_RE.search(s)
    if not m or re.sub(r"(?i)\b(?:lezione|sbobina|data|del(?:l['’])?|di)\b|[\W_]+", "", s[:m.start()] + s[m.end():]):
        return None
    return _day(m)


def title(s: str, loose: bool = False) -> dict | None:
    """«Lezione 3 - Il rene» → {n, name, label, sub}; None se la riga non è un titolo.
    loose: segnalibri e titoli di Word, che non sono mai pezzi di una frase."""
    s = _spell(s.strip()) if len(s) < 200 else ""
    m = (TITLE_RE.match(s) or ORDINAL_RE.match(s)) if len(s) <= 120 else None
    if not m or (d := DATE_RE.match(s, m.start("n"))) and _day(d):  # «Lezione 12 ottobre 2026»: è il giorno, non il numero
        return None
    n, rest, last = _number(m["n"]), m["rest"], 0
    if m.re is TITLE_RE and m["two"]:  # «Lezioni 12-13», ma non «Lezione 11 - 12 ottobre» né «Lezione 2 - Il cuore»
        last = _number(m["m"])
        if not (n < last <= n + 9 and (last == n + 1 or m["kind"][-1:].lower() in "ie") and re.match(r"\s*(?:$|[:.(|–—-])", rest)):
            last, rest = 0, m["two"] + rest
    if not n:
        return None
    kind = _kind(m)
    day = DATE_RE.search(rest)
    if day := day if day and _day(day) else None:
        rest = re.sub(r"(?i)\s*\bdel(?:l['’])?\s*$", "", rest[:day.start()]) + rest[day.end():]
    if not (loose or not rest.strip() or day and not re.sub(r"[\W_]", "", rest) or re.match(r"\s*[:.|(•–—-](?!\d)|\s+(?:[A-ZÀ-Ý«\"“]|\d+\s[a-zà-ý])", rest)):
        return None
    if not m["n"].isdigit() and re.match(r"\s+\w", rest) and not loose:  # «Lezione I farmaci»: è un articolo
        return None
    label = f"{kind[:-1]}{'i' if kind == 'Lezione' else 'e'} {n}-{last}" if last else f"{kind} {n}"
    sub = tidy(rest)
    return {"n": n, "label": label, "sub": sub, "name": named(label, sub)}


def tidy(s: str) -> str:
    """Il titolo pulito: senza puntini e numero di pagina dell'indice, estensione del file, simboli ai lati."""
    s = re.sub(r"(?:\.\s?){3,}\s*\d*\s*$|…\s*\d*\s*$", "", s[:300])
    s = re.sub(r"\.(?:pdf|docx?|pptx?|txt|md)$", "", s.strip(), flags=re.I).replace("_", " ")
    s = " ".join(s.split()).strip(" -–—:.,;|•#*()[]«»\"“”")
    return (s[:78].rsplit(" ", 1)[0] + "…") if len(s) > 80 else s


def named(label: str, sub: str) -> str:
    return f"{label}: {sub}" if sub else label


# ---------------------------------------------------------------- indizi
def _lines(text: str) -> list[tuple[int, str]]:
    out, pos = [], 0
    for raw in text.split("\n"):
        if raw.strip():
            out.append((pos + len(raw) - len(raw.lstrip()), raw.strip()))
        pos += len(raw) + 1
    return out


def _shape(s: str) -> str:
    """La riga senza i numeri: la stessa per tutte le pagine di un'intestazione ripetuta."""
    s = HEAD_RE.sub(lambda m: f" {m['kind']} 0 ", s)
    return re.sub(r"[\W_]+", " ", re.sub(rf"\d+|\b(?:{_MONTH})\b", "0", s.lower())).strip()


def _subtitle(lines: list, i: int) -> str:
    """Il titolo scritto sotto «LEZIONE 3», se è un titolo e non l'inizio del testo."""
    for j in range(i + 1, min(i + 6, len(lines))):  # tra il numero e il titolo ci possono stare docente, data, sbobinatore
        s = re.sub(r"(?i)^(?:argoment[oi](?: trattat[oi])?|titolo)\s*[:|]\s*", "", lines[j][1])
        if not s or day_line(s) or _PERSON.match(s):
            continue
        after = lines[j + 1][1] if j + 1 < len(lines) else ""
        good = 3 <= len(s) <= 70 and s[0].isupper() and not re.search(r"[.,;:]$|[.?!] ", s) and not after[:1].islower() and not title(s)
        return tidy(s) if good else ""
    return ""


def _odd_title(s: str, before: str, after: str, paged: bool) -> tuple[int, str, str] | None:
    """Un titolo scritto in un altro modo: «Fisiologia - Lezione 5», «Lezione 5 di Fisiologia», «Lezione 5a», «N. lezione» con il 5 nella
    cella accanto. Da solo non basta: vedi `_in_a_row`."""
    cell = after.isdecimal() and (paged or re.search(r"(?i)\bn", s))  # in un testo incollato «Sbobine» e sotto «12» è il numero di pagina
    m = HEAD_RE.search(s) or (HEAD_RE.search(f"{s} {after}") if cell else None)
    n = _number(m["n"]) if m else 0
    if not n or s[0].islower() or after[:1].islower() or QUOTED.search(s) or CARRIES_ON.search(before) or CARRIES_ON.search(s[:m.start()].rstrip(" ,")):
        return None
    rest = s[m.end():] if m.string == s else ""
    return n, f"{_kind(m)} {n}", tidy(rest) if re.match(r"\s*[:.|(•–—-]\s*[^\W\d]", rest) else ""


def _other_day(s: str, before: str) -> bool:
    """La data di un caso clinico, di una visita o di un appello, scritta sulla riga o nel titolo sopra."""
    return bool(NOT_A_LESSON.search(s) and not re.search(r"(?i)lez|sbob", s) or len(before) < 60 and before[-1:] != "." and NOT_A_LESSON.search(before))


def _heads(lines: list, zones: list) -> tuple[set, set]:
    """Le righe ripetute in cima o in fondo alle pagine: tutte, e quelle che portano il numero della lezione.
    Un titolo sta solo dove la lezione comincia; un'intestazione ha lo stesso numero su più pagine vicine."""
    seen, where = Counter(), {}
    for p, (ls, z) in enumerate(zip(lines, zones)):
        for shape, s in {(z[a], _shape(s)): s for a, s in ls if a in z}.items():
            seen[shape] += 1
            if (m := HEAD_RE.search(s)) and not s[0].islower():  # «nella lezione 2, il volume…» è testo, non un'intestazione
                where.setdefault((shape, m["n"]), []).append(p)
    near = lambda ps: any(b - a == 1 for a, b in zip(ps, ps[1:])) or any(c - a <= 4 for a, c in zip(ps, ps[2:]))
    return {k for k, c in seen.items() if c >= 3}, {shape for (shape, _), ps in where.items() if near(ps)}


def _cues(pages: list[str], paged: bool) -> tuple[list[Cue], list[Cue], list[Cue]]:
    """Titoli, intestazioni e date trovati nel testo, in ordine: prima lista i numeri, seconda i titoli insoliti, terza i giorni."""
    lines = [_lines(p) for p in pages]
    zones = [{**{a: "giù" for a, _ in ls[-ZONE:]}, **{a: "su" for a, _ in ls[:ZONE]}} if paged else {} for ls in lines]
    often, heads = _heads(lines, zones)
    nums, odd, days, cases = [], [], [], 0
    for p, ls in enumerate(lines):
        lead = 0  # testo della pagina prima di questa riga, intestazioni escluse
        for i, (at, s) in enumerate(ls):
            shape = (zones[p][at], _shape(s)) if at in zones[p] else ""
            head, numbered = shape in often, shape in heads
            top = not paged or lead < 80
            where, rank = (0 if paged and top else at), (3 if top else 2)
            d = day_line(s) or next((x for c in s.split(" | ") if (x := day_line(c))), None) if len(s) < 200 else None  # anche in una riga di tabella
            lead += 0 if head or d or _PERSON.match(s) else len(s)
            if len(s) > 140 or not re.search(r"(?i)\d|lez|sbob", s):
                continue
            before, after = (ls[i - 1][1] if i else ""), (ls[i + 1][1] if i + 1 < len(ls) else "")
            t = title(s)
            # un pezzo di frase andato a capo: «come visto nella / Lezione 5 / del corso»
            if t and not numbered and (CARRIES_ON.search(before) or not t["sub"] and after[:1].islower() and before and before[-1:] not in ".:;!?»”"):
                t = None
            if t:
                nums.append(Cue(p, 0 if numbered else where, t["n"], 1 if numbered else rank, t["label"], t["sub"] or _subtitle(ls, i)))
            elif numbered and (m := HEAD_RE.search(s)) and (n := _number(m["n"])) and not QUOTED.search(s[:m.start()]):
                nums.append(Cue(p, 0, n, 1, f"{_kind(m)} {n}"))
            elif o := _odd_title(s, before, after, paged):
                odd.append(Cue(p, where, o[0], rank, o[1], o[2] or _subtitle(ls, i)))
            alone = d and (not paged or top or zones[p].get(at) == "su")
            if not d and head and (m := DATE_RE.search(_spell(s))):
                d = _day(m)
            if d and _other_day(s, before):
                cases += 1
            elif d and (alone or head):
                days.append(Cue(p, where if alone else 0, d[0].toordinal(), 3 if alone else 1, _on(d[1]), _subtitle(ls, i) if alone else ""))
    return nums, odd, days if cases < 2 else []  # casi clinici, visite e appelli d'esame hanno una data anche loro


def _on(said: str) -> str:
    return f"Lezione {'dell’' if said.split()[0] in ('8', '11') else 'del '}{said}"


def _marks(marks, pages: list[str], paged: bool) -> list[tuple[int, str, int, int]]:
    """Segnalibri del PDF o titoli di Word come (livello, titolo, indice della pagina, posizione nel testo)."""
    out, lines, nxt = [], {}, 0
    for level, name, page in marks or ():
        name, p = " ".join(str(name).split()), (int(page) - 1 if paged else 0)
        if not name or not 0 <= p < len(pages):
            continue
        if p not in lines:
            rows = _lines(pages[p])
            lines[p] = [a for a, _ in rows], [" ".join(s.lower().split()) for _, s in rows]
        try:
            i = lines[p][1].index(name.lower(), 0 if paged else nxt)
            at = lines[p][0][i]
        except ValueError:
            if not paged:
                continue
            i = at = 0
        nxt = i + 1  # nel testo senza pagine i titoli vengono uno dopo l'altro
        out.append((int(level), name, p, 0 if paged and at < 80 else at))
    return out


# ---------------------------------------------------------------- sequenza
class _Text:
    """Il testo intero come una riga sola: serve a misurare quanto c'è tra un indizio e l'altro."""
    def __init__(self, pages: list[str], paged: bool):
        self.pages, self.paged, self.start, tot = pages, paged, [], 0
        for p in pages:
            self.start.append(tot)
            tot += len(p)
        self.total, self.n = tot, len(pages)

    def pos(self, c: Cue) -> int:
        return self.start[c.page] + c.at

    def near(self, a: Cue, b: Cue) -> bool:
        return self.pos(b) - self.pos(a) < SHORT and b.page - a.page <= 1

    def sizes(self, cs: list[Cue]) -> list[tuple[int, int]]:
        """(pagine, caratteri) di ogni pezzo."""
        ends = [(c.page, self.pos(c)) for c in cs[1:]] + [(self.n, self.total)]
        return [(p - c.page, q - self.pos(c)) for c, (p, q) in zip(cs, ends)]


def _clean(cues: list[Cue], text: _Text) -> tuple[list[Cue], list[Cue]]:
    """Gli indizi in ordine, uno per lezione, senza gli elenchi. Gli elenchi lunghi vanno via prima di unire: l'ultima voce
    dell'indice e il titolo della stessa lezione, pagine dopo, non sono la stessa cosa."""
    keep, index = _no_index(sorted(cues, key=lambda c: (c.page, c.at)), text, 3)
    keep, more = _no_index(_groups(keep), text, 2)
    return keep, index + more


def _groups(cues: list[Cue]) -> list[Cue]:
    """La stessa lezione nominata più volte di fila (intestazione su ogni pagina, titolo, segnalibro) diventa un indizio solo."""
    out: list[list[Cue]] = []
    for c in cues:
        if out and out[-1][0].key == c.key:
            out[-1].append(c)
        else:
            out.append([c])
    res = []
    for g in out:
        first = g[0]
        # l'intestazione o il segnalibro dicono la pagina, il titolo su quella pagina dice il punto esatto
        spot = next((c for c in g if c.page == first.page and c.rank == 2), first) if first.at == 0 and first.rank != 2 and \
            not any(c.page == first.page and c.at == 0 and c.rank == 3 and c is not first for c in g) else first
        # un annuncio in fondo alla pagina («Lezione 4») e subito dopo il titolo vero
        if spot.rank == 2:
            spot = next((c for c in g if c.page == spot.page + 1 and c.rank == 3 and c.at == 0), spot)
        near = [c for c in g if c.page - spot.page <= 1]
        res.append(replace(spot, rank=max(c.rank for c in g) if spot.rank != 2 else 2, sub=next((c.sub for c in near if c.sub), ""),
                           label=next((c.label for c in near if c.rank > 1), spot.label), times=sum(0.5 if c.rank == 2 else 1 for c in g)))
    return res


def _no_index(cs: list[Cue], text: _Text, least: int) -> tuple[list[Cue], list[Cue]]:
    """Toglie gli elenchi di lezioni (indice, programma): almeno `least` numeri diversi uno dopo l'altro, senza niente in mezzo."""
    runs: list[list[Cue]] = []
    for c in cs:
        last = runs[-1][-1] if runs else None
        if last and text.near(last, c) and not (c.key == last.key and c.page != last.page):  # la stessa intestazione su due pagine non è un elenco
            runs[-1].append(c)
        else:
            runs.append([c])
    every = Counter(c.key for c in cs)
    keep, index = [], []
    for r in runs:
        own = Counter(c.key for c in r)
        for c in r:
            # vera: da sola in cima alla sua pagina, oppure l'ultima, se i numeri tornano indietro (dopo l'indice comincia
            # la prima lezione) o se due titoli vicini non bastano a fare un elenco
            real = len(own) < least or c.rank == 3 and text.paged and c.at == 0 and {x.key for x in r if x.page == c.page} == {c.key} or c is r[-1] and (
                any(x.key >= c.key for x in r[:-1]) or len(own) == 2 and all(every[k] == own[k] for k in own))
            (keep if real else index).append(c)
    return keep, index


def _no_digest(gs: list[Cue], text: _Text) -> list[Cue]:
    """Toglie un programma con i riassunti: gli stessi numeri di un altro blocco, ma con pezzi molto più corti."""
    if len(gs) > MANY:
        return []
    blocks: list[list[int]] = []
    for i, g in enumerate(gs):
        if blocks and g.key > gs[blocks[-1][-1]].key:
            blocks[-1].append(i)
        else:
            blocks.append([i])
    size = text.sizes(gs)
    mid = [median(size[i][1] for i in b) for b in blocks]
    keys = [{gs[i].key for i in b} for b in blocks]
    drop = {i for x, b in enumerate(blocks) for i in b
            if len(b) > 1 and any(y != x and keys[x] <= keys[y] and mid[x] * 5 < mid[y] for y in range(len(blocks)))}
    return [g for i, g in enumerate(gs) if i not in drop]


def _by_number(a: Cue, b: Cue) -> float:
    """Quanto è strano passare da a a b: niente per la lezione dopo, poco se ne manca qualcuna, molto se si torna indietro."""
    d = b.key - a.key
    if d <= 0:
        return 1.5 if b.key <= 2 and b.rank != 2 else 9  # un altro docente che ricomincia da 1
    return min(0.4 * (d - 1), 0.5 if a.rank != 2 != b.rank else 9)


def _by_day(a: Cue, b: Cue) -> float:
    return 0 if 0 < b.key - a.key <= DAYS_APART else 9


def _sequence(gs: list[Cue], step) -> list[Cue]:
    """La sequenza più lunga e regolare. Vuota se lascia fuori troppi indizi: allora i numeri non sono quelli delle lezioni."""
    if not 1 < len(gs) <= MANY:
        return []
    best, prev = [1.0] * len(gs), [-1] * len(gs)
    for i, g in enumerate(gs):
        for j in range(i):
            s = best[j] + 1 - step(gs[j], g)
            if s > best[i] + 1e-9:
                best[i], prev[i] = s, j
    i = max(range(len(gs)), key=lambda x: best[x])
    score, idx = best[i], []
    while i >= 0:
        idx.append(i)
        i = prev[i]
    idx.reverse()
    against, proof, now = 0.0, 0.0, None
    for i, g in enumerate(gs):
        now = g.key if i in idx else now
        if g.key == now:  # anche un'altra citazione della lezione in corso
            proof += g.times
        else:
            against += 0.5 if g.rank == 2 else 1
    regular = score >= TRUST * (len(idx) + against) and proof >= PROOF * sum(g.times for g in gs)
    return [gs[i] for i in idx] if len(idx) > 1 and regular else []


def _long(gs: list[Cue], text: _Text) -> bool:
    return median(p if text.paged else c for p, c in text.sizes(gs)) >= (2 if text.paged else 1500)


def _in_a_row(gs: list[Cue], text: _Text) -> list[Cue]:
    """Titoli insoliti: bastano solo se sono almeno tre, con i numeri in fila (ne può mancare uno su quattro) e pezzi lunghi.
    Così restano fuori i rimandi e i numeri di pagina scritti sotto «Sbobine»."""
    steps = [b.key - a.key for a, b in zip(gs, gs[1:]) if b.key > 1 or a.key == 1]  # «Modulo 2 - Lezione 1» ricomincia: va bene
    return gs if len(steps) > 1 and min(steps) > 0 and steps.count(1) >= 0.75 * len(steps) and _long(gs, text) else []


def _no_print_date(days: list[Cue]) -> list[Cue]:
    """Toglie la data di stampa: sta su tutte le pagine, quindi scavalca le date delle lezioni."""
    first, last = {}, {}
    for c in days:
        first.setdefault(c.key, c.page)
        last[c.key] = c.page
    starts = sorted(first.values())
    return [c for c in days if bisect_left(starts, last[c.key]) - bisect_right(starts, first[c.key]) < 2]


def _chapters(marks: list, text: _Text) -> list[Cue]:
    """Segnalibri o titoli senza numero (PDF uniti, sbobine con solo il nome dell'argomento): il livello più alto con almeno due voci,
    o quello sotto se i pezzi sono enormi."""
    best: list[Cue] = []
    for level in sorted({m[0] for m in marks}):
        cs = [Cue(p, at, i, 3, tidy(name) or f"Parte {i + 1}") for i, (lv, name, p, at) in enumerate(marks) if lv == level]
        cs = [c for i, c in enumerate(cs) if not i or (c.page, c.at) > (cs[i - 1].page, cs[i - 1].at)]
        if len(cs) < 2:
            continue
        size = text.sizes(cs)
        scan = text.total < 100 * text.n  # pagine senza testo: contano solo le pagine
        pages = median(p for p, _ in size)
        if text.paged and pages < BIG_PAGES or not scan and median(c for _, c in size) < BIG_CHARS:
            break
        best = cs
        if pages <= HUGE:
            break
    return best


# ---------------------------------------------------------------- risultato
def find(pages: list[str], marks=(), paged: bool = True, name: str = "") -> list[dict]:
    """Le lezioni di un materiale, in ordine; elenco vuoto se il file va tenuto intero."""
    if not any(p.strip() for p in pages) and not marks:
        return []
    text = _Text(pages, paged)
    marks = _marks(marks, pages, paged)
    nums, odd, days = _cues(pages, paged)
    for _, m, p, at in marks:
        if t := title(tidy(m), loose=True):
            nums.append(Cue(p, at, t["n"], 3, t["label"], t["sub"]))
    keep, index = _clean(nums, text)
    seq = _sequence(_no_digest(keep, text), _by_number)
    if len(seq) > 1:  # «Prossima volta: Lezione 4» in fondo al file
        *size, (left, chars) = text.sizes(seq)
        if left <= 1 and (chars < SHORT or seq[-1].rank == 2 and chars * 10 < median(c for _, c in size)):
            seq = seq[:-1]
    whole = (m := HEAD_RE.search(name.replace("_", " "))) and m["kind"].lower() not in ("lezioni", "sbobine")  # «Lezione 5.pdf»: i suoi capitoli non sono lezioni
    chapters = _chapters(marks, text) if not whole else []
    if len(chapters) > 2 * len(seq):
        seq, index = chapters, []
    if len(seq) < 2 and not whole:
        seq, index = _clean(nums + odd, text)
        seq = _in_a_row(seq, text)
    if len(seq) < 2:
        seq, index = _sequence(_clean(_no_print_date(days), text)[0], _by_day), []
        if seq and not _long(seq, text):
            seq = []  # una data su ogni pagina: casi clinici, non lezioni
    return _build(seq, index, text) if len(seq) > 1 else []


def _build(seq: list[Cue], index: list[Cue], text: _Text) -> list[dict]:
    first = seq[0]
    listed = {c.page for c in index} if text.paged else set()  # l'indice non è testo della lezione
    before = [text.pages[p] for p in range(first.page) if p not in listed] + [text.pages[first.page][:first.at]]
    intro = sum(len(re.sub(r"[.…·_\s]{4,}", " ", x)) for x in before)  # i puntini di un sommario non sono testo
    if intro >= INTRO:
        # se l'indice parla della lezione prima della prima trovata, il pezzo iniziale è quella
        known = next((c for c in index if c.key == first.key - 1 and text.pos(c) < text.pos(first)), None)
        seq = [replace(known, page=0, at=0) if known else Cue(0, 0, 0, 3, "Parte iniziale"), *seq]
    else:
        seq = [replace(first, page=0, at=0), *seq[1:]]
    same = Counter(c.sub for c in seq)  # «Corso di Fisiologia» sotto ogni titolo non dice niente
    return [{"k": f"l{i + 1}", "name": named(c.label, c.sub if same[c.sub] == 1 else ""), "page": c.page + 1 if text.paged else 0, "at": c.at}
            for i, c in enumerate(seq)]


# ---------------------------------------------------------------- correzioni dello studente
def edit(ls: list[dict], op: dict, pages: list[str]) -> list[dict]:
    """rename, merge (alla lezione prima), split (a una pagina), whole (non dividere). Una lezione sola è il file intero."""
    what, i = op.get("op"), next((i for i, x in enumerate(ls) if x["k"] == op.get("k")), None)
    if what == "whole":
        return []
    if what == "split":
        return _split(ls, op.get("page"), pages)
    if i is None or what not in ("rename", "merge"):
        raise ValueError("Questa lezione non c'è più: chiudi e riapri la finestra.")
    if what == "rename":
        name = " ".join(str(op.get("name") or "").split())[:100]
        if not name:
            raise ValueError("Scrivi un nome.")
        return [dict(x, name=name) if x is ls[i] else x for x in ls]
    if not i:
        raise ValueError("È la prima: non c'è una lezione prima.")
    return [x for x in ls if x is not ls[i]] if len(ls) > 2 else []


def _split(ls: list[dict], page, pages: list[str]) -> list[dict]:
    if not isinstance(page, int) or isinstance(page, bool) or not 2 <= page <= len(pages):
        raise ValueError(f"Scegli una pagina da 2 a {len(pages)}." if len(pages) > 1 else "Questo materiale non ha pagine da dividere.")
    if same := next((x for x in ls if x["page"] == page), None):
        raise ValueError(f"A pagina {page} comincia già «{same['name']}».")
    if len(ls) >= 300:
        raise ValueError("Ci sono già troppe lezioni.")
    ls = ls or [{"k": "l1", "name": _opening(pages, 1), "page": 1, "at": 0}]
    new = {"k": f"l{1 + max(int(re.sub(r'[^0-9]', '', x['k']) or 0) for x in ls)}", "name": _opening(pages, page), "page": page, "at": 0}
    return sorted([*ls, new], key=lambda x: (x["page"], x["at"]))


def _opening(pages: list[str], page: int) -> str:
    """Il nome di una lezione che comincia a questa pagina: il suo titolo, se c'è, altrimenti il numero della pagina."""
    lines, before = _lines(pages[page - 1])[:6], {_shape(s) for _, s in _lines(pages[page - 2])[:ZONE]} if page > 1 else set()
    if t := next((t for _, s in lines if (t := title(s))), None):
        return t["name"]
    s = next((s for _, s in lines if _shape(s) not in before), "")
    return tidy(s) if 3 <= len(s) <= 70 and s[0].isupper() and s[-1] not in ".,;:" else f"Da pagina {page}"


# ---------------------------------------------------------------- a quale sezione appartiene una scheda
UNKNOWN, PROGRAM = "?", "programma"  # sezioni senza un file: nessuna fonte utile, schede scritte dal programma d'esame


def of(m: dict) -> list[dict]:
    """Le lezioni di un materiale (vuoto: il file è una sezione sola)."""
    ls = m.get("lessons")
    return ls.get("list") or [] if isinstance(ls, dict) else []


class Where:
    """In quale lezione di un materiale sta una frase. Il testo si legge solo se la pagina non basta: lezione che comincia a
    metà pagina, oppure Word e testo, che non hanno pagine. norm e qnorm: il confronto usato per controllare le fonti."""
    def __init__(self, lessons: list[dict], load, norm, qnorm):
        self.ls, self.load, self.norm, self.qnorm = lessons, load, norm, qnorm
        self.pieces: dict = {}
        self.memo: dict = {}

    def of(self, page, quote: str, found: bool) -> str | None:
        page = 0 if not self.ls[0]["page"] else page
        if not isinstance(page, int) or page < self.ls[0]["page"]:
            return None
        at = (page, quote, found)
        if at not in self.memo:
            self.memo[at] = self._of(page, quote, found)
        return self.memo[at]

    def _of(self, page: int, quote: str, found: bool) -> str | None:
        here = [x for x in self.ls if x["page"] == page and x["at"]]
        top = [x for x in self.ls if (x["page"], x["at"]) <= (page, 0)][-1]
        if not here:  # la pagina è tutta di una lezione; senza pagine né posizioni (materia importata) non si può sapere
            return top["k"] if page or len(self.ls) == 1 else None
        if page not in self.pieces:
            try:
                pages = self.load()
            except (OSError, ValueError):  # testo sparito o rovinato
                return None
            text = pages[max(page - 1, 0)] if page <= len(pages) else ""
            cuts = [0, *(x["at"] for x in here), len(text)]
            self.pieces[page] = [(x["k"], self.norm(text[a:b])) for x, a, b in zip([top, *here], cuts, cuts[1:])]
        q = f" {self.qnorm(quote)} "
        hits = [k for k, t in self.pieces[page] if q.strip() and q in t]
        if len(hits) == 1:
            return hits[0]
        # la frase comincia in fondo alla pagina e finisce in quella dopo; se invece è in due lezioni non si può dire
        return here[-1]["k"] if page and found and not hits else None


def place(t: dict, mats: dict, figs: dict, where, rank: dict) -> list[str]:
    """Le sezioni di una scheda. Prima quella da cui viene la maggior parte dei punti, poi le altre in cui è trattata."""
    votes, guess = Counter(), Counter()
    fixed = [key for m, k in t.get("places") or [] if (key := f"{m}:{k}" if k else m) in rank]  # da un pacchetto importato
    added = {p: m for m, ps in (t.get("extra") or {}).items() for p in ps or []}
    for p in t.get("points") or [""]:
        s = (t.get("sources") or {}).get(p) or {}
        m = mats.get(s.get("material")) or mats.get(added.get(p))
        if not m and t.get("src") == "programma":  # scritta dallo studente: il materiale, se c'è, non ne è la fonte
            votes[PROGRAM] += 1
            continue
        m = m or mats.get(t.get("materialId"))
        if not m:
            continue
        if not of(m):
            votes[m["id"]] += 1
        elif s and s.get("material") == m["id"]:
            k = where(m).of(s.get("page"), s.get("quote") or "", bool(s.get("found")))
            (votes if s.get("found") else guess)[k and f"{m['id']}:{k}" or ""] += 1  # senza frase ritrovata la pagina è solo un indizio
        elif fixed:
            votes[fixed[0]] += 1
    votes.pop("", None)
    guess.pop("", None)
    votes = votes or guess
    if not votes:
        for f in (figs.get(x) for x in t.get("figures") or []):
            m = mats.get(f.get("materialId")) if f else None
            if m and (k := where(m).of(f.get("page"), "", False) if of(m) else None):
                votes[f"{m['id']}:{k}"] += 1
    for k in fixed[1:]:
        votes[k] += 0
    if not votes:
        return [UNKNOWN]
    last = len(rank)
    main = min(votes, key=lambda k: (-votes[k], rank.get(k, last)))
    return [main, *sorted((k for k in votes if k not in (main, PROGRAM)), key=lambda k: rank.get(k, last))]


def order(name: str) -> list:
    """Ordine naturale: «Lezione 2» prima di «Lezione 10», «Lez. 3» e «Sbobina 4» nella stessa fila, le date per data."""
    s = re.sub(r"(?<=\d)_(?=\d)", "-", str(name)[:200]).replace("_", " ")
    s = DATE_RE.sub(lambda m: f" {d[0]:%Y%m%d} " if (d := _day(m)) else m[0], s)
    s = re.sub(rf"(?i)(?<!\w)(?:{_KIND})\s*(?:del\s+)?(?=\d{{8}})", " ", HEAD_RE.sub(lambda m: f" {_number(m['n']) or m['n']} ", s))
    s = "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))
    return [int(x) if i % 2 else x.strip() for i, x in enumerate(re.split(r"(\d+)", re.sub(r"[\W_]+", " ", s).strip()))]


def _file_order(m: dict) -> tuple:
    """I file vanno in fila per numero (o data) della loro prima lezione: «Appunti» con le lezioni 13-15 viene dopo «Sbobine» con le 1-12.
    Due corsi che cominciano tutti e due da 1 restano uno dopo l'altro, per nome."""
    name = order(m.get("name") or "")
    first = next((o[:2] for x in of(m) if len(o := order(x["name"])) > 1 and not o[0]), name[:2])
    return first, name, m.get("at") or 0


def arrange(mats: list[dict], topics: list[dict], figs: dict, where) -> tuple[list[dict], dict]:
    """Le sezioni di una materia nell'ordine giusto e, per ogni scheda, le sue. where(materiale) restituisce il suo Where."""
    out = []
    for m in sorted(mats, key=_file_order):
        base = {"mat": m["id"], "file": m.get("name") or ""}
        out += [{"key": f"{m['id']}:{x['k']}", "name": x["name"], **base} for x in of(m)] or [{"key": m["id"], "name": base["file"], **base, "file": ""}]
    out += [{"key": k, "name": x, "mat": None, "file": ""} for k, x in ((UNKNOWN, "Lezione non riconosciuta"), (PROGRAM, "Dal programma"))]
    rank, by = {s["key"]: i for i, s in enumerate(out)}, {m["id"]: m for m in mats}
    return out, {t["id"]: place(t, by, figs, where, rank) for t in topics}


# ---------------------------------------------------------------- parti per l'analisi
MID_CUT = 0.25  # quanto pesa un taglio dentro una lezione, in richieste all'AI: al massimo una su quattro in più


def parts(size: list[tuple[int, int]], starts: set[int], first: tuple[int, int], most: tuple[int, int]) -> list[list[int]]:
    """Come dividere i pezzi di un materiale (caratteri, figure) in parti per l'AI: poche, e tagliate dove comincia una
    lezione quando non costa quasi niente. Le lezioni corte stanno insieme. first: limiti della prima parte, che è piccola."""
    n = len(size)
    best, cut = [0.0] + [float("inf")] * n, [0] * (n + 1)
    for j in range(1, n + 1):
        chars = figs = 0
        for i in range(j - 1, -1, -1):
            chars, figs = chars + size[i][0], figs + size[i][1]
            if i < j - 1 and (chars > most[0] or figs > most[1]):
                break
            if not i and j > 1 and (chars > first[0] or figs > first[1]):
                break
            cost = best[i] + 1 + (0 if not i or i in starts else MID_CUT)
            if cost < best[j] - 1e-9:
                best[j], cut[j] = cost, i
    out, j = [], n
    while j:
        out.append(list(range(cut[j], j)))
        j = cut[j]
    return out[::-1]
