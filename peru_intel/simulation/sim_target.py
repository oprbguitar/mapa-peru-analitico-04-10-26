"""Objetivo simulado de un operativo: dirección real aproximada del punto + persona FICTICIA.

Reglas (AGENTS.md):
- Nunca se consulta ni se integra una base de personas reales. La persona se genera de forma
  determinista a partir de las coordenadas y lleva siempre la marca FICTICIO.
- El «DNI» no tiene el formato de un DNI peruano (8 dígitos): es «SIM-» + 6 caracteres
  alfanuméricos, para que nunca coincida con un documento real ni se confunda con uno.
- La dirección sale de OpenStreetMap (Nominatim, geocodificación inversa) o, si no responde,
  del distrito INEI del punto; se rotula como aproximada.
"""

from __future__ import annotations

import hashlib
import json
import urllib.parse

_NOMBRES = ["Ana", "Luis", "Rosa", "Jorge", "Carmen", "Miguel", "Lucía", "Pedro", "Elena", "Raúl", "Sofía", "Hugo",
            "Diana", "Óscar", "Julia", "Mario", "Patricia", "César", "Gloria", "Iván"]
_APELLIDOS = ["Prueba", "Ejemplo", "Ensayo", "Simulado", "Modelo", "Muestra", "Maqueta", "Borrador", "Ficción", "Demo"]
_ROLES = ["ocupante del inmueble (ficticio)", "propietario declarado (ficticio)", "persona de interés (ficticio)",
          "testigo (ficticio)"]
_ALFA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_CACHE: dict[tuple, dict] = {}


def _seed(lat: float, lon: float, salt: str = "") -> bytes:
    return hashlib.sha256(f"{lat:.5f},{lon:.5f},{salt}".encode()).digest()


def fake_person(lat: float, lon: float, salt: str = "") -> dict:
    h = _seed(lat, lon, salt)
    code = "".join(_ALFA[b % len(_ALFA)] for b in h[:6])
    return {
        "nombre": f"{_NOMBRES[h[6] % len(_NOMBRES)]} {_APELLIDOS[h[7] % len(_APELLIDOS)]} {_APELLIDOS[h[8] % len(_APELLIDOS)]}",
        "documento": f"SIM-{code}",
        "tipo_documento": "DNI SIMULADO (no válido, formato distinto del DNI)",
        "edad": 18 + h[9] % 60,
        "rol": _ROLES[h[10] % len(_ROLES)],
        "ficticio": True,
    }


def _reverse(lat: float, lon: float) -> dict | None:
    from ..sources.harvester import http_get
    url = "https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
        {"format": "jsonv2", "lat": f"{lat:.6f}", "lon": f"{lon:.6f}", "zoom": 18, "addressdetails": 1, "accept-language": "es"})
    try:
        d = json.loads(http_get(url, timeout=12, retries=1, min_interval=1.1))
    except Exception:  # noqa: BLE001
        return None
    a = d.get("address") or {}
    via = a.get("road") or a.get("pedestrian") or a.get("footway") or a.get("path")
    if not via:
        disp = d.get("display_name") or ""
        if not disp:
            return None
        return {"direccion": f"Cerca de: {disp}", "urbanizacion": None,
                "fuente": "OpenStreetMap · Nominatim (sin vía con nombre en el punto)", "osm": f"{d.get('osm_type', '')}/{d.get('osm_id', '')}"}
    num = a.get("house_number")
    return {"direccion": f"{via} {num}" if num else f"{via} s/n (número no registrado en OSM)",
            "urbanizacion": a.get("neighbourhood") or a.get("suburb") or a.get("quarter"),
            "fuente": "OpenStreetMap · Nominatim (geocodificación inversa)", "osm": f"{d.get('osm_type', '')}/{d.get('osm_id', '')}"}


def target(lat: float, lon: float, salt: str = "", online: bool = True) -> dict:
    if not (-19 < lat < 1 and -82 < lon < -68):
        raise ValueError("lat/lon fuera del Perú")
    key = (round(lat, 5), round(lon, 5), salt, online)
    if key in _CACHE:
        return _CACHE[key]
    from ..map import territory
    dist = None
    try:
        dist = territory.district_at(lat, lon)
    except Exception:  # noqa: BLE001
        dist = None
    addr = _reverse(lat, lon) if online else None
    out = {
        "lat": round(lat, 6), "lon": round(lon, 6),
        "direccion": addr or {"direccion": "Dirección no disponible: se muestra solo el distrito", "fuente": "Distritos INEI"},
        "distrito": dist,
        "persona": fake_person(lat, lon, salt),
        "kind": "simulacion",
        "aviso": "Objetivo SIMULADO para ensayo de operativos. La persona y su documento son FICTICIOS; "
                 "no provienen de RENIEC ni de ninguna base de personas. La dirección es aproximada.",
    }
    try:
        from . import is_local
        from ..local import people_local
        if is_local() and people_local.available():
            c = people_local.streets_near(lat, lon, 200, 4)
            out["calle"] = {k: c.get(k) for k in ("vias", "cruce", "frente", "manzana_lote", "postal")}
    except Exception:  # noqa: BLE001
        pass
    if len(_CACHE) > 500:
        _CACHE.clear()
    _CACHE[key] = out
    return out
