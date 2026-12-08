"""Edificaciones 3D de todo el Perú: PMTiles remoto de VIDA (Google Open Buildings V3 + Microsoft + OSM) leído por rangos HTTP.

No se descarga el archivo completo (~2 GB): solo la cabecera, los directorios y las teselas que se miran.
Cada tesela vista se guarda en data/cache/edificios/ y se sirve tal cual (MVT) al mapa, que la extruye en 3D.
La altura es ESTIMADA en el navegador a partir del área de la huella (VIDA no publica alturas).
"""
from __future__ import annotations

import gzip
import json
import os
import struct
import threading
import urllib.request

from .. import config

URL = os.environ.get("PI_BUILDINGS_PMTILES",
                     "https://data.source.coop/vida/google-microsoft-osm-open-buildings/pmtiles/by_country/country_iso=PER/PER.pmtiles")
UA = {"User-Agent": "MapaPeruAnalitico/1.0"}
_LOCK = threading.Lock()
_STATE: dict = {}
_DIRS: dict[tuple[int, int], list] = {}


def _range(offset: int, length: int) -> bytes:
    req = urllib.request.Request(URL, headers={**UA, "Range": f"bytes={offset}-{offset + length - 1}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    if len(data) != length:
        raise IOError("Rango incompleto del PMTiles")
    return data


def _varint(buf: bytes, pos: int) -> tuple[int, int]:
    shift = result = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7


def _decompress(data: bytes, comp: int) -> bytes:
    if comp == 2:
        return gzip.decompress(data)
    if comp in (0, 1):
        return data
    raise ValueError("Compresión PMTiles no soportada")


def _parse_dir(buf: bytes) -> list[tuple[int, int, int, int]]:
    n, p = _varint(buf, 0)
    ids, runs, lens, offs = [], [], [], []
    last = 0
    for _ in range(n):
        v, p = _varint(buf, p)
        last += v
        ids.append(last)
    for _ in range(n):
        v, p = _varint(buf, p)
        runs.append(v)
    for _ in range(n):
        v, p = _varint(buf, p)
        lens.append(v)
    for i in range(n):
        v, p = _varint(buf, p)
        offs.append(offs[i - 1] + lens[i - 1] if v == 0 and i > 0 else v - 1)
    return list(zip(ids, runs, lens, offs))


def zxy_to_id(z: int, x: int, y: int) -> int:
    acc = sum(4 ** i for i in range(z))
    n = 2 ** z
    d = 0
    s = n // 2
    tx, ty = x, y
    while s > 0:
        rx = 1 if tx & s else 0
        ry = 1 if ty & s else 0
        d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1:
                tx = s - 1 - tx
                ty = s - 1 - ty
            tx, ty = ty, tx
        s //= 2
    return acc + d


def header() -> dict:
    with _LOCK:
        if _STATE:
            return _STATE
        cache = config.DATA / "cache" / "edificios" / "header.bin"
        if cache.exists():
            h = cache.read_bytes()
        else:
            h = _range(0, 16384)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(h)
        if h[:7] != b"PMTiles" or h[7] != 3:
            raise ValueError("No es PMTiles v3")
        f = struct.unpack_from("<11Q", h, 8)
        clustered, icomp, tcomp, ttype, minz, maxz = struct.unpack_from("<6B", h, 96)
        _STATE.update(root_off=f[0], root_len=f[1], leaf_off=f[4], data_off=f[6], icomp=icomp, tcomp=tcomp, ttype=ttype,
                      minz=minz, maxz=maxz, raw=h)
        root = h[f[0]:f[0] + f[1]] if f[0] + f[1] <= len(h) else _range(f[0], f[1])
        _DIRS[(0, 0)] = _parse_dir(_decompress(root, icomp))
        return _STATE


def _find(entries, tid):
    lo, hi = 0, len(entries) - 1
    while lo <= hi:
        m = (lo + hi) // 2
        c = entries[m][0]
        if c < tid:
            lo = m + 1
        elif c > tid:
            hi = m - 1
        else:
            return entries[m]
    if hi >= 0:
        e = entries[hi]
        if e[1] == 0 or tid - e[0] < e[1]:
            return e
    return None


def tile(z: int, x: int, y: int) -> bytes | None:
    """MVT (sin comprimir) de la tesela o None si no hay edificaciones."""
    if not (0 <= z <= 20 and 0 <= x < 2 ** z and 0 <= y < 2 ** z):
        raise ValueError("Tesela no válida")
    path = config.DATA / "cache" / "edificios" / str(z) / str(x) / f"{y}.mvt"
    if path.exists():
        data = path.read_bytes()
        return data or None
    st = header()
    if z < st["minz"] or z > st["maxz"]:
        return None
    tid = zxy_to_id(z, x, y)
    key = (0, 0)
    for _ in range(4):
        entries = _DIRS.get(key)
        if entries is None:
            raw = _range(st["leaf_off"] + key[0], key[1])
            entries = _parse_dir(_decompress(raw, st["icomp"]))
            with _LOCK:
                if len(_DIRS) > 512:
                    _DIRS.pop(next(k for k in _DIRS if k != (0, 0)))
                _DIRS[key] = entries
        e = _find(entries, tid)
        if not e:
            data = b""
            break
        if e[1] > 0:
            data = _decompress(_range(st["data_off"] + e[3], e[2]), st["tcomp"])
            break
        key = (e[3], e[2])
    else:
        data = b""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data or None


def info() -> dict:
    st = header()
    meta = {}
    try:
        h = st["raw"]
        moff, mlen = struct.unpack_from("<2Q", h, 24)
        meta = json.loads(_decompress(_range(moff, mlen), st["icomp"]))
    except Exception:
        pass
    layers = [v.get("id") for v in meta.get("vector_layers", [])] if isinstance(meta, dict) else []
    return {"minzoom": st["minz"], "maxzoom": st["maxz"], "layers": layers, "url": URL,
            "tiles": "/api/v1/intel/buildings/{z}/{x}/{y}.pbf", "source_id": "vida_buildings",
            "note": "Altura estimada por área de la huella (no medida)."}
