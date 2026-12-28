"""Sul PC, ma come nel sito: un filo solo, e ogni attesa lascia lavorare gli altri. Prende il posto di vv/attesa.py quando un collaudo
si lancia con «--sospesa» (tests/isola.py). Rete, pause e thread usati fuori da vv/attesa.py bloccherebbero il sito: qui sono un errore."""
import asyncio
import queue
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import vv.attesa as vera

Cancelled, Slept, LocalServer, value, digest = vera.Cancelled, vera.Slept, vera.LocalServer, vera.value, vera.digest
LOOP, POOL = asyncio.new_event_loop(), ThreadPoolExecutor(40)
MAIN = threading.Thread(target=LOOP.run_forever, daemon=True)
MAIN.start()
BLOCCHI = []  # chi ha provato a fermare il filo
LAVORI = []  # le funzioni passate dal filo unico


def _vietato(nome, vero):
    def fn(*a, **k):
        if threading.current_thread() is MAIN and not sys._getframe(1).f_code.co_filename.endswith(("thread.py", "threading.py")):  # i fili di POOL sono di questo file
            import traceback
            dove = [f"{f.filename.replace(chr(92), '/').rsplit('/', 1)[-1]}:{f.lineno}" for f in traceback.extract_stack()[-6:-1]]
            BLOCCHI.append(f"{nome} da {' < '.join(reversed(dove))}")
            raise AssertionError(f"il sito resterebbe fermo: {BLOCCHI[-1]}")
        return vero(*a, **k)
    return fn


time.sleep = _vietato("sleep", time.sleep)
urllib.request.urlopen = _vietato("rete", urllib.request.urlopen)
threading.Thread.start = _vietato("thread", threading.Thread.start)
threading.Event.wait = _vietato("attesa", threading.Event.wait)


def run(coro):
    if threading.current_thread() is MAIN:
        return vera.run(coro)  # dentro il filo unico non si può aspettare: se serve, è un errore
    LAVORI.append(coro.__qualname__)
    return asyncio.run_coroutine_threadsafe(coro, LOOP).result()


async def _fuori(fn, *a):
    return await LOOP.run_in_executor(POOL, fn, *a)


async def wait(secs, cancel=None):
    end = time.time() + secs
    while True:
        if cancel and cancel.is_set():
            raise Cancelled
        if (left := end - time.time()) <= 0:
            return
        await asyncio.sleep(min(left, 0.02))


async def open(req, timeout):
    return await _fuori(lambda: urllib.request.urlopen(req, timeout=timeout))


async def read(res):
    return await _fuori(lambda: vera.run(vera.read(res)))


class Lines(vera.Lines):
    def __init__(self, res, cancel, until):
        self.cancel, self.until, self.box, self.gone = cancel, until, queue.Queue(), threading.Event()
        POOL.submit(self._read, res)

    async def _get(self):
        for _ in range(10):
            if not self.box.empty():
                return self.box.get_nowait()
            await asyncio.sleep(0.02)
        raise queue.Empty


async def together(coros):
    return await asyncio.gather(*coros)


def start(coro):
    LAVORI.append(coro.__qualname__)
    asyncio.run_coroutine_threadsafe(coro, LOOP)


async def reader(fn, *args):
    return await _fuori(fn, *args)


async def figures(paths, use):
    await asyncio.sleep(0)
    return await value(use())
