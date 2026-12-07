"""
Публичная витрина www.dropwork.work.
Статика из site/; маршруты /uslugi /sotrudnichestvo /zapreshhenka → index.html.
Порт по умолчанию 4174 — не 4173 (Mini App) и не 8000 (finance).
"""
import os
from http.server import HTTPServer, SimpleHTTPRequestHandler

SITE_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("SITE_PORT", "4174"))

SPA_PATHS = {
    "/",
    "/uslugi",
    "/sotrudnichestvo",
    "/zapreshhenka",
    "/privacy",
    "/index.html",
}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=SITE_DIR, **kwargs)

    def end_headers(self):
        p = self.path.split("?")[0]
        if p in SPA_PATHS or p.endswith((".html", ".js", ".css")):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
        super().end_headers()

    def _redirect_apex(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0].strip().lower().rstrip(".")
        if host != "dropwork.work":
            return False
        target = "https://www.dropwork.work" + (self.path or "/")
        self.send_response(301)
        self.send_header("Location", target)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        return True

    def do_HEAD(self):
        if self._redirect_apex():
            return
        return super().do_HEAD()

    def do_GET(self):
        if self._redirect_apex():
            return
        raw = self.path.split("?")[0]
        path = raw.rstrip("/") or "/"
        if path in SPA_PATHS or path == "/index.html":
            self.path = "/index.html"
        return super().do_GET()


if __name__ == "__main__":
    httpd = HTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Drop site http://127.0.0.1:{PORT}", flush=True)
    httpd.serve_forever()
