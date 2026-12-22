"""Azure AI Speech finto per i collaudi: nessuna quota consumata.
La chiave «chiave-giusta» funziona; il testo «QUOTA» dà 429, «GUASTO» dà 500, `fail` guasta tutto. Le richieste vanno in AzureFinto.seen."""
import io
import re
import threading
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def wav(seconds=0.4):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
        w.writeframes(b"\x00\x01" * int(24000 * seconds))
    return b.getvalue()


class AzureFinto:
    def __init__(self):
        seen, outer, self.fail = [], self, 0  # fail: codice HTTP per tutte le richieste (prova del ripiego)
        self.seen = seen

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
                voice = re.search(r'name="([^"]+)"', body)
                text = re.sub(r"<[^>]+>", "", body)
                seen.append({"path": self.path, "key": self.headers.get("Ocp-Apim-Subscription-Key"), "voice": voice and voice.group(1),
                             "type": self.headers.get("Content-Type"), "format": self.headers.get("X-Microsoft-OutputFormat"), "text": text})
                code, out = 200, wav(max(0.4, len(text) * 0.05))  # come il Kokoro finto: frasi lunghe, audio lungo
                if self.path != "/cognitiveservices/v1":
                    code, out = 404, b""
                elif self.headers.get("Ocp-Apim-Subscription-Key") != "chiave-giusta":
                    code, out = 401, b""
                elif outer.fail:
                    code, out = outer.fail, b""
                elif "QUOTA" in text:
                    code, out = 429, b""
                elif "GUASTO" in text:
                    code, out = 500, b""
                self.send_response(code)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
