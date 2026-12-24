"""Voci naturali di Microsoft Edge (Isabella, Diego, Elsa, Giuseppe): niente chiavi, niente account, niente da scaricare.

Edge le offre a ogni pagina web con speechSynthesis, la funzione standard dei browser. L'interfaccia di Viva voce sta in
Chrome, perché la dettatura di Edge in Italia non trascrive: qui si apre un secondo Edge, senza finestre e con un profilo suo,
su una pagina di Viva voce (/edge-voce) che legge le frasi e dice quando cominciano e quando finiscono.
Il testo del docente passa dai server di Microsoft, come con «Leggi ad alta voce». Se Edge manca o non risponde si passa
alla voce successiva. Provato su un PC Windows 11 il 24 dicembre 2026: si sente, nessuna finestra, prima frase dopo un secondo.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

from .ai import IS_WIN, NO_WINDOW, AIError
from .store import app_dir

VOICES = ("isabella", "diego", "elsa", "giuseppe")
MAX_PARTS, MAX_TEXT = 400, 600
START_S = 12   # quanto aspetto che Edge si apra e trovi le voci
FIRST_S = 8    # quanto aspetto che cominci una frase
IDLE_S = 240   # dopo questo silenzio Edge si chiude: niente processi in giro
POLL_S = 20    # ogni quanto la pagina torna a chiedere, se non c'è niente da leggere
DOWN = "La voce naturale di Edge non risponde."
# Le stesse opzioni della prova sul PC vero: altre (per esempio quelle che spengono le estensioni) possono togliere le voci.
FLAGS = ("--headless=new", "--no-first-run", "--no-default-browser-check", "--autoplay-policy=no-user-gesture-required",
         "--window-size=420,300", "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
         "--disable-backgrounding-occluded-windows")
if sys.platform == "darwin":  # niente finestre di macOS: Portachiavi e «dispositivi sulla rete locale»
    FLAGS += ("--use-mock-keychain", "--disable-features=MediaRouter,DialMediaRouteProvider")
MAC_DIR, MAC_APP = "edge.noindex", "Microsoft Edge.app"  # la copia preparata da vv/edge_mac.py


def find() -> list[str] | None:
    """Il comando di Edge, oppure None. VIVAVOCE_EDGE (collaudi): «no» lo spegne, una lista JSON lo sostituisce."""
    v = os.environ.get("VIVAVOCE_EDGE")
    if v:
        return None if v == "no" else json.loads(v)
    cands: list[str] = []
    if IS_WIN:
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe") as k:
                    cands.append(str(winreg.QueryValue(k, None) or "").strip('"'))
            except OSError:
                pass
        cands += [str(Path(b) / r"Microsoft\Edge\Application\msedge.exe")
                  for b in map(os.environ.get, ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")) if b]
    elif sys.platform == "darwin":
        cands = [str(b / MAC_APP / "Contents/MacOS/Microsoft Edge")
                 for b in (Path("/Applications"), Path.home() / "Applications", app_dir() / MAC_DIR)]
    else:
        cands = [shutil.which("microsoft-edge") or shutil.which("microsoft-edge-stable") or ""]
    exe = next((c for c in cands if c and Path(c).is_file()), None)
    return [exe] if exe else None


class EdgeVoice:
    def __init__(self, root: Path):
        self.root = root
        self.key = secrets.token_urlsafe(24)  # la pagina nascosta ha una chiave sua: non vede i dati dello studente
        self.port = 0
        self.proc: subprocess.Popen | None = None
        self.mine = False               # il processo avviato è proprio quello della pagina (non l'ha passata a un altro Edge)
        self.cond = threading.Condition()
        self.starting = threading.Lock()
        self.ready, self.names, self.why = False, [], ""
        self.seen = self.used = self.retry_at = 0.0
        self.cmd: dict = {"n": 0}       # l'ultimo comando per la pagina; n cresce sempre
        self.events: list[dict] = []    # quello che la pagina ha risposto al comando in corso
        self.current = self.hushed = 0  # numero della lettura in corso; quelle fino a hushed sono state fermate

    # ---------------------------------------------------------------- avvio e chiusura
    def status(self) -> dict:
        return {"ok": bool(find()), "why": self.why}

    def _dead(self) -> bool:
        return self.mine and (not self.proc or self.proc.poll() is not None)

    def _alive(self) -> bool:
        return self.ready and not self._dead() and time.time() - self.seen < POLL_S + 10

    def warm(self) -> None:
        """Apre Edge prima che serva (all'inizio dell'interrogazione), senza far aspettare nessuno."""
        if find() and time.time() >= self.retry_at:
            threading.Thread(target=self._warm, daemon=True).start()

    def _warm(self) -> None:
        try:
            self.ensure()
        except AIError:
            pass

    def ensure(self) -> None:
        with self.starting:
            self.used = time.time()
            if self._alive():
                return
            exe = find()
            if not exe:
                raise AIError("edge_off", "Microsoft Edge non è installato su questo computer.")
            self._kill()
            with self.cond:
                self.ready, self.why, self.mine = False, "", False
                self._send()  # un comando vuoto: la pagina nuova non rilegge l'ultima frase
            url = f"http://127.0.0.1:{self.port}/edge-voce?k={quote(self.key)}"
            try:
                self.proc = subprocess.Popen([*exe, f"--app={url}", f"--user-data-dir={self.root / 'edge-voce'}", *FLAGS],
                                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                             creationflags=NO_WINDOW, start_new_session=not IS_WIN)
            except OSError as e:
                self.why = f"{DOWN} ({e.strerror or e})"
            else:
                with self.cond:
                    self.cond.wait_for(lambda: self.ready or self.why, START_S)
            if not self.ready:
                why, self.why = self.why or DOWN, self.why or DOWN
                self.retry_at = time.time() + 60
                self.stop()
                raise AIError("edge_down", why)
            self.mine, self.used = self.proc.poll() is None, time.time()
            threading.Thread(target=self._idle, args=(self.proc,), daemon=True).start()

    def _idle(self, proc) -> None:
        while self.proc is proc:
            time.sleep(2)
            if time.time() - self.used > IDLE_S and self.proc is proc:
                self.stop()

    def _kill(self) -> None:
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            for end in (p.terminate, p.kill):
                try:
                    end()
                    p.wait(3)
                    return
                except (OSError, subprocess.TimeoutExpired):
                    pass

    def stop(self) -> None:
        """Chiude Edge. La pagina si chiude anche da sola se il programma sparisce."""
        if self.ready:
            self._send(cmd="chiudi")
        self.ready = False
        self._kill()

    # ---------------------------------------------------------------- pagina nascosta
    def next(self, n: int) -> dict:
        """Il prossimo comando dopo il numero n; vuoto se per un po' non ce n'è."""
        with self.cond:
            self.seen = time.time()
            self.cond.wait_for(lambda: self.cmd["n"] > n, POLL_S)
            self.seen = time.time()
            return self.cmd if self.cmd["n"] > n else {}

    def event(self, d: dict) -> None:
        with self.cond:
            self.seen = time.time()
            if d.get("ev") == "pronta":
                self.names = [str(x)[:120] for x in d.get("voci") or []][:40]
                self.ready = bool(self.names)
                self.why = "" if self.ready else "Le voci naturali di Edge non ci sono: serve internet."
            elif d.get("n") == self.cmd["n"] and d.get("ev") in ("inizio", "fine", "errore"):
                self.events.append(d)
            self.cond.notify_all()

    def _send(self, **cmd) -> int:
        with self.cond:
            self.cmd = {"n": self.cmd["n"] + 1, **cmd}
            self.events = []
            self.cond.notify_all()
            return self.cmd["n"]

    # ---------------------------------------------------------------- lettura
    def say(self, parts: list, voice: str, rate: float, seq: int):
        """Legge le frasi e restituisce via via {"ev": "inizio"|"fine", "i": frase}. Finisce prima se viene fermata.
        AIError: edge_off (non c'è), edge_down (non risponde)."""
        todo = [(k, t) for k, p in enumerate(parts[:MAX_PARTS]) if (t := " ".join(str(p).split())[:MAX_TEXT])]
        rate = min(1.5, max(0.7, float(rate or 1)))
        if voice not in VOICES or not todo:
            raise ValueError("Testo o voce non validi.")
        self.ensure()
        with self.cond:
            if seq <= self.hushed:  # fermata mentre Edge si apriva
                return
            self.current = seq
            n = self._send(cmd="leggi", parti=[t for _, t in todo], voce=voice, ritmo=rate)
        got = i = 0
        reading = False
        try:
            while i < len(todo):
                end = time.time() + (5 + len(todo[i][1]) / (7 * rate) if reading else FIRST_S)
                with self.cond:
                    while len(self.events) <= got and self.cmd["n"] == n and time.time() < end and not self._dead():
                        self.cond.wait(0.5)
                    if self.cmd["n"] != n:  # fermata, o sostituita da un'altra lettura
                        return
                    new, got = self.events[got:], len(self.events)
                self.used = time.time()
                if not new or any(e["ev"] == "errore" for e in new):
                    self.ready = False  # la prossima volta Edge riparte da capo
                    raise AIError("edge_down", DOWN)
                for e in new:
                    k, reading = min(len(todo) - 1, max(0, int(e.get("i") or 0))), e["ev"] == "inizio"
                    if not reading:
                        i = max(i, k + 1)
                    yield {"ev": e["ev"], "i": todo[k][0]}
        finally:
            if i < len(todo) and self.cmd["n"] == n:  # chi ascoltava se n'è andato, o Edge non risponde
                self._send(cmd="ferma")

    def hush(self, seq: int) -> None:
        """Ferma le letture fino al numero seq; una più nuova continua."""
        with self.cond:
            self.hushed = max(self.hushed, seq)
            if self.cmd.get("cmd") == "leggi" and self.current <= seq:
                self._send(cmd="ferma")
