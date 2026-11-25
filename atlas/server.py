from __future__ import annotations
from .i18n import tr

import json
import math
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .catalog import Catalog, validate_view
from .tiles import TileRenderer, manifest
from .timeline import DateFilter,date_summary
from .search_filter import SearchScoreCache
from .i18n import javascript as translation_script
from .web_assets import read_asset

WEB = Path(__file__).parent / "web"
ASSETS = {"": ("index.html", "text/html; charset=utf-8"),
          "app.js": ("app.js", "text/javascript; charset=utf-8"),
          "style.css": ("style.css", "text/css; charset=utf-8"),
          "vendor/openseadragon.min.js": ("vendor/openseadragon.min.js", "text/javascript; charset=utf-8"),
          "vendor/qwebchannel.js": ("vendor/qwebchannel.js", "text/javascript; charset=utf-8")}


class MapServer:
    """Read-only HTTP API; native side effects stay on the Qt WebChannel."""

    def __init__(self, project):
        self.project = Path(project)
        self.search_scores = SearchScoreCache()
        self.token = secrets.token_urlsafe(32)
        self.renderer = TileRenderer(project)
        self.slots = threading.BoundedSemaphore(4)
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def respond(self, status, data, content_type="application/json; charset=utf-8", cache=False):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "private,max-age=86400,immutable" if cache else "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Security-Policy", "default-src 'self' qrc:; script-src 'self' qrc:; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                parsed = urlparse(self.path)
                prefix = f"/{owner.token}/"
                if self.headers.get("Host") != f"127.0.0.1:{owner.port}" or not parsed.path.startswith(prefix):
                    self.respond(404, b"{}")
                    return
                route = parsed.path[len(prefix):]
                try:
                    if route == 'i18n.js':
                        self.respond(200, translation_script(), 'text/javascript; charset=utf-8')
                    elif route in ASSETS:
                        path, mime = ASSETS[route]
                        self.respond(200, read_asset(path), mime)
                    elif route == "manifest":
                        params=parse_qs(parsed.query)
                        view = validate_view(params.get("view",["similarity"])[0])
                        with Catalog(owner.project, readonly=True) as catalog:
                            self.respond(200, json.dumps(manifest(catalog,view,DateFilter.from_query(params),owner.search_scores.from_query(params))).encode())
                    elif route == 'timeline':
                        with Catalog(owner.project,readonly=True) as catalog:
                            self.respond(200,json.dumps(date_summary(catalog)).encode())
                    elif route == "hit":
                        params = parse_qs(parsed.query)
                        view = validate_view(params.get("view",["similarity"])[0])
                        x, y = float(params["x"][0]), float(params["y"][0])
                        if not math.isfinite(x) or not math.isfinite(y):
                            raise ValueError(tr('Koordinaten'))
                        with Catalog(owner.project, readonly=True) as catalog:
                            row = catalog.hit(x, y,view,DateFilter.from_query(params),owner.search_scores.from_query(params))
                            hit = {"id": row["id"], "path": row["path"]} if row else None
                            self.respond(200, json.dumps(hit).encode())
                    elif route == "folders":
                        params = parse_qs(parsed.query)
                        owner.search_scores.from_query(params)
                        values = [float(params[k][0]) for k in ("x0","y0","x1","y1","scale")]
                        if not all(math.isfinite(v) for v in values) or values[-1]<=0:
                            raise ValueError(tr('Ungültiger Ausschnitt'))
                        with Catalog(owner.project,readonly=True) as catalog:
                            regions = [dict(row) for row in catalog.regions(*values)]
                        self.respond(200,json.dumps(regions).encode())
                    elif route.startswith("tile/"):
                        parts = route.split("/")
                        view = "similarity"
                        if len(parts) == 6:
                            view = validate_view(parts.pop(1))
                        if len(parts) != 5 or not parts[-1].endswith(".png"):
                            raise ValueError(tr('Kachel'))
                        revision, level, x, y = map(int, [*parts[1:4], parts[4][:-4]])
                        if not owner.slots.acquire(timeout=10):
                            self.respond(503, b"{}")
                            return
                        try:
                            params = parse_qs(parsed.query)
                            data = owner.renderer.render(revision, level, x, y,view,DateFilter.from_query(params),owner.search_scores.from_query(params))
                        finally:
                            owner.slots.release()
                        self.respond(200, data, "image/png", cache=True)
                    else:
                        self.respond(404, b"{}")
                except (ValueError, KeyError, IndexError):
                    self.respond(400, b'{"error":"Invalid request"}')
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                except Exception:
                    self.respond(500, b'{"error":"Kachelanfrage fehlgeschlagen"}')

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.http.daemon_threads = True
        self.port = self.http.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/{self.token}/"
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True, name="atlas-http")
        self.thread.start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=2)
