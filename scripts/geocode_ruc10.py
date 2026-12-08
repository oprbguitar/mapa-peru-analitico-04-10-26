"""Geocodificador LOCAL de RUC 10 (persona natural con negocio) por su dirección fiscal.

Solo se ejecuta en la PC del titular de los datos. Lee en modo lectura:
  * ``empresas_full.db`` (padrón SUNAT local): RUC, estado, ubigeo y dirección fiscal de los RUC 10 activos.
  * ``osm-casas-v1.sqlite`` y ``osm-calles-v1.sqlite`` (OpenStreetMap local): números de puerta, lotes,
    calles y lugares por distrito INEI.

Escribe ``data/local/ruc10_geo.sqlite`` (ignorado por git y Docker) con SOLO: ruc, ubigeo, lat, lng,
precisión y la clave de la calle encontrada. No copia nombres, teléfonos, correos ni representantes;
la ficha se arma al vuelo desde el padrón local cuando se consulta.

Precisión, de mejor a peor (nunca se usa el centroide del distrito como punto):
  puerta       número de puerta exacto en OSM
  interpolada  entre dos números conocidos de la misma calle (mismo lado si es posible)
  lote         manzana + lote de OSM
  calle        punto sobre la calle (sin número reconocible)
  sector       urbanización / AA.HH. / centro poblado de OSM

Uso:
    python scripts/geocode_ruc10.py                 # todo el padrón (horas: lectura de ~24 GB)
    python scripts/geocode_ruc10.py --limit 200000  # prueba
"""

from __future__ import annotations

import argparse
import math
import os
import re
import sqlite3
import struct
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTAL = Path(os.environ.get("PI_EMPRESAS_DB", r"D:\databases\portal\empresas_full.db"))
PEOPLE = Path(os.environ.get("PI_PEOPLE_DIR", r"D:\databases\people"))
OUT = ROOT / "data" / "local" / "ruc10_geo.sqlite"

# ── normalización (misma regla que clave_mapa del mapa offline de calles) ─────────────────────────
TIPOS_VIA = {
    "AV", "AVE", "AVDA", "PSJ", "PRL", "AVENIDA", "JR", "JIRON", "JIR", "CALLE", "CAL", "CA", "CLL", "C", "PSJE", "PJE",
    "PJ", "PAS", "PASAJE", "PROL", "PROLONG", "PROLONGACION", "CARR", "CARRETERA", "CAR", "MALECON", "MLC", "ALAMEDA",
    "ALAM", "OVALO", "PLAZA", "PZA", "PARQUE", "BOULEVARD", "BLVD", "PASEO", "CAMINO", "VIA", "AUTOPISTA", "TRANSVERSAL",
}
SECTORES = {
    "AH": "AH", "AAHH": "AH", "AA": "AH", "ASENT": "AH", "ASENTAMIENTO": "AH", "PJ": "PJ", "PPJJ": "PJ", "PUEBLO": "PJ",
    "URB": "URB", "URBANIZACION": "URB", "CP": "CP", "CPM": "CP", "CPC": "CP", "CENTRO": "CP", "CAS": "CASERIO",
    "CASERIO": "CASERIO", "COOP": "COOP", "COOPERATIVA": "COOP", "ASOC": "ASOC", "ASC": "ASOC", "ASOCIACION": "ASOC",
    "APV": "APV", "RES": "RES", "RESIDENCIAL": "RES", "CONJ": "CONJ", "CONJUNTO": "CONJ", "COMUNIDAD": "COM",
    "COM": "COM", "ANEXO": "ANEXO", "SECTOR": "SECTOR", "SEC": "SECTOR", "BARRIO": "BARRIO", "UV": "UV",
    "LOTIZ": "LOTIZ", "LOTIZACION": "LOTIZ", "HABILITACION": "HAB", "HAB": "HAB", "ZONA": "ZONA", "ETAPA": "ETAPA",
    "POP": "URB", "CPR": "CP", "COO": "COOP",
}
RELLENO_SECTOR = {"H", "HUMANO", "JOVEN", "POBLADO", "MENOR", "DE", "VIVIENDA", "PRO", "NATIVA"}
ABREVIATURAS = {
    "STA": "SANTA", "STO": "SANTO", "SN": "SAN", "GRAL": "GENERAL", "GRL": "GENERAL", "MCAL": "MARISCAL",
    "PDTE": "PRESIDENTE", "PSTE": "PRESIDENTE", "CRNEL": "CORONEL", "CNEL": "CORONEL", "CAP": "CAPITAN",
    "TTE": "TENIENTE", "ALM": "ALMIRANTE", "ING": "INGENIERO", "DR": "DOCTOR", "SGTO": "SARGENTO",
    "UNO": "1", "DOS": "2", "TRES": "3", "CUATRO": "4", "CINCO": "5", "SEIS": "6", "SIETE": "7", "OCHO": "8",
    "NUEVE": "9", "DIEZ": "10", "ONCE": "11", "DOCE": "12", "TRECE": "13", "CATORCE": "14", "QUINCE": "15",
    "VEINTE": "20", "VEINTIOCHO": "28", "TREINTA": "30", "PRIMERO": "1",
}
VACIAS = {"DE", "LA", "LAS", "LOS", "DEL", "EL", "Y", "GENERAL", "MARISCAL", "PRESIDENTE", "CORONEL", "CAPITAN",
          "TENIENTE", "ALMIRANTE", "INGENIERO", "DOCTOR", "SARGENTO", "HEROES", "PROCER"}
_LIMPIA = re.compile(r"[^A-Z0-9Ñ]+")
_SUELTAS = re.compile(r"\b([A-Z]) (?=[A-Z]\b)")


def limpia(texto: str) -> str:
    t = (texto or "").upper()
    if not t.isascii():
        t = unicodedata.normalize("NFKD", t.replace("Ñ", "\x00")).encode("ascii", "ignore").decode("ascii").replace("\x00", "Ñ")
    t = t.replace("S/N", " SN ").replace("N°", " NRO ").replace("Nº", " NRO ")
    t = " ".join(_LIMPIA.sub(" ", t).split())
    return _SUELTAS.sub(r"\1", t) if " " in t else t


def clave(nombre: str) -> str:
    """«Avenida Mariscal Óscar R. Benavides» → «OSCAR R BENAVIDES» (igual que clave_mapa)."""
    tokens = limpia(nombre).split()
    if tokens and tokens[0] in TIPOS_VIA and len(tokens) > 1:
        tokens = tokens[1:]
    elif tokens and tokens[0] in SECTORES and len(tokens) > 1:
        tokens = tokens[1:]
        while len(tokens) > 1 and tokens[0] in RELLENO_SECTOR:
            tokens = tokens[1:]
    return " ".join(ABREVIATURAS.get(t, t) for t in tokens if ABREVIATURAS.get(t, t) not in VACIAS)


# ── análisis de la dirección fiscal SUNAT ────────────────────────────────────────────────────────
# «JR. INCA NRO. 130», «AV. LOS HEROES-ZONA K NRO. 597 POP CIUDAD DE DIOS URB.»,
# «MZA. U LTE. 27 VIV CHILLON 4TA ETAPA ASC.», «---- AGUSTIN DAVILA NRO. 244», «CAL. X MZA. E LTE. 9 Y P.J.»
_CORTES = {"NRO", "MZA", "MZ", "LTE", "LT", "INT", "DPTO", "DPT", "KM", "SN", "BLOCK", "BLQ", "PISO", "OF", "TDA", "CDRA"}
SUFIJO_SECTOR = re.compile(r"\b(URB|P\s?J|ASC|ASOC|A\s?H|AAHH|C\s?P|COOP|APV|RES|CONJ|SEC|SECTOR|ZONA|BARRIO|CAS|ANEXO|LOTIZ|HAB|UV|COM)\.?$")


def analiza(dir_fiscal: str) -> dict:
    t = limpia((dir_fiscal or "").replace("----", " "))
    tok = t.split()
    out: dict = {"via": "", "numero": None, "mz": None, "lt": None, "sector": ""}
    i, via = 0, []
    if tok and tok[0] in TIPOS_VIA:
        i = 1
    while i < len(tok) and tok[i] not in _CORTES:
        via.append(tok[i])
        i += 1
    while len(via) > 1 and via[-1].isdigit():  # «LORETO 255 257 NRO. 255»
        via = via[:-1]
    for k in range(1, len(via)):               # «LOS HEROES ZONA K» → la vía termina antes del sector
        if via[k] in SECTORES and via[k] not in ("C", "CA"):
            via = via[:k]
            break
    rest = tok[i:]
    out["via"] = clave(" ".join(via)) if via else ""
    j = 0
    while j < len(rest):
        w = rest[j]
        nxt = rest[j + 1] if j + 1 < len(rest) else ""
        if w == "NRO" and re.fullmatch(r"\d{1,5}[A-Z]?", nxt):
            out["numero"] = int(re.match(r"\d+", nxt).group())
            j += 2
            continue
        if w in ("MZA", "MZ") and nxt:
            out["mz"] = nxt
            j += 2
            continue
        if w in ("LTE", "LT") and re.fullmatch(r"\d{1,4}[A-Z]?", nxt):
            out["lt"] = nxt
            j += 2
            continue
        if w in ("INT", "DPTO", "DPT", "PISO", "OF", "TDA", "BLOCK", "BLQ", "KM", "CDRA") and nxt:
            j += 2
            continue
        break
    # lo que queda suele ser el sector («VIV CHILLON 4TA ETAPA ASC», «JOSE SANTOS ATAHUALPA PJ»)
    tail = rest[j:]
    if tail:
        s = [w for w in tail if w not in SECTORES and w not in RELLENO_SECTOR and w not in ("VIV", "POP", "PROG")]
        out["sector"] = clave(" ".join(s))
    # direcciones sin vía y solo «MZA. X LTE. N ...»: la vía capturada queda vacía
    if out["via"] and out["via"] in SECTORES:
        out["via"] = ""
    return out


# ── índice OSM en memoria ────────────────────────────────────────────────────────────────────────
def _ro(p: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
    c.text_factory = lambda b: b.decode("utf-8", "replace")
    return c


class Osm:
    def __init__(self):
        self.casa: dict[tuple[int, str], list[tuple[int, float, float]]] = defaultdict(list)
        for d, k, n, la, lo in _ro(PEOPLE / "osm-casas-v1.sqlite").execute(
                "SELECT distrito_id, clave, numero, lat, lng FROM casa WHERE numero IS NOT NULL"):
            self.casa[(d, k)].append((int(n), la, lo))
        for v in self.casa.values():
            v.sort()
        self.lote: dict[tuple[int, str, str], list[tuple[str, float, float]]] = defaultdict(list)
        for d, sec, mz, lt, la, lo in _ro(PEOPLE / "osm-casas-v1.sqlite").execute(
                "SELECT distrito_id, sector, manzana, lote, lat, lng FROM lote"):
            self.lote[(d, str(mz).upper(), str(lt).upper())].append((clave(sec or ""), la, lo))
        self.calle: dict[tuple[int, str], tuple[float, float]] = {}
        pts: dict[tuple[int, str], list[tuple[float, float]]] = defaultdict(list)
        for d, k, g in _ro(PEOPLE / "osm-calles-v1.sqlite").execute(
                "SELECT distrito_id, clave, geom FROM via WHERE clave <> '' AND distrito_id > 0"):
            vals = struct.unpack(f"<{len(g) // 4}f", g)
            pts[(d, k)].extend(zip(vals[0::2], vals[1::2]))
        for key, p in pts.items():           # vértice real más cercano al centro de la calle (queda sobre la vía)
            cx = sum(x for x, _ in p) / len(p)
            cy = sum(y for _, y in p) / len(p)
            x, y = min(p, key=lambda q: (q[0] - cx) ** 2 + (q[1] - cy) ** 2)
            self.calle[key] = (y, x)
        self.claves: dict[int, list[tuple[str, frozenset]]] = defaultdict(list)
        for d, k in self.calle:
            self.claves[d].append((k, frozenset(k.split())))
        self.lugar: dict[tuple[int, str], tuple[float, float]] = {}
        for d, k, la, lo in _ro(PEOPLE / "osm-calles-v1.sqlite").execute(
                "SELECT distrito_id, clave, lat, lng FROM lugar WHERE clave <> ''"):
            self.lugar.setdefault((d, k), (la, lo))

    def resuelve(self, ubigeo: int, via: str) -> str:
        """Clave exacta o, si no existe, la única calle del distrito cuyas palabras contienen (o están en) las buscadas:
        «BENAVIDES» → «ALFREDO BENAVIDES». Si hay más de una candidata no se adivina."""
        if not via or (ubigeo, via) in self.calle or (ubigeo, via) in self.casa:
            return via
        q = frozenset(via.split())
        cands = [k for k, ks in self.claves.get(ubigeo, ()) if q <= ks or (len(ks) >= 2 and ks <= q)]
        return cands[0] if len(cands) == 1 else via

    def ubica(self, ubigeo: int, a: dict) -> tuple[float, float, str, str] | None:
        via, num = self.resuelve(ubigeo, a["via"]), a["numero"]
        if via and num is not None:
            casas = self.casa.get((ubigeo, via))
            if casas:
                for n, la, lo in casas:
                    if n == num:
                        return la, lo, "puerta", via
                par = [c for c in casas if c[0] % 2 == num % 2] or casas
                lo_c = [c for c in par if c[0] < num]
                hi_c = [c for c in par if c[0] > num]
                if lo_c and hi_c:
                    (n0, a0, b0), (n1, a1, b1) = lo_c[-1], hi_c[0]
                    if n1 - n0 <= 400:
                        f = (num - n0) / (n1 - n0)
                        return a0 + f * (a1 - a0), b0 + f * (b1 - b0), "interpolada", via
        if a["mz"] and a["lt"]:
            cands = self.lote.get((ubigeo, a["mz"], a["lt"]), [])
            if a["sector"]:
                hit = [c for c in cands if c[0] and (c[0] in a["sector"] or a["sector"] in c[0])]
                if len(hit) == 1:
                    return hit[0][1], hit[0][2], "lote", hit[0][0]
            if len(cands) == 1 and not a["sector"]:
                return cands[0][1], cands[0][2], "lote", cands[0][0]
        if via and (ubigeo, via) in self.calle:
            la, lo = self.calle[(ubigeo, via)]
            return la, lo, "calle", via
        if a["sector"] and (ubigeo, a["sector"]) in self.lugar:
            la, lo = self.lugar[(ubigeo, a["sector"])]
            return la, lo, "sector", a["sector"]
        return None


def main() -> int:
    from peru_intel.simulation import is_local     # noqa: E402  (solo PC del titular)
    if not is_local():
        print("Solo se ejecuta en la instalación local.", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="máximo de RUC 10 leídos (0 = todos)")
    args = ap.parse_args()
    t0 = time.time()
    osm = Osm()
    print(f"OSM en memoria: {len(osm.casa)} calles con puertas, {len(osm.calle)} calles, {len(osm.lote)} lotes "
          f"({time.time() - t0:.0f}s)", flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    o = sqlite3.connect(tmp)
    o.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE geo (ruc TEXT PRIMARY KEY, ubigeo TEXT, lat REAL, lng REAL, precision TEXT, via TEXT);
        CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
    """)
    src = _ro(PORTAL)
    # recorrido secuencial de la tabla (NOT INDEXED): el índice por RUC obliga a saltos aleatorios en 24 GB
    q = ("SELECT ruc, ubigeo, direccion_fiscal FROM empresa NOT INDEXED WHERE substr(ruc, 1, 2) = '10' "
         "AND estado_ruc = 'ACTIVO' AND ubigeo IS NOT NULL AND direccion_fiscal IS NOT NULL")
    stats: dict[str, int] = defaultdict(int)
    batch = []
    for ruc, ubi, dirf in src.execute(q):
        stats["leidos"] += 1
        try:
            u = int(str(ubi).strip())
        except ValueError:
            stats["sin_ubigeo"] += 1
            continue
        hit = osm.ubica(u, analiza(dirf))
        if hit:
            la, lo, prec, via = hit
            stats[prec] += 1
            batch.append((ruc, f"{u:06d}", round(la, 6), round(lo, 6), prec, via))
        else:
            stats["sin_ubicar"] += 1
        if len(batch) >= 20000:
            o.executemany("INSERT OR REPLACE INTO geo VALUES (?,?,?,?,?,?)", batch)
            batch.clear()
        if stats["leidos"] % 200000 == 0:
            print(f"{stats['leidos']:,} leídos · {dict(stats)} · {time.time() - t0:.0f}s", flush=True)
        if args.limit and stats["leidos"] >= args.limit:
            break
    if batch:
        o.executemany("INSERT OR REPLACE INTO geo VALUES (?,?,?,?,?,?)", batch)
    o.executescript("""
        CREATE VIRTUAL TABLE geo_rt USING rtree(id, minx, maxx, miny, maxy);
        INSERT INTO geo_rt SELECT rowid, lng, lng, lat, lat FROM geo;
    """)
    import json
    o.executemany("INSERT INTO meta VALUES (?,?)", [
        ("generado", time.strftime("%Y-%m-%dT%H:%M:%S")), ("stats", json.dumps(stats)),
        ("fuente_padron", "SUNAT padrón RUC (base local empresas_full.db)"),
        ("fuente_geo", "OpenStreetMap (osm-casas-v1, osm-calles-v1) © colaboradores de OSM, ODbL"),
    ])
    o.commit()
    o.close()
    os.replace(tmp, OUT)
    ok = sum(stats[k] for k in ("puerta", "interpolada", "lote", "calle", "sector"))
    print(f"Listo: {ok:,} de {stats['leidos']:,} ubicados ({100 * ok / max(1, stats['leidos']):.1f}%) · {dict(stats)} · "
          f"{time.time() - t0:.0f}s → {OUT}", flush=True)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
