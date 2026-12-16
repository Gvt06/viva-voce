"""Collegamento alle AI.

ClaudeCode: usa il comando `claude` installato e collegato dall'utente (Claude Code, con il suo
            account Pro o superiore). Ogni richiesta è un `claude -p` senza strumenti: il programma
            non legge né salva mai le credenziali di Claude.
Gemini:     usa una chiave API gratuita di Google AI Studio incollata dall'utente.

Interfaccia comune: complete(system, messages, tier, images, want_json, on_text, cancel) -> testo.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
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
        return subprocess.run([self.binary(), *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, cwd=self.workdir, creationflags=NO_WINDOW, **extra)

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
        st = {"name": self.name, "label": self.label, "installed": bool(b), "ready": False, "detail": ""}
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
        if os.environ.get("VIVAVOCE_TEST_INSTALLER"):  # solo nei collaudi: un finto installer, niente rete
            cmd = [sys.executable, os.environ["VIVAVOCE_TEST_INSTALLER"]]
        elif IS_WIN:
            cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "irm https://claude.ai/install.ps1 | iex"]
        else:
            cmd = ["/bin/bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"]
        try:
            r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=900, cwd=str(Path.home()), creationflags=NO_WINDOW)
            out = (r.stdout or "") + "\n" + (r.stderr or "")
        except (OSError, subprocess.TimeoutExpired) as e:
            out = str(e)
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
        msg_on = "Accedi con il tuo account Claude nella pagina che si apre nel browser."
        msg_off = "Fatto: torna su Viva voce. Puoi chiudere questa finestra."
        if IS_WIN:
            exe, home, appdata = b, str(Path.home()), os.environ.get("APPDATA", "")
            if exe.lower().startswith(home.lower() + "\\"):
                exe = "%USERPROFILE%" + exe[len(home):]
            elif appdata and exe.lower().startswith(appdata.lower() + "\\"):
                exe = "%APPDATA%" + exe[len(appdata):]
            f = root / "collega-claude.cmd"
            f.write_text("\r\n".join(["@echo off", "chcp 65001 >nul", "title Collega Claude Code", "echo.", f"echo   {msg_on}", "echo.",
                                       f'"{exe}" auth login', "echo.", f"echo   {msg_off}", "pause >nul", ""]), encoding="utf-8", newline="")
            os.startfile(str(f))  # noqa: S606 - apre una finestra del terminale
            return
        f = root / ("collega-claude.command" if sys.platform == "darwin" else "collega-claude.sh")
        f.write_text("\n".join(["#!/bin/bash", "clear", "echo", f"echo '  {msg_on}'", "echo", f'"{b}" auth login', "echo",
                                f"echo '  {msg_off}'", 'read -r -p "  Premi Invio per chiudere. " _', ""]), encoding="utf-8")
        f.chmod(0o755)
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(f)])
            return
        for term in (["x-terminal-emulator", "-e"], ["gnome-terminal", "--"], ["konsole", "-e"], ["xterm", "-e"]):
            if shutil.which(term[0]):
                subprocess.Popen(term + ["bash", str(f)], start_new_session=True)
                return
        raise AIError("no_terminal", f"Apri un terminale e scrivi: {b} auth login")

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
        env = dict(os.environ)
        env.setdefault("DISABLE_AUTOUPDATER", "1")
        # Con una chiave API nell'ambiente Claude Code fatturerebbe a consumo: la tolgo, si usa il piano.
        env.pop("ANTHROPIC_API_KEY", None)
        env.pop("ANTHROPIC_AUTH_TOKEN", None)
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


# =====================================================================  Gemini
class Gemini:
    name = "gemini"
    label = "Gemini (gratuito)"

    def __init__(self, settings: dict):
        self.settings = settings
        self.base = os.environ.get("VIVAVOCE_GEMINI_BASE", "https://generativelanguage.googleapis.com").rstrip("/")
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


# =====================================================================  scelta automatica
class Router:
    def __init__(self, workdir: Path, settings: dict):
        self.settings = settings
        self.claude = ClaudeCode(workdir, settings)
        self.gemini = Gemini(settings)

    def statuses(self, refresh: bool = False) -> dict:
        c = self.claude.status(refresh)
        g = self.gemini.status(refresh)
        active = self.pick(quiet=True)
        return {"choice": self.settings.get("provider", "auto"), "active": active.name if active else None,
                "providers": [c, g]}

    def pick(self, quiet: bool = False):
        pref = self.settings.get("provider", "auto")
        if pref == "claude":
            return self.claude if self.claude.binary() else None
        if pref == "gemini":
            return self.gemini if self.gemini.key() else None
        if self.claude.binary() and self.claude.status().get("ready"):
            return self.claude
        if self.gemini.key():
            return self.gemini
        return None

    def complete(self, **kw) -> tuple[str, str]:
        p = self.pick()
        if not p:
            raise AIError("not_configured", "Nessuna AI collegata: apri Impostazioni e collega Claude Code o Gemini.")
        return p.complete(**kw), p.name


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
