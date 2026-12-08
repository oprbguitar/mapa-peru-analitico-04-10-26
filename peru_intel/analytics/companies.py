"""Empresas en el mapa: solo personas jurídicas activas (padrón RUC SUNAT consolidado en el Portal de Empresas local).

Orígenes, en orden:
1. Base completa local (`PI_EMPRESAS_DB` o D:\\databases\\portal\\empresas_full.db) — todas las personas jurídicas con coordenadas.
2. Extracto publicado `data/normalized/empresas_mapa.sqlite` (comercio exterior, web propia, ≥ 20 trabajadores o entidad pública).

En línea solo personas jurídicas (RUC 20). En la instalación LOCAL, con la base completa del propietario, también
RUC 10 (persona natural con negocio): RUC, nombre o razón, rubro, dirección fiscal y estado del padrón SUNAT.
Nunca se devuelven teléfonos, correos, WhatsApp, redes ni representantes.
«Contrastar con la web»: descarga la portada pública declarada por la empresa y compara su texto con el rubro CIIU;
el resultado es una comparación automática de palabras (no una verificación legal).
"""
from __future__ import annotations

import html
import ipaddress
import os
import re
import socket
import sqlite3
import threading
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from .. import config

FULL_DB = Path(os.environ.get("PI_EMPRESAS_DB", r"D:\databases\portal\empresas_full.db"))
EXTRACT = config.DATA / "normalized" / "empresas_mapa.sqlite"
FIELDS = ("ruc", "razon_social", "nombre_comercial", "ciiu_codigo", "ciiu_descripcion", "rubro_normalizado", "comercio_exterior",
          "sitio_web", "num_trabajadores", "direccion_fiscal", "ubigeo", "departamento", "provincia", "distrito", "latitud",
          "longitud", "condicion_domicilio", "buen_contribuyente", "es_entidad_publica", "productos_servicios", "tipo_contribuyente",
          "fecha_inscripcion", "num_contratos", "monto_contratado")
_LOCAL = threading.local()


def _conn():
    c = getattr(_LOCAL, "c", None)
    if c is None:
        if FULL_DB.exists() and os.environ.get("PI_EMPRESAS_FULL", "1") == "1":
            c = sqlite3.connect(f"file:{FULL_DB.as_posix()}?mode=ro", uri=True, check_same_thread=False)
            c.execute("PRAGMA query_only=1")
            _LOCAL.kind = "completa"
        elif EXTRACT.exists():
            c = sqlite3.connect(f"file:{EXTRACT.as_posix()}?mode=ro", uri=True, check_same_thread=False)
            _LOCAL.kind = "extracto"
        else:
            return None
        _LOCAL.c = c
    return c


def status() -> dict:
    c = _conn()
    return {"available": bool(c), "origin": getattr(_LOCAL, "kind", None),
            "note": "Solo personas jurídicas activas; sin datos de personas naturales."}


def _row(r) -> dict:
    d = dict(zip(FIELDS, r))
    return d


def _local() -> bool:
    from ..simulation import is_local
    return is_local() and getattr(_LOCAL, "kind", None) == "completa"


def natural_allowed() -> bool:
    _conn()
    return _local()


def in_bbox(bbox: list[float], rubro: str | None = None, comex: bool = False, limit: int = 1500, tipo: str = "juridica") -> dict:
    c = _conn()
    if not c:
        return {"available": False, "items": []}
    w, s, e, n = bbox
    if (e - w) * (n - s) > 4.0:
        return {"available": True, "items": [], "zoom_in": True, "origin": _LOCAL.kind}
    if tipo in ("natural", "todas") and _local():
        nat = _naturals_bbox(c, bbox, min(limit, 3000))
    else:
        nat, tipo = [], "juridica"
    items = [] if tipo == "natural" else _juridicas_bbox(c, bbox, rubro, comex, min(limit, 3000))
    if rubro:
        nat = [it for it in nat if it.get("rubro_normalizado") == rubro]
    if comex:
        nat = []
    truncated = len(items) >= min(limit, 3000) or len(nat) >= min(limit, 3000)
    items += nat
    for it in items:
        it["tipo"] = "natural" if str(it["ruc"]).startswith("10") else "juridica"
    return {"available": True, "origin": _LOCAL.kind, "items": items, "tipo": tipo, "natural_allowed": _local(),
            "natural_geo": geo_status() if _local() else None, "truncated": truncated,
            "provenance": {"publisher": "SUNAT (padrón RUC) · Aduanet · sitios web declarados · OpenStreetMap", "nature": "oficial",
                           "geographic_level": "punto geocodificado (dirección fiscal)",
                           "transformation": "Portal de Empresas local: geocodificación de la dirección fiscal; filtro activo. "
                                             "RUC 10: geocodificador local sobre calles y números de OSM (campo precision)"}}


def _juridicas_bbox(c, bbox, rubro, comex, limit) -> list[dict]:
    w, s, e, n = bbox
    cond, args = ["latitud BETWEEN ? AND ?", "longitud BETWEEN ? AND ?"], [s, n, w, e]
    idx = ""
    if _LOCAL.kind == "completa":
        cond += ["tipo_persona = 'Persona Juridica'", "estado_ruc = 'ACTIVO'"]
        idx = "INDEXED BY ix_emp_mapa"
    if rubro:
        cond.append("rubro_normalizado = ?")
        args.append(rubro)
    if comex:
        cond.append("comercio_exterior IS NOT NULL")
    sel = ", ".join(FIELDS[:16])
    rows = c.execute(f"SELECT {sel} FROM empresa {idx} WHERE {' AND '.join(cond)} LIMIT ?", (*args, limit)).fetchall()
    return [dict(zip(FIELDS[:16], r)) for r in rows]


# RUC 10 geocodificados en esta PC por scripts/geocode_ruc10.py (nunca se versiona ni se despliega)
GEO_DB = config.DATA / "local" / "ruc10_geo.sqlite"


def _geo():
    g = getattr(_LOCAL, "g", None)
    if g is None and GEO_DB.exists():
        g = sqlite3.connect(f"file:{GEO_DB.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        _LOCAL.g = g
    return g


def geo_status() -> dict:
    g = _geo()
    if not g:
        return {"available": False, "note": "Ejecuta scripts/geocode_ruc10.py en esta PC para ubicar los RUC 10."}
    meta = dict(g.execute("SELECT k, v FROM meta").fetchall())
    import json
    return {"available": True, "generado": meta.get("generado"), "stats": json.loads(meta.get("stats") or "{}"),
            "fuente": meta.get("fuente_geo")}


def _naturals_bbox(c, bbox, limit) -> list[dict]:
    g = _geo()
    if not g:
        return []
    w, s, e, n = bbox
    geo = g.execute("SELECT ruc, lat, lng, precision FROM geo WHERE rowid IN "
                    "(SELECT id FROM geo_rt WHERE minx >= ? AND maxx <= ? AND miny >= ? AND maxy <= ?) LIMIT ?",
                    (w, e, s, n, limit)).fetchall()
    if not geo:
        return []
    by = {r[0]: r for r in geo}
    sel = ", ".join(FIELDS[:14])
    out = []
    rucs = list(by)
    for i in range(0, len(rucs), 500):
        part = rucs[i:i + 500]
        for r in c.execute(f"SELECT {sel} FROM empresa WHERE ruc IN ({','.join('?' * len(part))})", part):
            d = dict(zip(FIELDS[:14], r))
            _, la, lo, prec = by[d["ruc"]]
            d.update(latitud=la, longitud=lo, precision=prec, comercio_exterior=None, sitio_web=None)
            out.append(d)
    return out


def ficha(ruc: str) -> dict | None:
    if not re.fullmatch(r"20\d{9}", ruc or "") and not (re.fullmatch(r"10\d{9}", ruc or "") and natural_allowed()):
        return None       # RUC 10 = persona natural: solo en la instalación local con la base completa
    c = _conn()
    if not c:
        return None
    r = c.execute(f"SELECT {', '.join(FIELDS)} FROM empresa WHERE ruc = ?", (ruc,)).fetchone()
    if not r:
        return None
    d = _row(r)
    if ruc.startswith("10"):
        g = _geo()
        hit = g.execute("SELECT lat, lng, precision, via FROM geo WHERE ruc = ?", (ruc,)).fetchone() if g else None
        d["geo"] = ({"lat": hit[0], "lng": hit[1], "precision": hit[2], "via": hit[3], "naturaleza": "calculado",
                     "fuente": "geocodificador local sobre OpenStreetMap"} if hit else None)
    d["enlaces"] = {
        "sunat": "https://e-consultaruc.sunat.gob.pe/cl-ti-itmrconsruc/FrameCriterioBusquedaWeb.jsp",
        "oece": f"https://contratacionesabiertas.oece.gob.pe/proveedor/PE-RUC-{ruc}",
        "buscar_web": "https://duckduckgo.com/?q=" + urllib.parse.quote(f'"{d["razon_social"]}" {ruc}'),
    }
    return d


# ── contraste con la web pública ─────────────────────────────────────────────
STOP = set("de la el los las y en del a por para con sin o u e al sus su se que como mas otros otras otro otra actividades "
           "servicios servicio venta ventas por mayor menor n c p ncp".split())


def _words(s: str) -> set[str]:
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z]{4,}", s) if w not in STOP}


def _safe_url(url: str) -> str:
    if re.match(r"^[a-z][a-z0-9+-]*:", url or "", re.I) and not re.match(r"^https?://", url, re.I):
        raise ValueError("Solo http/https")
    if not re.match(r"^https?://", url or "", re.I):
        url = "https://" + (url or "").strip()
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.port not in (None, 80, 443):
        raise ValueError("URL no válida")
    try:
        infos = socket.getaddrinfo(u.hostname, None)
    except OSError as e:
        raise ValueError("Dominio no resuelve") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("Destino no público")
    return url


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _safe_url(newurl)              # cada salto también debe ser público
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def web_contrast(ruc: str) -> dict:
    d = ficha(ruc)
    if not d:
        raise KeyError(ruc)
    site = (d.get("sitio_web") or "").split()[0] if d.get("sitio_web") else ""
    if not site:
        return {"ruc": ruc, "sitio": None, "veredicto": "sin_web", "nota": "La empresa no declara sitio web en la base.",
                "buscar": d["enlaces"]["buscar_web"]}
    try:
        url = _safe_url(site)
    except ValueError as e:
        return {"ruc": ruc, "sitio": site, "veredicto": "no_responde", "nota": f"Sitio declarado no consultable: {e}.",
                "buscar": d["enlaces"]["buscar_web"]}
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (MapaPeruAnalitico; contraste de rubro)"})
    try:
        with opener.open(req, timeout=12) as r:
            raw = r.read(600_000)
            final = r.geturl()
    except Exception as e:  # noqa: BLE001
        return {"ruc": ruc, "sitio": url, "veredicto": "no_responde", "nota": f"El sitio no respondió ({type(e).__name__}).",
                "buscar": d["enlaces"]["buscar_web"]}
    txt = raw.decode("utf-8", "ignore")
    title = html.unescape(re.search(r"<title[^>]*>(.*?)</title>", txt, re.S | re.I).group(1).strip()) if re.search(r"<title", txt, re.I) else ""
    m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)', txt, re.I)
    desc = html.unescape(m.group(1).strip()) if m else ""
    body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", txt, flags=re.S | re.I)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    body = re.sub(r"\s+", " ", body)[:20000]
    rubro_w = _words(f"{d.get('ciiu_descripcion')} {d.get('productos_servicios') or ''}")
    web_w = _words(f"{title} {desc} {body}")
    common = sorted(rubro_w & web_w)
    ratio = len(common) / max(1, len(rubro_w))
    name_ok = any(w in web_w for w in _words(d["razon_social"])) or ruc in body
    verdict = "coincide" if ratio >= 0.4 and name_ok else "parcial" if ratio >= 0.15 or name_ok else "no_coincide"
    return {"ruc": ruc, "sitio": final, "titulo": title[:160], "descripcion": desc[:300], "palabras_rubro": sorted(rubro_w)[:20],
            "coincidencias": common[:20], "proporcion": round(ratio, 2), "menciona_empresa": name_ok, "ruc_en_web": ruc in body,
            "veredicto": verdict, "naturaleza": "calculado",
            "nota": "Comparación automática de palabras entre la actividad CIIU declarada en SUNAT y la portada pública del sitio.",
            "buscar": d["enlaces"]["buscar_web"]}


def _up(s: str) -> str:
    return unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().upper().strip()


def naturals_in_district(dep: str, prov: str, dist: str, limit: int = 150) -> dict:
    """RUC 10 (persona natural con negocio) con distrito asignado en la base local. Solo instalación local.

    Sin teléfonos, correos ni representantes. La base trae distrito para una fracción pequeña de los RUC 10:
    el conteo es de los que lo tienen, no del total real del distrito.
    """
    if not natural_allowed():
        raise PermissionError("RUC 10 solo en la instalación local con la base completa")
    c = _conn()
    args = (_up(dep), _up(prov), _up(dist))
    est = c.execute("SELECT estado_ruc, count(*) FROM empresa INDEXED BY ix_emp_geo WHERE departamento = ? AND provincia = ? AND distrito = ? "
                    "AND tipo_persona LIKE 'Persona Natural%' GROUP BY 1 ORDER BY 2 DESC", args).fetchall()
    rows = c.execute("SELECT ruc, razon_social, nombre_comercial, ciiu_descripcion, rubro_normalizado, direccion_fiscal, condicion_domicilio "
                     "FROM empresa INDEXED BY ix_emp_geo WHERE departamento = ? AND provincia = ? AND distrito = ? "
                     "AND tipo_persona LIKE 'Persona Natural%' AND estado_ruc = 'ACTIVO' LIMIT ?", (*args, min(limit, 500))).fetchall()
    keys = ("ruc", "nombre", "nombre_comercial", "actividad", "rubro", "direccion_fiscal", "condicion_domicilio")
    return {"local_only": True, "por_estado": dict(est), "activos": [dict(zip(keys, r)) for r in rows],
            "nota": "Padrón SUNAT local. Solo RUC 10 con distrito asignado en la base (cobertura parcial); sin geocodificar.",
            "kind": "oficial"}
