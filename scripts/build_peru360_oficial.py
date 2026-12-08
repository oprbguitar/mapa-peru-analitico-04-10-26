"""Perú 360 — capas oficiales: conflictos sociales (Defensoría), obras paralizadas (CGR) y cartera minera (INGEMMET/MINEM).

Las descargas se guardan como snapshot inmutable vía SourceHarvester (data/raw/<fuente>/<fecha>/) y se registran en el manifiesto.
Salida: apps/web/data/peru360/{conflictos,obras_paralizadas,proyectos_mineros}.json

Uso: python scripts/build_peru360_oficial.py [--offline]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from peru_intel.map import territory  # noqa: E402
from peru_intel.sources import harvester, registry  # noqa: E402

OUT = ROOT / "apps" / "web" / "data" / "peru360"
RCS_URL = "https://www.defensoria.gob.pe/wp-content/uploads/2026/11/RCS_272_octubre_2026.html"
CGR_URL = ("https://cdn.www.gob.pe/uploads/document/file/9416533/"
           "7715417-informe-de-obras-publicas-paralizadas-en-el-territorio-nacional-a-diciembre-2025f.PDF")
MIN_URL = ("https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/SERV_CARTERA_PROYECTOS_MINEROS/MapServer/0/query"
           "?where=1%3D1&outFields=*&returnGeometry=false&f=json")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def snap(source_id, url, filename, offline):
    p = harvester.latest(source_id, filename)
    if offline and p:
        return p, harvester.sha256_file(p)
    s = harvester.fetch(source_id, url, filename, timeout=180, retries=2)
    return s.path, s.sha256


DEPTS = {norm(r["nombre"]): r for r in territory.index() if r["nivel"] == "departamento"}
DISTS = [r for r in territory.index() if r["nivel"] == "distrito"]


def find_district(dist: str, prov: str | None, dep: str | None):
    nd, npv, ndp = norm(dist), norm(prov or ""), norm(dep or "")
    if ndp in ("lima metropolitana", "lima provincias"):
        ndp = "lima"
    cand = [r for r in DISTS if norm(r["nombre"]) == nd]
    if len(cand) > 1 and npv:
        cand = [r for r in cand if norm(r["provincia"]) == npv] or cand
    if len(cand) > 1 and ndp:
        cand = [r for r in cand if norm(r["departamento"]) == ndp] or cand
    return cand[0] if cand else None


def conflicts(offline):
    path, sha = snap("defensoria_conflictos", RCS_URL, "RCS_272_octubre_2026.html", offline)
    s = path.read_text(encoding="utf-8", errors="ignore")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    lines = [ln.strip() for ln in t.split("\n") if ln.strip()]
    out, miss = [], []
    for i, ln in enumerate(lines):
        if not ln.startswith("Tipo:") or i < 1:
            continue
        title = lines[i - 1]
        m = re.match(r"(.*)\(([^()]+)\)\s*$", title)
        dep = m.group(2).strip() if m else ""
        block = lines[i:i + 40]

        def field(name):
            for j, b in enumerate(block):
                if b.startswith(name):
                    rest = b[len(name):].strip()
                    return rest or (block[j + 1] if j + 1 < len(block) else "")
            return ""
        ubic = field("Ubicación:")
        caso = field("Caso:")
        dm = re.search(r"[Dd]istritos? de ([^,;]+?)(?:,| y |$)", ubic)
        pm = re.search(r"[Pp]rovincias? de ([^,;]+?)(?:,| y |$)", ubic)
        d = find_district(dm.group(1), pm.group(1) if pm else None, dep) if dm else None
        lat = lon = None
        level = "distrito"
        if d:
            lat, lon, ub = d["lat"], d["lon"], d["ubigeo"]
        else:
            dd = DEPTS.get(norm(dep.split("/")[0].split(",")[0]).replace("lima metropolitana", "lima").replace("lima provincias", "lima"))
            if dd:
                lat, lon, ub, level = dd["lat"], dd["lon"], dd["ubigeo"], "departamento"
            else:
                miss.append(title)
                continue
        out.append({"n": (m.group(1).strip() if m else title)[:160], "dep": dep, "tipo": field("Tipo:"), "codigo": field("Código:"),
                    "ubicacion": ubic[:200], "ingreso": field("Ingreso al registro:"), "competencia": field("Competencia:"),
                    "fase": field("Fase / Diálogo:"), "caso": caso[:700], "lat": lat, "lon": lon, "ubigeo": ub, "nivel": level})
    seen, uniq = set(), []
    for c in out:
        if c["codigo"] in seen:
            continue
        seen.add(c["codigo"])
        uniq.append(c)
    doc = {"fuente": "Defensoría del Pueblo — Reporte de Conflictos Sociales N.° 272 (octubre 2026)", "url": RCS_URL, "sha256": sha,
           "periodo": "2026-10", "naturaleza": "oficial", "nota": "Punto = centroide del distrito de la ficha (no la ubicación exacta).",
           "items": uniq}
    (OUT / "conflictos.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    registry.record("defensoria_conflictos", last_downloaded=registry_now(), checksum=sha, status="ok",
                    raw_path=str(path.relative_to(ROOT)), normalized_path="apps/web/data/peru360/conflictos.json")
    print("conflictos", len(uniq), "sin ubicar", len(miss), miss[:5])


def registry_now():
    from peru_intel.storage import sqlite_store
    return sqlite_store.now_iso()


def obras(offline):
    import fitz
    path, sha = snap("cgr_obras_paralizadas", CGR_URL, "obras_paralizadas_dic2025.pdf", offline)
    doc = fitz.open(path)
    text = doc[8].get_text() + "\n" + doc[9].get_text()
    toks = [x.strip() for x in text.split("\n") if x.strip()]
    rows = []
    i = 0
    while i < len(toks) - 5:
        name = toks[i]
        if re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñ .]+$", name) and re.match(r"^[\d,]+$", toks[i + 1]) and toks[i + 2].endswith("%") \
                and re.match(r"^\d+$", toks[i + 3]) and toks[i + 4].endswith("%") and re.match(r"^[\d,]+$", toks[i + 5]):
            if name != "Total" and not name.startswith("G. "):
                nm = norm(name).replace("pc del callao", "callao")
                dd = DEPTS.get(nm) or DEPTS.get({"ancash": "ancash", "junin": "junin"}.get(nm, nm))
                rows.append({"departamento": name, "ubigeo": dd["ubigeo"] if dd else None, "costo_actualizado_soles": int(toks[i + 1].replace(",", "")),
                             "obras": int(toks[i + 3]), "saldo_por_ejecutar_soles": int(toks[i + 5].replace(",", "")),
                             "lat": dd["lat"] if dd else None, "lon": dd["lon"] if dd else None})
            i += 6
            continue
        i += 1
    out = {"fuente": "Contraloría General de la República — Informe N.° 001-2026-CG/SESNC, Tabla 3", "url": CGR_URL, "sha256": sha,
           "corte": "2025-12-31", "naturaleza": "oficial", "nivel": "departamento", "total_obras": sum(r["obras"] for r in rows), "items": rows}
    (OUT / "obras_paralizadas.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    registry.record("cgr_obras_paralizadas", last_downloaded=registry_now(), checksum=sha, status="ok",
                    raw_path=str(path.relative_to(ROOT)), normalized_path="apps/web/data/peru360/obras_paralizadas.json")
    print("obras paralizadas: departamentos", len(rows), "total", out["total_obras"])


def mineros(offline):
    path, sha = snap("ingemmet_cartera_minera", MIN_URL, "cartera_proyectos.json", offline)
    d = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    items = []
    for f in d.get("features", []):
        a = f["attributes"]
        if a.get("LATITUD") is None:
            continue
        inv = {y: a.get(f"INV_{y}") for y in range(2019, 2027) if a.get(f"INV_{y}")}
        exp = {y: a.get(f"EXP_{y}") for y in range(2019, 2027) if a.get(f"EXP_{y}")}
        items.append({"n": a.get("UNIDAD"), "tipo": a.get("COD_TIPO"), "estado": a.get("ESTADO"), "categoria": a.get("CATEGORIA"),
                      "elementos": a.get("ELE_PRINC"), "ubigeo": a.get("DISTRITO"), "altitud": a.get("ALTITUD"),
                      "cartera": a.get("CARTERA_PROY"), "inversion_musd": inv, "exploracion_musd": exp,
                      "comentario": (a.get("CMT_MINERIA") or "")[:400], "ficha": a.get("RUTA_PDF"),
                      "lat": round(a["LATITUD"], 5), "lon": round(a["LONGITUD"], 5)})
    out = {"fuente": "INGEMMET GEOCATMIN — Cartera de proyectos mineros (MINEM)", "url": MIN_URL.split("/query")[0], "sha256": sha,
           "naturaleza": "oficial", "items": items}
    (OUT / "proyectos_mineros.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    registry.record("ingemmet_cartera_minera", last_downloaded=registry_now(), checksum=sha, status="ok",
                    raw_path=str(path.relative_to(ROOT)), normalized_path="apps/web/data/peru360/proyectos_mineros.json")
    print("proyectos mineros", len(items))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for fn in (conflicts, obras, mineros):
        try:
            fn(a.offline)
        except Exception as e:  # cada fuente es independiente
            print(fn.__name__, "ERROR", e)
