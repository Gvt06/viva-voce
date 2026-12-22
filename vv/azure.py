"""Voce naturale di Azure AI Speech (Isabella, Diego). Chiave e regione sono dello studente, mai di Viva voce.

Livello gratuito F0 (fonti ufficiali, PIANO.md 1.4.1): 0,5 milioni di caratteri al mese, 20 richieste al minuto.
Il conteggio su questo computer si ferma al limite gratuito, così chi crea per sbaglio una risorsa a pagamento (S0)
non spende con Viva voce. Altri computer o altre app sulla stessa risorsa non sono contati: la guida chiede F0.
"""
from __future__ import annotations

import http.client
import re
import threading
import time
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

from .ai import AIError, _test_base

VOICES = {"isabella": "it-IT-IsabellaNeural", "diego": "it-IT-DiegoNeural"}
FREE_CHARS = 500_000
MAX_TEXT = 600
MAX_AUDIO = 8 * 1024 * 1024
REGION_RE = re.compile(r"[a-z][a-z0-9]{2,29}")  # finisce nel nome del server: solo lettere e cifre
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")  # non valgono in XML: Azure rifiuterebbe la frase
_lock = threading.Lock()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # la chiave non segue mai un rinvio verso un altro server
        return None


_open = urllib.request.build_opener(_NoRedirect).open


def month() -> str:
    return time.strftime("%Y-%m")


def used(settings: dict) -> int:
    u = settings.get("azureUsage") or {}
    return int(u.get("chars", 0)) if u.get("month") == month() else 0


def _count(store, delta: int) -> int:
    with _lock:
        n = max(0, used(store.settings) + delta)
        store.update_settings({"azureUsage": {"month": month(), "chars": n}})
        return n


def say(store, text: str, voice: str) -> tuple[bytes, int]:
    """WAV della frase e caratteri gratuiti usati nel mese.
    AIError: azure_off, azure_key, azure_month (limite gratuito di questo computer), azure_quota (429), azure_down."""
    text = " ".join(CONTROL_RE.sub(" ", str(text)).split())[:MAX_TEXT]
    if voice not in VOICES or not text:
        raise ValueError("Testo o voce non validi.")
    st = store.settings
    key, region = st.get("azureKey") or "", st.get("azureRegion") or ""
    if not key or not REGION_RE.fullmatch(region):
        raise AIError("azure_off", "La voce naturale non è attivata.")
    with _lock:  # i caratteri si prenotano prima di chiedere: due frasi insieme non superano il limite
        if used(store.settings) + len(text) > FREE_CHARS:
            raise AIError("azure_month", "I caratteri gratuiti di questo mese sono finiti: fino al primo del mese parla l'altra voce.")
        store.update_settings({"azureUsage": {"month": month(), "chars": used(store.settings) + len(text)}})
    ssml = f'<speak version="1.0" xml:lang="it-IT"><voice name="{VOICES[voice]}">{escape(text)}</voice></speak>'
    base = _test_base("VIVAVOCE_AZURE_BASE", f"https://{region}.tts.speech.microsoft.com")
    req = urllib.request.Request(base + "/cognitiveservices/v1", data=ssml.encode("utf-8"), method="POST", headers={
        "Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm", "User-Agent": "VivaVoce"})
    try:
        with _open(req, timeout=10) as r:
            audio = r.read(MAX_AUDIO)
    except urllib.error.HTTPError as e:
        _count(store, -len(text))  # richiesta rifiutata: Azure non la conta
        if e.code in (401, 403):
            raise AIError("azure_key", "Azure non accetta la chiave o la regione: ricopiale da «Chiavi ed endpoint» della tua risorsa.") from None
        if e.code == 429:
            raise AIError("azure_quota", "Azure chiede una pausa (troppe frasi in un minuto o caratteri del mese finiti): per un po' parla l'altra voce.") from None
        raise AIError("azure_down", f"Azure non ha risposto bene (errore {e.code}): per un po' parla l'altra voce.") from None
    except urllib.error.URLError:
        _count(store, -len(text))
        raise AIError("azure_down", "Azure non risponde (internet assente o lento): per un po' parla l'altra voce.") from None
    except (TimeoutError, OSError, http.client.HTTPException):  # la frase potrebbe essere stata contata: resta prenotata
        raise AIError("azure_down", "Azure non risponde (internet assente o lento): per un po' parla l'altra voce.") from None
    if audio[:4] != b"RIFF":
        raise AIError("azure_down", "Azure ha risposto senza audio: per un po' parla l'altra voce.")
    return audio, used(store.settings)
