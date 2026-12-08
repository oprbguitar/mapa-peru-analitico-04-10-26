"""Perú 360 — capas nacionales desde el extracto OpenStreetMap del Perú (Geofabrik, .osm.pbf).

Entrada : peru-latest.osm.pbf (Geofabrik, ODbL). Se registra como fuente `osm_peru_pbf` (copia inmutable en data/raw).
Salida  : apps/web/data/peru360/<capa>.json  (filas compactas: lon, lat, nombre, ubigeo, detalle)
          apps/web/data/peru360/lineas.json  (ferrocarriles, metro, represas como líneas)
          apps/web/data/peru360/distritos.json (conteos por distrito → brechas y CSV nacional)
          apps/web/data/peru360/meta.json

Uso:  python scripts/build_peru360.py --pbf D:/databases/osm/peru-latest.osm.pbf
Naturaleza: «en vivo de tercero» (OSM, ubicación aproximada); los conteos por distrito son «calculado».
Nunca se reparte una cifra: cada punto cae en un solo distrito por punto-en-polígono INEI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from datetime import date
from pathlib import Path

import osmium

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from peru_intel.map import territory  # noqa: E402

OUT = ROOT / "apps" / "web" / "data" / "peru360"

# capa → (grupo, etiqueta, función de clasificación sobre tags)
LAYERS: dict[str, dict] = {
    "huacas":        {"g": "Cultura e historia", "t": "Huacas y sitios arqueológicos"},
    "museos":        {"g": "Cultura e historia", "t": "Museos"},
    "cultura":       {"g": "Cultura e historia", "t": "Centros culturales, teatros y bibliotecas"},
    "monumentos":    {"g": "Cultura e historia", "t": "Monumentos e iglesias históricas"},
    "parques":       {"g": "Cultura e historia", "t": "Parques y áreas verdes con nombre"},
    "gobierno":      {"g": "Estado", "t": "Entidades del Estado (ministerios, sedes, oficinas públicas)"},
    "municipios":    {"g": "Estado", "t": "Municipalidades"},
    "justicia":      {"g": "Estado", "t": "Poder Judicial, fiscalías y juzgados"},
    "penales":       {"g": "Estado", "t": "Establecimientos penitenciarios"},
    "partidos":      {"g": "Estado", "t": "Locales de partidos políticos (declarados en OSM)"},
    "embajadas":     {"g": "Estado", "t": "Embajadas y consulados"},
    "bomberos":      {"g": "Seguridad", "t": "Compañías de bomberos"},
    "policia":       {"g": "Seguridad", "t": "Comisarías y sedes policiales"},
    "universidades": {"g": "Educación", "t": "Universidades"},
    "institutos":    {"g": "Educación", "t": "Institutos y escuelas superiores"},
    "colegios":      {"g": "Educación", "t": "Colegios (solo conteo por distrito)"},
    "hospitales":    {"g": "Salud", "t": "Hospitales y clínicas"},
    "minas":         {"g": "Minería y energía", "t": "Minas, canteras y unidades mineras"},
    "represas":      {"g": "Minería y energía", "t": "Represas y embalses"},
    "energia":       {"g": "Minería y energía", "t": "Centrales eléctricas"},
    "aeropuertos":   {"g": "Transporte", "t": "Aeropuertos y aeródromos"},
    "estaciones":    {"g": "Transporte", "t": "Estaciones de tren y metro"},
    "puertos":       {"g": "Transporte", "t": "Puertos y terminales"},
    "refugios":      {"g": "Emergencia", "t": "Puntos de reunión y zonas seguras"},
}
POINT_ONLY_COUNT = {"colegios"}

_GOV_NAME = re.compile(r"ministerio|gobierno regional|prefectura|subprefectura|reniec|sunat|sunarp|migraciones|essalud|"
                       r"defensor[ií]a|contralor[ií]a|jne|onpe|indecopi|osinergmin|sutran|sucamec|serfor|senasa|ana\b|ala\b", re.I)
_JUST = re.compile(r"judicial|juzgado|corte superior|fiscal[ií]a|ministerio p[uú]blico|m[oó]dulo b[aá]sico de justicia", re.I)
_MINE = re.compile(r"\bmina\b|minera|minero|unidad minera|tajo|relave|socav[oó]n|compa[nñ][ií]a minera", re.I)
_CHURCH_HIST = re.compile(r"catedral|bas[ií]lica|convento|santuario|templo colonial|iglesia matriz", re.I)


def classify(t) -> list[str]:
    """Una entidad puede pertenecer a más de una capa (p. ej., museo dentro de una huaca)."""
    out: list[str] = []
    g = t.get
    am, hi, tour, off, lei, mm, lu, ind = g("amenity"), g("historic"), g("tourism"), g("office"), g("leisure"), g("man_made"), g("landuse"), g("industrial")
    name = g("name") or ""
    if hi in ("archaeological_site", "ruins") or g("site_type") in ("temple", "fortification", "settlement"):
        out.append("huacas")
    if tour == "museum" or am == "museum":
        out.append("museos")
    if am in ("arts_centre", "theatre", "library", "cultural_centre", "community_centre") and name:
        out.append("cultura")
    if hi in ("monument", "castle", "fort", "city_gate") or (hi in ("church", "building", "heritage") and name) or \
            (am == "place_of_worship" and g("heritage")) or (am == "place_of_worship" and _CHURCH_HIST.search(name)):
        out.append("monumentos")
    if lei in ("park", "nature_reserve", "garden") and name:
        out.append("parques")
    if off == "government" or (g("government") and name) or (name and _GOV_NAME.search(name) and (off or am == "public_building" or g("building") == "government")):
        if not _JUST.search(name):
            out.append("gobierno")
    if am == "townhall" or (name and re.match(r"municipalidad", name, re.I) and (am or off or g("building"))):
        out.append("municipios")
    if am == "courthouse" or (name and _JUST.search(name) and (am or off or g("building"))):
        out.append("justicia")
    if am == "prison" or (name and re.search(r"penal\b|penitenciari|\binpe\b|centro juvenil", name, re.I) and (am or off or g("building") or lu)):
        out.append("penales")
    if off == "political_party" or g("political_party"):
        out.append("partidos")
    if am in ("embassy",) or off == "diplomatic" or g("diplomatic"):
        out.append("embajadas")
    if am == "fire_station":
        out.append("bomberos")
    if am == "police":
        out.append("policia")
    if am == "university":
        out.append("universidades")
    if am == "college":
        out.append("institutos")
    if am in ("school", "kindergarten"):
        out.append("colegios")
    if am in ("hospital", "clinic"):
        out.append("hospitales")
    if lu == "quarry" or mm in ("mineshaft", "adit") or ind == "mine" or g("resource") or (name and _MINE.search(name) and (lu or ind or mm)):
        out.append("minas")
    if g("waterway") == "dam" or mm == "dam" or g("water") == "reservoir" or lu == "reservoir" or g("reservoir_type"):
        out.append("represas")
    if g("power") == "plant":
        out.append("energia")
    if g("aeroway") == "aerodrome":
        out.append("aeropuertos")
    if g("railway") in ("station", "halt") or (g("public_transport") == "station" and (g("train") == "yes" or g("subway") == "yes" or g("light_rail") == "yes")):
        out.append("estaciones")
    if lu == "port" or ind == "port" or g("harbour") == "yes":
        out.append("puertos")
    if g("emergency") in ("assembly_point", "safe_area") or (am == "shelter" and g("shelter_type") in ("emergency", "evacuation")):
        out.append("refugios")
    return out


def detail(t, layer: str) -> str:
    g = t.get
    bits = []
    for k in ("operator", "iata", "icao", "plant:source", "plant:output:electricity", "resource", "heritage:operator", "ele",
              "religion", "addr:street", "addr:housenumber", "website"):
        v = g(k)
        if v:
            bits.append(f"{k}={v}")
    for k in ("amenity", "historic", "tourism", "office", "landuse", "man_made", "power", "railway", "aeroway", "waterway"):
        v = g(k)
        if v:
            bits.insert(0, f"{k}={v}")
            break
    return " · ".join(bits)[:220]


LINE_KIND = {"rail": "ferrocarril", "subway": "metro", "light_rail": "metro", "narrow_gauge": "ferrocarril",
             "construction": "obra", "proposed": "proyecto", "disused": "en desuso", "abandoned": "abandonada", "tram": "tranvía"}


def simplify(pts, eps=0.00025):
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1e-12
    dmax, idx = 0.0, 0
    for i in range(1, len(pts) - 1):
        p = pts[i]
        d = abs(dy * p[0] - dx * p[1] + b[0] * a[1] - b[1] * a[0]) / n
        if d > dmax:
            dmax, idx = d, i
    if dmax > eps:
        return simplify(pts[: idx + 1], eps)[:-1] + simplify(pts[idx:], eps)
    return [a, b]


class Handler(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.rows: dict[str, list] = {k: [] for k in LAYERS}
        self.lines: list[dict] = []
        self.seen_ways: set[int] = set()

    def _add(self, cats, lon, lat, t, oid):
        name = t.get("name") or t.get("official_name") or ""
        for c in cats:
            self.rows[c].append([round(lon, 5), round(lat, 5), name, None, detail(t, c), oid])

    def node(self, n):
        if not n.tags:
            return
        cats = classify(n.tags)
        if cats and n.location.valid():
            self._add(cats, n.location.lon, n.location.lat, n.tags, f"n{n.id}")

    def way(self, w):
        t = w.tags
        rw = t.get("railway")
        if rw in LINE_KIND and rw not in ("abandoned",):
            try:
                pts = [(nd.lon, nd.lat) for nd in w.nodes if nd.location.valid()]
            except osmium.InvalidLocationError:
                pts = []
            if len(pts) >= 2:
                kind = LINE_KIND[rw]
                if rw in ("construction", "proposed"):
                    kind = LINE_KIND[rw]
                self.lines.append({"k": kind, "n": t.get("name") or "", "o": t.get("operator") or "", "u": t.get("usage") or "",
                                   "c": [[round(x, 5), round(y, 5)] for x, y in simplify(pts)]})
        if t.get("waterway") == "dam":
            try:
                pts = [(nd.lon, nd.lat) for nd in w.nodes if nd.location.valid()]
            except osmium.InvalidLocationError:
                pts = []
            if len(pts) >= 2:
                self.lines.append({"k": "represa", "n": t.get("name") or "", "o": t.get("operator") or "", "u": "",
                                   "c": [[round(x, 5), round(y, 5)] for x, y in simplify(pts, 0.00005)]})
        if not t or w.is_closed():   # las cerradas se tratan como áreas
            return
        cats = classify(t)
        if not cats:
            return
        try:
            pts = [(nd.lon, nd.lat) for nd in w.nodes if nd.location.valid()]
        except osmium.InvalidLocationError:
            return
        if pts:
            mid = pts[len(pts) // 2]
            self._add(cats, mid[0], mid[1], t, f"w{w.id}")

    def area(self, a):
        cats = classify(a.tags)
        if not cats:
            return
        xs = ys = 0.0
        cnt = 0
        area_deg = 0.0
        try:
            for ring in a.outer_rings():
                pts = [(nd.lon, nd.lat) for nd in ring]
                for i in range(len(pts) - 1):
                    xs += pts[i][0]
                    ys += pts[i][1]
                    cnt += 1
                    area_deg += pts[i][0] * pts[i + 1][1] - pts[i + 1][0] * pts[i][1]
        except osmium.InvalidLocationError:
            return
        if not cnt:
            return
        oid = ("w" if a.from_way() else "r") + str(a.orig_id())
        lat = ys / cnt
        km2 = abs(area_deg) / 2 * (111.32 ** 2) * math.cos(math.radians(lat))
        t = a.tags
        name = t.get("name") or t.get("official_name") or ""
        for c in cats:
            d = detail(t, c)
            if km2 >= 0.001:
                d = (d + f" · área≈{km2:.3f} km²").strip(" ·")
            self.rows[c].append([round(xs / cnt, 5), round(lat, 5), name, None, d[:240], oid])


def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        k = (round(r[0], 3), round(r[1], 3), r[2].lower())
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbf", default=r"D:\databases\osm\peru-latest.osm.pbf")
    a = ap.parse_args()
    pbf = Path(a.pbf)
    t0 = time.time()
    h = Handler()
    h.apply_file(str(pbf), locations=True, idx="flex_mem")
    print(f"lectura {time.time() - t0:.0f} s", flush=True)

    dist_counts: dict[str, dict[str, int]] = {}
    meta_layers = {}
    OUT.mkdir(parents=True, exist_ok=True)
    for layer, info in LAYERS.items():
        rows = dedupe(h.rows[layer])
        kept = []
        for r in rows:
            d = territory.district_at(r[1], r[0])
            if not d:
                continue
            r[3] = d.get("u")
            dist_counts.setdefault(r[3], {}).setdefault(layer, 0)
            dist_counts[r[3]][layer] += 1
            kept.append(r)
        meta_layers[layer] = {**info, "n": len(kept), "con_nombre": sum(1 for r in kept if r[2])}
        if layer not in POINT_ONLY_COUNT:
            (OUT / f"{layer}.json").write_text(json.dumps({"f": ["lon", "lat", "nombre", "ubigeo", "detalle", "osm"], "r": kept},
                                                          ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{layer:14s} {len(kept):7d}", flush=True)

    # líneas: ferrocarril/metro/represas dentro del Perú (punto medio en territorio)
    lines = [ln for ln in h.lines if territory.district_at(ln["c"][len(ln["c"]) // 2][1], ln["c"][len(ln["c"]) // 2][0])]
    (OUT / "lineas.json").write_text(json.dumps(lines, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("líneas", len(lines))
    (OUT / "distritos.json").write_text(json.dumps(dist_counts, separators=(",", ":")), encoding="utf-8")
    sha = hashlib.sha256()
    with pbf.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            sha.update(chunk)
    meta = {"fuente": "OpenStreetMap — extracto Geofabrik peru-latest.osm.pbf", "licencia": "ODbL 1.0 © colaboradores de OpenStreetMap",
            "url": "https://download.geofabrik.de/south-america/peru.html", "archivo_fecha": date.fromtimestamp(pbf.stat().st_mtime).isoformat(),
            "procesado": date.today().isoformat(), "sha256": sha.hexdigest(), "naturaleza": "en vivo de tercero (ubicación aproximada)",
            "transformacion": "pyosmium: clasificación por etiquetas, centroide de áreas, deduplicación ~100 m, punto-en-polígono distrital INEI; "
                              "líneas simplificadas Douglas-Peucker (~25 m).",
            "capas": meta_layers, "lineas": len(lines)}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"total {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
