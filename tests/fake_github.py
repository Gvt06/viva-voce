"""La pagina «ultima Release» di GitHub, finta (vv/novita.py). STATE["rel"] è la risposta: un oggetto, un testo qualunque, o un codice di errore."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATE = {"rel": 404, "seen": []}
DOWN = "https://github.com/Gvt06/viva-voce/releases/download/"
FILES = ("Viva.voce.Setup.exe", "Viva.voce.Mac.Apple.Silicon.dmg", "Viva.voce.Mac.Intel.dmg")


def release(v, body="Novità: ora il docente aspetta che tu finisca.\nWindows: scarica…", files=FILES):
    return {"tag_name": f"v{v}", "html_url": f"https://github.com/Gvt06/viva-voce/releases/tag/v{v}", "body": body,
            "assets": [{"name": n, "browser_download_url": f"{DOWN}v{v}/{n}"} for n in files]}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        STATE["seen"].append({"path": self.path, "headers": dict(self.headers)})
        rel = STATE["rel"]
        body = json.dumps(rel).encode() if isinstance(rel, (dict, list)) else str(rel).encode()
        self.send_response(rel if isinstance(rel, int) else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}"
