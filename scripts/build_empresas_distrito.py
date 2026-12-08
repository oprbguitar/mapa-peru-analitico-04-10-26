"""Conteo de personas jurídicas ACTIVAS por distrito (UBIGEO) y rubro, con cuántas hacen comercio exterior.

Entrada: empresas_full.db del Portal de Empresas (padrón RUC SUNAT). Salida: apps/web/data/peru360/empresas_distrito.json
Naturaleza: oficial (conteo directo del padrón por el UBIGEO del domicilio fiscal). Sin datos de personas naturales.
"""
import json, sqlite3, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
db = sys.argv[1] if len(sys.argv) > 1 else r"D:\databases\portal\empresas_full.db"
c = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
t = time.time()
out = {}
for ub, rubro, comex, n in c.execute(
        "SELECT ubigeo, rubro_normalizado, comercio_exterior IS NOT NULL, count(*) FROM empresa INDEXED BY ix_emp_tipo_conf "
        "WHERE tipo_persona = 'Persona Juridica' AND estado_ruc = 'ACTIVO' AND ubigeo IS NOT NULL GROUP BY 1, 2, 3"):
    d = out.setdefault(ub, {"total": 0, "comex": 0, "rubros": {}})
    d["total"] += n
    if comex:
        d["comex"] += n
    d["rubros"][rubro or "Sin rubro"] = d["rubros"].get(rubro or "Sin rubro", 0) + n
doc = {"fuente": "SUNAT — padrón RUC consolidado en el Portal de Empresas local", "naturaleza": "oficial",
       "nota": "Personas jurídicas activas por UBIGEO del domicilio fiscal (no del local donde operan).", "distritos": out}
(ROOT / "apps/web/data/peru360/empresas_distrito.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("distritos", len(out), "empresas", sum(v["total"] for v in out.values()), f"{time.time()-t:.0f}s")
