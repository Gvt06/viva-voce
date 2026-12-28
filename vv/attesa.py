"""Le attese: rete, pause, lavori lunghi, lettura dei file. È il punto in cui il programma sul computer e il sito sono diversi.

Qui ogni attesa ferma il suo filo, e una funzione «async» arriva in fondo al primo colpo (run): come se non lo fosse.
Nel sito c'è un filo solo: queste funzioni le sostituisce sito/nucleo.py, e mentre una aspetta le altre richieste vanno avanti.
Perciò nel codice in comune: mai aspettare (await) con un lock preso; rete, pause e thread solo da qui.
Lo controlla tests/attesa_sospesa.py, che sul PC si comporta come il sito.
"""
from __future__ import annotations

import contextlib
import hashlib
import http.client
import http.server
import inspect
import io
import queue
import socketserver
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor


ASLEEP = 20  # secondi: se tra due passi ne passano così tanti, il computer o il telefono dormiva


class Cancelled(Exception):
    """Annullato mentre si aspettava."""


class Slept(OSError):
    """Il computer o il telefono si è addormentato durante l'attesa: la rete è persa, ma l'AI non c'entra. Si rifà la stessa richiesta."""


class LocalServer(http.server.ThreadingHTTPServer):
    """Un server di questo computer (127.0.0.1): il programma, il ritorno dall'accesso a ChatGPT, il sito di prova."""

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)  # non quello di HTTPServer: chiede alla rete come si chiama 127.0.0.1, e su certi Mac la risposta arriva dopo 36 secondi
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # la pagina si è chiusa a metà risposta: non è un guasto
            super().handle_error(request, client_address)


def run(coro):
    """Il risultato di una funzione «async», quando chi chiama non lo è."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    coro.close()
    raise RuntimeError("un'attesa vera in una funzione che non aspetta")


async def value(x):
    """x, o il suo risultato se è una funzione «async» partita: Claude e ChatGPT rispondono subito, le AI gratuite no."""
    return await x if inspect.isawaitable(x) else x


async def wait(secs: float, cancel: threading.Event | None = None) -> None:
    if (cancel or threading.Event()).wait(secs):
        raise Cancelled


async def open(req: urllib.request.Request, timeout: float):
    return urllib.request.urlopen(req, timeout=timeout)


async def read(res) -> bytes:
    with res:
        return res.read()


class Lines:
    """Le righe di una risposta che arriva poco per volta, non oltre l'ora until(): poi TimeoutError. La rete si legge in un filo a parte, perché
    chi ragiona a lungo manda di continuo righe vuote o commenti, e il tempo massimo del collegamento ricomincerebbe ogni volta da capo."""

    def __init__(self, res, cancel: threading.Event | None, until):
        self.cancel, self.until = cancel, until
        self.box: queue.Queue = queue.Queue()
        self.gone = threading.Event()
        threading.Thread(target=self._read, args=(res,), daemon=True).start()

    def _read(self, res) -> None:
        try:
            for raw in res:
                self.box.put(raw)
                if self.gone.is_set():
                    break
            self.box.put(None)
        except (OSError, http.client.HTTPException, ValueError) as e:
            self.box.put(e)
        finally:
            with contextlib.suppress(OSError):
                res.close()

    async def _get(self) -> bytes | None:
        got = self.box.get(timeout=0.2)
        if isinstance(got, Exception):
            raise got
        return got

    async def next(self) -> bytes | None:
        """La prossima riga; None alla fine."""
        while True:
            if self.cancel and self.cancel.is_set():
                raise Cancelled
            if time.time() > self.until():
                raise TimeoutError
            before = time.time()
            try:
                got = await self._get()
            except (queue.Empty, OSError, http.client.HTTPException, ValueError) as e:
                if time.time() - before > ASLEEP:
                    raise Slept from None
                if isinstance(e, queue.Empty):
                    continue
                raise
            return got

    def close(self) -> None:
        self.gone.set()


async def together(coros: list) -> list:
    """Insieme: una lenta non fa aspettare le altre."""
    with ThreadPoolExecutor(len(coros)) as pool:
        return list(pool.map(run, coros))


def start(coro) -> None:
    """Un lavoro lungo, che va avanti da solo."""
    threading.Thread(target=run, args=(coro,), daemon=True).start()


async def digest(data: bytes) -> str:
    """L'impronta di un file. Nel sito data è il file scelto dallo studente, che non passa dalla memoria del programma."""
    return hashlib.sha1(data).hexdigest()


def seekable(data: bytes):
    """Un file scelto dallo studente, da leggere avanti e indietro. Nel sito si legge dal disco, a pezzi."""
    return io.BytesIO(data)


async def reader(fn, *args):
    """Una lettura di PDF, immagini o Word (vv/ingest.py, vv/domande.py). Nel sito la fa un aiutante a parte, che poi si spegne:
    PyMuPDF occupa molta memoria e sul telefono non deve restare acceso durante l'esame."""
    return fn(*args)


async def figures(paths: list, use):
    """use() con i grafici a portata di mano: nel sito stanno nell'archivio del browser e si prendono solo quando servono."""
    return await value(use())
