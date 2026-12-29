"""Voce offline del docente (1.4.0): Kokoro v1.0 (if_sara, im_nicola) con la libreria C di sherpa-onnx 1.13.8.

Si scarica una volta sola in <home>/voce (circa 395 MB): download ripreso dopo un'interruzione, SHA256 controllato.
Gli indirizzi sono solo di quelli che non cambiano contenuto: una versione, una revisione o un'impronta (tests/test_voce.py).
La sintesi gira in un processo a parte (`--voce-worker`) che tiene il modello caricato: se la libreria nativa
si blocca, Viva voce resta in piedi e la pagina torna alla voce del browser.
Il testo passa come UTF-8 su stdin: il programma a riga di comando di sherpa-onnx su Windows perde le lettere accentate.
Versione fissa: dalla 2.x sherpa-onnx ha tolto espeak-ng e Kokoro non legge più l'italiano.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import tarfile
import threading
import time
import zipfile
from pathlib import Path

from .ai import IS_WIN, NO_WINDOW, AIError, _test_base

TEST_BASE = _test_base("VIVAVOCE_VOCE_BASE", "")  # nei collaudi ogni file arriva da un server finto
GH = "https://github.com/k2-fsa/sherpa-onnx/releases/download/v1.13.8/"
HF = "https://huggingface.co/csukuangfj/kokoro-multi-lang-v1_0/resolve/8da34122463e59320677a45b8b86ff182ba07c82/"
ENGINES = {  # (sistema, processore): archivio, sha256 (uguale al digest di GitHub), byte, libreria C
    ("win32", "x64"): (GH + "sherpa-onnx-v1.13.8-win-x64-shared-MT-Release.tar.bz2",
                       "6dffdc715a4465b989446a6105265d2cb345e7101591a17d35534b6758f6e8df", 24805859, "sherpa-onnx-c-api.dll"),
    ("darwin", "arm64"): (GH + "sherpa-onnx-v1.13.8-osx-arm64-shared.tar.bz2",
                          "b10e5c7e2c30ea03de9c442655d14860d9edc475c6251d58a8f5f06e913a1d56", 20314448, "libsherpa-onnx-c-api.dylib"),
    ("darwin", "x64"): (GH + "sherpa-onnx-v1.13.8-osx-x64-shared.tar.bz2",
                        "54aad64acee9d2d596535a6080d6f22602a720af5460e1d50461b1e1b06bee40", 22846038, "libsherpa-onnx-c-api.dylib"),
}
# fp32: su un portatile dual-core è il doppio più veloce dell'int8 (0,7 contro 1,5 volte il parlato)
MODEL = {  # file: da dove, sha256, byte
    "model.onnx": (HF + "model.onnx", "b40f62b166ac8164b0627ef48a0b358eda0985e272fb03ef5252e7206305da11", 325560556),
    "voices.bin": (HF + "voices.bin", "1c5a5b983d3d50d8586d437a51f3faa2da7919ce76a013c081e65671a3447c29", 28200960),
    "tokens.txt": (HF + "tokens.txt", "6ebb6bb288f20f3ae8d004d3c2ca27697da27c037d75e81a60e2a6a663f95425", 687),
    # la pronuncia sono 355 file piccoli: gli stessi stanno, in uno zip solo, in un pacchetto di PyPI (da lì si prende solo la cartella)
    "espeak-ng-data": ("https://files.pythonhosted.org/packages/38/23/64a9fae86b5aedd3a3b0aab942f41237aebe74e2d28e3364880d1bfa7e47/"
                       "piper_phonemize-1.1.0-cp311-cp311-macosx_10_14_x86_64.whl",
                       "d4b9265213ab53275d52318c18226c30c1cde5ab6d829f73c6ae6b8deb49e612", 16031645),
}
VOICES = {"sara": 35, "nicola": 36}
TEST = "Buongiorno, cominciamo. Mi parli del ciclo cardiaco e di che cosa succede alla pressione durante la sistole."
MAX_TEXT = 600


def platform_key() -> tuple[str, str]:
    m = platform.machine().lower()
    return sys.platform, {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(m, m)


def wav_float(samples: bytes, rate: int) -> bytes:
    """WAV a 32 bit in virgola mobile, mono: i campioni di sherpa-onnx così come sono."""
    n = len(samples)
    return (b"RIFF" + struct.pack("<I", 36 + n) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 3, 1, rate, rate * 4, 4, 32)
            + b"data" + struct.pack("<I", n) + samples)


def safe_parts(name: str) -> list[str] | None:
    """Percorso dentro l'archivio senza la cartella iniziale; None se esce dalla cartella o è assoluto."""
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")]
    if len(parts) < 2 or any(p == ".." or ":" in p for p in parts) or name.startswith("/"):
        return None
    return parts[1:]


def download(url: str, dest: Path, size: int, sha: str, job: dict, before: int) -> None:
    """Scarica con curl: riprende da dove era arrivato, si può annullare, controlla byte e SHA256."""
    curl = shutil.which("curl")
    if not curl:
        raise AIError("voce_rete", "Manca curl, che serve per scaricare la voce: aggiorna Windows o macOS.")
    if TEST_BASE:
        url = f"{TEST_BASE}/{url.rsplit('/', 1)[-1]}"
    stuck = 0
    while stuck < 5:  # GitHub interrompe spesso i download lunghi: si riprende da dove si era arrivati
        have = dest.stat().st_size if dest.exists() else 0
        if have >= size:
            break
        https = [] if url.startswith("http://127.0.0.1") else ["--proto", "=https", "--proto-redir", "=https"]  # http solo per i collaudi
        p = subprocess.Popen([curl, *https, "-fsSL", "--connect-timeout", "20", "--speed-limit", "1000", "--speed-time", "30", "-C", "-", "-o", str(dest), url],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        while p.poll() is None:
            if job["cancel"].is_set():
                p.kill()
                raise AIError("cancelled", "Download della voce annullato: riprende da qui la prossima volta.")
            job["i"] = before + (dest.stat().st_size if dest.exists() else 0)
            time.sleep(0.5)
        if (dest.stat().st_size if dest.exists() else 0) == have:
            stuck += 1  # nessun progresso: rete assente o server fermo
            time.sleep(3)
        else:
            stuck = 0
    if not dest.exists() or dest.stat().st_size < size:  # il pezzo già scaricato resta: si riparte da lì
        raise AIError("voce_rete", "Non riesco a scaricare la voce: controlla la connessione e riprova. Riprende da dove si è fermata.")
    h = hashlib.sha256()
    with open(dest, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    if dest.stat().st_size != size or h.hexdigest() != sha:
        dest.unlink(missing_ok=True)
        raise AIError("voce_rete", "Il file della voce scaricato è danneggiato: riprova a scaricarlo.")


class Voce:
    def __init__(self, root: Path):
        self.dir = root / "voce"
        self.engine = ENGINES.get(platform_key())
        self.lock = threading.Lock()   # una sintesi alla volta: il processo della voce è uno solo
        self.start_lock = threading.Lock()
        self.newest = 0  # turno più recente chiesto dalla pagina: le frasi di turni vecchi si saltano
        self.proc: subprocess.Popen | None = None
        self.worker_cmd = os.environ.get("VIVAVOCE_VOCE_WORKER")  # collaudi: un motore finto

    # ------------------------------------------------------------ stato
    def info(self) -> dict:
        try:
            return json.loads((self.dir / "pronta.json").read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def status(self) -> dict:
        i = self.info()
        return {"supported": bool(self.engine or self.worker_cmd), "ready": bool(i.get("ok")), "rtf": i.get("rtf"),
                "mb": round((sum(size for *_, size in MODEL.values()) + (self.engine[2] if self.engine else 0)) / 1e6)}

    # ------------------------------------------------------------ installazione
    def _extract(self, archive: Path, where, dest: Path) -> None:
        """Estrae da un .tar.bz2 o da uno zip i file per cui where(percorso) dà dove metterli dentro dest; gli altri si saltano."""
        zipped = zipfile.is_zipfile(archive)
        with zipfile.ZipFile(archive) if zipped else tarfile.open(archive, "r:bz2") as a:
            for m in a.infolist() if zipped else a:
                parts = safe_parts(m.filename if zipped else m.name)
                rel = where(parts) if parts and not (m.is_dir() if zipped else not m.isfile()) else None
                if not rel:
                    continue
                out = dest.joinpath(*rel)
                out.parent.mkdir(parents=True, exist_ok=True)
                with a.open(m) if zipped else a.extractfile(m) as src, open(out, "wb") as f:
                    shutil.copyfileobj(src, f)
                if not zipped and m.mode & 0o100:
                    out.chmod(0o755)

    def install(self, job: dict) -> dict:
        if not self.engine:
            raise AIError("voce_sistema", "La voce offline non è disponibile su questo sistema: resta la voce del browser.")
        self.stop()
        (self.dir / "pronta.json").unlink(missing_ok=True)
        dl = self.dir / "scarico"
        dl.mkdir(parents=True, exist_ok=True)
        *engine, lib = self.engine
        files = {"motore.tar.bz2": engine, **MODEL}
        job["n"], done = sum(size for *_, size in files.values()), 0
        for name, (url, sha, size) in files.items():
            download(url, dl / name, size, sha, job, done)
            done += size
        job["message"] = "Preparo la voce del docente…"
        for d in ("motore", "kokoro"):
            shutil.rmtree(self.dir / d, ignore_errors=True)
        self._extract(dl / "motore.tar.bz2", lambda p: p[1:] if len(p) == 2 and p[0] == "lib" and p[1].endswith((".dll", ".dylib")) else None,
                      self.dir / "motore")
        self._extract(dl / "espeak-ng-data", lambda p: p if p[0] == "espeak-ng-data" else None, self.dir / "kokoro")
        for f in MODEL:
            if f != "espeak-ng-data":
                os.replace(dl / f, self.dir / "kokoro" / f)
        if not (self.dir / "motore" / lib).exists() or not (self.dir / "kokoro" / "espeak-ng-data" / "it_dict").exists():
            raise AIError("voce_rete", "L'archivio della voce non contiene i file attesi.")
        job["message"] = "Provo la voce…"
        self.finish()
        shutil.rmtree(dl, ignore_errors=True)
        return self.status()

    def finish(self) -> None:
        """Prima frase di prova: carica il modello e misura la velocità di questo computer."""
        self.say("Bene.", "sara", ready=True)  # carica il modello: il tempo di caricamento non conta nella misura
        t = time.time()
        wav = self.say(TEST, "sara", ready=True)
        rtf = (time.time() - t) / max(0.1, (len(wav) - 44) / 4 / 24000)
        (self.dir / "pronta.json").write_text(json.dumps({"ok": True, "rtf": round(rtf, 2), "at": time.time()}), "utf-8")

    # ------------------------------------------------------------ sintesi
    def _cmd(self) -> list[str]:
        if self.worker_cmd:
            return json.loads(self.worker_cmd)
        lib = self.engine[3] if self.engine else ""
        me = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).resolve().parent.parent / "vivavoce.py")]
        return [*me, "--voce-worker", str(self.dir), lib, str(max(1, min(4, (os.cpu_count() or 2) // 2)))]

    def stop(self) -> None:
        if self.proc:
            try:
                self.proc.kill()
                self.proc.wait(5)  # su Windows la DLL resta occupata finché il processo non è finito
            except (OSError, subprocess.TimeoutExpired):
                pass
            self.proc = None

    def _ask(self, req: dict, timeout: float) -> bytes:
        if not self.proc or self.proc.poll() is not None:
            self.proc = subprocess.Popen(self._cmd(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         creationflags=NO_WINDOW)
        p = self.proc
        p.stdin.write(json.dumps(req).encode("utf-8") + b"\n")
        p.stdin.flush()
        out: dict = {}

        def read():
            head = json.loads(p.stdout.readline() or b"null")
            out["head"] = head
            if isinstance(head, dict) and head.get("ok"):
                out["data"] = p.stdout.read(int(head.get("n") or 0))
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        reader.join(timeout)
        if reader.is_alive():
            self.stop()  # bloccato: lo fermo, la richiesta dopo ne avvia un altro
            raise TimeoutError
        head = out.get("head")
        if not isinstance(head, dict):
            raise EOFError
        if not head.get("ok"):
            raise AIError("voce_errore", str(head.get("error") or "Errore della voce."))
        data = out.get("data", b"")
        if len(data) != int(head.get("n") or 0):
            raise EOFError  # processo caduto a metà risposta
        return data

    def say(self, text: str, voice: str, ready: bool = False, turn: int = 0) -> bytes:
        sid = VOICES.get(voice)
        text = " ".join(str(text).split())[:MAX_TEXT]
        if sid is None or not text:
            raise ValueError("Testo o voce non validi.")
        if not (ready or self.status()["ready"]):
            raise AIError("voce_assente", "La voce del docente non è ancora scaricata.")
        self.newest = max(self.newest, turn)
        with self.lock:
            if turn and turn < self.newest:  # la pagina ha già smesso di leggere quel testo
                raise AIError("voce_superata", "Frase non più necessaria.")
            for attempt in (1, 2):
                try:
                    return self._ask({"text": text, "sid": sid}, 120)
                except (OSError, EOFError, TimeoutError, ValueError):
                    self.stop()
                    if attempt == 2:
                        raise AIError("voce_errore", "La voce del docente non risponde: uso quella del browser.")
        raise AssertionError  # pragma: no cover


# ---------------------------------------------------------------- processo della voce (ctypes, solo stdlib)
def _load(base: Path, lib_name: str, threads: int):
    import ctypes as C
    P, F, I = C.c_char_p, C.c_float, C.c_int32

    def S(name, *f):
        return type(name, (C.Structure,), {"_fields_": list(f)})
    # copia esatta di sherpa-onnx/c-api/c-api.h alla v1.13.8: con un'altra versione la struttura cambia
    Vits = S("Vits", ("model", P), ("lexicon", P), ("tokens", P), ("data_dir", P), ("noise_scale", F), ("noise_scale_w", F),
             ("length_scale", F), ("dict_dir", P))
    Matcha = S("Matcha", ("acoustic_model", P), ("vocoder", P), ("lexicon", P), ("tokens", P), ("data_dir", P), ("noise_scale", F),
               ("length_scale", F), ("dict_dir", P))
    Kokoro = S("Kokoro", ("model", P), ("voices", P), ("tokens", P), ("data_dir", P), ("length_scale", F), ("dict_dir", P),
               ("lexicon", P), ("lang", P))
    Kitten = S("Kitten", ("model", P), ("voices", P), ("tokens", P), ("data_dir", P), ("length_scale", F))
    Zip = S("Zip", ("tokens", P), ("encoder", P), ("decoder", P), ("vocoder", P), ("data_dir", P), ("lexicon", P), ("feat_scale", F),
            ("t_shift", F), ("target_rms", F), ("guidance_scale", F))
    Pocket = S("Pocket", ("lm_flow", P), ("lm_main", P), ("encoder", P), ("decoder", P), ("text_conditioner", P), ("vocab_json", P),
               ("token_scores_json", P), ("voice_embedding_cache_capacity", I))
    Super = S("Super", ("duration_predictor", P), ("text_encoder", P), ("vector_estimator", P), ("vocoder", P), ("tts_json", P),
              ("unicode_indexer", P), ("voice_style", P))
    Model = S("Model", ("vits", Vits), ("num_threads", I), ("debug", I), ("provider", P), ("matcha", Matcha), ("kokoro", Kokoro),
              ("kitten", Kitten), ("zipvoice", Zip), ("pocket", Pocket), ("supertonic", Super))
    Cfg = S("Cfg", ("model", Model), ("rule_fsts", P), ("max_num_sentences", I), ("rule_fars", P), ("silence_scale", F))
    Audio = S("Audio", ("samples", C.POINTER(F)), ("n", I), ("sample_rate", I))
    eng = base / "motore"
    if IS_WIN:
        os.add_dll_directory(str(eng))
    else:  # onnxruntime prima, così la libreria di sherpa-onnx la trova già caricata
        C.CDLL(str(eng / "libonnxruntime.dylib"), mode=C.RTLD_GLOBAL)
    lib = C.CDLL(str(eng / lib_name))
    lib.SherpaOnnxCreateOfflineTts.restype = C.c_void_p
    lib.SherpaOnnxCreateOfflineTts.argtypes = [C.POINTER(Cfg)]
    lib.SherpaOnnxOfflineTtsGenerate.restype = C.POINTER(Audio)
    lib.SherpaOnnxOfflineTtsGenerate.argtypes = [C.c_void_p, P, I, F]
    lib.SherpaOnnxDestroyOfflineTtsGeneratedAudio.argtypes = [C.POINTER(Audio)]
    k = base / "kokoro"
    c = Cfg()
    c.model.num_threads, c.model.provider, c.max_num_sentences, c.silence_scale = threads, b"cpu", 1, 0.2
    c.model.kokoro = Kokoro(str(k / "model.onnx").encode(), str(k / "voices.bin").encode(), str(k / "tokens.txt").encode(),
                            str(k / "espeak-ng-data").encode(), 1.0, b"", b"", b"it")
    tts = lib.SherpaOnnxCreateOfflineTts(C.byref(c))
    if not tts:
        raise RuntimeError("modello della voce non caricato")

    def gen(text: str, sid: int) -> bytes:
        a = lib.SherpaOnnxOfflineTtsGenerate(tts, text.encode("utf-8"), sid, 1.0)
        try:
            return wav_float(C.string_at(a.contents.samples, a.contents.n * 4), a.contents.sample_rate)
        finally:
            lib.SherpaOnnxDestroyOfflineTtsGeneratedAudio(a)
    return gen


def worker(args: list[str]) -> None:
    """`--voce-worker <cartella> <libreria> <thread>`: una richiesta JSON per riga, risposta {"ok", "n"} e poi n byte di WAV."""
    base, lib_name, threads = Path(args[0]), args[1], int(args[2])
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    gen = None
    for line in inp:
        try:
            req = json.loads(line)
            if req.get("ping"):
                data = b""
            else:
                gen = gen or _load(base, lib_name, threads)
                data = gen(str(req["text"]), int(req["sid"]))
            out.write(json.dumps({"ok": True, "n": len(data)}).encode() + b"\n" + data)
        except Exception as e:  # noqa: BLE001 - l'errore torna al server, il processo resta vivo
            out.write(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"}).encode() + b"\n")
        out.flush()
