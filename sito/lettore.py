"""La lettura dei file nel browser (lettore.js). Un PDF si legge a pezzi e ogni pezzo si salva subito: se il telefono chiude la pagina, o la
memoria finisce, si riprende da lì."""
from __future__ import annotations

import pickle
import sys
import time
from pathlib import Path

import pymupdf
import sito
from pyodide.ffi import JsException, to_js

from vv import domande, ingest  # noqa: F401  (domande.read_file si chiama per nome)

FILE = Path("/in/file")
EVERY = 4                  # secondi tra un salvataggio e l'altro
MEMORY = 500 * 1024 ** 2   # oltre si riparte con un aiutante pulito: la memoria presa non si restituisce


async def go(key: str, job):
    """Il risultato, o l'errore da spiegare allo studente. Niente se c'è ancora da leggere: continua un altro aiutante."""
    module, name, args = pickle.loads(job.to_bytes())  # noqa: S301 - lo ha appena scritto nucleo.py
    try:
        if name == "read_any" and (args[0].lower().endswith(".pdf") or FILE.open("rb").read(5) == b"%PDF-"):
            out = await _pdf(key, args[2], args[3])
            if out is None:
                return None
        else:
            out = getattr(sys.modules[module], name)(*[FILE.read_bytes() if a is None else a for a in args])
    except (MemoryError, JsException):  # JsException: lo spazio è finito mentre si mettevano da parte le pagine lette
        raise
    except ValueError as e:
        out = ValueError(str(e))
    except Exception as e:  # del tipo che c'è solo qui (PyMuPDF): di là non si potrebbe leggere
        out = RuntimeError(f"{type(e).__name__}: {e}")
    figs = [p for p in Path("/dati/figure").glob("*") if p.is_file()]
    if figs:
        await sito.salva(to_js(_rows(figs)))
    return to_js([pickle.dumps(out), [[str(p), p.read_bytes()] for p in (getattr(out, "images", None) or [])]])


async def _pdf(key: str, folder: Path, prefix: str):
    doc, ex = ingest.open_pdf(FILE, folder)
    if old := await sito.letto():
        ex = pickle.loads(old.to_bytes())  # noqa: S301 - scritto qui sotto
    last = time.time()
    while len(ex.pages) < doc.page_count:
        ingest.read_page(doc, ex, folder, prefix)
        if time.time() - last < EVERY or len(ex.pages) == doc.page_count:
            continue
        figs = list(folder.iterdir())
        await sito.salva(to_js([["arrivi", key + "/letto", pickle.dumps(ex)], ["arrivi", key + "/pagina", [len(ex.pages)]], *_rows(figs)]))
        for p in figs:
            p.unlink()
        pymupdf.TOOLS.store_shrink(100)
        sito.pagina(len(ex.pages), doc.page_count)
        if sito.memoria() > MEMORY:
            return None
        last = time.time()
    return ex


def _rows(figs: list) -> list:
    return [["figure", p.name, p.read_bytes()] for p in figs]
