"""Servidor local (stdlib): API v1, SSE, proxy del mapa base y la interfaz web.

Seguridad local:
- escucha en 127.0.0.1 por defecto;
- CSP 'self' (el navegador solo habla con este servidor; las claves de terceros nunca salen del backend);
- las peticiones POST exigen JSON y, si traen cabecera Origin, que coincida con este servidor (anti-CSRF);
- cuerpo máximo 64 KB; rutas de archivos estáticos confinadas a apps/web.
"""
from __future__ import annotations

import base64
import gzip
import hmac
import json
import mimetypes
import os
import re
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from .. import config, simulation, users
from ..live import bus
from ..map import basemaps, ofm_proxy
from ..weather import overlays as wx_overlays
from ..sources import registry
from . import api

CSP = ("default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
       "script-src 'self'; worker-src 'self' blob:; connect-src 'self'; font-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
MAX_BODY = 64 * 1024
MAX_AUDIO = 8 * 1024 * 1024
_CSP_CACHE = {"t": 0.0, "v": CSP}


def csp() -> str:
    """CSP 'self'; si el usuario habilitó la voz Realtime, se añade SOLO ese origen a connect-src (WebRTC/SDP)."""
    if time.time() - _CSP_CACHE["t"] > 5:
        from ..ai import voice
        extra = " ".join(voice.connect_origins())
        _CSP_CACHE.update(t=time.time(), v=CSP.replace("connect-src 'self'", f"connect-src 'self' {extra}".rstrip()))
    return _CSP_CACHE["v"]
TILE_RX = re.compile(r"^/api/v1/intel/traffic/tiles/(\d{1,2})/(\d{1,7})/(\d{1,7})\.png$")
FLOW_RX = re.compile(r"^/api/v1/intel/traffic/flow/(\d{1,2})/(\d{1,7})/(\d{1,7})\.pbf$")
WX_TILE_RX = re.compile(r"^/api/v1/intel/weather/tiles/(gibs|senamhi|owm|tomorrow)/([a-z0-9_]{1,24})/(\d{1,2})/(\d{1,7})/(\d{1,7})\.(png|jpg)$")
SNAP_RX = re.compile(r"^/api/v1/intel/vision/snap/([0-9a-f]{6,16})/(\d{1,2})\.jpg$")
BASE_TILE_RX = re.compile(r"^/tiles/base/([a-z0-9]{1,12})/(\d{1,2})/(\d{1,7})/(\d{1,7})$")
IMAGE_TILE_RX = re.compile(r"^/api/v1/imagery/tiles/([A-Za-z0-9_]{1,80})/(\d{1,2})/(\d{1,7})/(\d{1,7})\.png$")
CLOUD_TILE_RX = re.compile(r"^/api/v1/intel/weather/clouds/tiles/(\d{1,2})/(\d{1,7})/(\d{1,7})\.png$")
STREET_IMAGE_RX = re.compile(r"^/api/v1/street/image/(\d{1,30})$")
OVERLAY_RX = re.compile(r"^/api/v1/intel/overlays/([a-z_]{2,32})/(\d{1,2})/(\d{1,7})/(\d{1,7})\.png$")
BUILDINGS_RX = re.compile(r"^/api/v1/intel/buildings/(\d{1,2})/(\d{1,7})/(\d{1,7})\.pbf$")
STREET_TILE_RX = re.compile(r"^/api/v1/street/tiles/(\d{1,2})/(\d{1,7})/(\d{1,7})\.pbf$")


def _public_origin(host: str, port: int, scheme: str) -> str:
    safe_host = host if re.fullmatch(r"[A-Za-z0-9.\-\[\]:]+", host) else f"127.0.0.1:{port}"
    safe_scheme = scheme.lower() if scheme.lower() in ("http", "https") else "http"
    return f"{safe_scheme}://{safe_host}"


_GZ: dict[int, bytes] = {}  # cuerpos ya comprimidos (límites, catálogos): no se recomprimen en cada pedido
_AUTH_FAILURES: dict[str, tuple[int, float]] = {}
_AUTH_FAILURES_LOCK = threading.Lock()
_AUTH_WINDOW_SECONDS = 300
_AUTH_MAX_FAILURES = 10


def _gzip(body: bytes) -> bytes:
    k = hash(body)
    z = _GZ.get(k)
    if z is None:
        z = gzip.compress(body, 5)
        if len(_GZ) > 96:
            _GZ.pop(next(iter(_GZ)))
        _GZ[k] = z
    return z


class Handler(BaseHTTPRequestHandler):
    server_version = "MapaPeruAnalitico/0.1"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # silencio salvo errores
        if config.setting("debug"):
            super().log_message(fmt, *args)

    # ── salida ────────────────────────────────────────────────────────────
    def _send(self, status: int, body: bytes, ctype: str, cache: str = "no-store", compress: bool = True,
              extra_headers: dict[str, str] | None = None):
        if compress and len(body) > 1400 and "gzip" in (self.headers.get("Accept-Encoding") or "") and \
                not ctype.startswith(("image/", "application/x-protobuf", "font/")):
            body = _gzip(body)
            self.send_response(status)
            self.send_header("Content-Encoding", "gzip")
        else:
            self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        if getattr(self, "_etag", None):
            self.send_header("ETag", self._etag)
            self._etag = None
        self.send_header("Content-Security-Policy", csp())
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, data, cache: str = "no-store"):
        self._send(status, json.dumps(data, ensure_ascii=False, default=str).encode("utf-8"),
                   "application/json; charset=utf-8", cache)

    # ── entrada ───────────────────────────────────────────────────────────
    def do_HEAD(self):
        self.do_GET()

    def _authorized(self, path: str, method: str) -> bool:
        expected = os.environ.get("PI_PUBLIC_ACCESS_PASSWORD", "")
        if not expected or (path == "/api/v1/health" and method in ("GET", "HEAD")):
            return True
        now = time.monotonic()
        client = self.client_address[0]
        with _AUTH_FAILURES_LOCK:
            previous = _AUTH_FAILURES.get(client)
            throttled = bool(previous and now - previous[1] < _AUTH_WINDOW_SECONDS and
                              previous[0] >= _AUTH_MAX_FAILURES)
        if throttled:
            return self._auth_challenge(429, b"Demasiados intentos.", retry_after=True)
        header = self.headers.get("Authorization", "")
        scheme, _, token = header.partition(" ")
        try:
            credentials = base64.b64decode(token, validate=True).decode("utf-8") if scheme.lower() == "basic" else ""
        except (ValueError, UnicodeDecodeError):
            credentials = ""
        _, separator, supplied = credentials.partition(":")
        if separator and hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8")):
            with _AUTH_FAILURES_LOCK:
                _AUTH_FAILURES.pop(client, None)
            return True
        with _AUTH_FAILURES_LOCK:
            attempts, started = _AUTH_FAILURES.get(client, (0, now))
            if now - started >= _AUTH_WINDOW_SECONDS:
                attempts, started = 0, now
            attempts += 1
            _AUTH_FAILURES[client] = (attempts, started)
            if len(_AUTH_FAILURES) > 4096:
                _AUTH_FAILURES.clear()
                _AUTH_FAILURES[client] = (attempts, started)
        limited = attempts >= _AUTH_MAX_FAILURES
        body = b"Demasiados intentos." if limited else b"Se requiere autenticacion."
        return self._auth_challenge(429 if limited else 401, body, retry_after=limited)

    def _auth_challenge(self, status: int, body: bytes, retry_after: bool = False) -> bool:
        self._send(status, body, "text/plain; charset=utf-8", extra_headers={
            "WWW-Authenticate": 'Basic realm="Mapa Peru Analitico", charset="UTF-8"',
            **({"Retry-After": str(_AUTH_WINDOW_SECONDS)} if retry_after else {}),
        })
        return False

    def _identify(self, path: str) -> bool:
        """Usuario local de la petición (§8). Con usuarios creados, la API exige sesión salvo salud y autenticación."""
        user = users.resolve(self.headers.get("Cookie"))
        users.current.set(user)
        if user is None and path.startswith("/api/") and path != "/api/v1/health" and not path.startswith("/api/v1/auth/"):
            self._json(401, {"error": "Inicia sesión para continuar", "login": True})
            return False
        return True

    def do_GET(self):
        url = urlparse(self.path)
        path = url.path
        if not self._authorized(path, self.command):
            return
        if not self._identify(path):
            return
        try:
            if path == "/api/v1/stream":
                return self._sse()
            query = parse_qs(url.query)
            if path == "/api/v1/imagery/crop":
                from ..imagery import service
                image_id = api._one(query, "id", "")
                data = api._provider_call(service.crop_geotiff, image_id, api._one(query, "bbox"), api._one(query, "geometry"))
                return self._send(200, data, "image/tiff", compress=False,
                                  extra_headers={"Content-Disposition": 'attachment; filename="sentinel2-recorte.tif"'})
            m = IMAGE_TILE_RX.fullmatch(path)
            if m:
                from ..imagery import service
                data = api._provider_call(service.render_tile, m[1], int(m[2]), int(m[3]), int(m[4]))
                return self._send(200, data, "image/png", "max-age=86400", compress=False)
            m = CLOUD_TILE_RX.fullmatch(path)
            if m:
                from ..weather import clouds
                data = api._provider_call(clouds.tile, *map(int, m.groups()), api._one(query, "time"), api._one(query, "key") == "1")
                return self._send(200, data, "image/png", "max-age=600", compress=False)
            m = OVERLAY_RX.fullmatch(path)
            if m:
                from ..map import overlays
                data = api._provider_call(overlays.tile, m[1], *map(int, m.groups()[1:]))
                return self._send(200, data, "image/png", "max-age=86400", compress=False) if data else self._send(204, b"", "image/png")
            m = BUILDINGS_RX.fullmatch(path)
            if m:
                from ..map import buildings
                data = api._provider_call(buildings.tile, *map(int, m.groups()))
                return self._send(200, data, "application/x-protobuf", "max-age=604800", compress=False) if data else self._send(204, b"", "application/x-protobuf")
            m = STREET_IMAGE_RX.fullmatch(path)
            if m:
                from ..live import street_imagery
                data, ctype = api._provider_call(street_imagery.thumbnail, m[1], api._one(query, "size", "") == "2048")
                return self._send(200, data, ctype, "max-age=300", compress=False)
            m = STREET_TILE_RX.fullmatch(path)
            if m:
                from ..live import street_imagery
                data = api._provider_call(street_imagery.coverage_tile, *map(int, m.groups()))
                return self._send(200, data, "application/x-protobuf", "max-age=86400", compress=False) if data else self._send(204, b"", "application/x-protobuf")
            m = TILE_RX.match(path)
            if m:
                data = api.TRAFFIC.tile(*map(int, m.groups()))
                return self._send(200, data, "image/png", "max-age=60") if data else self._send(204, b"", "image/png")
            m = FLOW_RX.fullmatch(path)
            if m:
                data = api._provider_call(api.TRAFFIC.flow_vector, *map(int, m.groups()))
                return self._send(200, data, "application/x-protobuf", "max-age=60", compress=False) if data else self._send(204, b"", "application/x-protobuf")
            m = WX_TILE_RX.match(path)
            if m:
                r = wx_overlays.tile(m[1], m[2], int(m[3]), int(m[4]), int(m[5]), api._one(query, "date"))
                if r is None:
                    return self._send(404, b"", "text/plain")
                return self._send(200 if r[0] else 204, r[0], r[1], "max-age=900")
            if path == "/api/v1/municipal/logo":
                from .. import municipal
                lg = municipal.logo() if simulation.is_local() else None
                return self._send(200, lg[0], lg[1], "no-cache", compress=False) if lg else self._send(404, b"", "text/plain")
            m = SNAP_RX.match(path)
            if m:
                data, ctype = api.vision_snapshot(m[1], int(m[2]))
                return self._send(200, data, ctype, "no-store")
            m = BASE_TILE_RX.match(path)
            if m:
                r = basemaps.tile(m[1], int(m[2]), int(m[3]), int(m[4]))
                return self._send(200, r[0], r[1], "max-age=2592000") if r else self._send(404, b"", "text/plain")
            if path.startswith("/api/"):
                return self._json(200, api.route_get(path, parse_qs(url.query)))
            if path.startswith("/geo/") and path.endswith(".geojson"):
                data = api.boundaries(path[5:-8])
                return self._send(200, data, "application/geo+json", "max-age=86400") if data else self._json(404, {"error": "no existe"})
            if path.startswith("/ofm/"):
                host = self.headers.get("Host") or f"127.0.0.1:{self.server.server_port}"
                scheme = os.environ.get("PI_PUBLIC_SCHEME", "http")
                r = ofm_proxy.get(unquote(path[5:]), origin=_public_origin(host, self.server.server_port, scheme))
                if not r:
                    return self._send(404, b"", "text/plain")
                cache = "max-age=31536000, immutable" if path.endswith((".pbf", ".png")) else "no-cache"
                return self._send(200, r[0], r[1], cache)
            return self._static(path)
        except (api.ApiError, users.AuthError) as e:
            self._json(e.status, {"error": str(e)})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            self._json(500, {"error": "error interno"})

    def do_POST(self):
        if not self._authorized(urlparse(self.path).path, self.command):
            return
        if not self._identify(urlparse(self.path).path):
            return
        try:
            origin = self.headers.get("Origin")
            host = self.headers.get("Host")
            if origin and urlparse(origin).netloc != host:
                return self._json(403, {"error": "origen no permitido"})
            path = urlparse(self.path).path
            if path == "/api/v1/ai/voice/stt":  # audio binario del micrófono
                ctype = (self.headers.get("Content-Type") or "").split(";")[0]
                if not ctype.startswith("audio/"):
                    return self._json(415, {"error": "se requiere audio/*"})
                n = int(self.headers.get("Content-Length") or 0)
                if n <= 0 or n > MAX_AUDIO:
                    return self._json(413, {"error": "audio vacío o mayor a 8 MB"})
                from ..ai import gateway, voice
                try:
                    return self._json(200, voice.stt(self.rfile.read(n), ctype))
                except gateway.GatewayError as e:
                    return self._json(409, {"error": f"{e.code}: {e}"})
            if path == "/api/v1/ai/voice/tts":
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_BODY or "application/json" not in (self.headers.get("Content-Type") or ""):
                    return self._json(400, {"error": "JSON {text}"})
                from ..ai import gateway, voice
                body = json.loads(self.rfile.read(n) or b"{}")
                try:
                    audio, meta = voice.tts(str(body.get("text") or ""))
                except gateway.GatewayError as e:
                    return self._json(409, {"error": f"{e.code}: {e}"})
                if audio is None:
                    return self._json(200, meta)
                return self._send(200, audio, "audio/mpeg", "no-store", compress=False)
            if "application/json" not in (self.headers.get("Content-Type") or ""):
                return self._json(415, {"error": "se requiere JSON"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._json(413, {"error": "cuerpo demasiado grande"})
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                return self._json(400, {"error": "se esperaba un objeto JSON"})
            if path == "/api/v1/local/shutdown":
                # cerrar el mapa: solo instalación local y solo desde esta misma PC (no deja el proceso cargando de fondo)
                if not simulation.is_local() or self.client_address[0] not in ("127.0.0.1", "::1"):
                    return self._json(403, {"error": "Solo en la instalación local, desde esta PC"})
                srv = self.server
                threading.Timer(0.4, srv.shutdown).start()
                print("Cierre pedido desde el mapa. Deteniendo…", flush=True)
                return self._json(200, {"ok": True, "message": "Mapa cerrado. Puedes cerrar esta pestaña."})
            if path == "/api/v1/auth/login":
                if not simulation.is_local():
                    return self._json(403, {"error": "Disponible solo en la instalación local"})
                token, user = users.login(body.get("name"), body.get("pin"))
                cookie = f"pi_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={users.SESSION_TTL}"
                return self._send(200, json.dumps({"user": user}, ensure_ascii=False).encode(), "application/json; charset=utf-8",
                                  extra_headers={"Set-Cookie": cookie})
            if path == "/api/v1/auth/logout":
                users.logout(self.headers.get("Cookie"))
                return self._send(200, b'{"ok": true}', "application/json; charset=utf-8",
                                  extra_headers={"Set-Cookie": "pi_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"})
            self._json(200, api.route_post(urlparse(self.path).path, body))
        except (api.ApiError, users.AuthError) as e:
            self._json(e.status, {"error": str(e)})
        except ValueError as e:
            self._json(400, {"error": f"JSON inválido: {e}"})
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            self._json(500, {"error": "error interno"})

    def _static(self, path: str):
        if path in ("", "/"):
            path = "/index.html"
        target = (config.WEB / path.lstrip("/")).resolve()
        if config.WEB.resolve() not in target.parents or not target.is_file():
            return self._send(404, "No encontrado".encode(), "text/plain; charset=utf-8")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        cache = "no-cache" if target.suffix in (".html", ".js", ".css", ".json", ".geojson") else "max-age=604800"
        st = target.stat()
        etag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
        if self.headers.get("If-None-Match") == etag:  # recarga local: 304 sin volver a enviar el archivo
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", cache)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._etag = etag
        self._send(200, target.read_bytes(), ctype, cache)

    def _sse(self):
        q = bus.subscribe()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(b"retry: 5000\n\n")
            self.wfile.flush()
            while True:
                try:
                    msg = q.get(timeout=20)
                except Exception:  # noqa: BLE001 — latido para mantener viva la conexión
                    msg = ": ping\n\n"
                self.wfile.write(msg.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            bus.unsubscribe(q)
            self.close_connection = True


def run(host: str = "127.0.0.1", port: int = 8360, live: bool = True, open_browser: bool = False) -> None:
    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("font/woff2", ".woff2")
    mimetypes.add_type("application/geo+json", ".geojson")
    config.ensure_dirs()
    registry.sync()
    if live:
        from ..live import load_all
        load_all()
    def _warm():
        time.sleep(120)  # después del arranque: no compite con la primera carga del mapa
        try:
            from ..analytics import patterns
            patterns.warmup()
        except Exception:  # noqa: BLE001 — opcional
            pass
    if config.setting("warm_patterns", "0") == "1":
        threading.Thread(target=_warm, name="warmup", daemon=True).start()
    srv = ThreadingHTTPServer((host, port), Handler)
    srv.daemon_threads = True
    url = f"http://{host}:{port}/"
    print(f"Mapa Perú Analítico en {url}  (Ctrl+C para detener)", flush=True)
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("Detenido.")
    finally:
        srv.server_close()
        time.sleep(0.1)
