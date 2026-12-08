"""Extracto de empresas para el mapa (solo PERSONAS JURÍDICAS activas con coordenadas) desde el Portal de Empresas local.

Entrada : empresas_full.db (padrón RUC SUNAT consolidado + Aduanet + contacto web), solo lectura.
Salida  : data/normalized/empresas_mapa.sqlite (tabla empresa + índice R-tree) — se publica en el contenedor.
Criterio: Persona Jurídica, estado ACTIVO, con latitud/longitud y al menos una señal: comercio exterior, sitio web,
          ≥ 20 trabajadores declarados o entidad pública. No se copia ningún dato de personas naturales
          (ni representantes, ni teléfonos ni correos).

Uso: python scripts/build_empresas_mapa.py [--db D:/databases/portal/empresas_full.db]
"""
from __future__ import annotations

import argparse
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "normalized" / "empresas_mapa.sqlite"
COLS = ("ruc", "razon_social", "nombre_comercial", "tipo_contribuyente", "condicion_domicilio", "ciiu_codigo", "ciiu_descripcion",
        "rubro_normalizado", "comercio_exterior", "sitio_web", "num_trabajadores", "direccion_fiscal", "ubigeo", "departamento",
        "provincia", "distrito", "latitud", "longitud", "buen_contribuyente", "es_entidad_publica", "productos_servicios",
        "fecha_inscripcion", "num_contratos", "monto_contratado")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=r"D:\databases\portal\empresas_full.db")
    a = ap.parse_args()
    src = sqlite3.connect(f"file:{Path(a.db).as_posix()}?mode=ro", uri=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    dst = sqlite3.connect(tmp)
    dst.execute(f"CREATE TABLE empresa ({', '.join(c + (' TEXT PRIMARY KEY' if c == 'ruc' else '') for c in COLS)})")
    dst.execute("CREATE VIRTUAL TABLE empresa_rt USING rtree(id, minx, maxx, miny, maxy)")
    t0 = time.time()
    q = (f"SELECT {', '.join(COLS)} FROM empresa INDEXED BY ix_emp_mapa WHERE latitud IS NOT NULL AND latitud BETWEEN -18.6 AND 0.1 "
         "AND longitud BETWEEN -81.5 AND -68.5 AND tipo_persona = 'Persona Juridica' AND estado_ruc = 'ACTIVO' AND "
         "(comercio_exterior IS NOT NULL OR sitio_web IS NOT NULL OR num_trabajadores >= 20 OR es_entidad_publica = 1)")
    n = 0
    batch = []
    for row in src.execute(q):
        row = list(row)
        ps = row[COLS.index("productos_servicios")]
        if ps:
            row[COLS.index("productos_servicios")] = ps[:300]
        batch.append(row)
        if len(batch) >= 5000:
            dst.executemany(f"INSERT OR IGNORE INTO empresa VALUES ({','.join('?' * len(COLS))})", batch)
            n += len(batch)
            batch.clear()
            print(n, f"{time.time() - t0:.0f}s", flush=True)
    if batch:
        dst.executemany(f"INSERT OR IGNORE INTO empresa VALUES ({','.join('?' * len(COLS))})", batch)
        n += len(batch)
    dst.execute("INSERT INTO empresa_rt SELECT rowid, longitud, longitud, latitud, latitud FROM empresa")
    dst.execute("CREATE INDEX ix_ubigeo ON empresa(ubigeo)")
    dst.commit()
    dst.execute("VACUUM")
    dst.close()
    tmp.replace(OUT)
    print("listo", n, f"{time.time() - t0:.0f}s", OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
