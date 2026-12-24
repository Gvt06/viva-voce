"""Collegamento alle AI.

ClaudeCode: usa il comando `claude` installato e collegato dall'utente (Claude Code, con il suo
            account Pro o superiore). Ogni richiesta è un `claude -p` senza strumenti: il programma
            non legge né salva mai le credenziali di Claude.
Le altre:   ChatGPT con il piano dell'utente (vv/chatgpt.py), Gemini, Groq e OpenRouter con una chiave gratuita (vv/gratuite.py).
Router:     sceglie quale risponde e passa alla successiva quando una non va.

Interfaccia comune: complete(system, messages, tier, images, want_json, on_text, cancel) -> testo.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


class AIError(Exception):
    def __init__(self, code: str, message: str, wait: float = 0, day: bool = False, account: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.wait = wait        # secondi da aspettare, se il fornitore lo dice
        self.day = day          # limite giornaliero: non torna tra poco
        self.account = account  # riguarda tutta la chiave, non un solo modello


def pause(secs: float, cancel: threading.Event | None = None) -> None:
    if (cancel or threading.Event()).wait(secs):
        raise AIError("cancelled", "Annullato.")


IS_WIN = sys.platform.startswith("win")
NO_WINDOW = 0x08000000 if IS_WIN else 0


def _render_conversation(messages: list[dict]) -> str:
    """Trasforma i turni in un unico messaggio (Claude Code riceve un messaggio per richiesta)."""
    if len(messages) == 1:
        return messages[0]["content"]
    parts = ["Conversazione finora, dal primo messaggio all'ultimo. Tu sei l'assistente: rispondi solo all'ultimo messaggio dell'utente, nel formato richiesto dalle istruzioni.\n"]
    for m in messages:
        tag = "UTENTE" if m["role"] == "user" else "ASSISTENTE (tu)"
        parts.append(f"=== {tag} ===\n{m['content'].strip()}\n")
    parts.append("=== FINE CONVERSAZIONE ===\nScrivi ora la tua prossima risposta come assistente.")
    return "\n".join(parts)


def _test_base(env: str, default: str) -> str:
    """Indirizzo del fornitore; nei collaudi un finto, ma solo su questo computer (la chiave non deve partire altrove)."""
    v = os.environ.get(env, "")
    host = urllib.parse.urlsplit(v).hostname if v else None
    return (v if host in ("127.0.0.1", "localhost") else default).rstrip("/")


def open_terminal(root: Path, slug: str, title: str, exe: str, args: str, msg_on: str) -> None:
    """Apre una finestra del terminale che esegue il comando ufficiale di accesso (claude auth login).
    L'accesso lo fa l'utente nel browser, con il flusso del fornitore: Viva voce non vede né salva le credenziali."""
    msg_off = "Fatto: torna su Viva voce. Puoi chiudere questa finestra."
    if re.search(r'["%^&|<>\'$`!\r\n]', exe):  # il percorso finisce in un file di comandi: niente caratteri speciali
        raise AIError("no_terminal", f"Apri un terminale e scrivi: {exe} {args}")
    if IS_WIN:
        home, appdata, local = str(Path.home()), os.environ.get("APPDATA", ""), os.environ.get("LOCALAPPDATA", "")
        for base, var in ((local, "%LOCALAPPDATA%"), (appdata, "%APPDATA%"), (home, "%USERPROFILE%")):  # dal più lungo
            if base and exe.lower().startswith(base.lower() + "\\"):
                exe = var + exe[len(base):]
                break
        f = root / f"{slug}.cmd"
        f.write_text("\r\n".join(["@echo off", "chcp 65001 >nul", f"title {title}", "echo.", f"echo   {msg_on}", "echo.",
                                   f'"{exe}" {args}', "echo.", f"echo   {msg_off}", "pause >nul", ""]), encoding="utf-8", newline="")
        os.startfile(str(f))  # noqa: S606 - apre una finestra del terminale
        return
    f = root / (f"{slug}.command" if sys.platform == "darwin" else f"{slug}.sh")
    f.write_text("\n".join(["#!/bin/bash", "clear", "echo", f"echo '  {msg_on}'", "echo", f"{shlex.quote(exe)} {args}", "echo",
                            f"echo '  {msg_off}'", 'read -r -p "  Premi Invio per chiudere. " _', ""]), encoding="utf-8")
    f.chmod(0o755)
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(f)])
        return
    for term in (["x-terminal-emulator", "-e"], ["gnome-terminal", "--"], ["konsole", "-e"], ["xterm", "-e"]):
        if shutil.which(term[0]):
            subprocess.Popen(term + ["bash", str(f)], start_new_session=True)
            return
    raise AIError("no_terminal", f"Apri un terminale e scrivi: {exe} {args}")


def _official_install(cmd_win: str, cmd_unix: str, test_env: str) -> str:
    """Esegue l'installer ufficiale del fornitore nella cartella dell'utente (niente amministratore). Restituisce l'output."""
    if os.environ.get(test_env):  # solo nei collaudi: un finto installer, niente rete
        cmd = [sys.executable, os.environ[test_env]]
    elif IS_WIN:
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd_win]
    else:
        cmd = ["/bin/bash", "-c", cmd_unix]
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900, cwd=str(Path.home()), creationflags=NO_WINDOW)
        return (r.stdout or "") + "\n" + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)


def _img_block(path: Path) -> dict:
    data = path.read_bytes()
    mt = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return {"type": "image", "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(data).decode()}}


# =====================================================================  Claude Code
class ClaudeCode:
    name = "claude"
    label = "Claude Code"

    def __init__(self, workdir: Path, settings: dict):
        self.workdir = workdir
        self.settings = settings
        self._bin = None
        self._flags = None
        self._status = None
        self._status_at = 0.0
        self.lock = threading.Lock()

    # ---------------------------------------------------------------- ricerca
    def binary(self) -> str | None:
        if self._bin and Path(self._bin).exists():
            return self._bin
        custom = self.settings.get("claudePath")
        cands = [custom] if custom else []
        found = shutil.which("claude")
        if found:
            cands.append(found)
        home = Path.home()
        cands += [str(home / ".local" / "bin" / ("claude.exe" if IS_WIN else "claude")),
                  str(home / ".claude" / "local" / ("claude.exe" if IS_WIN else "claude")),
                  "/opt/homebrew/bin/claude", "/usr/local/bin/claude",
                  str(Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd") if IS_WIN else ""]
        for c in cands:
            if c and Path(c).exists():
                self._bin = c
                return c
        return None

    def _run(self, args: list[str], timeout: int = 30, stdin: str | None = None):
        extra = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
        return subprocess.run([self.binary(), *args], capture_output=True, text=True, encoding="utf-8", env=self._env(),
                              errors="replace", timeout=timeout, cwd=self.workdir, creationflags=NO_WINDOW, **extra)

    # Una chiave API di Anthropic nell'ambiente vince sul piano e si paga a consumo: decide lo studente, mai di nascosto.
    KEY_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")

    @classmethod
    def env_key(cls) -> bool:
        return any(os.environ.get(k) for k in cls.KEY_VARS)

    @classmethod
    def key_mark(cls) -> str:
        """Impronta breve della chiave presente: la scelta «chiave» vale solo per quella chiave, mai per una nuova."""
        raw = "|".join(os.environ.get(k, "") for k in cls.KEY_VARS)
        return hashlib.sha256(raw.encode()).hexdigest()[:16] if raw.strip("|") else ""

    def billing(self) -> str:
        """'piano', 'chiave', oppure 'chiedi' se c'è una chiave e lo studente non ha ancora scelto."""
        if not self.env_key():
            return "piano"
        c = self.settings.get("claudeAuth")
        if c == "chiave" and self.settings.get("claudeAuthMark") != self.key_mark():
            return "chiedi"  # chiave cambiata dopo la scelta: si richiede
        return c if c in ("piano", "chiave") else "chiedi"

    def _env(self) -> dict:
        env = dict(os.environ)
        env.setdefault("DISABLE_AUTOUPDATER", "1")
        if self.billing() != "chiave":  # piano scelto (o scelta non ancora fatta): la chiave non arriva a Claude Code
            for k in self.KEY_VARS:
                env.pop(k, None)
        return env

    def flags(self) -> set[str]:
        if self._flags is None:
            try:
                out = self._run(["--help"], timeout=30).stdout
            except Exception:
                out = ""
            self._flags = set(re.findall(r"--[a-z][a-z-]+", out))
        return self._flags

    def status(self, refresh: bool = False) -> dict:
        if not refresh and self._status and time.time() - self._status_at < 60:
            return self._status
        b = self.binary()
        st = {"name": self.name, "label": self.label, "installed": bool(b), "ready": False, "detail": "", "billing": self.billing(), "apiKeyEnv": self.env_key()}
        if not b:
            st["detail"] = "Claude Code non è installato su questo computer."
        else:
            try:
                ver = self._run(["--version"], timeout=30).stdout.strip()
                st["version"] = re.sub(r"\s*\(Claude Code\)\s*$", "", ver)
                res = self._run(["auth", "status", "--json"], timeout=30)
                info = json.loads(res.stdout or "{}")
                st["ready"] = bool(info.get("loggedIn"))
                st["account"] = info.get("authMethod", "")
                st["detail"] = "Collegato al tuo account." if st["ready"] else "Installato ma non collegato: premi «Accedi al tuo account Claude»."
            except json.JSONDecodeError:
                st["ready"] = True  # versione che non ha 'auth status --json': lo scopriamo alla prima richiesta
                st["detail"] = "Installato: il collegamento verrà verificato alla prima domanda."
            except Exception as e:
                st["detail"] = f"Claude Code non risponde: {e}"
        self._status, self._status_at = st, time.time()
        return st

    # ---------------------------------------------------------------- installazione e accesso
    def install(self, job: dict | None = None) -> dict:
        """Installa Claude Code con l'installer ufficiale di Anthropic, nella cartella dell'utente (niente amministratore)."""
        out = _official_install("irm https://claude.ai/install.ps1 | iex", "curl -fsSL https://claude.ai/install.sh | bash",
                                "VIVAVOCE_TEST_INSTALLER")
        self._bin = self._flags = self._status = None
        if not self.binary():
            raise AIError("install_failed", "Installazione di Claude Code non riuscita: controlla la connessione e riprova, "
                                            "oppure usa il comando manuale qui sotto. Dettagli: " + out.strip()[-400:])
        return {"path": self.binary()}

    def open_login(self, root: Path) -> None:
        """Apre un terminale con 'claude auth login': l'accesso si fa nel browser, con il flusso di Anthropic.
        Viva voce non vede né salva le credenziali."""
        b = self.binary()
        if not b:
            raise AIError("not_configured", "Prima installa Claude Code.")
        self._status = None
        open_terminal(root, "collega-claude", "Collega Claude Code", b, "auth login",
                      "Accedi con il tuo account Claude nella pagina che si apre nel browser.")

    def model_for(self, tier: str) -> str:
        if tier == "quick":
            return self.settings.get("claudeQuickModel") or "haiku"
        if tier == "complex":
            return self.settings.get("claudeComplexModel") or "opus"
        return self.settings.get("claudeModel") or "sonnet"

    # ---------------------------------------------------------------- richiesta
    def complete(self, system: str, messages: list[dict], tier: str = "default", images: list[Path] | None = None,
                 want_json: bool = False, on_text=None, cancel: threading.Event | None = None, timeout: int = 420,
                 _system_inline: bool = False) -> str:
        b = self.binary()
        if not b:
            raise AIError("not_configured", "Claude Code non è installato.")
        if self.billing() == "chiedi":
            raise AIError("claude_billing", "Su questo computer c'è una chiave API di Anthropic: scegli se usare il tuo piano Claude "
                                            "o la chiave, che si paga a consumo.")
        fl = self.flags()
        text = _render_conversation(messages)
        if _system_inline:
            text = f"ISTRUZIONI DA SEGUIRE IN TUTTA LA RISPOSTA:\n{system}\n\n{text}"
        if want_json:
            text += "\n\nRispondi solo con il JSON richiesto, senza testo prima o dopo."
        content = [{"type": "text", "text": text}] + [_img_block(p) for p in (images or [])]
        line = json.dumps({"type": "user", "message": {"role": "user", "content": content}, "parent_tool_use_id": None}, ensure_ascii=False)

        sysfile = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8", dir=self.workdir)
        sysfile.write(system)
        sysfile.close()
        args = [b, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                "--model", self.model_for(tier)]
        if "--include-partial-messages" in fl:
            args.append("--include-partial-messages")
        if not _system_inline:
            args += ["--system-prompt-file", sysfile.name]  # accettata anche se l'aiuto non la elenca
        if "--tools" in fl:
            args += ["--tools", ""]
        for opt in ("--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands"):
            if opt in fl:
                args.append(opt)
        env = self._env()
        try:
            proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    cwd=self.workdir, env=env, creationflags=NO_WINDOW)
        except OSError as e:
            os.unlink(sysfile.name)
            raise AIError("not_configured", f"Non riesco ad avviare Claude Code: {e}")

        stderr_chunks: list[bytes] = []
        t_err = threading.Thread(target=lambda: stderr_chunks.append(proc.stderr.read()), daemon=True)
        t_err.start()

        def feed():
            try:
                proc.stdin.write(line.encode("utf-8") + b"\n")
                proc.stdin.close()
            except Exception:
                pass
        threading.Thread(target=feed, daemon=True).start()

        killer_done = threading.Event()

        def watchdog():
            start = time.time()
            while proc.poll() is None and not killer_done.is_set():
                if (cancel and cancel.is_set()) or time.time() - start > timeout:
                    try:
                        proc.kill()
                    except Exception:
                        pass
                    return
                time.sleep(0.2)
        threading.Thread(target=watchdog, daemon=True).start()

        acc, final, err = "", None, None
        try:
            for raw in proc.stdout:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    ev = json.loads(raw)
                except Exception:
                    continue
                t = ev.get("type")
                if t == "stream_event":
                    e = ev.get("event") or {}
                    d = e.get("delta") or {}
                    if e.get("type") == "content_block_delta" and d.get("type") == "text_delta":
                        acc += d.get("text", "")
                        if on_text:
                            on_text(acc)
                elif t == "assistant":
                    if ev.get("error"):
                        err = ev.get("error")
                    msg = ev.get("message") or {}
                    full = "".join(c.get("text", "") for c in msg.get("content", []) if isinstance(c, dict) and c.get("type") == "text")
                    if full and len(full) > len(acc):
                        acc = full
                        if on_text:
                            on_text(acc)
                elif t == "result":
                    final = ev
            proc.wait(timeout=30)
        finally:
            killer_done.set()
            try:
                os.unlink(sysfile.name)
            except OSError:
                pass

        if cancel and cancel.is_set():
            raise AIError("cancelled", "Annullato.")
        if final is None:
            t_err.join(3)
            tail = b"".join(stderr_chunks).decode("utf-8", "replace")[-400:]
            if "unknown option" in tail and "system-prompt-file" in tail and not _system_inline:
                return self.complete(system, messages, tier, images, want_json, on_text, cancel, timeout, _system_inline=True)
            if proc.returncode not in (0, None):
                raise AIError("upstream", f"Claude Code si è chiuso senza risposta. {tail}".strip())
            raise AIError("timeout", "Claude Code non ha risposto in tempo.")
        if final.get("is_error"):
            raise _map_claude_error(str(final.get("result") or ""), err)
        result = final.get("result")
        return result if isinstance(result, str) and result.strip() else acc


def _map_claude_error(text: str, err) -> AIError:
    low = text.lower()
    if err == "authentication_failed" or any(k in low for k in ("sign in", "signed in", "not logged", "login", "authentication")):
        return AIError("not_logged_in", "Claude Code non è collegato a un account: apri il terminale, scrivi claude e accedi. " + text[:160])
    if "usage limit" in low or "limit reached" in low or "rate_limit" in str(err) or "rate limit" in low:
        return AIError("usage_limit", "Hai raggiunto il limite del tuo piano Claude: riprova quando si azzera. " + text[:160])
    if "overloaded" in low:
        return AIError("upstream", "Claude è sovraccarico in questo momento: riprova tra poco.")
    if "model" in low and ("not found" in low or "not available" in low or "invalid" in low):
        return AIError("bad_model", "Il modello scelto non è disponibile per il tuo account: cambialo nelle impostazioni. " + text[:160])
    return AIError("upstream", text[:300] or "Errore di Claude Code.")


# Errori dopo i quali si passa al fornitore successivo, senza fermare l'interrogazione
FALLBACK = {"rate_limited", "usage_limit", "upstream", "timeout", "offline", "too_large", "no_vision", "bad_key", "bad_model", "not_logged_in",
            "not_configured", "refused", "not_eligible"}
# Dopo questi il fornitore va in fondo alla fila per un po': la prossima domanda non perde tempo a riprovarlo per primo
TIRED = {"rate_limited": 90, "usage_limit": 600, "upstream": 60, "timeout": 120, "offline": 30}


# =====================================================================  scelta automatica
class Router:
    ORDER = ("claude", "chatgpt", "gemini", "groq", "openrouter")   # analisi e voto
    QUICK = ("claude", "chatgpt", "groq", "gemini", "openrouter")   # domande: Groq risponde in un attimo e non è quasi mai pieno
    FREE = ("gemini", "groq", "openrouter")

    def __init__(self, workdir: Path, settings: dict):
        self.settings = settings
        self.claude = ClaudeCode(workdir, settings)
        from .chatgpt import ChatGPT  # qui: questi moduli usano AIError di questo
        from .gratuite import Gemini, Groq, OpenRouter
        self.chatgpt = ChatGPT(workdir.parent, settings)
        self.gemini = Gemini(settings)
        self.groq = Groq(settings)
        self.openrouter = OpenRouter(settings)
        self.by_name = {p.name: p for p in (self.claude, self.chatgpt, self.gemini, self.groq, self.openrouter)}
        self._down: dict[str, float] = {}  # fornitori in fondo alla fila, fino a quando

    def statuses(self, refresh: bool = False) -> dict:
        with ThreadPoolExecutor(len(self.ORDER)) as pool:  # insieme: uno lento non fa aspettare gli altri
            provs = list(pool.map(lambda n: self.by_name[n].status(refresh), self.ORDER))
        active = self.pick(quiet=True)
        return {"choice": self.settings.get("provider", "auto"), "active": active.name if active else None, "providers": provs,
                "keyPages": {n: p.page for n, p in self.by_name.items() if getattr(p, "page", "")}}  # fisse: il client sceglie solo il nome

    def _usable(self, p) -> bool:
        if p.name == "claude":
            return bool(p.binary()) and bool(p.status().get("ready"))
        if p.name == "chatgpt":
            return p.ready()
        return bool(p.key())

    def chain(self, images: bool = False, tier: str = "default") -> list:
        """Fornitori da provare in ordine. Con una scelta precisa c'è solo quello; con «auto» tutti quelli pronti."""
        pref = self.settings.get("provider", "auto")
        if pref in self.by_name:
            p = self.by_name[pref]
            ok = bool(p.binary()) if pref == "claude" else p.ready() if pref == "chatgpt" else bool(p.key())
            return [p] if ok else []
        return list(self._lazy(images, tier))

    def _lazy(self, images: bool = False, tier: str = "default"):
        """Come chain() ma controlla un fornitore solo quando serve: il primo pronto risponde senza attese."""
        if self.settings.get("provider", "auto") in self.by_name:
            yield from self.chain(images)
            return
        names = list(self.QUICK if tier == "quick" else self.ORDER)
        if images:  # chi legge le immagini prima; gli altri lavorano sul testo
            names.sort(key=lambda n: not getattr(self.by_name[n], "vision", True))
        now = time.time()
        names.sort(key=lambda n: self._down.get(n, 0) > now)
        for n in names:
            if self._usable(self.by_name[n]):
                yield self.by_name[n]

    def pick(self, quiet: bool = False, tier: str = "quick"):
        return next(self._lazy(tier=tier), None)

    def complete(self, on_switch=None, **kw) -> tuple[str, str]:
        errs: dict[str, AIError] = {}
        auto = self.settings.get("provider", "auto") not in self.by_name
        for p in self._lazy(images=bool(kw.get("images")), tier=kw.get("tier") or "default"):
            if errs and on_switch:
                on_switch(p)
            try:  # le AI gratuite sanno aspettare una pausa breve, ma prima si prova con le altre
                out = p.complete(**kw, **({"patient": False} if auto and p.name in self.FREE else {}))
                self._down.pop(p.name, None)
                return out, p.name
            except AIError as e:
                if e.code == "cancelled" or e.code not in FALLBACK:
                    raise
                errs[p.name] = e
                if e.code in TIRED:
                    self._down[p.name] = time.time() + TIRED[e.code]
        if not errs:
            raise AIError("not_configured", "Nessuna AI collegata: apri Impostazioni e collega un'AI.")
        tier = "quick" if kw.get("tier") == "quick" else "default"
        soon = min(((e.wait, n) for n, e in errs.items() if auto and n in self.FREE and not e.day and 0 < e.wait <= self.by_name[n].PATIENCE[tier]), default=None)
        if soon and not any(e.code == "too_large" for e in errs.values()):  # nessuna risponde: aspetto quella che si libera prima
            p = self.by_name[soon[1]]
            if on_switch and len(errs) > 1:
                on_switch(p)
            try:
                pause(soon[0] + 0.5, kw.get("cancel"))
                return p.complete(**kw, patient=False), p.name
            except AIError as e:
                if e.code == "cancelled":
                    raise
                errs[p.name] = e
        # il motivo che conta è quello dell'AI preferita; ma se a una bastava un testo più corto, quello si può rimediare
        raise next((e for e in errs.values() if e.code == "too_large"), None) or next(errs[n] for n in self.ORDER if n in errs)

    def ask(self, name: str) -> dict:
        """«Prova»: una domanda vera, piccola. Una chiave valida non basta a sapere se l'AI risponde: i server possono essere pieni."""
        p, t = self.by_name[name], None
        st = p.test() if hasattr(p, "test") else p.status(refresh=True)
        if not st.get("ready"):
            return st
        t = time.time()
        try:
            p.complete(system="Rispondi in italiano con una sola frase breve.", tier="quick",
                       messages=[{"role": "user", "content": "Dimmi soltanto che sei pronto a interrogarmi."}])
        except AIError as e:
            return {**st, "answered": False, "detail": e.message}
        self._down.pop(name, None)
        secs = f"{time.time() - t:.1f}".replace(".", ",")
        model = getattr(p, "last", "")
        return {**st, "answered": True, "detail": f"Ha risposto in {secs} secondi{f' con {model}' if model else ''}."}


def parse_json(text: str):
    """Legge un JSON anche se è dentro un blocco ``` o ha una frase prima o dopo."""
    t = re.sub(r"```(?:json)?", "", text or "").strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    a, b = t.find("{"), t.rfind("}")
    a2, b2 = t.find("["), t.rfind("]")
    for x, y in ((a, b), (a2, b2)):
        if x >= 0 and y > x:
            try:
                return json.loads(t[x:y + 1])
            except Exception:
                continue
    raise AIError("invalid_json", "La risposta dell'AI non era leggibile: riprova.")
