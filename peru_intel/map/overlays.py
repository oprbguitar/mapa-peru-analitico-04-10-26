"""Capas oficiales en ráster por tesela (INGEMMET GEOCATMIN, MINAM GeoServidor, GFW, SoilGrids) a través del servidor.

- Lista blanca: solo los servicios de OVERLAYS; el navegador nunca elige la URL de origen.
- Caché en disco (data/cache/overlays) con vigencia de 7 días: la segunda vista es instantánea y sobrevive al reinicio.
- Si el proveedor falla se devuelve la última copia vencida (nunca una imagen inventada) o 204.
"""
from __future__ import annotations

import math
import re
import threading
import time
import urllib.parse

from .. import config
from ..sources.harvester import http_get

GEOCATMIN = "https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/"
MINAM = "https://geoservidorperu.minam.gob.pe/arcgis/rest/services/"
ISRIC = "https://maps.isric.org/mapserv?map=/map/{m}.map"

# id → (grupo, título, fuente, tipo, servicio, capas, opacidad, nota)
OVERLAYS: dict[str, dict] = {
    # Minería
    "catastro_minero": {"g": "Minería", "t": "Catastro minero (derechos vigentes)", "src": "ingemmet_geocatmin", "k": "arcgis",
                        "u": GEOCATMIN + "SERV_CATASTRO_MINERO_WGS84/MapServer", "l": "show:0", "o": 0.7, "min": 7},
    "reinfo": {"g": "Minería", "t": "REINFO: mineros en formalización", "src": "ingemmet_geocatmin", "k": "arcgis",
               "u": GEOCATMIN + "SERV_REINFO/MapServer", "l": None, "o": 0.85, "min": 6},
    "pasivos_mineros": {"g": "Minería", "t": "Pasivos ambientales mineros", "src": "ingemmet_geocatmin", "k": "arcgis",
                        "u": GEOCATMIN + "SERV_PASIVO_AMBIENTAL/MapServer", "l": None, "o": 0.9},
    "lotes_petroleros": {"g": "Minería", "t": "Lotes petroleros", "src": "minam_geoservidor", "k": "arcgis",
                         "u": MINAM + "ServicioTematico/MapServer", "l": "show:26", "o": 0.55},
    # Suelo y geología
    "suelo_carbono": {"g": "Suelo y geología", "t": "Suelo: carbono orgánico 0–5 cm (SoilGrids)", "src": "isric_soilgrids", "k": "wms",
                      "u": ISRIC.format(m="soc"), "l": "soc_0-5cm_mean", "o": 0.7, "max": 12},
    "suelo_ph": {"g": "Suelo y geología", "t": "Suelo: pH en agua 0–5 cm (SoilGrids)", "src": "isric_soilgrids", "k": "wms",
                 "u": ISRIC.format(m="phh2o"), "l": "phh2o_0-5cm_mean", "o": 0.7, "max": 12},
    "suelo_arcilla": {"g": "Suelo y geología", "t": "Suelo: % de arcilla 0–5 cm (SoilGrids)", "src": "isric_soilgrids", "k": "wms",
                      "u": ISRIC.format(m="clay"), "l": "clay_0-5cm_mean", "o": 0.7, "max": 12},
    "geologia": {"g": "Suelo y geología", "t": "Geología integrada 1:100 000", "src": "ingemmet_geocatmin", "k": "arcgis",
                 "u": GEOCATMIN + "SERV_GEOLOGIA_100K_INTEGRADA/MapServer", "l": None, "o": 0.6},
    "fallas": {"g": "Suelo y geología", "t": "Fallas geológicas", "src": "ingemmet_geocatmin", "k": "arcgis",
               "u": GEOCATMIN + "SERV_GEOLOGIA_FALLAS/MapServer", "l": None, "o": 0.9},
    "peligros_geo": {"g": "Suelo y geología", "t": "Peligros geológicos (inventario)", "src": "ingemmet_geocatmin", "k": "arcgis",
                     "u": GEOCATMIN + "SERV_PELIGROS_GEOLOGICOS/MapServer", "l": None, "o": 0.9},
    "volcanes": {"g": "Suelo y geología", "t": "Volcanes y peligro volcánico", "src": "ingemmet_geocatmin", "k": "arcgis",
                 "u": GEOCATMIN + "SERV_VOLCANES/MapServer", "l": None, "o": 0.8},
    "hidrogeologia": {"g": "Agua", "t": "Hidrogeología (acuíferos)", "src": "ingemmet_geocatmin", "k": "arcgis",
                      "u": GEOCATMIN + "SERV_HIDROGEOLOGIA_PERU/MapServer", "l": None, "o": 0.6},
    # Ambiente y territorio
    "deforestacion": {"g": "Ambiente", "t": "Pérdida de bosque 2001–2024 (GFW/UMD)", "src": "gfw_tree_loss", "k": "xyz",
                      "u": "https://tiles.globalforestwatch.org/umd_tree_cover_loss/v1.11/tcd_30/{z}/{x}/{y}.png", "o": 0.9, "max": 12},
    "anp": {"g": "Ambiente", "t": "Áreas naturales protegidas y amortiguamiento", "src": "minam_geoservidor", "k": "arcgis",
            "u": MINAM + "ServicioANP/MapServer", "l": "show:4,5,6,7", "o": 0.55},
    "cobertura_vegetal": {"g": "Ambiente", "t": "Cobertura vegetal (MINAM)", "src": "minam_geoservidor", "k": "arcgis",
                          "u": MINAM + "Servicios_GeoPERU/ServicioCoberturaVegetal_MINAM/MapServer", "l": None, "o": 0.6},
    "ecosistemas": {"g": "Ambiente", "t": "Mapa de ecosistemas (MINAM)", "src": "minam_geoservidor", "k": "arcgis",
                    "u": MINAM + "Servicios_GeoPERU/ServicioEcosistemas_MINAM/MapServer", "l": None, "o": 0.6},
    "clima_clasif": {"g": "Ambiente", "t": "Clasificación climática (SENAMHI vía MINAM)", "src": "minam_geoservidor", "k": "arcgis",
                     "u": MINAM + "ServicioTematico/MapServer", "l": "show:35", "o": 0.55},
    "heladas": {"g": "Ambiente", "t": "Frecuencia de heladas", "src": "minam_geoservidor", "k": "arcgis",
                "u": MINAM + "ServicioTematico/MapServer", "l": "show:34", "o": 0.55},
    # Territorio y decretos
    "zee": {"g": "Ordenamiento territorial", "t": "Zonificación Ecológica y Económica aprobada (ZEE)", "src": "minam_geoservidor", "k": "arcgis",
            "u": MINAM + "ServicioZEE/MapServer", "l": None, "o": 0.6},
    "comunidades": {"g": "Ordenamiento territorial", "t": "Comunidades nativas y campesinas", "src": "minam_geoservidor", "k": "arcgis",
                    "u": MINAM + "ServicioTematico/MapServer", "l": "show:30,38", "o": 0.55},
    "reservas_indigenas": {"g": "Ordenamiento territorial", "t": "Reservas territoriales indígenas (PIACI)", "src": "minam_geoservidor", "k": "arcgis",
                           "u": MINAM + "ServicioTematico/MapServer", "l": "show:7", "o": 0.55},
    "arqueologia_minam": {"g": "Ordenamiento territorial", "t": "Sitios arqueológicos declarados (polígonos)", "src": "minam_geoservidor", "k": "arcgis",
                          "u": MINAM + "ServicioTematico/MapServer", "l": "show:2", "o": 0.8},
    "huella_humana": {"g": "Ordenamiento territorial", "t": "Huella humana (MINAM)", "src": "minam_geoservidor", "k": "arcgis",
                      "u": MINAM + "Servicio_Huellahumana/MapServer", "l": None, "o": 0.6},
}

TTL = 7 * 86400
_LOCKS: dict[str, threading.Lock] = {}
_EMPTY_MAX = 120   # bytes: PNG vacío del proveedor (tesela sin elementos)


def catalog() -> list[dict]:
    return [{"id": k, "group": v["g"], "title": v["t"], "source_id": v["src"], "opacity": v["o"], "minzoom": v.get("min", 4),
             "maxzoom": v.get("max", 17), "tiles": f"/api/v1/intel/overlays/{k}/{{z}}/{{x}}/{{y}}.png"} for k, v in OVERLAYS.items()]


def _bbox3857(z: int, x: int, y: int) -> list[float]:
    extent = math.pi * 6378137
    step = 2 * extent / 2 ** z
    return [x * step - extent, extent - (y + 1) * step, (x + 1) * step - extent, extent - y * step]


def source_url(oid: str, z: int, x: int, y: int) -> str:
    o = OVERLAYS[oid]
    if o["k"] == "xyz":
        return o["u"].format(z=z, x=x, y=y)
    bbox = ",".join(f"{v:.3f}" for v in _bbox3857(z, x, y))
    if o["k"] == "wms":
        return o["u"] + "&" + urllib.parse.urlencode({"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": o["l"],
                                                       "STYLES": "", "FORMAT": "image/png", "TRANSPARENT": "true", "CRS": "EPSG:3857",
                                                       "BBOX": bbox, "WIDTH": 256, "HEIGHT": 256})
    params = {"bbox": bbox, "bboxSR": 3857, "imageSR": 3857, "size": "256,256", "format": "png32", "transparent": "true",
              "dpi": 96, "f": "image"}
    if o.get("l"):
        params["layers"] = o["l"]
    return o["u"] + "/export?" + urllib.parse.urlencode(params)


def tile(oid: str, z: int, x: int, y: int) -> bytes | None:
    if oid not in OVERLAYS:
        raise KeyError(oid)
    if not (0 <= z <= 18 and 0 <= x < 2 ** z and 0 <= y < 2 ** z):
        raise ValueError("Tesela no válida")
    o = OVERLAYS[oid]
    if z < o.get("min", 0) - 1 or z > o.get("max", 18):
        return None
    folder = config.DATA / "cache" / "overlays" / oid / str(z) / str(x)
    path = folder / f"{y}.png"
    if path.exists() and time.time() - path.stat().st_mtime < TTL:
        data = path.read_bytes()
        return data if len(data) > _EMPTY_MAX else None
    lock = _LOCKS.setdefault(f"{oid}/{z}/{x}/{y}", threading.Lock())
    with lock:
        try:
            data = http_get(source_url(oid, z, x, y), timeout=25, retries=1, headers={"User-Agent": "MapaPeruAnalitico/1.0"})
        except Exception:
            data = None
        if data and data[:8] == b"\x89PNG\r\n\x1a\n":
            folder.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return data if len(data) > _EMPTY_MAX else None
        if path.exists():           # proveedor caído: última copia (vencida) en lugar de nada
            return path.read_bytes()
        return None


OVERLAY_RX = re.compile(r"^/api/v1/intel/overlays/([a-z_]{2,32})/(\d{1,2})/(\d{1,7})/(\d{1,7})\.png$")
