# Hoja de ruta por fases — estado real al 2026-10-04

## Entrega territorial 0.5.0 — 11 de octubre de 2026

| Capacidad | Estado verificado | Límite operativo |
|---|---|---|
| Sentinel-2 por área rectangular/poligonal | Implementado; STAC y GeoTIFF reales verificados | Últimas escenas disponibles, no imagen en tiempo real; escena puede cubrir parcialmente el área |
| Comparador histórico | Superposición A/B y deslizador de opacidad | Comparación visual, sin clasificación automática de cambios |
| Antenas OSM | Render y restauración al cambiar base verificados; consulta real inicial de 13 objetos | Overpass presentó fallos 500/504 posteriores; disponibilidad externa variable |
| OSIPTEL | Filtros por operador/tecnología/medida y positivos/cero declarado | Corte 2025; no estima señal real; faltantes no equivalen a ausencia |
| Vuelos 3D | Histórico local, vacíos explícitos, reproducción y controles | Siete días recibidos por el servidor; retención efímera en Render Free |
| Mapillary | Proxy, capa, visor y estado sin clave implementados/pruebas | Fotografías reales pendientes de clave Mapillary configurada |
| Nubes NOAA | Mosaico infrarrojo observado con hora publicada verificado | Nubes y superficie, no máscara exclusiva; proveedor y latencia de origen |

Evidencia de aceptación/publicación: `docs/eos/PLAN-territorial-2026-10-11.md`.

Priorización del plan maestro local (fases, local frente a web, huecos frente a GOdEyes): `docs/ROADMAP-PLAN-MAESTRO.md`.

Leyenda: ✅ hecho y verificado · 🟡 parcial / requiere configuración · ⬜ pendiente

| Fase | Contenido | Estado | Evidencia / lo que falta |
|---|---|---|---|
| 0 · EOS y auditoría | EOS 4.1.0 instalado (`--host all`), ADOPT, AUDIT, ADR 0001–0004 | ✅ | `docs/eos/`, `docs/adr/` (ADR en estado PROPUESTO hasta tu aceptación) |
| 1 · Mapa standalone | Proxy OFM con caché, paquete territorial, `Ruc360MapAdapter`, offline | ✅ | Falta auditar la carpeta 3SL (no encontrada) y PMTiles |
| 2 · Catálogo de fuentes | `source_registry`, raw inmutable, manifiesto, DuckDB/Parquet, SourceHarvester | ✅ | Pruebas de inmutabilidad y cambio de esquema |
| 3 · Seguridad ciudadana | SIDPOL, indicadores MININTER, población, MPFN, DEVIDA, choropleth por escalas, histórico, índice v1 | ✅ | Percepción de inseguridad: no está en los datasets abiertos usados |
| 4 · Capas RUC360/God's Eye | Vuelos ✅ · satélites ✅ · puertos ✅ · centros de datos ✅ · barcos AIS 🟡 | 🟡 | AIS requiere clave aisstream.io |
| 5 · Tráfico | `TrafficProvider` + `TomTomProvider` | 🟡 | Requiere clave TomTom |
| 6 · Ambiente | IGP+USGS ✅ · GFS/ECMWF ✅ · **clima combinado por punto** ✅ (Open-Meteo + MET Norway sin clave; WeatherAPI, Visual Crossing, OpenWeather, Tomorrow.io 🟡 con clave) · **SENAMHI IDESEP WMS** ✅ · **NASA GIBS** ✅ · FIRMS 🟡 · **eventos naturales NASA EONET** ✅ (sin clave, 11/10/2026) · estaciones SENAMHI 🟡 (CSV) · tsunami ⬜ | 🟡 | Proveedores con clave sin probar con claves reales |
| 6b · Vista realista | Satélite híbrido, Sentinel-2, topográfico, IGN, relieve 3D Terrarium + sombreado + cielo | ✅ | Reutiliza en solo lectura la caché de RUC360 (`data/teselas`) |
| 6c · Interfaz HUD | Estilo táctico inspirado en God's Eye View, noche/día | ✅ | `DESIGN.md` v0.2 |
| 7 · IA | Router local/externo, DataAgent, GeoAnalyst, Verifier | ✅ | Probado con Ollama `qwen3.5:9b` (7/7 oraciones verificadas) |
| 8 · Predicción | StatsForecast AutoETS + anomalías; respaldo naive estacional | ✅ | `requirements-forecast.txt` |
| 9 · Cámaras | Vision Edge: registro, prueba Dahua, búsqueda en red, visor/mosaico, go2rtc, ingesta de eventos | ✅ | Probar con el XVR conectado; nodo de detección fuera del repo |
| 10 · API Route 360 | `/api/v1/intel/*` solo lectura | ✅ (contrato) | Autenticación para acceso en red pendiente |

| 11 · Decisión | Informador 360, observatorio, patrones (Gi*, secuencias, lead/lag, cambios, anomalías, competencia de modelos), rutas estratégicas, Event Store H3 | ✅ | v0.3 |
| 12 · Fuentes de riesgo | INDECI SINPAD, MTC vías, INGEMMET (en línea), RENIPRESS, colegios/bomberos OSM, GDELT (no verificado) | ✅ | datosabiertos exige descarga manual (HTTP 418) |
| 13 · El Niño | ENFEN, ICEN, NOAA CPC, historias animadas, corrientes | ✅ | Actualizar `config/enso_eventos.json` cada comunicado |
| 14 · AI Gateway y voz | Modos EOS, intersección, presupuesto, circuitos, administrador; asistente local/pago y Realtime | ✅ | Probar proveedores de pago con claves reales |
| 15 · Contenedor | Dockerfile, compose con perfiles, exportación a .tar | 🟡 | Construir y probar con Docker Desktop encendido |
| 16 · Conectividad territorial | Cobertura OSIPTEL 2025 por centro poblado y telecom OSM por área visible | 🟡 | Corte OSIPTEL anual; validar futuras actualizaciones. OSM es comunitario e incompleto; PRONATEL, OpenCellID y fibra requieren revisión de fuente, licencia y granularidad |
| 17 · Siguiente | WorldPop/GHSL/VIIRS, COES, CDC-MINSA, Overture, SatNOGS/SDR, Valhalla offline | ⬜ | Priorizar con el usuario |

## Siguientes pasos sugeridos

1. Aceptar o ajustar los ADR (cambiar `status: PROPOSED` → `ACCEPTED`).
2. Cargar claves BYOK en «Claves» y validar AIS, TomTom y FIRMS (hallazgo A-07).
3. Migrar el almacenamiento de claves a DPAPI (hallazgo A-01).
4. Entregar la carpeta 3SL para auditar la cartografía detallada.
5. Programar `ingest all --download` mensual (SIDPOL e indicadores se actualizan cada mes).
6. Empaquetar `data/peru` + teselas como PMTiles para la versión web.

## El Niño 360 · entrega progresiva 14/10/2026

- A: auditoría de los módulos y fuentes existentes; reutilización de historias y registros SINPAD/DesInventar.
- B: inspector con tres momentos, consulta territorial y puntos orientativos para ampliar implementados. Agrupamiento geográfico y puntos de quebradas verificados pendientes.
- C: capítulos con fecha, navegación, velocidad de lectura y filtro mensual sincronizado de registros implementados. Los meses sin cobertura NASA no se sustituyen con imágenes actuales.
- D: accesos de navegación a Costa, Sierra central/sur y Selva alta; modelos locales y capas detalladas pendientes.
- E: editor y persistencia de supuestos conceptuales; calibración hidrológica, huellas y exposición pendientes.
- F: comparación de entradas A/B y exportación JSON implementadas; comparación de impactos, pronóstico integrado, necesidades cuantificadas e informes pendientes.

Consultar el apartado «El Niño 360» de DOCUMENTACION.md para uso y límites. No considerar las etapas D–F completas por disponer de la interfaz.

## Niño costero 2026–2027 · 2 de noviembre de 2026

- ✅ Escenarios CENEPRED oct–dic 2026 y verano 2027 por distrito, base PMLL 2024-2026, puntos/tramos críticos ANA, zonas INGEMMET y susceptibilidad.
- ✅ Cauces HydroRIVERS con vertiente y km al mar; flujo animado por cercanía, simulación ilustrativa de lluvia y huaico con letrero, 3D.
- 🟡 Cauces OSM por vista (`/layers/waterways`) dependen de Overpass; aún sin botón en la interfaz.
- ⬜ Avisos meteorológicos SENAMHI diarios y escenarios CENEPRED «con base en avisos» (lbam) como capa de corto plazo.
- ✅ Leyendas ocultables (mar NASA solo a pedido, leyenda flotante del Niño costero) e interruptor «Mapa de color».
- ✅ Nubes NOAA con clave de brillo y bucle horario; tráfico TomTom vectorial animado; radios del Perú y lanzamientos (GOdEyes).
- ⬜ De GOdEyes aún sin equivalente peruano verificado: CCTV públicas, radar meteorológico, receptores locales ADS-B/AIS, voz ampliada.

## Perú 360 · 8 de diciembre de 2026

Entregado: modo Perú 360 (capas OSM nacionales, capas oficiales, distrito y brechas, radar, redes, evacuación, trenes y
corredores futuros, empresas con contraste web, 3D, exportación) y objetivo simulado ficticio en Operativos.

Pendiente:
- Locales partidarios del ROP/JNE (hoy solo hay 22 en OSM). El portal no ofrece descarga abierta estable.
- Zonas de vida (Holdridge) y decretos regionales de ZEE en texto. Hoy la ZEE es la capa ráster del MINAM.
- Conflictos multirregionales sin ubicar (6). Obras paralizadas por distrito cuando la CGR publique ese nivel.
- Datos abiertos de datosabiertos.gob.pe: su API CKAN no respondía (404) durante la entrega.
- Altura real de los edificios (LiDAR o catastro) en lugar de la estimada por área.
