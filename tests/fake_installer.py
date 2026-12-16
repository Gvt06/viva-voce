"""Finto installer di Claude Code per i collaudi (macOS e Linux): mette un `claude` finto in ~/.local/bin, come quello vero."""
import shlex
import sys
import time
from pathlib import Path

dst = Path.home() / ".local" / "bin"
dst.mkdir(parents=True, exist_ok=True)
time.sleep(1.5)
fake = Path(__file__).resolve().parent / "fake_claude" / "claude"
(dst / "claude").write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(fake))} \"$@\"\n")
(dst / "claude").chmod(0o755)
print("Claude Code installato (finto).")
