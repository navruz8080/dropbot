"""
SPA-сервер для React Mini App.
- Статика из frontend/dist; остальные пути → index.html (react-router).
- Пути /api/* проксируются на FastAPI (по умолчанию 127.0.0.1:8000; порт: SERVE_API_PORT,
  не BACKEND_PORT — он часто занят другим процессом в .env). С baseURL /api/v1
  запросы с https://app.dropwork.work не уходили «в пустоту» (иначе Network Error).
"""
import os
import http.client
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

DIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend", "dist")
PORT = int(os.environ.get("FRONTEND_PORT", "4173"))
# Только SERVE_API_PORT — не BACKEND_PORT (в окружении часто 8080 и другой HTTP → 404 на /api).
SERVE_API_PORT = int(os.environ.get("SERVE_API_PORT", "8080"))
BACKEND = ("127.0.0.1", SERVE_API_PORT)

# Заголовки, которые нельзя пробрасывать клиенту или которые задаёт клиентский HTTP
_SKIP_REQUEST_HEADERS = frozenset(
    {"host", "connection", "proxy-connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade"}
)
_SKIP_RESPONSE_HEADERS = frozenset({"connection", "transfer-encoding", "keep-alive"})


class SPAHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIST_DIR, **kwargs)

    def end_headers(self):
        path = self.path.split("?")[0]
        # Ответы API уже несут свой Cache-Control. Не подменять его.
        if path.startswith("/api") or path.startswith("/v1"):
            super().end_headers()
            return
        # Имена в /assets/ содержат хеш сборки: их можно держать год.
        # index.html без хеша, его всегда берём заново, иначе останется старый бандл.
        if path.startswith("/assets/"):
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        elif path in ("/", "/index.html") or path.endswith(".html"):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
        super().end_headers()

    def _proxy_to_api(self) -> bool:
        # /api/* — основной путь; /v1/* — зеркало API без /api (webapp/main.py), нужно для retry фронта при 404.
        p = self.path.split("?")[0]
        if not (p.startswith("/api") or p.startswith("/v1")):
            return False

        body = None
        if self.command in ("POST", "PUT", "PATCH"):
            n = int(self.headers.get("Content-Length", 0) or 0)
            if n > 0:
                body = self.rfile.read(n)

        hout = {}
        for k, v in self.headers.items():
            if k.lower() in _SKIP_REQUEST_HEADERS:
                continue
            hout[k] = v

        try:
            conn = http.client.HTTPConnection(*BACKEND, timeout=180)
            conn.request(self.command, self.path, body=body, headers=hout)
            res = conn.getresponse()
            self.send_response(res.status)
            for hk, hv in res.getheaders():
                if hk.lower() in _SKIP_RESPONSE_HEADERS:
                    continue
                self.send_header(hk, hv)
            self.end_headers()
            data = res.read()
            if data:
                self.wfile.write(data)
            conn.close()
        except OSError as e:
            self.send_error(502, f"API unavailable: {e}")
        return True

    def do_OPTIONS(self):
        if self._proxy_to_api():
            return
        self.send_error(404)

    def do_GET(self):
        if self._proxy_to_api():
            return
        path = self.path.split("?")[0]
        full = os.path.join(DIST_DIR, path.lstrip("/"))
        if "." in os.path.basename(path) and os.path.exists(full):
            super().do_GET()
        else:
            self.path = "/index.html"
            super().do_GET()

    def do_HEAD(self):
        if self._proxy_to_api():
            return
        path = self.path.split("?")[0]
        full = os.path.join(DIST_DIR, path.lstrip("/"))
        if "." in os.path.basename(path) and os.path.exists(full):
            super().do_HEAD()
        else:
            self.path = "/index.html"
            super().do_HEAD()

    def do_POST(self):
        if self._proxy_to_api():
            return
        self.send_error(404)

    def do_PUT(self):
        if self._proxy_to_api():
            return
        self.send_error(404)

    def do_PATCH(self):
        if self._proxy_to_api():
            return
        self.send_error(404)

    def do_DELETE(self):
        if self._proxy_to_api():
            return
        self.send_error(404)

    def log_message(self, fmt, *args):
        pass


class SPAServer(ThreadingHTTPServer):
    """Один медленный запрос к API не должен останавливать остальные экраны."""

    daemon_threads = True
    request_queue_size = 128


if __name__ == "__main__":
    os.chdir(DIST_DIR)
    print(
        f"SPA server + /api proxy -> http://{BACKEND[0]}:{SERVE_API_PORT} "
        f"(set SERVE_API_PORT to change) on http://127.0.0.1:{PORT}"
    )
    SPAServer(("127.0.0.1", PORT), SPAHandler).serve_forever()
