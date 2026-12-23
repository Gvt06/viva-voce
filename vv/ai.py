"""Collegamento alle AI.

ClaudeCode: usa il comando `claude` installato e collegato dall'utente (Claude Code, con il suo
            account Pro o superiore). Ogni richiesta è un `claude -p` senza strumenti: il programma
            non legge né salva mai le credenziali di Claude.
Gemini:     usa una chiave API gratuita di Google AI Studio incollata dall'utente.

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
from pathlib import Path


class AIError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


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
    """Apre una finestra del terminale che esegue il comando ufficiale di accesso (claude auth login, codex login).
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


# =====================================================================  Codex (ChatGPT)
class Codex:
    """Usa il comando `codex` ufficiale di OpenAI, collegato dall'utente al suo account ChatGPT con `codex login`
    nel suo terminale. Ogni richiesta è un `codex exec` in sola lettura, in una cartella vuota, senza salvare la
    sessione. Viva voce non legge né copia mai `~/.codex/auth.json`. Sperimentale: vedi PIANO.md."""
    name = "codex"
    label = "ChatGPT (Codex)"
    vision = True

    def __init__(self, workdir: Path, settings: dict):
        self.workdir = workdir
        self.settings = settings
        self._bin = None
        self._flags = None
        self._status = None
        self._status_at = 0.0

    def binary(self) -> str | None:
        if self._bin and Path(self._bin).exists():
            return self._bin
        exe = "codex.exe" if IS_WIN else "codex"
        home, local = Path.home(), os.environ.get("LOCALAPPDATA", "")
        cands = [self.settings.get("codexPath") or "", shutil.which("codex") or "",
                 str(Path(local) / "Programs" / "OpenAI" / "Codex" / "bin" / exe) if IS_WIN and local else "",
                 str(home / ".local" / "bin" / exe), str(home / ".codex" / "bin" / exe),
                 str(Path(os.environ.get("APPDATA", "")) / "npm" / "codex.cmd") if IS_WIN else ""]
        if not os.environ.get("VIVAVOCE_ISOLATO"):  # nei collaudi mai un Codex vero (tests/isola.py)
            cands += ["/opt/homebrew/bin/codex", "/usr/local/bin/codex"]
        for c in cands:
            if c and Path(c).exists():
                self._bin = c
                return c
        return None

    def _env(self) -> dict:
        env = dict(os.environ)
        # Con una chiave API nell'ambiente Codex fatturerebbe a consumo: la tolgo, si usa il piano ChatGPT.
        for k in ("OPENAI_API_KEY", "CODEX_API_KEY"):
            env.pop(k, None)
        return env

    def _run(self, args: list[str], timeout: int = 30):
        return subprocess.run([self.binary(), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, cwd=self._empty_dir(), env=self._env(), stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)

    def _empty_dir(self) -> Path:
        d = self.workdir / "codex-vuota"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def flags(self) -> set[str]:
        if self._flags is None:
            try:
                out = self._run(["exec", "--help"]).stdout
            except Exception:
                out = ""
            found = set(re.findall(r"--[a-z][a-z-]+", out))
            if not found:
                return found  # riprovo la prossima volta, invece di perdere --ephemeral per sempre
            self._flags = found
        return self._flags

    def status(self, refresh: bool = False) -> dict:
        if not refresh and self._status and time.time() - self._status_at < 60:
            return self._status
        b = self.binary()
        st = {"name": self.name, "label": self.label, "installed": bool(b), "ready": False, "detail": "", "experimental": True}
        if not b:
            st["detail"] = "Codex non è installato su questo computer."
        else:
            try:
                st["version"] = self._run(["--version"]).stdout.strip().replace("codex-cli ", "")
                r = self._run(["login", "status"])
                st["ready"] = r.returncode == 0 and "not logged" not in (r.stdout + r.stderr).lower()
                st["detail"] = "Collegato al tuo account ChatGPT." if st["ready"] else "Installato ma non collegato: premi «Accedi con ChatGPT»."
            except Exception as e:
                st["detail"] = f"Codex non risponde: {e}"
        self._status, self._status_at = st, time.time()
        return st

    def install(self, job: dict | None = None) -> dict:
        out = _official_install("irm https://chatgpt.com/codex/install.ps1 | iex", "curl -fsSL https://chatgpt.com/codex/install.sh | sh",
                                "VIVAVOCE_TEST_CODEX_INSTALLER")
        self._bin = self._flags = self._status = None
        if not self.binary():
            raise AIError("install_failed", "Installazione di Codex non riuscita: controlla la connessione e riprova. Dettagli: " + out.strip()[-400:])
        return {"path": self.binary()}

    def open_login(self, root: Path) -> None:
        b = self.binary()
        if not b:
            raise AIError("not_configured", "Prima installa Codex.")
        self._status = None
        open_terminal(root, "collega-chatgpt", "Collega ChatGPT", b, "login",
                      "Accedi con il tuo account ChatGPT nella pagina che si apre nel browser.")

    def complete(self, system: str, messages: list[dict], tier: str = "default", images: list[Path] | None = None,
                 want_json: bool = False, on_text=None, cancel: threading.Event | None = None, timeout: int = 420) -> str:
        b = self.binary()
        if not b:
            raise AIError("not_configured", "Codex non è installato.")
        text = ("ISTRUZIONI DA SEGUIRE IN TUTTA LA RISPOSTA (non usare strumenti, non leggere file, rispondi solo con il testo):\n"
                f"{system}\n\n{_render_conversation(messages)}")
        if want_json:
            text += "\n\nRispondi solo con il JSON richiesto, senza testo prima o dopo."
        fl = self.flags()
        out = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, dir=self.workdir)
        out.close()
        args = [b, "exec"]
        for p in images or []:  # subito dopo exec: -i accetta più valori e si mangerebbe il «-» finale
            args += ["-i", str(p)]
        args += ["--sandbox", "read-only", "--skip-git-repo-check", "-C", str(self._empty_dir()), "-o", out.name]
        if "--ephemeral" in fl:
            args.append("--ephemeral")
        if "--json" in fl:
            args.append("--json")
        model = self.settings.get("codexQuickModel" if tier == "quick" else "codexModel")
        if model:
            args += ["-m", str(model)]
        args += ["-c", 'model_reasoning_effort="low"' if tier == "quick" else 'model_reasoning_effort="medium"',
                 "-c", "shell_environment_policy.inherit=none"]  # un eventuale comando non vede l'ambiente
        args.append("-")
        try:
            proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    cwd=self._empty_dir(), env=self._env(), creationflags=NO_WINDOW)
        except OSError as e:
            os.unlink(out.name)
            raise AIError("not_configured", f"Non riesco ad avviare Codex: {e}")
        stderr: list[bytes] = []
        threading.Thread(target=lambda: stderr.append(proc.stderr.read()), daemon=True).start()

        def feed():
            try:
                proc.stdin.write(text.encode("utf-8"))
                proc.stdin.close()
            except Exception:
                pass
        threading.Thread(target=feed, daemon=True).start()
        start, err, acc = time.time(), "", ""

        def guard():  # timeout e Annulla anche se Codex resta muto
            while proc.poll() is None:
                if (cancel and cancel.is_set()) or time.time() - start > timeout:
                    proc.kill()
                    return
                time.sleep(0.5)
        threading.Thread(target=guard, daemon=True).start()
        try:
            for raw in proc.stdout:
                if (cancel and cancel.is_set()) or time.time() - start > timeout:
                    proc.kill()
                    break
                try:
                    ev = json.loads(raw)
                except Exception:
                    continue
                item = ev.get("item") or {}
                if ev.get("type") == "item.completed" and item.get("type") == "agent_message" and item.get("text"):
                    acc = item["text"]
                    if on_text:
                        on_text(acc)
                elif ev.get("type") in ("error", "turn.failed"):
                    err = str(ev.get("message") or (ev.get("error") or {}).get("message") or ev)
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
            final = Path(out.name).read_text("utf-8", "replace").strip()
        finally:
            try:
                os.unlink(out.name)
            except OSError:
                pass
        if cancel and cancel.is_set():
            raise AIError("cancelled", "Annullato.")
        result = final or acc
        if not result.strip():
            tail = err or b"".join(stderr).decode("utf-8", "replace")[-400:]
            raise _map_codex_error(tail)
        return result


def _map_codex_error(text: str) -> AIError:
    low = text.lower()
    if any(k in low for k in ("not logged", "login", "401", "unauthorized", "sign in")):
        return AIError("not_logged_in", "Codex non è collegato al tuo account ChatGPT: premi «Accedi con ChatGPT».")
    if "usage limit" in low or "rate limit" in low or "429" in low or "quota" in low:
        return AIError("usage_limit", "Hai raggiunto il limite del tuo piano ChatGPT: riprova quando si azzera.")
    if "model" in low and ("not supported" in low or "not found" in low or "does not exist" in low):
        return AIError("bad_model", "Il modello scelto non è disponibile con il tuo piano ChatGPT.")
    return AIError("upstream", ("Codex non ha dato risposta. " + text[:200]).strip())


# =====================================================================  Gemini
class Gemini:
    name = "gemini"
    label = "Gemini (gratuito)"

    def __init__(self, settings: dict):
        self.settings = settings
        self.base = _test_base("VIVAVOCE_GEMINI_BASE", "https://generativelanguage.googleapis.com")
        self._models: list[str] | None = None
        self._models_key = ""

    def key(self) -> str:
        return (self.settings.get("geminiKey") or "").strip()

    def _req(self, path: str, body: dict | None = None, stream: bool = False, timeout: int = 300):
        url = f"{self.base}/v1beta/{path}"
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": self.key()})
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode("utf-8", "replace")).get("error", {}).get("message", "")
            except Exception:
                msg = ""
            raise _map_gemini_error(e.code, msg)
        except urllib.error.URLError as e:
            raise AIError("upstream", f"Non riesco a raggiungere Gemini: {e.reason}")

    def models(self, refresh: bool = False) -> list[str]:
        if self._models is not None and not refresh and self._models_key == self.key():
            return self._models
        res = self._req("models?pageSize=200", timeout=30)
        data = json.loads(res.read().decode("utf-8"))
        names = [m["name"].split("/", 1)[-1] for m in data.get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
        self._models, self._models_key = names, self.key()
        return names

    def model_for(self, tier: str) -> str:
        pref = self.settings.get("geminiQuickModel" if tier == "quick" else "geminiModel")
        if pref:
            return pref
        names = self.models()
        bad = re.compile(r"(image|tts|audio|live|embedding|vision|learnlm|aqa|gemma|robotics|computer|exp|thinking-exp)", re.I)
        good = [n for n in names if n.startswith("gemini") and not bad.search(n)]

        def version(n):
            m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
            return float(m.group(1)) if m else 0.0

        def rank(n, want_lite):
            lite = "lite" in n
            return (lite == want_lite, "preview" not in n, version(n), -len(n))

        if not good:
            raise AIError("bad_key", "Nessun modello Gemini disponibile con questa chiave.")
        flash = [n for n in good if "flash" in n]
        pool = flash or good
        return max(pool, key=lambda n: rank(n, tier == "quick"))

    def status(self, refresh: bool = False) -> dict:
        st = {"name": self.name, "label": self.label, "installed": True, "ready": False, "detail": ""}
        if not self.key():
            st["detail"] = "Nessuna chiave: creane una gratis su Google AI Studio e incollala qui."
            return st
        try:
            names = self.models(refresh)
            st["ready"] = bool(names)
            st["models"] = [n for n in names if n.startswith("gemini")][:40]
            st["detail"] = f"Chiave valida. Modelli: {self.model_for('quick')} per le domande, {self.model_for('default')} per analisi e voto."
        except AIError as e:
            st["detail"] = e.message
        return st

    def complete(self, system: str, messages: list[dict], tier: str = "default", images: list[Path] | None = None,
                 want_json: bool = False, on_text=None, cancel: threading.Event | None = None, timeout: int = 300) -> str:
        if not self.key():
            raise AIError("not_configured", "Manca la chiave di Gemini.")
        contents = []
        for m in messages:
            contents.append({"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]})
        if images:
            for p in images:
                mt = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
                contents[-1]["parts"].append({"inline_data": {"mime_type": mt, "data": base64.b64encode(p.read_bytes()).decode()}})
        gen = {"temperature": 0.5, "maxOutputTokens": 16384}
        if want_json:
            gen["responseMimeType"] = "application/json"
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gen}
        model = self.model_for(tier)
        res = self._req(f"models/{model}:streamGenerateContent?alt=sse", body, stream=True, timeout=timeout)
        acc, finish = "", ""
        try:
            for raw in res:
                if cancel and cancel.is_set():
                    raise AIError("cancelled", "Annullato.")
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                try:
                    ev = json.loads(line[5:].strip())
                except Exception:
                    continue
                for c in ev.get("candidates", []):
                    for part in (c.get("content") or {}).get("parts", []):
                        if part.get("text") and not part.get("thought"):
                            acc += part["text"]
                    finish = c.get("finishReason") or finish
                if ev.get("promptFeedback", {}).get("blockReason"):
                    raise AIError("refused", "Gemini ha bloccato la richiesta.")
                if on_text and acc:
                    on_text(acc)
        finally:
            try:
                res.close()
            except Exception:
                pass
        if not acc.strip():
            if finish == "SAFETY":
                raise AIError("refused", "Gemini ha bloccato la risposta.")
            raise AIError("upstream", "Gemini non ha dato risposta: riprova.")
        return acc


def _map_gemini_error(code: int, msg: str) -> AIError:
    low = msg.lower()
    if code == 429 or "quota" in low or "exhausted" in low:
        when = "domani (la quota giornaliera si azzera alle 9 italiane circa)" if ("day" in low or "daily" in low or "perday" in low) else "tra un minuto"
        return AIError("rate_limited", f"Limite gratuito di Gemini raggiunto: riprova {when}.")
    if code in (400, 401, 403) and ("api key" in low or "api_key" in low or "permission" in low or "unauthenticated" in low):
        return AIError("bad_key", "La chiave di Gemini non è valida o non è abilitata.")
    if code == 404:
        return AIError("bad_model", "Modello Gemini non trovato: scegline un altro nelle impostazioni.")
    if code in (500, 502, 503, 504):
        return AIError("upstream", "Gemini è sovraccarico o non raggiungibile: riprova tra poco.")
    return AIError("upstream", f"Errore di Gemini ({code}): {msg[:200]}")


# =====================================================================  Groq e OpenRouter (API compatibile OpenAI)
class OpenAICompat:
    """Fornitori gratuiti con chiave e API compatibile OpenAI. Gli indirizzi sono fissi qui, mai dal client."""
    vision = False

    def __init__(self, settings: dict, name: str, label: str, base: str, key_setting: str, env_base: str,
                 prefer: list[str], prefer_quick: list[str], only_free: bool = False, extra: dict | None = None):
        self.settings, self.name, self.label, self.key_setting = settings, name, label, key_setting
        self.base = _test_base(env_base, base)
        self.prefer, self.prefer_quick, self.only_free, self.extra = prefer, prefer_quick, only_free, extra or {}
        self._models: list[str] | None = None
        self._models_key = ""

    def key(self) -> str:
        return (self.settings.get(self.key_setting) or "").strip()

    def _req(self, path: str, body: dict | None = None, timeout: int = 300):
        req = urllib.request.Request(f"{self.base}/{path}", data=json.dumps(body).encode() if body is not None else None,
                                     method="POST" if body is not None else "GET",
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key()}",
                                              "X-Title": "Viva voce"})
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(e.read().decode("utf-8", "replace"))
                msg = str((d.get("error") or {}).get("message") or d.get("message") or "")
            except Exception:
                msg = ""
            raise _map_compat_error(self.label, e.code, msg)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise AIError("upstream", f"Non riesco a raggiungere {self.label}: {getattr(e, 'reason', e)}")

    def models(self, refresh: bool = False) -> list[str]:
        if self._models is not None and not refresh and self._models_key == self.key():
            return self._models
        data = json.loads(self._req("models", timeout=30).read().decode("utf-8"))
        bad = re.compile(r"(whisper|tts|guard|embed|audio|image|vision|orpheus|playai|compound)", re.I)
        names = [m.get("id", "") for m in data.get("data", []) if isinstance(m, dict) and m.get("id") and not bad.search(m["id"])]
        if self.only_free:
            names = [n for n in names if n.endswith(":free")]
        self._models, self._models_key = names, self.key()
        return names

    def model_for(self, tier: str) -> str:
        pref = self.settings.get(f"{self.name}{'Quick' if tier == 'quick' else ''}Model")
        if pref:
            return pref
        names = self.models()
        if not names:
            raise AIError("bad_key", f"Nessun modello gratuito disponibile su {self.label} con questa chiave.")
        for want in (self.prefer_quick if tier == "quick" else []) + self.prefer:
            for n in names:
                if want in n:
                    return n
        return names[0]

    def status(self, refresh: bool = False) -> dict:
        st = {"name": self.name, "label": self.label, "installed": True, "ready": False, "detail": ""}
        if not self.key():
            st["detail"] = "Nessuna chiave: prendine una gratis e incollala qui."
            return st
        try:
            self.models(refresh)
            st["ready"] = True
            st["detail"] = f"Chiave valida. Modello: {self.model_for('default')}."
        except AIError as e:
            st["detail"] = e.message
        return st

    def complete(self, system: str, messages: list[dict], tier: str = "default", images: list[Path] | None = None,
                 want_json: bool = False, on_text=None, cancel: threading.Event | None = None, timeout: int = 300) -> str:
        if not self.key():
            raise AIError("not_configured", f"Manca la chiave di {self.label}.")
        # chi non legge le immagini lavora sul testo (descrizioni e didascalie): meglio che fermarsi
        msgs = [{"role": "system", "content": system}] + [{"role": m["role"], "content": m["content"]} for m in messages]
        body = {"model": self.model_for(tier), "messages": msgs, "stream": True, "temperature": 0.5, **self.extra}
        if want_json:
            body["response_format"] = {"type": "json_object"}
        try:
            res = self._req("chat/completions", body, timeout=timeout)
        except AIError as e:
            if not (want_json and "(400)" in e.message):
                raise
            body.pop("response_format")  # alcuni modelli gratuiti non accettano il formato JSON: parse_json regge il testo
            res = self._req("chat/completions", body, timeout=timeout)
        acc = ""
        try:
            for raw in res:
                if cancel and cancel.is_set():
                    raise AIError("cancelled", "Annullato.")
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    ev = json.loads(data)
                except Exception:
                    continue
                if ev.get("error"):
                    raise _map_compat_error(self.label, int((ev["error"] or {}).get("code") or 500) if str((ev["error"] or {}).get("code") or "").isdigit() else 500,
                                            str((ev["error"] or {}).get("message") or ""))
                for c in ev.get("choices") or []:
                    piece = (c.get("delta") or {}).get("content")
                    if piece:
                        acc += piece
                if on_text and acc:
                    on_text(acc)
        finally:
            try:
                res.close()
            except Exception:
                pass
        acc = re.sub(r"<think>.*?</think>\s*", "", acc, flags=re.S)  # alcuni modelli scrivono il ragionamento
        if not acc.strip():
            raise AIError("upstream", f"{self.label} non ha dato risposta: riprovo con un altro.")
        return acc


def _map_compat_error(label: str, code: int, msg: str) -> AIError:
    low = msg.lower()
    if code == 429 or "rate limit" in low or "quota" in low:
        return AIError("rate_limited", f"Limite gratuito di {label} raggiunto per ora.")
    if code in (401, 403) or "api key" in low or "invalid key" in low:
        return AIError("bad_key", f"La chiave di {label} non è valida.")
    if code == 404:
        return AIError("bad_model", f"Modello non trovato su {label}.")
    if code == 402:
        return AIError("rate_limited", f"{label}: il modello gratuito non è disponibile ora.")
    return AIError("upstream", f"{label} non risponde ({code}). {msg[:160]}".strip())


def Groq(settings: dict) -> OpenAICompat:
    return OpenAICompat(settings, "groq", "Groq (gratuito)", "https://api.groq.com/openai/v1", "groqKey", "VIVAVOCE_GROQ_BASE",
                        prefer=["gpt-oss-120b", "llama-3.3-70b", "kimi-k2", "qwen3-32b"], prefer_quick=["llama-3.3-70b", "gpt-oss-120b"])


def OpenRouter(settings: dict) -> OpenAICompat:
    # data_collection: deny esclude i fornitori che conservano i testi o li usano per addestrare
    return OpenAICompat(settings, "openrouter", "OpenRouter (gratuito)", "https://openrouter.ai/api/v1", "openrouterKey",
                        "VIVAVOCE_OPENROUTER_BASE", prefer=["deepseek-chat", "deepseek-v3", "llama-3.3-70b", "qwen3", "gemma-3-27b"],
                        prefer_quick=["llama-3.3-70b", "deepseek-chat"], only_free=True,
                        extra={"provider": {"data_collection": "deny"}})


# Pagine ufficiali dove prendere la chiave gratuita (fisse: il client sceglie solo il nome del fornitore)
KEY_PAGES = {"gemini": "https://aistudio.google.com/apikey", "groq": "https://console.groq.com/keys",
             "openrouter": "https://openrouter.ai/settings/keys"}

# Errori dopo i quali si passa al fornitore successivo, senza fermare l'interrogazione
FALLBACK = {"rate_limited", "usage_limit", "upstream", "timeout", "no_vision", "bad_key", "bad_model", "not_logged_in", "not_configured", "refused"}


# =====================================================================  scelta automatica
class Router:
    ORDER = ("claude", "codex", "gemini", "groq", "openrouter")

    def __init__(self, workdir: Path, settings: dict):
        self.settings = settings
        self.claude = ClaudeCode(workdir, settings)
        self.codex = Codex(workdir, settings)
        self.gemini = Gemini(settings)
        self.groq = Groq(settings)
        self.openrouter = OpenRouter(settings)
        self.by_name = {p.name: p for p in (self.claude, self.codex, self.gemini, self.groq, self.openrouter)}

    def statuses(self, refresh: bool = False) -> dict:
        provs = [self.by_name[n].status(refresh) for n in self.ORDER]
        active = self.pick(quiet=True)
        return {"choice": self.settings.get("provider", "auto"), "active": active.name if active else None,
                "providers": provs, "keyPages": KEY_PAGES}

    def _usable(self, p) -> bool:
        if p.name in ("claude", "codex"):
            return bool(p.binary()) and bool(p.status().get("ready"))
        return bool(p.key())

    def chain(self, images: bool = False) -> list:
        """Fornitori da provare in ordine. Con una scelta precisa c'è solo quello; con «auto» tutti quelli pronti."""
        pref = self.settings.get("provider", "auto")
        if pref in self.by_name:
            p = self.by_name[pref]
            ok = bool(p.binary()) if pref in ("claude", "codex") else bool(p.key())
            return [p] if ok else []
        return list(self._lazy(images))

    def _lazy(self, images: bool = False):
        """Come chain() ma controlla un fornitore solo quando serve: il primo pronto risponde senza attese."""
        if self.settings.get("provider", "auto") in self.by_name:
            yield from self.chain(images)
            return
        names = list(self.ORDER)
        if images:  # chi legge le immagini prima; gli altri lavorano sul testo
            names.sort(key=lambda n: not getattr(self.by_name[n], "vision", True))
        for n in names:
            if self._usable(self.by_name[n]):
                yield self.by_name[n]

    def pick(self, quiet: bool = False):
        return next(self._lazy(), None)

    def complete(self, on_switch=None, **kw) -> tuple[str, str]:
        first, i = None, -1
        for i, p in enumerate(self._lazy(images=bool(kw.get("images")))):
            if i and on_switch:
                on_switch(p)
            try:
                return p.complete(**kw), p.name
            except AIError as e:
                if e.code == "cancelled" or e.code not in FALLBACK:
                    raise
                first = first or e
        if i < 0:
            raise AIError("not_configured", "Nessuna AI collegata: apri Impostazioni e collega un'AI.")
        raise first  # il motivo che conta è quello della prima AI, la preferita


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
