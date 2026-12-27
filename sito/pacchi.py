"""I due pacchi del sito che lo studente scarica solo se vuole: «voce» (il docente, Supertonic 3) e «scritto» (la trascrizione, Whisper base).

Ogni pacco è una fila di parti da 4 MB: il download va avanti anche se cade la rete, e nessun file supera il limite di Cloudflare Pages.
Gli originali si prendono da Hugging Face con impronte fisse. I modelli della voce si riducono a 8 bit con sito/riduci.py (serve uv).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
PART = 4_000_000
ENGINE = ("https://registry.npmjs.org/onnxruntime-web/-/onnxruntime-web-1.31.1.tgz", "bdccdb9fbb9ab537247c0c734e9b1d2b1b338b4f2a09faa58f0dc1cfa27c312c",
          ("ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"))
SUPERTONIC = "https://huggingface.co/Supertone/supertonic-3/resolve/3cadd1ee6394adea1bd021217a0e650ede09a323/"
WHISPER = "https://huggingface.co/onnx-community/whisper-base/resolve/27a07b4b52b3a4c5886134bb4320e93e1a4bbc7c/"
MODELS = {  # nome: impronta dell'originale, impronta della versione a 8 bit
    "duration_predictor": ("c3eb91414d5ff8a7a239b7fe9e34e7e2bf8a8140d8375ffb14718b1c639325db", "1bd28cbc5797f5c53d7d0ad377dd4074b5d708825d89914ce24ee6a0ebbf1fbd"),
    "text_encoder": ("c7befd5ea8c3119769e8a6c1486c4edc6a3bc8365c67621c881bbb774b9902ff", "224a9b56edb47aac445e2e19eb7013f74e1ed7fd76eee2a344aceabca2503fe6"),
    "vector_estimator": ("883ac868ea0275ef0e991524dc64f16b3c0376efd7c320af6b53f5b780d7c61c", "1f000995f4d172ffec9dd476314d6a4252833800b79aebf73bd0a26499bdaf70"),
    "vocoder": ("085de76dd8e8d5836d6ca66826601f615939218f90e519f70ee8a36ed2a4c4ba", "bcc63993a04549549be1ae167b10b85060e77a51f296048fc556af99d051fe42"),
}
STYLES = {"sara": ("voice_styles/F1.json", "bbdec6ee00231c2c742ad05483df5334cab3b52fda3ba38e6a07059c4563dbc2"),
          "nicola": ("voice_styles/M1.json", "e35604687f5d23694b8e91593a93eec0e4eca6c0b02bb8ed69139ab2ea6b0a5b")}
LETTERS = 0x2100  # l'italiano sta tutto qui sotto; il resto della tabella non serve


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _small(cache: Path, fetch) -> dict[str, bytes]:
    """I modelli della voce a 8 bit: si preparano una volta sola."""
    out = cache / "voce8"
    files = {n: out / f"{n}.onnx" for n in MODELS}
    if not all(f.exists() and sha(f.read_bytes()) == MODELS[n][1] for n, f in files.items()):
        out.mkdir(parents=True, exist_ok=True)
        big = cache / "voce32"
        big.mkdir(exist_ok=True)
        for n in MODELS:
            (big / f"{n}.onnx").write_bytes(fetch(f"{SUPERTONIC}onnx/{n}.onnx", MODELS[n][0]))
        print("Riduco i modelli della voce…", flush=True)
        subprocess.run(["uv", "run", str(HERE / "riduci.py"), str(big), str(out)], check=True)
        for n, f in files.items():
            if sha(f.read_bytes()) != MODELS[n][1]:
                raise SystemExit(f"{f.name}: la versione ridotta non è quella prevista (sito/riduci.py).")
    return {f"{n}.onnx": f.read_bytes() for n, f in files.items()}


def voice(cache: Path, fetch) -> dict[str, bytes]:
    cfg = json.loads(fetch(SUPERTONIC + "onnx/tts.json", "42078d3aef1cd43ab43021f3c54f47d2d75ceb4e75f627f118890128b06a0d09"))
    letters = json.loads(fetch(SUPERTONIC + "onnx/unicode_indexer.json", "9bf7346e43883a81f8645c81224f786d43c5b57f3641f6e7671a7d6c493cb24f"))
    flat = lambda x: [v for y in x for v in flat(y)] if isinstance(x, list) else [x]
    styles = {}
    for name, (path, want) in STYLES.items():
        s = json.loads(fetch(SUPERTONIC + path, want))
        styles[name] = {k: [flat(s[f"style_{k}"]["data"]), s[f"style_{k}"]["dims"]] for k in ("ttl", "dp")}
    k = cfg["ttl"]["chunk_compress_factor"]
    data = {"rate": cfg["ae"]["sample_rate"], "chunk": cfg["ae"]["base_chunk_size"] * k, "dim": cfg["ttl"]["latent_dim"] * k, "letters": letters[:LETTERS], "voices": styles}
    return {"dati.json": json.dumps(data, separators=(",", ":")).encode(), **_small(cache, fetch)}


def _bytes_of() -> dict[str, int]:
    """Nel vocabolario di Whisper ogni byte è scritto con un carattere visibile (tabella di GPT-2): qui da carattere a byte."""
    seen = [*range(33, 127), *range(161, 173), *range(174, 256)]
    rest = [b for b in range(256) if b not in seen]
    return {**{chr(b): b for b in seen}, **{chr(256 + i): b for i, b in enumerate(rest)}}


def speech(cache: Path, fetch) -> dict[str, bytes]:
    words = json.loads(fetch(WHISPER + "vocab.json", "50d6a919f0a0601d56a04eb583c780d18553aa388254ba3158eb6a00f13e2c1a"))
    gen = json.loads(fetch(WHISPER + "generation_config.json", "61070cf8de25b1e9256e8e102ded49d8d24a8369ed36ef84fdf21549e68125a0"))
    table, rows = _bytes_of(), [""] * (max(words.values()) + 1)
    for w, i in words.items():
        rows[i] = "".join(chr(table[c]) for c in w)  # un carattere per byte: il browser li ricompone in UTF-8
    data = {"words": rows, "never": gen["suppress_tokens"], "notFirst": gen["begin_suppress_tokens"]}
    return {"dati.json": json.dumps(data, separators=(",", ":")).encode(),
            "ascolta.onnx": fetch(WHISPER + "onnx/encoder_model_int8.onnx", "ca6177401f86a2c6b4dc5f7fc02fbca680678906bd0c22f6d89f0b80f124253f"),
            "scrivi.onnx": fetch(WHISPER + "onnx/decoder_model_merged_int8.onnx", "fa3ef9902734ce5ae6f9ef2bdb2ba9a6c4b5785b09f4f420ce036573dc9d090b")}


def write(app: Path, packs: dict[str, dict[str, bytes]]) -> dict:
    """Le parti nella cartella del sito. Dà l'indice: per ogni pacco quante parti, quanti MB e dove sta ogni file."""
    index = {}
    for name, files in packs.items():
        whole, where = b"".join(files.values()), {}
        for n, data in files.items():
            where[n] = [sum(size for _, size in where.values()), len(data)]
        (app / name).mkdir()
        cuts = range(0, len(whole), PART)
        for i, at in enumerate(cuts):
            (app / name / f"{i:02}.bin").write_bytes(whole[at:at + PART])
        index[name] = {"part": PART, "n": len(cuts), "size": len(whole), "files": where}
    return index
