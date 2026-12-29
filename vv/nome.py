"""Il nome mostrato allo studente, in un punto solo: cambia NOME e cambia dappertutto (interfaccia, messaggi, installatori, Release, sito).
E chi lo gestisce, per le pagine legali (sito/ingresso/privacy e condizioni): `python vv/nome.py` dice che cosa manca per pubblicarle.

Non cambiano MAI con il nome, perché servono a ritrovare materie e progressi di chi ha già il programma: la cartella dei dati `~/VivaVoce`
(vv/store.py), il formato e l'estensione `.vivavoce` dei pacchetti, `VivaVoce.exe`, l'AppId in packaging/windows/VivaVoce.iss e il
bundle_identifier in packaging/vivavoce.spec. Lo controlla tests/test_nome.py.
"""
from html import escape

NOME = "Viva voce"
TITOLARE = "Gaetano Vassallo Todaro"
CONTATTO = ""  # l'indirizzo e-mail
FORNITORE_MAIL = ""  # chi gestisce quella casella di posta
DATA_LEGALE = ""  # da quando vale questa versione delle pagine, per esempio «10 gennaio 2027»
VERSIONE_LEGALE = 1  # sale quando in Privacy o Condizioni cambia qualcosa di importante: l'app lo dice una volta a chi la usa già


def missing() -> list[str]:
    """Quello che manca perché le pagine legali si possano pubblicare."""
    return [k for k in ("TITOLARE", "CONTATTO", "FORNITORE_MAIL", "DATA_LEGALE") if not globals()[k].strip()]


def fill(page: str) -> str:
    """Una pagina con il nome e chi la gestisce al posto dei segnaposto. Quello che non c'è ancora si legge «da completare», senza link."""
    if not CONTATTO:
        page = page.replace('<a href="mailto:__VV_CONTATTO__">__VV_CONTATTO__</a>', "__VV_CONTATTO__")
    for k, v in {"NAME": NOME, "TITOLARE": TITOLARE, "CONTATTO": CONTATTO, "FORNITORE_MAIL": FORNITORE_MAIL, "DATA": DATA_LEGALE, "VERSIONE": str(VERSIONE_LEGALE)}.items():
        page = page.replace(f"__VV_{k}__", escape(v or "da completare"))
    return page


if __name__ == "__main__" and missing():
    raise SystemExit("Le pagine legali non sono complete. In vv/nome.py manca: " + ", ".join(missing()))
