"""Avviso di versione nuova: al massimo una volta al giorno si legge l'ultima Release pubblica su GitHub.
La richiesta non dice niente dello studente. Qui non si scarica e non si installa niente."""
from __future__ import annotations

import http.client
import json
import platform
import re
import sys
import threading
import time
import urllib.request

from .ai import _test_base

REPO = "Gvt06/viva-voce"
API = _test_base("VIVAVOCE_GITHUB", "https://api.github.com")
SITE = f"https://github.com/{REPO}/releases/"
LATER = 7 * 86400  # «Più tardi»: una settimana, o meno se esce una versione ancora più nuova
_lock = threading.Lock()


def _nums(v) -> tuple:
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", str(v or ""))
    nums = [int(x) for x in m.group(1).split(".")] if m else []
    return tuple(nums + [0] * (4 - len(nums)))


def newer(a, b) -> bool:
    return _nums(a) > _nums(b)


def _latest() -> dict:
    """La versione più nuova con il file per questo computer, o {} se non c'è o GitHub non risponde."""
    try:
        req = urllib.request.Request(f"{API}/repos/{REPO}/releases/latest", headers={"User-Agent": "Mozilla/5.0", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            rel = json.loads(r.read(1_000_000))
        end = {"win32": "Setup.exe", "darwin": "Apple.Silicon.dmg" if platform.machine() == "arm64" else "Intel.dmg"}.get(sys.platform)
        url = next((a["browser_download_url"] for a in rel["assets"] if a["name"].endswith(end)), "") if end else rel["html_url"]
        if not any(_nums(rel["tag_name"])) or not url.startswith(SITE):  # il file può arrivare qualche minuto dopo: se ne riparla domani
            return {}
        what = re.search(r"^Novità:\s*(.+)$", rel.get("body") or "", re.M)
        return {"v": rel["tag_name"].lstrip("v"), "url": url, "what": re.sub(r"[<>*_`#\[\]]", "", what.group(1)).strip()[:160] if what else ""}
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):  # senza rete non è un problema da mostrare
        return {}


def news(store, version: str) -> dict:
    """La versione da proporre adesso: {v, what, url}, o {}."""
    with _lock:
        if store.settings.get("updates") is False:
            return {}
        u, today = store.settings.get("update") or {}, time.strftime("%Y-%m-%d")
        if u.get("day") != today:
            u = {**u, **_latest(), "day": today}
            store.update_settings({"update": u})
        if not newer(u.get("v"), version) or u.get("skip") == u["v"] and time.time() < u.get("until", 0):
            return {}
        return {k: u.get(k, "") for k in ("v", "what", "url")}


def later(store) -> None:
    u = store.settings.get("update") or {}
    store.update_settings({"update": {**u, "skip": u.get("v"), "until": time.time() + LATER}})
