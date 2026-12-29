"""Scrive nei file audio di «Prova una domanda» che la voce è sintetica (etichetta ID3, che i lettori musicali mostrano come commento). Il suono non cambia.
Da rilanciare quando si rifanno le voci: python sito/etichetta.py. Lo controlla tests/sito_ingresso.py."""
from __future__ import annotations

from pathlib import Path

AUDIO = Path(__file__).resolve().parent / "ingresso" / "audio"
SAYS = "Voce sintetica generata con AI"


def seven(n: int) -> bytes:
    """Le misure in un'etichetta ID3v2.4: sette bit per byte."""
    return bytes(n >> s & 127 for s in (21, 14, 7, 0))


def split(data: bytes) -> tuple[bytes, bytes]:
    """(quello che c'è nell'etichetta, il suono). Senza etichetta la prima parte è vuota."""
    if data[:3] != b"ID3":
        return b"", data
    if data[3] != 4 or data[5]:
        raise ValueError("etichetta diversa da quelle che scrive ffmpeg (ID3v2.4 semplice)")
    end = 10 + sum(b << s for b, s in zip(data[6:10], (21, 14, 7, 0)))
    return data[10:end], data[end:]


def label(data: bytes) -> bytes:
    frames, sound = split(data)
    if SAYS.encode() in frames:
        return data
    text = b"\x03ita\x00" + SAYS.encode()
    frames = b"COMM" + seven(len(text)) + b"\x00\x00" + text + frames
    return b"ID3\x04\x00\x00" + seven(len(frames)) + frames + sound


if __name__ == "__main__":
    for f in sorted(AUDIO.glob("*.mp3")):
        f.write_bytes(label(f.read_bytes()))
