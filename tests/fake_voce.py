"""Motore della voce finto per i collaudi: stesso protocollo di `vivavoce.py --voce-worker` (vv/voce.py, worker).
Risponde con un WAV in virgola mobile di 0,05 s per carattere; annota ogni testo ricevuto in FAKE_VOCE_LOG.
Il testo «CRASH» fa uscire il processo, come una libreria nativa che si blocca."""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from vv.voce import wav_float  # noqa: E402

log = os.environ.get("FAKE_VOCE_LOG")
for line in sys.stdin.buffer:
    req = json.loads(line)
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(req, ensure_ascii=False) + "\n")
    if req.get("text") == "CRASH":
        sys.exit(3)
    n = int(len(req.get("text", "")) * 0.05 * 24000)
    data = wav_float(struct.pack(f"<{n}f", *([0.1, -0.1] * (n // 2) + [0.0] * (n % 2))), 24000)
    sys.stdout.buffer.write(json.dumps({"ok": True, "n": len(data)}).encode() + b"\n" + data)
    sys.stdout.buffer.flush()
