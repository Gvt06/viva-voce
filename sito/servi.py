"""Il sito su questo computer, con le stesse intestazioni che avrà su Cloudflare Pages (_headers). Serve a provarlo.

    python sito/servi.py [cartella] [porta]      di partenza dist-sito/ e 8790
"""
from __future__ import annotations

import functools
import http.server
import sys
from pathlib import Path


class Server(http.server.ThreadingHTTPServer):  # non quello di vv.server: vuole PyMuPDF, che il Python del computer può non avere
    allow_reuse_address = sys.platform != "win32"  # su Windows due programmi si dividerebbero la porta

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # la pagina si è chiusa a metà risposta: non è un guasto
            super().handle_error(request, client_address)


def headers(folder: Path) -> list[tuple[str, list[tuple[str, str]]]]:
    out: list = []
    for line in (folder / "_headers").read_text("utf-8").splitlines():
        if line.startswith("/"):
            out.append((line.strip(), []))
        elif line.strip():
            k, v = line.strip().split(": ", 1)
            out[-1][1].append((k, v))
    return out


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
                      ".wasm": "application/wasm", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json", ".whl": "application/zip"}

    def log_message(self, *a):
        pass

    def end_headers(self):
        path = self.path.split("?")[0]
        for start, rows in headers(Path(self.directory)):
            for k, v in rows if path == start or start.endswith("*") and path.startswith(start[:-1]) else []:
                self.send_header(k, v)
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def serve(folder: Path, port: int = 0, handler=Handler) -> Server:
    return Server(("127.0.0.1", port), functools.partial(handler, directory=str(folder)))


if __name__ == "__main__":
    srv = serve(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "dist-sito", int(sys.argv[2]) if len(sys.argv) > 2 else 8790)
    print(f"Il sito è su http://127.0.0.1:{srv.server_address[1]}/ (Ctrl+C per fermarlo)", flush=True)
    srv.serve_forever()
