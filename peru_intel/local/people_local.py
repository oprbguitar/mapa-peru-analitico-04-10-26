"""Calles y estadística del padrón local (D:\\databases\\people) — SOLO instalación local.

Qué se usa:
- OSM derivado (osm-calles, osm-casas): vías con trazo, números de casa, manzanas, lotes y códigos postales.
- reniec-direcciones: SOLO conteos agregados por distrito y por calle (registros, direcciones, rango de numeración).
- reniec-analytics: cubo agregado sexo × año de nacimiento × provincia.

Qué NO se usa nunca: la tabla `residente`, los índices de DNI, nombres, familias u homónimos, ni conteos por
puerta. Ningún resultado identifica a una persona. Conteos menores que K_MIN se suprimen («<10»).
Nada de esto se publica: el despliegue en línea no tiene la carpeta y los endpoints exigen instalación local.
"""

from __future__ import annotations

import json
import math
import os
import sqlite3
import struct
import threading
from pathlib import Path

ROOT = Path(os.environ.get("PI_PEOPLE_DIR", r"D:\databases\people"))
K_MIN = 10
_LOCK = threading.Lock()
_CONN: dict[str, sqlite3.Connection] = {}
_CUBE: dict | None = None
CLASES = {1: "autopista", 2: "vía expresa", 3: "avenida principal", 4: "avenida", 5: "calle", 6: "jirón/pasaje", 7: "peatonal"}


def _db(name: str) -> sqlite3.Connection | None:
    p = ROOT / name
    if not p.exists():
        return None
    with _LOCK:
        if name not in _CONN:
            c = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True, check_same_thread=False)
            c.row_factory = sqlite3.Row
            _CONN[name] = c
        return _CONN[name]


def available() -> bool:
    return (ROOT / "osm-calles-v1.sqlite").exists()


def status() -> dict:
    files = {n: (ROOT / n).exists() for n in ("osm-calles-v1.sqlite", "osm-casas-v1.sqlite", "reniec-direcciones-v1.sqlite", "reniec-analytics-v2.json")}
    return {"available": available(), "files": files, "k_min": K_MIN, "local_only": True,
            "nota": "Solo agregados y calles. Sin personas, DNI, nombres ni conteos por puerta."}


def _sup(n):
    return None if n is None else (n if n >= K_MIN else f"<{K_MIN}")


def _m(lat1, lon1, lat2, lon2) -> float:
    k = math.pi / 180
    x = (lon2 - lon1) * k * math.cos((lat1 + lat2) / 2 * k)
    return 6371000 * math.hypot(x, (lat2 - lat1) * k)


def _line(blob: bytes) -> list[tuple[float, float]]:
    v = struct.unpack(f"<{len(blob) // 4}f", blob)
    return list(zip(v[0::2], v[1::2]))      # (lon, lat)


def _proj(lat, lon, line):
    """Punto más cercano de la polilínea: (metros, lon, lat, metros desde el inicio)."""
    best = (1e18, 0.0, 0.0, 0.0)
    acc = 0.0
    kx = math.cos(lat * math.pi / 180)
    for (x1, y1), (x2, y2) in zip(line, line[1:]):
        dx, dy = (x2 - x1) * kx, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, (((lon - x1) * kx) * dx + (lat - y1) * dy) / L2))
        px, py = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        d = _m(lat, lon, py, px)
        seg = _m(y1, x1, y2, x2)
        if d < best[0]:
            best = (d, px, py, acc + seg * t)
        acc += seg
    return best


def streets_near(lat: float, lon: float, radius_m: float = 250, n: int = 6) -> dict:
    """Vías, intersección, casas numeradas, manzana/lote y código postal alrededor de un punto."""
    if not (-19 < lat < 1 and -82 < lon < -68):
        raise ValueError("lat/lon fuera del Perú")
    vc = _db("osm-calles-v1.sqlite")
    if vc is None:
        return {"available": False}
    radius_m = max(30.0, min(1500.0, radius_m))
    dlat = radius_m / 111000
    dlon = dlat / max(0.2, math.cos(lat * math.pi / 180))
    rows = vc.execute("SELECT v.id, v.clase, v.nombre, v.clave, v.distrito_id, v.geom FROM via_rt r JOIN via v ON v.id = r.id "
                      "WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?",
                      (lon + dlon, lon - dlon, lat + dlat, lat - dlat)).fetchall()
    vias = []
    for r in rows:
        line = _line(r["geom"])
        if len(line) < 2:
            continue
        d, px, py, along = _proj(lat, lon, line)
        if d <= radius_m:
            vias.append({"id": r["id"], "nombre": r["nombre"] or "(sin nombre en OSM)", "clave": r["clave"], "clase": CLASES.get(r["clase"], str(r["clase"])),
                         "distrito": r["distrito_id"], "m": round(d, 1), "punto": [round(px, 6), round(py, 6)], "_line": line})
    vias.sort(key=lambda v: v["m"])
    # una entrada por nombre (las vías OSM vienen en tramos)
    seen, uniq = set(), []
    for v in vias:
        k = v["clave"] or v["id"]
        if k in seen:
            continue
        seen.add(k)
        uniq.append(v)
    cruce = _intersection(uniq[:6])
    casas = _houses(lat, lon, radius_m)
    out = {"available": True, "lat": lat, "lon": lon, "radio_m": radius_m,
           "vias": [{k: v[k] for k in ("nombre", "clase", "m", "punto", "distrito")} for v in uniq[:n]],
           "cruce": cruce, "casas": casas["casas"], "frente": _facing(uniq[0], casas["todas"]) if uniq else None,
           "manzana_lote": _lot(lat, lon), "postal": _postal(lat, lon),
           "calle_padron": _street_stats(uniq[0]) if uniq else None,
           "fuente": "OpenStreetMap (derivado local) · agregados del padrón local", "kind": "calculado"}
    return out


def _intersection(vias: list[dict]) -> dict | None:
    """Cruce más cercano entre la vía principal y otra con distinto nombre (vértices compartidos o a ≤ 8 m)."""
    if len(vias) < 2:
        return None
    a = vias[0]
    best = None
    for b in vias[1:]:
        if not b["clave"] or b["clave"] == a["clave"]:
            continue
        for (x, y) in b["_line"]:
            d, px, py, _ = _proj(y, x, a["_line"])
            if d <= 8:
                dist = _m(a["punto"][1], a["punto"][0], py, px)
                if not best or dist < best["m"]:
                    best = {"con": b["nombre"], "m": round(dist, 1), "punto": [round(px, 6), round(py, 6)]}
    return best


def _houses(lat, lon, radius_m):
    c = _db("osm-casas-v1.sqlite")
    if c is None:
        return {"casas": [], "todas": []}
    d = min(radius_m, 200) / 111000
    rows = c.execute("SELECT clave, numero, numero_txt, lat, lng FROM casa WHERE lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?",
                     (lat - d, lat + d, lon - d * 1.05, lon + d * 1.05)).fetchall()
    todas = sorted(({"calle": r["clave"], "numero": r["numero_txt"] or r["numero"], "n": r["numero"], "m": round(_m(lat, lon, r["lat"], r["lng"]), 1),
                     "punto": [round(r["lng"], 6), round(r["lat"], 6)]} for r in rows), key=lambda h: h["m"])
    return {"casas": [{k: h[k] for k in ("calle", "numero", "m", "punto")} for h in todas[:8]], "todas": todas}


def _facing(via: dict, casas: list[dict]) -> dict | None:
    """Número de puerta estimado frente al punto: casa conocida o interpolada entre las dos más cercanas de la misma vía."""
    same = [h for h in casas if h["calle"] and via.get("clave") and h["calle"] == via["clave"] and isinstance(h["n"], int)]
    if not same:
        return None
    if same[0]["m"] <= 12:
        return {"calle": via["nombre"], "numero": str(same[0]["numero"]), "metodo": "casa numerada en OSM", "m": same[0]["m"]}
    if len(same) >= 2:
        a, b = same[0], same[1]
        w = a["m"] / max(0.1, a["m"] + b["m"])
        est = int(round(a["n"] + (b["n"] - a["n"]) * w))
        return {"calle": via["nombre"], "numero": f"≈{est}", "metodo": f"interpolado entre {a['numero']} y {b['numero']}", "m": a["m"]}
    return {"calle": via["nombre"], "numero": f"cerca del {same[0]['numero']}", "metodo": "casa numerada más cercana", "m": same[0]["m"]}


def _lot(lat, lon):
    c = _db("osm-casas-v1.sqlite")
    if c is None:
        return None
    d = 0.0012
    r = min(c.execute("SELECT sector, manzana, lote, lat, lng FROM lote WHERE lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?",
                      (lat - d, lat + d, lon - d, lon + d)).fetchall(), key=lambda r: _m(lat, lon, r["lat"], r["lng"]), default=None)
    if not r:
        return None
    m = _m(lat, lon, r["lat"], r["lng"])
    return {"sector": r["sector"], "manzana": r["manzana"], "lote": r["lote"], "m": round(m, 1)} if m <= 80 else None


def _postal(lat, lon):
    c = _db("osm-casas-v1.sqlite")
    if c is None:
        return None
    d = 0.02
    r = min(c.execute("SELECT codigo, lat, lng FROM postal WHERE lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?",
                      (lat - d, lat + d, lon - d, lon + d)).fetchall(), key=lambda r: _m(lat, lon, r["lat"], r["lng"]), default=None)
    return r["codigo"] if r else None


def _street_stats(via: dict) -> dict | None:
    """Agregados del padrón para la calle (por distrito + clave del nombre). Sin puertas ni personas."""
    c = _db("reniec-direcciones-v1.sqlite")
    if c is None or not via.get("clave"):
        return None
    r = c.execute("SELECT c.nombre, c.tipo, c.personas, c.direcciones, c.num_min, c.num_max, c.manzanas FROM calle c "
                  "JOIN distrito d ON d.id = c.distrito_id WHERE d.ubigeo = ? AND c.clave = ? ORDER BY c.personas DESC LIMIT 1",
                  (f"{int(via['distrito']):06d}" if via.get("distrito") else "", via["clave"])).fetchone()
    if not r:
        return None
    return {"nombre": r["nombre"], "tipo": r["tipo"], "registros": _sup(r["personas"]), "direcciones": _sup(r["direcciones"]),
            "numeracion": [r["num_min"], r["num_max"]] if r["num_min"] is not None else None, "manzanas": r["manzanas"],
            "nota": "Conteo agregado de registros del padrón con esa calle; no es población actual ni identifica a nadie."}


def _cube() -> dict:
    global _CUBE
    if _CUBE is None:
        p = ROOT / "reniec-analytics-v2.json"
        _CUBE = json.loads(p.read_text(encoding="utf-8")).get("cube", {}) if p.exists() else {}
    return _CUBE


def district_stats(ubigeo: str) -> dict:
    if not (ubigeo or "").isdigit() or len(ubigeo) != 6:
        raise ValueError("ubigeo de 6 dígitos")
    c = _db("reniec-direcciones-v1.sqlite")
    if c is None:
        return {"available": False}
    d = c.execute("SELECT departamento, provincia, distrito, personas, calles, direcciones FROM distrito WHERE ubigeo = ?", (ubigeo,)).fetchone()
    if not d:
        return {"available": True, "found": False}
    top = c.execute("SELECT c.nombre, c.tipo, c.personas, c.direcciones FROM calle c JOIN distrito x ON x.id = c.distrito_id "
                    "WHERE x.ubigeo = ? ORDER BY c.personas DESC LIMIT 10", (ubigeo,)).fetchall()
    # pirámide de la PROVINCIA (el cubo agregado no baja a distrito: no se reparte)
    key = f"{d['departamento']}|{d['provincia']}"
    pyr: dict[str, dict[str, int]] = {}
    for k, v in _cube().items():
        parts = k.split("")
        if len(parts) != 3 or parts[2] != key or parts[0] not in ("male", "female") or not (parts[1].isdigit() and len(parts[1]) == 4 and parts[1] >= "1900"):
            continue
        sex = "hombres" if parts[0] == "male" else "mujeres"
        dec = f"{parts[1][:3]}0s"
        pyr.setdefault(dec, {"hombres": 0, "mujeres": 0})[sex] += v
    return {"available": True, "found": True, "ubigeo": ubigeo, "distrito": d["distrito"], "provincia": d["provincia"], "departamento": d["departamento"],
            "registros": _sup(d["personas"]), "calles": d["calles"], "direcciones": _sup(d["direcciones"]),
            "calles_top": [{"nombre": r["nombre"], "tipo": r["tipo"], "registros": _sup(r["personas"]), "direcciones": _sup(r["direcciones"])} for r in top],
            "piramide_provincia": {"provincia": d["provincia"], "por_decada_nacimiento": dict(sorted(pyr.items()))},
            "kind": "calculado", "local_only": True,
            "nota": "Agregados del padrón local (registros por domicilio declarado). No es censo ni población actual."}
