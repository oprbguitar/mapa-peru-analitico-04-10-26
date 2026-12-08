# Documentación — Mapa Perú Analítico

## Inicio con color, casos de prensa, proximidad de calle y padrón local · 8 de diciembre de 2026

**Cómo acceder (botones del panel «Bienvenido» al abrir el mapa):**
1. **Colorear un departamento, provincia o distrito**: abre Perú 360 → Territorio.
2. **Capas nacionales y oficiales**: abre Perú 360 → Capas y Oficial.
3. **Edificios 3D de colores**: abre Perú 360 → 3D. Acerca el mapa a nivel 14.
4. **Operativos con casos reales de prensa**: abre Operativos → Guardados.

| Pedido | Resultado |
|---|---|
| El inicio se veía feo | Al abrir, cada departamento tiene un color de orientación con su nombre (no codifica cifras) y el panel **Bienvenido** muestra accesos directos. Se oculta al activar una capa temática o al cambiar de modo. |
| Simulaciones con casos reales de prensa | Operativos → Guardados → **Casos reales de prensa**: 6 casos con su nota (Caretas, Correo, RPP, El Peruano), entre ellos Titanic 2026, Los Letales del Norte, Cuentas del miedo, Los Gotas del Callao, Centinela de Hierro (Pataz) y Lima Este. La fecha, las entidades, los efectivos, los inmuebles, los detenidos y los lugares salen de la nota. El punto exacto (centroide del distrito o sede OSM), la hora y la dotación por punto son **supuestos**. Sin nombres de personas. |
| Proximidad de calle bien detallada (solo en esta PC) | Perú 360 → Radar y zonas → **▦ Calle**: vías a menos de 250 m con su distancia, cruce más cercano, número de puerta frente al punto (casa OSM o interpolado), puertas numeradas cercanas, manzana/lote, código postal y agregados del padrón por calle. El objetivo simulado de Operativos también lo incluye. |
| Integrar `D:\databases\people` (solo local) | Se usa **solo como direcciones y estadística agregada**: registros, calles y direcciones por distrito, calles con más registros, pirámide de nacimientos por provincia y conteos por calle, con supresión de valores menores que 10. **No** se leen la tabla `residente`, los índices de DNI, nombres, familias ni homónimos, y no hay conteos por puerta: ningún resultado identifica a una persona. Ruta `PI_PEOPLE_DIR`; endpoints `/api/v1/local/*` con 403 en línea. |
| Integrar RUC 10 (solo local) | Territorio → ficha del distrito: RUC 10 con distrito asignado (conteo por estado y lista de activos, sin teléfonos, correos ni representantes). **Empresas → Tipo: RUC 10 o Ambos**: puntos rosados ubicados por el geocodificador local `scripts/geocode_ruc10.py` (ver abajo). En línea: 403 y sin puntos. |

Verificación: 222 pruebas, `design-lint` APROBADO; en el navegador se comprobaron el inicio coloreado, el caso «Cuentas del miedo»
(10 puntos), la calle en Av. José Pardo (cruce con Elías Aguirre a 14 m, puerta ≈615 y código postal 15074) y la ficha de
Miraflores con el padrón local y los RUC 10.

## Perú 360: mapa operativo nacional · 8 de diciembre de 2026

Modo nuevo **Perú 360** (segundo botón de la barra) con diez pestañas. Lleva a todo el país lo que DepLima / Lima Digital
hacía para Lima. «Simular» quedó **oculto y deshabilitado** («en revisión»), porque era la opción que aún no funcionaba.

| Pestaña | Qué hace | Naturaleza del dato |
|---|---|---|
| Capas | 24 capas nacionales: huacas (3 171), museos, cultura, monumentos, parques (5 459), Estado, municipios, justicia, penales (97), **locales de partidos políticos** (22 en OSM), embajadas, bomberos, policía (1 470), universidades (445), institutos, hospitales (3 740), minas (1 438), represas (2 075), energía, aeropuertos (147), estaciones, puertos, refugios; líneas de tren y metro | En vivo de tercero (OSM, PBF Geofabrik del 11-oct-2026) |
| Oficial | Conflictos sociales (Defensoría, Reporte N.° 272, oct. 2026: 88 casos ubicados por distrito o departamento, 6 multirregionales sin ubicar); obras paralizadas por departamento (CGR, a dic. 2025: 2 416); cartera de proyectos mineros (INGEMMET, 158); 23 capas ráster oficiales: catastro minero, REINFO, pasivos, lotes petroleros, SoilGrids (carbono, pH, arcilla), geología, fallas, peligros, volcanes, hidrogeología, deforestación (GFW), ANP, cobertura vegetal, ecosistemas, clima, heladas, **ZEE**, comunidades, reservas indígenas, arqueología y huella humana | Dato oficial |
| Territorio | Elige **Departamento, Provincia o Distrito** (botones o listas encadenadas) y haz clic en el mapa: se colorea solo ese territorio y, opcionalmente, cada una de sus provincias o distritos con un color distinto y su nombre. La ficha suma ascendentemente los distritos (nunca reparte) y sus subdivisiones se pueden abrir con un clic | Oficial, calculado o estimación |
| Distrito | Clic en el mapa: delimita el distrito (exterior atenuado) y arma una ficha con población, denuncias 2025 y tasa, empresas activas por rubro, **brechas** (comisaría, hospital, bomberos, colegio, municipio, refugio, con el más cercano), inventario y CSV | Oficial, calculado o estimación, según la cifra |
| Radar y zonas | Radar de entidades cercanas con barrido animado y enlaces; zona por polígono (doble clic para cerrar) con inventario | Calculado |
| Redes | Redes de universidades, comisarías, penales y minería (árbol de expansión mínima + k vecinos) con listado | Calculado |
| Evacuar | Ruta a pie o en vehículo hasta el refugio o la salida más cercana (OSRM); radio de impacto | Calculado; si no hay servicio de rutas, línea recta rotulada como estimación |
| Trenes | Red ferroviaria y metro existentes y **corredores futuros simulados** entre aeropuertos (MST + enlace a la estación existente más cercana a 150 km o menos) | Proyección (no es un proyecto oficial) |
| Empresas | Personas jurídicas (solo RUC 20) a la vista con rubro, CIIU y comercio exterior; **contraste con su web**: coincide / parcial / no coincide / sin web / no responde | Dato oficial (SUNAT) + calculado |
| 3D | Edificios extruidos (VIDA Google+Microsoft+OSM, PMTiles por rangos) en estilos **Neón por altura**, **Arcoíris** o **Sobrio**, que brotan desde el suelo y admiten vuelo en órbita; altura estimada en pisos de 3 m según el área de la huella; terreno y **línea de visión** entre dos puntos | Estimación |
| Exportar | CSV nacional por distrito, CSV de las capas activas, de obras, de conflictos y de proyectos mineros (UTF-8 con BOM) | — |

**Operativos**: cada operativo puede **generar un objetivo simulado**, compuesto por:
- la dirección aproximada del punto (OSM Nominatim o, si no responde, el distrito INEI);
- una **persona ficticia** con documento `SIM-XXXXXX`. Ese formato no es el de un DNI de 8 dígitos y nunca coincide con uno real.

La persona del objetivo es siempre ficticia. `D:\databases\people` se usa solo en local, como calles y estadística
agregada (ver la sección del 8 de diciembre). Nunca para identificar o ubicar a una persona.

### Cómo regenerar los datos

```powershell
python scripts/build_peru360.py            # PBF OSM → apps/web/data/peru360/*.json (≈7 min, requiere pyosmium)
python scripts/build_peru360_oficial.py    # Defensoría, CGR, INGEMMET (registra en el catálogo; --offline usa data/raw)
python scripts/build_empresas_mapa.py      # extracto data/normalized/empresas_mapa.sqlite (solo RUC 20 activos)
python scripts/build_empresas_distrito.py  # conteo por distrito y rubro
```

`PI_EMPRESAS_DB` apunta a la base completa local (si no existe, se usa el extracto de 3 458 empresas con señales).
`PI_BUILDINGS_PMTILES` cambia la fuente de edificios. Los overlays y los edificios pasan por un proxy con lista blanca y
caché de 7 días en `data/cache/`.

**Límites**:
- Los puntos de OSM tienen cobertura desigual, y «sin registro» puede ser un faltante en OSM.
- Las obras paralizadas solo existen por departamento, porque la CGR no publica el detalle distrital y no se reparten (regla 3).
- La altura de los edificios es estimada.
- Los corredores de tren son una simulación.

Verificación: 218 pruebas (`tests/test_peru360.py` nuevo), `design-lint` APROBADO.

## Leyendas ocultables, nubes y tráfico animados e integraciones de GOdEyes · 2 de noviembre de 2026

| Pedido | Resultado |
|---|---|
| La leyenda «Anomalía de temperatura del mar» colgaba en todo el mapa | La tarjeta «El Niño en el mapa» plegada ya no dibuja nada: ni la capa NASA del mar, ni su leyenda, ni flechas, rótulos o corrientes. La temperatura del mar y su leyenda aparecen al desplegar la tarjeta o con la casilla **Temperatura del mar (NASA) y su leyenda** del panel Niño costero. |
| Leyenda por colores y líneas de la simulación, ocultable | Leyenda flotante **Leyenda · mes** abajo a la izquierda: solo muestra lo visible (niveles, cauces al mar/Amazonía, flujo, frente de huaico, lluvia, puntos y tramos ANA, zonas INGEMMET). Se pliega a su título; en pantallas menores de 1024 px empieza plegada. |
| Desactivar el mapa de color | Interruptor **Mapa de color**: apaga juntos los rellenos de distritos, la mancha de susceptibilidad y el mar NASA; quedan cauces, puntos y animación. |
| Nubes reales como en GOdEyes | Infrarrojo NOAA nowCOAST con la **clave de brillo de GOdEyes** (`infraredAlpha.js`, MIT): brillo lineal 0,4–0,7 → opacidad *smoothstep*; suelo y mar transparentes, topes fríos como velo blanco. Bucle de las últimas 5 horas observadas con fundido (0,9 s por hora, pausa en la más reciente); con movimiento reducido, solo la última. `…/clouds/tiles/{z}/{x}/{y}.png?time=&key=1`. |
| Tráfico TomTom animado como en GOdEyes | Desde nivel 11, teselas vectoriales TomTom «Traffic flow» (`/api/v1/intel/traffic/flow/{z}/{x}/{y}.pbf`, clave solo en el servidor): vehículos que avanzan por cada vía con color y velocidad según `traffic_level` (verde ≥ 0,85, ámbar ≥ 0,55, rojo menor; umbrales de GOdEyes); vías cerradas sin vehículos. En vista amplia sigue el ráster de color. |
| Integraciones de GOdEyes | **Radios del Perú** (radio-browser.info, 64 emisoras HTTPS con ubicación; clic para escucharlas en el mapa) en Infraestructura, y **Próximos lanzamientos espaciales** (Launch Library 2) junto a Satélites. Ambas con respaldo en disco: si el proveedor falla se muestra la última copia con «desactualizado (N min)» y un aviso, nunca como dato en vivo. |

Fuera de esta entrega (GOdEyes usa CesiumJS y servicios de EE. UU./Europa sin equivalente peruano verificado): CCTV públicas,
radar meteorológico CONUS, receptores locales ADS-B/AIS y ampliaciones de voz. Quedan en `docs/ROADMAP.md`.
Verificación: 207 pruebas (`PYTHONIOENCODING=utf-8`), `design-lint` APROBADO; navegador en una instancia temporal: nubes en bucle
sobre la Amazonía, 585 tramos de tráfico animados en Lima (z14), 159 puntos de radio, leyenda del mar oculta hasta pedirla.

## Niño costero 2026–2027: lluvias, quebradas y huaicos sobre el mapa · 2 de noviembre de 2026

**Qué se hizo.** En el modo **El Niño**, la ficha derecha abre con la banda **Niño costero 2026–2027** (replegable). Permite filtrar
por mes (nov 2026 → jun 2027), elegir amenaza (huaicos y deslizamientos / inundación) y activar capas que el propio mapa dibuja:

| Capa | Fuente y fecha | Naturaleza |
|---|---|---|
| Distritos en riesgo del mes | CENEPRED · SIGRID, escenarios por pronóstico trimestral 101 (oct–dic 2026) y 100 (verano 2027), actualización set. 2026; abr–jun 2027 sin escenario → base PMLL 2024-2026 | oficial |
| Cauces que van al mar (Pacífico) y hacia la Amazonía/Titicaca | HydroRIVERS v1.0 (HydroSHEDS, CC BY 4.0): tramos en sentido del flujo, vertiente y km al mar calculados con `NEXT_DOWN` | calculado |
| Tramos y puntos críticos | ANA (fichas vía SIGRID): coordenadas UTM de **inicio y fin** publicadas, convertidas a WGS84 | oficial |
| Zonas críticas | INGEMMET (vía SIGRID) | oficial |
| Susceptibilidad (mancha) | Entrega local «Data Niño 2026/» del PMLL 2024-2026 (UTM 18S) rasterizada en Web Mercator (~330 m/píxel) | oficial |

Pronóstico citado por mes: **Comunicado Oficial ENFEN N.° 19-2026** (30/10/2026; próximo 13/11/2026): Niño 1+2 extraordinario hasta
febrero 2027, descenso hasta junio; lluvias sobre lo normal en costa norte, sierra occidental, costa central y sierra central
occidental (nov–ene) y en costa norte, costa central y sierra norte occidental en verano; caudales altos en Tumbes, Chira, Piura,
La Leche y Jequetepeque y desde diciembre en Chillón, Rímac y Lurín. `config/enso_eventos.json` quedó actualizado a ese comunicado.

**Animación por cercanía.** Vista nacional: líneas estáticas. **Nivel 7+**: guiones que avanzan aguas abajo en los cauces «activos»
(distrito con nivel alto o muy alto en el mes, o punto crítico ANA a ≤ 2 km). **Nivel 9+** con «Simulación automática al acercar»:
lluvia ilustrativa (inclinada con el viento real del centro, Open-Meteo), frente de huaico que recorre cada quebrada del Pacífico de
distritos con nivel alto y un letrero **Simulación** en el inicio de la quebrada más cercana al centro, con su cuenca y km al mar, más
un rótulo en su final («Desemboca en el mar» / «Sigue aguas abajo»). La lluvia se apaga fuera de la vertiente del Pacífico y en
meses sin pronóstico de lluvias. Todo es nativo de MapLibre: funciona igual con **3D/relieve**. «Lectura con IA de esta vista» usa
el asistente existente (cita ENFEN, Verifier); la IA no calcula cifras ni niveles. Clic en cualquier elemento abre su ficha y enlace.

**Otros cambios.** Las secciones del panel El Niño (estado ENFEN, ICEN, comparación, historias, corrientes, IA, fuentes) son
replegables; «El Niño 360» y la tarjeta «El Niño en el mapa» empiezan plegadas. **Noche/día ya no cambia el mapa**: solo encabezados,
paneles y letras; el mapa base se cambia en «Capas». `GET /api/v1/intel/layers/waterways?bbox=` devuelve cauces OSM del área visible
con destino (río, mar a ≤ 1,5 km de la costa OSM, fuera de vista) — Overpass estuvo saturado al construir esto, por eso la base
nacional es HydroRIVERS.

**Contraste.** CENEPRED publicó los **mismos niveles** distritales para oct–dic 2026 y verano 2027. Frente a la base PMLL 2024-2026,
875 distritos suben de nivel en al menos una amenaza; los distritos con riesgo muy alto por movimientos en masa pasan de 262 a 686
y por inundación de 78 a 112 (calculado sobre 1 824 distritos con geometría).

**Regenerar** (los originales van a `data/raw/`, fuera de Git):

```bash
curl -L -o data/raw/cenepred/escenario_trimestral/100_tabla.zip https://sigrid.cenepred.gob.pe/sigridv3/storage/escenario_trimestral/100_tabla.zip
curl -L -o data/raw/cenepred/escenario_trimestral/101_tabla.zip https://sigrid.cenepred.gob.pe/sigridv3/storage/escenario_trimestral/101_tabla.zip
python scripts/build_nino_costero.py          # distritos, críticos, susceptibilidad (≈ 10 min por el raster) · --skip-raster
python scripts/build_cauces.py                # HydroRIVERS_v10_sa_shp descomprimido en data/raw/hydrosheds/
```

Cada comunicado nuevo: actualizar `ENFEN` y `MONTHS` en `apps/web/js/nino-costero.js` y `config/enso_eventos.json`; con un escenario
CENEPRED nuevo, cambiar los ids en `SCENARIOS` del script. **Límites:** HydroRIVERS tiene ~500 m de resolución y no calza con cada
calle; la lluvia y el huaico son ilustrativos (sin milímetros, caudal ni alcance); los niveles nunca se reparten a centros poblados.
Verificación: 203 pruebas (`PYTHONIOENCODING=utf-8`), `design-lint` APROBADO, navegador: z11 en Lima Este con letrero y frente de
huaico, 3D con relieve, modo día sin cambio del mapa y 360 px sin desplazamiento horizontal.

## Radar de comisarías, limpiar ejemplos y un solo puerto con cierre · 12 de octubre de 2026

| Pedido | Resultado |
|---|---|
| Borrar o retirar los operativos de ejemplo y volver a aplicarlos | En **Operativos**: **Retirar ejemplo** quita solo los operativos de ejemplo (marcados «ejemplo»; también los guardados con la versión anterior) y conserva los tuyos; **Limpiar todo** vacía el plan (con confirmación; los planes guardados no se tocan); **Ejemplo** los vuelve a agregar sin borrar los tuyos. |
| Ubicar comisarías y ver su radar / alrededores con un clic, también en Mapa | Botón **◎ Comisarías** en la barra de vista del mapa (y **◎ Radar de comisarías** en Operativos → Apoyos). Con el radar activo, cada comisaría territorial a la vista muestra su **radio de inflexión** (mitad de la distancia a la vecina) y un clic en el mapa abre la **más cercana** con su **área de atención** (Voronoi), anillos de inflexión, inflexión media y alcance, barrido animado, vecinas (clic para saltar), sedes dentro del área y denuncias oficiales del **distrito** tal cual (sin repartir). También desde el popup de una comisaría (**◎ Radar y área de atención**). |
| El área se veía mínima en Lima | Las direcciones, divisiones, escuelas, batallones y similares (DIRPROC, DIVINCRI, DIPROVE, Policía Canina…) ya no cuentan como «vecinas»: solo las dependencias territoriales. |
| Un solo puerto y poder cerrar el mapa | Se quitaron las configuraciones 8361/8362: el mapa usa solo **8360**. **⏻ Cerrar mapa** (menú ⋯, solo en la instalación local) detiene el servidor; **CERRAR-MAPA.bat** hace lo mismo; si el mapa ya está abierto, **INICIAR-MAPA.bat** pregunta *[A] Abrir* o *[C] Cerrar*. El cierre solo se acepta desde esta PC y desde la propia página (403 desde otro origen). |

API: `GET /api/v1/intel/coverage/radar?bbox=` · `GET /api/v1/intel/coverage/nearest?…&territorial=1` · `POST /api/v1/local/shutdown` (local).
Verificación: 196 pruebas, `design-lint` APROBADO; navegador en 8360: radar en Mapa (Comisaría PNP Rímac: 1,58 km², inflexión 0,55 km) y
en Operativos; retirar/limpiar/reaplicar ejemplo; el botón de cierre dejó sin procesos los puertos 8360–8362.


## Operativos conjuntos sobre el mapa · 12 de octubre de 2026

Modo **Operativos** en la barra superior (en línea y local). Guía de uso: [docs/GUIA-OPERATIVOS.md](docs/GUIA-OPERATIVOS.md).

### Qué se hizo

| Pedido | Resultado |
|---|---|
| Simular operativos en conjunto y en simultáneo, en varias regiones | Hasta 12 operativos por plan, cada uno con número, color, incidencia, prioridad, hora de inicio, minutos en sitio y complejidad. Se crean con clic en el mapa, se arrastran y se ven todos a la vez (chips + «Vista conjunta»). **Ejemplo** carga 4 operativos en Lima, Callao, Iquitos y Piura. |
| Ver apoyos locales (comisarías, hospitales, fiscalías, mercados, aeropuertos, puertos, bases militares y navales) y conectarlos | Capa de apoyos por categoría (12 tipos) y pestaña **Apoyos** con los 3 más cercanos de cada tipo; **Conectar** dibuja el enlace al operativo y queda en el plan. Nueva fuente `osm_infraestructura` (124 aeropuertos, 28 puertos, 153 instalaciones militares, 28 navales, 1 915 mercados) por `SourceHarvester`. |
| Elegir vehículos, personal, intervenciones; cada uno con color y gráfico | 14 tipos de recurso (patrullero, motorizado, unidad especial, agentes a pie, dron, serenazgo, ambulancia, bomberos, fiscal, Ejército, Marina, helicóptero, camión logístico, colaboración externa), cada uno con **color y sigla** propios, cantidad, personas, demora de salida, origen automático o fijado en el mapa y «ensayar falla». Plantillas por incidencia. |
| Recorrido animado y tiempo según tráfico, incidencia y fallas | Al **Calcular**, cada recurso sale de su sede, sigue la ruta OSRM por calles (aire y agua en línea recta) y llega; se ven alistamiento, rumbo, rastro recorrido, falla (⚠, parada), unidades en sitio alrededor del punto y retorno. Tiempo = OSRM × factor del recurso × tráfico (perfil horario supuesto, TomTom si hay clave o factor fijo) ÷ lluvia × complejidad; Monte Carlo con semilla → **P50/P90**. |
| Costo logístico, operativo y fiscal; Policía, Fuerzas Armadas y colaboraciones externas | Desglose por institución (PNP, municipal, salud, bomberos, Ministerio Público, FF. AA., logística, externos) y por tipo (personal, vehículos, despliegue). Solo con el **tarifario que ingresa el usuario**; «Cargar ejemplo» trae valores ilustrativos rotulados **EJEMPLO · no oficial**. Aeronaves cobran solo horas de vuelo. |
| Dos visores en paralelo que se actualizan en tiempo real | **Visor 1 · Tablero en vivo** (reloj T+ y hora, unidades por fase, personal en sitio, km, costo acumulado, llegadas por operativo, costo por institución). **Visor 2 · Cronograma y bitácora** (Gantt por recurso con P90 y cursor arrastrable; eventos del minuto). Editar el plan recalcula solo (0,7 s). |
| Descargar, grabar video, guardar | **● Grabar video** (MP4/WebM 720p o 1080p) del operativo animado de principio a fin con HUD táctico (DTG, UTM, T+, totales, leyenda, «SIMULACIÓN · RECURSOS HIPOTÉTICOS»); **PNG** del cuadro; **CSV** con el desglose por recurso, método y fuentes; **JSON** del plan. **Guardados**: biblioteca en el navegador y apertura de archivos. |

### Naturaleza de cada dato

- **Oficial:** hospitales y establecimientos de salud (RENIPRESS).
- **En vivo de tercero:** comisarías, serenazgo, fiscalía, judicial, bomberos, aeropuertos, puertos, bases y mercados (OpenStreetMap, ubicación aproximada); tráfico TomTom si hay clave.
- **Calculado:** rutas OSRM, distancias, km recorridos.
- **Estimación:** tiempos de llegada (P50/P90), fallas, costos. Todo supuesto (perfil horario, velocidades, minutos por incidencia, probabilidad de falla) es visible y editable. El tarifario de ejemplo no es oficial.
- No usa información reservada ni dotaciones reales; los recursos son hipotéticos (ejercicio de mesa).

### Archivos

`peru_intel/simulation/joint_ops.py` (motor), `peru_intel/ingestion/infrastructure.py` (fuente nueva),
`apps/web/js/joint-ops.js` · `joint-ops-model.js` · `joint-ops-view.js` · `joint-ops-media.js`, `apps/web/css/joint-ops.css`,
tokens `--ops-*` en `tokens.css`, `tests/test_joint_ops.py`. API en [docs/API.md](docs/API.md#operativos-conjuntos-en-línea-y-local).

### Verificación

192 pruebas Python aprobadas (9 nuevas). `design-lint` APROBADO (0/20). Navegador real a 1440 px y 375 px: ejemplo de 4
operativos con 21 recursos y 13 rutas OSRM; animación con rastro y siglas; costo por institución con tarifas de ejemplo;
video MP4 de 3,1 MB y PNG de 370 KB generados; sin desplazamiento horizontal en móvil.


## El Niño explicado, cobertura de comisarías, clima, calle, satélite y claves de modelos · 12 de octubre de 2026

### Qué se hizo

| Pedido | Resultado |
|---|---|
| Ayuda de Simular → Operativo tapaba el mapa | Aviso compacto bajo la barra, con ✕; se cierra solo a los 8 s y no vuelve en la sesión. Sin unidades ya no aparece la tarjeta «Elige una unidad…» sobre la zona. |
| Vistas superpuestas en Simular | La barra ocupa todo el ancho y se parte en filas (sin desplazamiento). Su altura real (`--sim-top-h`, medida con ResizeObserver) coloca debajo la capa táctica (izquierda) y nivel/3D/relieve (derecha). |
| Medir no era exacto | Distancia geodésica (haversine, radio medio WGS84) en m o km con 3 decimales, tramo en vivo hasta el cursor, rumbo, panel con total y último tramo. Doble clic termina; Esc borra. |
| Cuadrícula de hasta ½ km | Cuadrícula **UTM real** (líneas de este/norte de la zona del centro, inversa UTM submétrica): apagada → 1 km → 500 m (botón o tecla G). |
| Menús que no se cerraban (🔔, ⋯) | Se cierran al retirar el puntero (pausa de 450 ms), con clic fuera o Esc. |
| Clima interactivo con la clave | Botón **☁ Clima**: proveedor (OpenWeather, Tomorrow.io, NASA, SENAMHI) × tipo (lluvia, nubes, temperatura, viento, presión), opacidad y valor exacto al hacer clic (todos los proveedores lado a lado). Las teselas con clave pasan por el servidor; la clave no llega al navegador. |
| Claves de JEV y otros modelos | En **Claves → Modelos e intérpretes**: agregar con selector (JEV, Anthropic, OpenAI, Gemini, DeepSeek, Groq, OpenRouter, Mistral, otro compatible), usar, probar, editar y quitar. «Usar» copia la conexión a `jev_url/jev_api_key` o `external_*`; JEV envía su clave como Bearer. |
| Mapillary no funcionaba con la clave | La clave era válida; la búsqueda por recuadro de la Graph API responde «reduce the amount of data» en Lima. Ahora: cobertura con las **teselas vectoriales oficiales** (verde, zoom ≥ 13), clic → foto más cercana a ~60 m, recorrido por la secuencia (◀ ▶ y reproducción), filtros Todas/360°/Planas y año mínimo, panorámicas arrastrables. |
| Selector de imágenes NASA como Gods View | Panel «Imágenes recientes»: Seleccionar área / Usar vista / Limpiar, fuente **Sentinel‑2 10 m** o **NASA VIIRS diaria**, modos **Imagen · vs Mapa base · A / B** con cortina arrastrable (segundo mapa sincronizado y recortado), opacidad, exportar GeoTIFF (Sentinel‑2) y Detalles. |
| Comisaría: rango, punto de inflexión, serenazgo dentro, dotación | Herramienta **⌖ Comisaría** en Operativo: área de atención por cercanía (Voronoi), radio de inflexión (mitad de la distancia a la comisaría vecina), radio medio, sedes de serenazgo/fiscalía/judicial dentro, cifras oficiales del **distrito** tal cual (sin repartir) y un **estimador de dotación** con supuestos editables. |
| Punto crítico: sedes cercanas y tiempo en paralelo, cerrar bloques | Herramienta **◎ Incidente**: sedes más cercanas por tipo con tiempo estimado, primera llegada y llegada de todas; **Despachar** coloca las unidades en esas sedes y el simulador recalcula; **Cerrar bloque** (perímetro) y **Cortar vía** (tramo). |
| El Niño explicado en el mapa | Al abrir **El Niño**: anomalía de temperatura del mar NASA GHRSST MUR por fecha con la **paleta oficial GIBS** (leyenda exacta y lectura del valor al clic), evolución mes a mes con reproducción, corrientes reales animadas (Open-Meteo Marine) y un esquema en 5 pasos (mar cálido → humedad → lluvias → quebradas → impactos) con flujos animados y rótulos numerados. |
| Barra inferior plegable | Pestaña **▾ Ocultar** en el borde superior de la línea de tiempo (también en tableta y móvil) y tecla **T**; «▴ Tiempo» la vuelve a mostrar. |
| Simular en línea | El laboratorio corre también en Render con techos ligeros (`PUBLIC_LIMITS`) y una simulación a la vez (429 si hay otra). `PI_SIM_PUBLIC=0` lo desactiva. |

### Naturaleza de cada dato nuevo

- **Oficial:** anomalía y temperatura del mar NASA GHRSST MUR y su paleta (GIBS), lluvia NASA IMERG, VIIRS color real, cifras MININTER/SIDPOL del distrito.
- **En vivo de tercero:** OpenWeather, Tomorrow.io, Mapillary, sedes OpenStreetMap.
- **Modelo:** corrientes Open-Meteo Marine.
- **Calculado:** área de atención, radio de inflexión, conteos dentro del área, distancia geodésica, cuadrícula UTM.
- **Estimación:** tiempos de llegada (línea recta × rodeo ÷ velocidad del simulador) y el estimador de dotación (fórmula y supuestos visibles; no es una norma).
- **Esquema conceptual:** flechas de los 5 pasos de El Niño (ENFEN/SENAMHI); no son mediciones y no llevan cifras propias.
- La anomalía NASA MUR existe desde 2019‑07‑23 en GIBS: para 1982‑83 y 1997‑98 se usa el ICEN del gráfico inferior.

### API nueva

`GET /api/v1/meta/models` · `POST /api/v1/meta/models {action: save|activate|deactivate|delete|test}` ·
`GET /api/v1/intel/coverage/comisaria?id=` · `GET /api/v1/intel/coverage/nearest?lat=&lon=&n=` ·
`GET /api/v1/intel/weather/colormap/ssta` · `GET /api/v1/intel/weather/gibs-range/<capa>` ·
`GET /api/v1/intel/weather/tiles/{owm|tomorrow|gibs|senamhi}/<capa>/{z}/{x}/{y}.png[?date=]` ·
`GET /api/v1/street/tiles/{z}/{x}/{y}.pbf` · `GET /api/v1/street/near?lon=&lat=&pano=&since=` ·
`GET /api/v1/street/meta/<id>` · `GET /api/v1/street/sequence/<id>` · `GET /api/v1/street/image/<id>?size=2048`.

### Verificación

183 pruebas Python aprobadas (5 nuevas en `tests/test_coverage_models.py`; 3 pruebas actualizadas a la nueva regla de
simulación en línea). `design-lint` APROBADO. Navegador real a 1440 px y 375 px: Mapillary con 3 274 tramos de cobertura y
secuencia de 199 fotos en Lima; NASA A/B 2026‑10‑11 vs 2025‑10‑11; nubes OpenWeather y clima por punto (5/7 proveedores);
anomalía NASA del 2026‑10‑10 leída como «mayor que +3,0 °C» frente a Piura (coherente con ENFEN: Niño 1+2 extraordinario);
área de atención y despacho de incidente en Lima.

## Edición municipal (venta a municipalidades) · 12 de octubre de 2026

`peru_intel/municipal.py`, `apps/web/js/municipal.js`, Herramientas → **Municipal** (rol con permiso de ajustes; solo local).
Configura nombre, ubigeo (distrito o provincia del paquete territorial), responsable, cargo, correo y logo (PNG/JPEG
validado por firma, ≤ 300 KB) en `data/branding/` (no se versiona ni va a la imagen de la nube). Efectos: marca en la barra,
arranque en el territorio (la geolocalización no lo pisa), zona inicial del simulador e encabezado en informes.
**Perfil** con cifras publicadas y su procedencia (población INEI/MININTER, denuncias SIDPOL del último año y comparación,
hospitales y establecimientos RENIPRESS, bomberos/comisarías/serenazgo OSM marcados como colaborativos). **Kit de
presentación** imprimible: perfil, captura del territorio, capacidades implementadas, requisitos, privacidad y propuesta con
alcance, plazo e inversión **a definir**. API: `GET|POST /api/v1/municipal`, `GET /api/v1/municipal/logo`,
`GET /api/v1/municipal/profile?ubigeo=`, `GET /api/v1/municipal/kit`. Pruebas: `tests/test_municipal.py` y
`tests/e2e/municipal.mjs` (se niega a correr si ya hay una edición real y borra la de prueba al terminar).

## Imprevistos combinables, capa táctica y recorrido 3D con grabación · 12 de octubre de 2026

- **Imprevistos** (lluvia intensa, hora punta, huaico, sedes cerradas, más llamadas): cada ficha se activa/desactiva con un
  clic y se combinan (lluvia: la más fuerte; porcentajes: el mayor). «Todos» activa o apaga el conjunto; sin ninguna, «sin
  imprevistos». El escenario guarda la combinación (`preset` = ids unidos por «+»).
- **Capa táctica** (`apps/web/js/sim-tactical.js`): retícula, lat/lon (DMS) y **UTM WGS84** bajo el cursor (verificado: Lima
  18L, Arequipa 19K, Iquitos 18M), rumbo, **DTG Zulu**, cuadrícula de 1 km, indicativos con estado por unidad, registro de
  eventos del tiempo virtual y anillos de alcance 5/10/15 min (línea recta ÷ rodeo × velocidad efectiva).
- **Recorrido 3D** (`apps/web/js/cinematic.js`): tomas con pose, viaje y pausa (suavizado cúbico, rumbo por arco corto),
  prefabricados (órbita, acercamiento, sobrevuelo), relieve 3D y satélite, **grabación** con `MediaRecorder` de un lienzo
  compuesto (mapa + marcadores + HUD) a MP4/WebM descargado en la PC, y guion JSON. Inspirado en el «director» de God's Eye
  View; código propio. Prueba: `tests/e2e/cinematic.mjs` (graba y verifica un MP4 real).

## Evacuación con agentes sintéticos (S4) · 12 de octubre de 2026

Cuarto motor del simulador (**Evacuación**; `peru_intel/simulation/agents.py`, `apps/web/js/sim-agents.js`). Agentes
sintéticos uniformes en el área o perímetro (no son personas ni población repartida) se desplazan a pie (4,5 km/h) o en
vehículo (25 km/h) con variación individual hacia el punto seguro más cercano sin cruzar tramos cortados (si no hay, rodeo
declarado). Congestión emergente por densidad en celdas de 250 m (BPR: v ÷ (1 + 0,15·(d/c)⁴)). Paso de 30 s, hasta 120 min,
réplicas con semilla. Salidas: % evacuado a 10/30/60 min, t50/t90, no llegan, carga y exceso de capacidad por punto,
celdas congestionadas, curva acumulada y reproducción de 400 agentes de muestra por minuto. JEV evalúa «% evacuado en
30 min»; informes y escenarios lo incluyen. Tramos y perímetro se comparten con el Operativo. API:
`POST /api/v1/sim/agents/run` (registrado como `agt-<hash>`). Pruebas: `tests/test_agents.py` (tiempo acotado por distancia,
congestión, evitar punto bloqueado, perímetro) y `tests/e2e/simulation-agents.mjs`. Guía: pasos 16–17.

## Ciclo de vida de escenarios, exportar e importar (§7.3) · 12 de octubre de 2026

Estados: **borrador** → **configurado** (zona y unidades) → **validado para simular** (coordinación) → **finalizado** (al
guardar con una ejecución terminada) → **revisado** (coordinación, con nota obligatoria) → **archivado** (desarchivar vuelve a
borrador). Las transiciones automáticas y manuales quedan en el historial del escenario (fecha, autor, nota) y en la
auditoría; los cambios avisan a coordinación. La etiqueta de estado aparece junto al nombre y en «Comparar»; un escenario en
borrador o sin revisar no se presenta como recomendación validada. «Ver cifras» → **Estado y archivo del escenario**:
acciones permitidas, historial, **Exportar archivo** (JSON con huella SHA-256) e **Importar escenario** (verifica la huella;
crea una copia «(importado)» sin ejecuciones, que se repiten en la PC que importa).
API: `POST /api/v1/sim/scenarios/<id>/state {state, note}`, `GET /api/v1/sim/scenarios/<id>/export`,
`POST /api/v1/sim/scenarios/import {payload}`.

## Estrategia: perímetro, notas y medición (§5) · 12 de octubre de 2026

En **Operativo**: **⬠ Perímetro** (polígono irregular de 3–200 vértices; las llamadas sintéticas caen dentro por muestreo de
rechazo, verificado punto en polígono), **✎ Nota** (referencia, evidencia o riesgo; hasta 100; viajan con el escenario y
salen en el informe) y **↔ Medir** (km en línea recta). Los cambios de perímetro y notas aparecen en «Desarrollo del
escenario». Pasos 14–15 de la guía. Pruebas en `tests/test_operations.py`, `tests/test_reports.py` y `tests/e2e/simulation-ops.mjs`.

## Informes (§10) y cámaras en vivo (§7) · 12 de octubre de 2026

**Informes** (`peru_intel/reports.py`, `apps/web/js/reports.js`): botón **Informe** en la barra del operativo (informe del
escenario con su desarrollo por versiones), **Informe imprimible** en «Ver cifras» (una ejecución) e **Informe comparativo**
en «Comparar escenarios». Documento HTML autónomo en pestaña nueva (Ctrl+S guarda, Ctrl+P → PDF) con captura del mapa,
resumen ejecutivo construido con reglas a partir de las cifras (sin IA), resultados con rangos, unidades, supuestos,
fuentes con fecha de descarga, evaluación JEV y limitaciones. «Desarrollo del escenario» lista cada versión con sus cambios
exactos y **Abrir esta versión** la recupera en el mapa. Limitación: los marcadores HTML (letras de las unidades) no salen
en la captura; sí la zona, tramos, llamadas y mosaicos. API: `GET /api/v1/reports/run/<run_id>`,
`/api/v1/reports/scenario/<esc-id>`, `/api/v1/reports/compare?ids=a,b`.

**Cámaras en vivo** (`peru_intel/vision/live.py`, `apps/web/js/cam-player.js`): por canal, WebRTC vía go2rtc (la oferta
SDP pasa por el servidor, que la reenvía a go2rtc local o de la red; el navegador no se conecta directo a otro puerto) y
fotos (~1 s) como respaldo automático con el motivo visible. Cada celda muestra modo (EN VIVO · WebRTC / FOTO / SIMULADO),
retraso aproximado (búfer de jitter + mitad del RTT), última imagen y cortes. Ventana flotante movible y mosaico.
**Lista de verificación** en Cámaras (grabador, canales, ubicación, go2rtc, flujos, señal, WebRTC) y **señal simulada**
para probar el visor sin equipo. Prueba con el equipo real: **pendiente**, pasos en [docs/PRUEBA-CAMARAS.md](docs/PRUEBA-CAMARAS.md).
API: `GET /api/v1/intel/vision/selftest`, `GET /api/v1/intel/vision/streams`, `POST /api/v1/intel/vision/webrtc {cam, ch, sdp}`.
Pruebas: `tests/test_vision_live.py` (contra un go2rtc simulado) y `tests/e2e/cameras-live.mjs` (no abre canales reales).

## Consola de conexiones (§3) · 11 de octubre de 2026

Herramientas (⋯) → **Conexiones** (solo administración, solo local). Una ficha por cada una de las 60 fuentes del catálogo
y por las conexiones propias (Ollama, IA externa, JEV externo, go2rtc): finalidad, dirección (solo `esquema://host`, nunca
ruta ni consulta), autenticación («configurada / falta clave», jamás el valor), frecuencia y refresco, última
sincronización, estado (en línea, desactualizado, error, sin configurar, datos locales, a demanda), respaldo si falla y
qué la usa. **Probar** refresca la capa en vivo o hace un HEAD de 6 s a la dirección pública; un fallo deja un aviso
técnico para la administración y la prueba queda en la auditoría. **Quién hace qué**: motor de cálculo (local),
interpretación (JEV: `jev-ref` o URL externa, editable aquí), explicación (consola «IA») y decisión (persona).
**Fuentes por simulación**: qué datos usa cada motor. Las claves se siguen editando en **Claves** (`data/config.local.json`).
Código: `peru_intel/connections.py`, `apps/web/js/connections.js`. API: `GET /api/v1/admin/connections`,
`POST /api/v1/admin/connections/<id>/test`. Pruebas: `tests/test_connections.py` (ningún secreto ni ruta en la
respuesta, solo administración, fallo avisado) y `tests/e2e/connections.mjs` (solo lectura).

## JEV, avisos y usuarios con roles · 11 de octubre de 2026

**JEV (§2 / §9.1)** — `peru_intel/jev/`. Evaluador desacoplado del motor: recibe una ejecución y devuelve una
**puntuación interna** (la métrica principal tal cual, 0–100; `probability` siempre `null`), **incertidumbre** (precisión
de la mediana ±1,96·σ/√n), **variabilidad** entre repeticiones, **calidad de datos** (fuentes colaborativas, antigüedad,
avisos del motor) y una **decisión**: aceptable para explorar · más iteraciones · más datos · otro modelo · revisión
humana, con hechos numerados. `compare` ordena escenarios y marca **empates técnicos** (rangos solapados).
No se encontró el JEV original en las carpetas del usuario: rige `jev-ref-0.1` (reglas en `reference.py`) y un adaptador
HTTP opcional (`jev_url`) que debe cumplir el contrato; si falla, vuelve a `jev-ref` y lo declara.
En el mapa: línea «JEV · ±precisión · variabilidad · decisión» en el marcador, con **Aplicar** cuando pide más repeticiones.

**Avisos (§9)** — `peru_intel/notify.py`, campana 🔔. Tipos: observado · técnico (capas en vivo con error o vencidas,
sin repetir) · predictivo (de JEV, siempre con incertidumbre y hechos) · actividad (escenarios, tareas). Destinatarios:
todos, un rol o una persona; «leído» por usuario. `data/notifications/` (no se versiona).

**Usuarios, roles y actividades (§8)** — `peru_intel/users.py`, `peru_intel/activities.py`, botón de cuenta.
Sin usuarios rige el **uso personal** (nada cambia). «Activar usuarios» crea el primer administrador y desde ahí se pide
iniciar sesión (PIN con scrypt; cookie HttpOnly SameSite=Strict; 5 intentos/5 min). Roles: administrador (todo),
coordinador (simular, escenarios, asignar actividades), participante (sus actividades y avisos; sin Simular ni claves).
El servidor aplica los permisos; la interfaz solo oculta. Actividades con escenario vinculado, fecha límite, estados
(pendiente, en curso, hecha, bloqueada) e historial; cada cambio queda en la auditoría (`audit_log`) y avisa.
Todo esto es solo local: en la nube no se ofrece. `data/users/` no se versiona ni se copia a la imagen.

API: `GET /api/v1/jev/contract`, `POST /api/v1/jev/evaluate {run_id}`, `POST /api/v1/jev/compare {run_ids|scenario_ids}`,
`GET /api/v1/notifications?type=`, `POST /api/v1/notifications/read {ids|all}`, `GET /api/v1/auth/me`,
`POST /api/v1/auth/login|logout`, `GET|POST /api/v1/users`, `POST /api/v1/users/<id>/role|remove`,
`GET /api/v1/users/directory`, `GET|POST /api/v1/activities`, `POST /api/v1/activities/<id>/status`.
Pruebas: `tests/test_jev_notify.py`, `tests/test_users.py` (incluye el servidor HTTP real con cookie) y
`tests/e2e/users-roles.mjs` (**solo contra un servidor aislado**: `PI_DATA_DIR=<carpeta vacía> python -m peru_intel serve --port 8362`).

## Operativo simulado y escenarios A/B/C · 11 de octubre de 2026

Tercer motor del simulador (**Operativo**), pasos 10–13 de [docs/GUIA-SIMULADOR.md](docs/GUIA-SIMULADOR.md):

- **Marcar en el mapa:** unidades hipotéticas (patrullero, serenazgo, ambulancia, bomberos) arrastrables y **tramos
  cortados** dibujados punto a punto. Máximo 40 unidades y 30 tramos.
- **Motor** (`peru_intel/simulation/operations.py`): llamadas sintéticas Poisson (tasa y mezcla declaradas; seguridad →
  patrullero/serenazgo, médica → ambulancia, incendio → bomberos), despacho a la unidad libre compatible más rápida, cola
  FIFO por tipo, traslado geodésico × rodeo ÷ velocidad (lluvia, congestión) + retardo, **+60 % por tramo cortado
  cruzado** (sin red vial), tiempo en escena exponencial y regreso a la base. Réplica 0 = cronología reproducible;
  20 réplicas = intervalos. Salidas: % a tiempo, respuesta p50/p90, sin atender, ocupación por unidad, saturadas (≥ 80 %).
- **Tiempo virtual** en el mapa (`apps/web/js/sim-ops.js`): reproducir, pausar, ⏮, −15/+15 min, línea de tiempo, ×10/×30/×120.
- **Escenarios** (`peru_intel/simulation/scenarios.py`, `data/simulation/scenarios/`): guardar crea versiones (fecha,
  autor, especificación, run_id, métricas); duplicar crea una copia independiente con su origen; comparar lista todos.
- API local: `POST /api/v1/sim/operations/run`, `GET|POST /api/v1/sim/scenarios`, `GET /api/v1/sim/scenarios/<id>`,
  `POST /api/v1/sim/scenarios/<id>/duplicate` (403 en la nube).
- Ética: ejercicio de mesa; no usa denuncias ni personas, no reparte cifras, no genera órdenes ni rutas sobre personas reales.
- Pruebas: `tests/test_operations.py` (tiempo exacto, cruce de tramos, FIFO, reproducibilidad, avisos, versiones,
  duplicado, 403) y `tests/e2e/simulation-ops.mjs` (1440 y 360 px; borra los escenarios que crea).

## Simulador sobre el mapa (rediseño interactivo) · 11 de octubre de 2026

Guía con capturas: **[docs/GUIA-SIMULADOR.md](docs/GUIA-SIMULADOR.md)**. Resumen:

- **Simular** ya no abre un formulario lateral: todo sucede en el mapa. Un **clic** coloca la zona (radio inicial según
  el zoom) y simula al instante; el **asa del borde** cambia el radio (1–30 km, pasos de 0,5) y el **centro** la mueve.
- **Fichas de escenario** flotantes (lluvia intensa, hora punta, huaico, sedes cerradas, más llamadas, todo junto)
  y servicio/motor en la barra superior; cada cambio recalcula solo (respuestas viejas se descartan).
- Resultado en un **marcador** sobre la zona (hoy → hipótesis, animado) y un **mosaico** de tiempos: cortina
  arrastrable **hoy ⟷ hipótesis** o vista **qué cambia** (mejora / igual / empeora / sin servicio).
- La **lluvia del escenario** se dibuja dentro de la zona (hipotética, rotulada; rayado fijo con movimiento reducido).
- Las **sedes** aparecen solas; tocar una la cierra/reabre en la hipótesis. En **Capacidad** se colorean por ocupación.
- **Ver cifras** abre el panel con tablas, supuestos, fuentes, ajustes finos e historial (`sim-data.js`).
- Código: `simulation.js` (coordinación y controles), `sim-zone.js`, `sim-rain.js`, `sim-swipe.js`, `sim-data.js`.
  El radio libre se valida en `accessibility.normalize` y se redondea a 0,5 km (registro idempotente).
- Pruebas: `tests/e2e/simulation-lab.mjs` (1280 y 360 px: clic, escenario, cortina, radio por teclado, capacidad, cifras,
  limpieza al salir, lienzo de lluvia vacío sin lluvia). Capturas de la guía: `scripts/capturas_guia_simulador.mjs`.
- Estrategia del producto (EOS 4.2.0): `docs/ESTRATEGIA-SIMULACION.md`.

## Laboratorio de simulación · pestaña «Capacidad» (S3, eventos discretos) · 11 de octubre de 2026

Dentro de **Simular** hay dos pestañas: **Accesibilidad** (la ya existente) y **Capacidad** (nueva). Capacidad usa la
misma área, servicio e hipótesis B (lluvia, congestión, sedes fuera, rodeo, cierre manual de sedes) y añade:

- **Llamadas por hora en A** (tasa de Poisson): es un **supuesto del usuario**; nunca se deriva repartiendo cifras
  distritales. Las llamadas caen uniformemente en el área del círculo (no según población).
- **Unidades o camas por sede** (igual para todas; la API acepta `capacity_by_id` por sede) y **atención media** (exponencial).
- **Cambio de demanda** en B (−50 % a +200 %), horizonte (8–72 h), réplicas (10–100) y semilla.

Flujo modelado con SimPy: llegada → cola única FIFO → asignación a la sede operativa **más cercana con unidad libre**
→ traslado (mismo modelo de `accessibility`: distancia geodésica × rodeo ÷ velocidad + retardo) → atención → liberación.
La unidad queda ocupada durante traslado + atención; no se modela el regreso. A y B comparten los números aleatorios
(llegadas por adelgazamiento, ubicaciones, atenciones, velocidades, retardos y disponibilidad de sedes).

Salidas (mediana y percentiles 5–95 entre réplicas, naturaleza `estimacion`, validez «exploratorio»): espera p50/p90,
respuesta (espera + traslado) p50/p90, % de llamadas atendidas en ≤ 30 min con intervalo pareado B − A, utilización
mediana por sede, llamadas derivadas (su sede más cercana estaba llena), sedes cuello de botella (utilización ≥ 80 %) y
llamadas sin asignar si el sistema se satura. El mapa colorea las sedes por utilización (A o B). Se modelan las 25 sedes
más cercanas al centro; límite de 20 s y 100 000 llamadas esperadas por corrida.

Dependencia **opcional**: `pip install -r requirements-simulation.txt` (SimPy 4). Sin ella la pestaña lo explica, el
catálogo marca S3 «requiere SimPy» y la API responde 503; Accesibilidad sigue funcionando. La imagen Docker la incluye.
Validación: caso M/M/1 con solución cerrada (λ = 3/h, μ = 5/h → Wq = 18 min, P(Wq = 0) = 0,4, p90 ≈ 53,75 min, ρ = 0,6).
API local: `POST /api/v1/sim/queue/run`; las corridas se registran como `cap-<hash>` junto a las de accesibilidad (`acc-<hash>`).
Código: `peru_intel/simulation/queue.py`. Pruebas: `tests/test_simulation.py` (`QueueTest`) y `tests/e2e/simulation-lab.mjs`.

## Laboratorio de simulación (solo local) · 11 de octubre de 2026

Modo **Simular** (aparece solo al ejecutar en la PC con `INICIAR-MAPA.bat`; en la nube no se muestra y la API responde 403).

> Sustituido por el simulador sobre el mapa (sección anterior); se conserva como registro del primer diseño.

1. Fija el centro del área (**Marcar en el mapa** o **Centro de la vista**) y elige el radio (5, 10, 20 o 30 km).
2. Elige el servicio: hospitales o establecimientos de salud (RENIPRESS, oficial), bomberos o comisarías (OpenStreetMap).
3. Define la hipótesis B: lluvia, congestión, porcentaje de servicios fuera de operación y rodeo por cortes de vía.
   Tras una corrida, haz clic en una sede del mapa para cerrarla en B y vuelve a simular.
4. **Simular A y B** devuelve tiempo mediano y área a ≤ 15/30/45 min con percentiles 5–95, la diferencia B − A y su
   intervalo, y colorea el mapa (A, B o cambio). **Repetir con otra semilla** comprueba la estabilidad.

Modelo: distancia geodésica × rodeo ÷ velocidad + retardo de despacho; velocidad, disponibilidad y retardo inciertos
(Monte Carlo, semilla reproducible, mismos números aleatorios en A y B). Es una **estimación exploratoria**: sin red
vial calibrada ni capacidad de las sedes. Los porcentajes son de área, no de población (no se reparten cifras distritales).
API local: `GET /api/v1/sim/engines`, `POST /api/v1/sim/accessibility/run`, `GET /api/v1/sim/runs[/<run_id>]`.
Registro: `data/simulation/runs/` (no se versiona). Código: `peru_intel/simulation/`, `apps/web/js/simulation.js`.

## Inicio limpio y comparador simplificado · 11 de octubre de 2026

- El mapa se prepara sin esperar estadísticas: denuncias, historial y límites territoriales detallados se cargan al activar una capa.
- El inicio no marca denuncias. Capas, Ficha y Tiempo comienzan plegados en el primer uso de esta interfaz; luego recuerdan su estado.
  Las acciones secundarias están en **Herramientas (⋯)**. El indicador de proveedores solo muestra capas activadas.
- El navegador solicita ubicación; si se permite, centra la vista allí. Si se deniega, mantiene Perú.
  El giro suave se detiene al interactuar, pausa en pestañas ocultas y respeta movimiento reducido.
- En **Satélite**, selecciona una zona y pulsa **Buscar imágenes**. Se muestra automáticamente la adquisición más reciente;
  elige otra fecha en B para comparar. Filtros, polígono y descarga están en **Fechas, filtros y descarga**.
  Una selección excesiva pide acercar el mapa; no se presenta como ausencia de imágenes.
- Al elegir un territorio en el buscador, el mapa vuela al instante; la ficha se completa después.
- Salir de **Satélite** devuelve el mapa limpio (sin escenas ni área) y restaura la base anterior; entrar activa la base satelital.
- Marcar la zona lanza la búsqueda sola. Con la vista nacional, se busca en un recuadro central de ~0,3° y se acerca el mapa.
- Nube (Render): el contenedor empaqueta `apps/web/js` en un solo módulo minificado con esbuild (≈225 KB frente a 344 KB
  y ~25 peticiones). En local se sirve el código fuente legible; el repositorio no se ofusca para no perder mantenibilidad.
- El catálogo conserva su fecha y huella de procedencia en una caché de 120 segundos. Las teselas leen únicamente la ventana
  necesaria y sus niveles reducidos; la descarga GeoTIFF conserva la resolución original.

Comprobación local: mapa preparado en 0,56–1,07 segundos a 360/768/1280/1600 px con caché de mapa base existente;
no es una promesa para redes lentas ni tiempo de descarga completo de las imágenes satelitales. Consulta real STAC de Lima:
22 adquisiciones en aproximadamente 1,4 segundos, repetida en 16 ms. Tesela fría de proveedor: 7,11 segundos.

## Actualización 0.5.0 · 11 de octubre de 2026

La vista territorial incorpora los modos **Satélite**, **Vuelos 3D** y **Calle**, y mantiene las capas de antenas y cobertura en Infraestructura.

### Satélite reciente e histórico

1. Abre **Satélite** y acerca el mapa al área de interés en el Perú.
2. Dibuja un rectángulo con dos clics o un polígono con tres o más vértices y «Cerrar polígono».
   En móvil el dibujo abre la pestaña Mapa; vuelve a Ficha para cerrar el polígono. «Área visible» usa el rectángulo de la vista.
3. Consulta las adquisiciones más recientes o filtra Desde/Hasta y nubosidad máxima. Cada resultado muestra fecha/hora UTC,
   resolución publicada y nubosidad de **la escena completa**, no del área seleccionada.
4. Selecciona una escena **A** y otra **B**. El deslizador cambia la opacidad de B sobre A; ambas fechas permanecen visibles.
   También puedes buscar otro período conservando A. Es comparación visual: no cuantifica ni atribuye causas de deforestación,
   expansión urbana, minería o inundaciones automáticamente.
5. **GeoTIFF A/B** descarga RGB georreferenciado con CRS, transformación, fecha de adquisición, enlace STAC y polígono en sus etiquetas.
   Una escena puede cubrir solo parte del área; no se presenta como un mosaico completo. Consulta hasta 4 grados cuadrados;
   exportación hasta 0,08 grados cuadrados y 40 millones de valores de banda. Reduce el área si se supera el límite.

Fuente: Copernicus Sentinel-2 L2A, catálogo público Element 84 Earth Search y COG RGB públicos de AWS.
El mapa base «Sentinel-2 2024» sigue siendo un mosaico separado: no sirve para acreditar una adquisición reciente.
El backend genera teselas PNG y recortes con Rasterio/GDAL; máximo dos operaciones raster simultáneas, caché de teselas en
`data/cache/imagery`, metadatos originales mediante SourceHarvester en `data/raw` (inmutables y fuera de Git).
El lanzador nativo comprueba Rasterio y lo instala junto con las dependencias del núcleo si falta; la imagen de producción también lo incluye.

### Antenas y telecomunicaciones

Activa **Antenas móviles**, **Antenas de telecomunicaciones** o **Torres de comunicación** en Infraestructura.
Desde una vista nacional se acerca automáticamente al centro para consultar OSM sin pedir todo el país.
La capa se actualiza al mover el mapa y se restaura al cambiar el mapa base. Una falla de Overpass conserva la consulta anterior y lo indica.
Cada objeto muestra operador, tecnología y altura solo cuando constan; revisión OSM, hora de consulta y distancia geométrica
al centro de la vista. OSM es comunitario e incompleto: no acredita cobertura ni intensidad de señal.

La cobertura OSIPTEL mantiene su corte 2025 y sus puntos por centro poblado. El filtro **Cero declarado** exige cero explícito
para los campos seleccionados; los valores faltantes nunca se convierten en cero. No encontrar un objeto OSM tampoco demuestra una zona sin cobertura.
La estimación de señal real requerirá mediciones, parámetros de radio, relieve y otros datos adicionales.

### Vuelos 3D y fotografías de calle

- **Vuelos 3D:** elige un intervalo UTC de hasta siete días, busca vuelos guardados y selecciona una aeronave. Usa Reproducir/Pausar,
  velocidad o el deslizador temporal. Son posiciones recibidas por **este servidor** al activar Vuelos en las capas en vivo;
  no es un archivo universal de vuelos anteriores. Hay muestreo por desplazamiento o cada 120 segundos y retención de siete días.
  Los vacíos de más de cinco minutos no se unen. La altitud es barométrica en pies convertida a metros; no es altura exacta sobre terreno.
  Altitud cero heredada es ambigua y se muestra como desconocida. El desplazamiento entre muestras se rotula interpolación visual.
- **Calle:** configura el token de una aplicación Mapillary en **Claves**, acerca la vista (máximo 0,25 grados por lado) y busca imágenes.
  Selecciona un punto o fotografía para ver su fecha de captura UTC y atribución. La clave permanece en el backend y todas las fotos pasan
  por un proxy limitado; no sale al navegador. Sin clave o sin cobertura, se muestra el estado explícito. No se incluye una clave preconfigurada.

### Nubes observadas

**Nubes satelitales reales** reemplaza el simulador meteorológico. Usa el mosaico global infrarrojo NOAA nowCOAST que también utiliza
GOdEyes. Solo acepta horas publicadas en GetCapabilities y muestra la hora en la capa; no infiere una adquisición desde la fecha del sistema.
Incluye nubes **y temperatura de superficie**: no es una máscara exclusiva de nubes ni una imagen óptica color real. Resolución aproximada 3 km,
actualización de origen horaria y latencia aproximada de 2–3 h. Si el proveedor falla, no se sustituye por partículas simuladas.

### Verificación y operación

Pruebas de esta ampliación: 107 pruebas Python aprobadas, cobertura del 90 % en los módulos Python nuevos/modificados de estas capas;
no representa cobertura total del proyecto. Pruebas de interfaz a 360/768/1280/1600 px, antenas conservadas al cambiar base y reproducción 3D
con fixtures de prueba. Consulta real: adquisiciones del 6 y 3 de octubre de 2026, GeoTIFF EPSG:32718 de 111×113 píxeles con etiquetas verificadas.
Navegador real: capa NOAA del 11 de octubre a las 16:00 UTC y trayectoria ADS-B `e80481` de ocho posiciones comprobadas sin errores JavaScript.
NOAA y OSM también se verifican con consultas de proveedor. Fotos Mapillary reales quedan pendientes de una clave configurada.
Overpass devolvió inicialmente 13 objetos reales; consultas posteriores presentaron 500/504 en los servidores públicos.
La restauración/dibujo se prueba con fixtures independientes de esa disponibilidad y el estado de falla se muestra en la capa.
`pip-audit` sobre dependencias núcleo e imágenes: sin vulnerabilidades conocidas en la consulta realizada.

Render Free conserva el código desplegado pero su filesystem es efímero: reinicios/despliegues pueden eliminar históricos ADS-B, ajustes BYOK,
metadatos descargados y cachés. Para conservar claves Mapillary en ese servicio usa la variable secreta `PI_MAPILLARY_TOKEN` en Render;
el diálogo Claves guarda un archivo local efímero en esa modalidad. No se modificó la autenticación pública existente.

Contratos y evidencia adicional: [API](docs/API.md) y [plan de integración](docs/eos/PLAN-territorial-2026-10-11.md).

Plataforma **standalone y local-first** de inteligencia geoespacial y situacional del Perú. Reúne en un solo
mapa seguridad ciudadana, movilidad, ambiente, infraestructura y espacio, con la procedencia de cada cifra a
la vista. Versión 0.4.0 · 8 de octubre de 2026.

---

## 1. Qué se hizo

| Bloque | Resultado |
|---|---|
| Gobierno de desarrollo | EOS 4.1.0 instalado desde `dev-funcy-agents-03-10-26` (13 subagentes, 6 skills de modo). Informes ADOPT y AUDIT en `docs/eos/`, ADR 0001–0004 en `docs/adr/`. |
| Territorio | Paquete `data/peru/` con 25 departamentos, 195 provincias (unidas desde distritos) y 1 826 distritos, generado desde la cartografía INEI que ya usan OCE/FEDTID y RUC360. |
| Mapa base | MapLibre GL 5.24 (vendorizado de RUC360) + OpenFreeMap a través de un proxy con caché en disco portado de RUC360. Lo ya visto funciona sin internet. |
| Fuentes oficiales | SIDPOL (MININTER), indicadores y tendencias de seguridad ciudadana (MININTER), población proyectada (INEI vía MININTER), delitos denunciados (MPFN), cultivos/erradicación/decomisos (DEVIDA), puertos (APN + NGA WPI). |
| Registro de fuentes | `source_registry` (SQLite) + `data/catalog/manifest.json` (versionado): institución, URL, licencia, nivel, cobertura, fecha de descarga, SHA-256, transformación. |
| Seguridad y criminalidad | Choropleth por departamento → provincia → distrito, solo donde la fuente tiene esa granularidad. Siempre: absoluto, tasa por 100 mil y cambio %. |
| Índice compuesto | «Índice Situacional Perú v1» (no oficial), reproducible desde `config/crime_index_v1.yaml`, con desglose «¿por qué tiene este valor?». |
| Proyección | StatsForecast AutoETS (intervalos 80/95 %) + detección de anomalías; respaldo naive estacional declarado. |
| IA | DataAgent → GeoAnalyst → Verifier. Ollama local por defecto; API externa solo autorizada y con datos agregados. |
| En vivo | Vuelos (adsb.lol), embarcaciones (AIS, BYOK), satélites (CelesTrak + satellite.js), sismos (IGP + USGS), focos de calor (NASA FIRMS, BYOK), eventos naturales (NASA EONET, sin clave, apagada por defecto), clima (SENAMHI observado + GFS/ECMWF modelo), tráfico (TomTom, BYOK), puertos, centros de datos. |
| Clima combinado | Clic en cualquier punto del mundo: Open-Meteo (principal) y MET Norway sin clave; WeatherAPI, Visual Crossing, OpenWeather y Tomorrow.io con clave opcional. Cada proveedor se muestra por separado, más un «consenso» calculado (mediana y dispersión). En Perú se suma la estación SENAMHI más cercana (si se configuró) y se sugieren capas oficiales. |
| Capas meteorológicas | SENAMHI · IDESEP (WMS oficiales: aviso de lluvias 24 h, activación de quebradas, UV 48 h, probabilidad de lluvia/Tmáx, anomalías, índice de humedad, FWI de incendios, climatología del mes) y NASA GIBS (color real VIIRS, nubes, IMERG, aerosoles, temperatura de superficie y del mar). |
| Vista realista y 3D | Mapa base nocturno, calles, satélite híbrido (Esri), Sentinel-2 2024, topográfico, Carta Nacional IGN; relieve 3D con Terrain Tiles (Terrarium), sombreado, exageración vertical y cielo atmosférico. Patrón y caché tomados de RUC360. |
| Interfaz HUD | Estilo táctico inspirado en God's Eye View: mapa a pantalla completa, paneles flotantes translúcidos con escuadras cian, modo noche/día. |
| API | `/api/v1/*` estable y de solo lectura para Route 360 (ver `docs/API.md`). |
| Autoarranque | `INICIAR-MAPA.bat` (doble clic). |

## 2. Tecnologías

- **Backend:** Python 3.11+ (biblioteca estándar: `http.server`, `sqlite3`, `ssl/socket` para AIS), **DuckDB** (Parquet, spatial para disolver provincias), **openpyxl** (XLSX de DEVIDA y diccionarios). Opcional: **StatsForecast** + pandas.
- **Frontend:** HTML + CSS con tokens + módulos ES sin build. **MapLibre GL JS 5.24** (build CSP), **satellite.js**. Fuentes Space Grotesk, Noto Sans, Space Mono (locales).
- **Datos:** `data/raw` (originales inmutables, fuera de git) · `data/parquet` (normalizados) · `data/peru` (territorio) · `data/catalog` (procedencia).
- **IA:** Ollama (local) o cualquier API compatible con OpenAI.
- **Pruebas:** `unittest` (17 pruebas) y Playwright headless (15 comprobaciones E2E, 4 anchos).

## 3. Cómo se usa

### Arranque con doble clic

1. Doble clic en **`INICIAR-MAPA.bat`**.
2. Ejecuta Python directamente, sin Docker ni WSL. Solo instala dependencias si faltan (`duckdb`, `openpyxl`, `h3`, `numpy`); no importa StatsForecast ni descarga fuentes durante el arranque.
3. Se abre el navegador en `http://127.0.0.1:8360/`. Cierra la ventana negra para detener el servidor.
   La comprobación inicial espera hasta cinco segundos para reconocer correctamente un puerto libre en Windows.

Si faltan datos, el mapa arranca igualmente e informa cómo cargarlos con `python -m peru_intel ingest all --download`.
Las actualizaciones se ejecutan explícitamente, fuera del inicio habitual. El lanzador comprueba la identidad
del servidor antes de reutilizar el puerto. No inicia servicios de voz, cámaras ni modelos automáticamente.

El precalentamiento de modelos de Patrones queda desactivado: se calculan al solicitar esa función. Para habilitarlo
explícitamente usa `PI_WARM_PATTERNS=1` antes de arrancar. StatsForecast sigue siendo opcional.
Los servicios externos de voz y go2rtc requieren una instalación nativa aparte si se desean esas capacidades;
el mapa, la API, los datos locales y las fotos de cámaras no requieren Docker. Docker queda como alternativa opcional.
Los datos y claves de un volumen Docker no se copian automáticamente: el inicio nativo utiliza la carpeta `data/` del proyecto.

Verificación del 8 de octubre de 2026: Python 3.12.10 en Windows, servidor nativo en puerto de prueba 8361:
salud disponible en 1,33 s; GET `/` en 0,651 s; estado API en 0,019 s. Son medidas locales de una ejecución,
no tiempos garantizados de renderizado ni de descarga de teselas externas. 55 pruebas Python aprobadas.
Comprobación de carga en Chromium a 360/768/1280/1600 px: sin desbordamiento horizontal ni errores JavaScript;
25 polígonos departamentales dibujados a 1280 px. El smoke E2E completo queda pendiente: su selector `#ai-run`
agotó el tiempo de espera al navegar a Cusco. Se observaron desconexiones de clientes al cerrar las páginas de prueba.

### Arranque manual

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-forecast.txt   # opcional
python -m peru_intel serve --open
```

### En la interfaz

- **Capas (izquierda):** familias Seguridad, Movilidad, Ambiente, Infraestructura y Espacio. En Seguridad se elige
  UNA capa temática (denuncias, victimización, homicidios y violencia, criminalidad organizada, capacidad policial,
  Fiscalía, drogas/TID, índice compuesto). Las capas en vivo se encienden con casillas; «sin clave» indica que falta
  configurar el proveedor.
- **Infraestructura → Telecomunicaciones:** cobertura móvil declarada por OSIPTEL (corte 2025), filtrable por operadora,
  tecnología y medida (`CG` / `CG+CAR`). Los puntos representan centros poblados y los porcentajes son declaraciones de
  operadoras. Antenas y torres OSM se consultan para el área visible y se distinguen como cartografía comunitaria ODbL,
  incompleta y no oficial. Cada punto muestra su procedencia y límite de interpretación.
- **Otras capas ya disponibles:** puertos y centros de datos en Infraestructura; salud, hospitales, educación y bomberos
  en Servicios; emergencias INDECI, vías afectadas MTC, ambiente y población en sus familias actuales.
- **Nivel:** Departamento / Provincia / Distrito. Un nivel aparece deshabilitado cuando la fuente no lo publica:
  nunca se reparte una cifra regional entre distritos.
- **Leyenda:** cambia la medida — Denuncias (absoluto, oficial), Tasa (calculada), Cambio (calculado).
- **Línea de tiempo (abajo):** AHORA = año en curso; 24 H / 7 D / 30 D = último mes publicado para la estadística y
  ventana de sismos y focos de calor; 1 AÑO = último año completo; 5 AÑOS = último año completo comparado con
  5 años antes. Clic en un año de la serie para verlo.
- **Ficha (derecha):** clic en un territorio o búsqueda por nombre. Muestra tríada, modalidades, índice con
  «¿Por qué tiene este valor?», serie y proyección, indicadores MININTER, Fiscalía, DEVIDA y **Fuentes de esta ficha**.
- **Vista y relieve (familia del riel) y botones 3D · Relieve · N sobre el mapa:** cambia el mapa base, activa el
  relieve 3D (arrastra con clic derecho o Ctrl para inclinar y girar), el sombreado, la exageración vertical y la
  opacidad de la capa temática. «N» devuelve el norte arriba.
- **Clima en un punto (Ambiente):** activa la casilla y haz clic en cualquier lugar del mundo. La ficha muestra el
  proveedor principal, la tabla de todos los proveedores, el consenso calculado y las próximas 24 h. «sin clave» o
  «cuota agotada» indican por qué un proveedor no respondió.
- **Capas meteorológicas (Ambiente):** elige una capa SENAMHI (oficial) o NASA GIBS (satélite) y su opacidad.
- **Analizar con IA:** redacta un análisis citando hechos numerados; cada oración se marca VERIFICADO o NO VERIFICADO.
- **Fuentes:** registro maestro con naturaleza del dato, cobertura, fecha de descarga y checksum.
- **Claves:** BYOK de aisstream.io, TomTom, NASA FIRMS, CSV de SENAMHI y modelos de IA. Se guardan solo en
  `data/config.local.json` y nunca vuelven al navegador.

### Línea de comandos

```bash
python -m peru_intel sources                      # estado del registro de fuentes
python -m peru_intel ingest all --download        # actualizar todas las fuentes oficiales
python -m peru_intel ingest sidpol --dir <carpeta> # usar archivos ya descargados
python -m peru_intel ingest telecom --dir <carpeta> # CSV oficial cobertura-movil-osiptel.csv
python -m peru_intel index                        # recalcular e imprimir el índice
python -m peru_intel build-territory --from <dir> # regenerar data/peru
python -m peru_intel export-ofm                   # copiar la caché de mapas de RUC360
```

## 4. Instrucciones específicas

### Publicación protegida en Render

El contenedor puede exponerse detrás de autenticación HTTP Basic configurando `PI_PUBLIC_ACCESS_PASSWORD` como
variable secreta del servicio. Configura también `PI_PUBLIC_SCHEME=https` cuando el proveedor termine TLS antes de
la aplicación, para que los estilos del mapa generen recursos del mismo origen seguro. Render asigna `PORT` al
contenedor; el punto de entrada y la comprobación de salud usan ese valor. Usa una contraseña larga y
única; no la guardes en Git ni en `data/config.local.json`.
Si la variable no existe, el servidor conserva el modo local sin autenticación. `/api/v1/health` queda disponible
para la comprobación de salud del proveedor. En Render Free el sistema de archivos es efímero: los ajustes hechos
desde la interfaz y las cachés locales se pierden al reiniciar, suspender o volver a desplegar el servicio.

### Actualizar datos oficiales (mensual)

SIDPOL y los indicadores MININTER se publican cada mes. Cuando el portal cambie el nombre del archivo, actualiza
la URL en `peru_intel/sources/catalog.py` (`download`) y ejecuta `python -m peru_intel ingest sidpol --download`.
Si el esquema cambia, el adaptador se detiene con un mensaje y `download_log.schema_changed` queda en 1.

La cobertura OSIPTEL corresponde al dataset anual con cobertura 2025 (metadatos publicados el 2026-05-12; última
actualización reportada 2025-05-31). Descarga el CSV desde la ficha oficial enlazada en «Infraestructura →
Telecomunicaciones», guárdalo como `cobertura-movil-osiptel.csv` y ejecuta `ingest telecom`. El portal puede bloquear
descargas automáticas con HTTP 418; se importa la descarga manual, se conserva el original bajo `data/raw/`
(ignorado por Git) y se actualizan Parquet y manifiesto. OpenStreetMap se consulta por ventana visible; OpenCellID y
scraping de Checa tu Señal no están conectados.

### Población (tasas)

Por defecto se usa `POBLACION_PROYECTADA` del dataset de indicadores MININTER (proyección INEI). Para usar un
archivo INEI directo, colócalo en `data/raw/inei/poblacion.csv` con columnas `nivel,ubigeo,anio,poblacion`
(`nivel` = departamento | provincia | distrito) y ejecuta `python -m peru_intel ingest indicadores`.

### SENAMHI

No hay una URL pública estable verificada del dataset horario de estaciones automáticas. En **Claves → CSV de
estaciones SENAMHI** indica una URL o ruta local; el adaptador reconoce columnas estación, fecha, temperatura,
humedad, precipitación, latitud, longitud, altitud, departamento, provincia, distrito y UBIGEO.

### Clima: orden de proveedores y cuotas

`weather_order` (en «Claves») define el orden; el primero que responde es el «principal». Cuotas diarias aplicadas en
el backend (`data/live/weather_quota.json`): Open-Meteo 9 000, MET Norway 5 000, WeatherAPI 3 000, Visual Crossing 900,
OpenWeather 900, Tomorrow.io 450. Caché de 10 min por punto (rejilla de ~5 km). Open-Meteo es gratuito solo para uso no
comercial: para uso comercial cambia el orden a `metno,...` o contrata su plan comercial.

### Índice Situacional Perú v1

`config/crime_index_v1.yaml`: denuncias por 100 mil (30 %), robo + extorsión + secuestro por 100 mil (20 %),
victimización ENAPRES (20 %), homicidios por 100 mil (15 %), variación interanual de denuncias (15 %).
Normalización mín–máx entre departamentos (0–100, mayor = posición relativa más desfavorable). Faltantes:
se reponderan las variables disponibles; si cubren < 60 % del peso, no hay puntaje. Cambiar cualquier valor
exige crear `crime_index_v2.yaml` para que las puntuaciones antiguas sigan siendo reproducibles.

### Integración con Route 360

Route 360 consulta `GET /api/v1/intel/...` (ver `docs/API.md`). Para exponer la API en la red local hará falta
autenticación (pendiente); por ahora el servidor escucha solo en 127.0.0.1.

### Pruebas

```bash
python -m unittest discover -s tests -v
PLAYWRIGHT_MODULE=<ruta a playwright> node tests/e2e/smoke.mjs output/e2e
node "C:\Users\oprbg\Documents\Claude\AI-Design-Harness\bin\design-lint.mjs" .
```

## 5. Contexto de desarrollo

- **Principio rector:** no reconstruir lo que ya existe. RUC360 aportó el mapa (proxy OFM, MapLibre, capas vivas,
  patrón IA); OCE/FEDTID aportó los pipelines oficiales (portados a Python y generalizados); God's Eye View aportó
  patrones de proveedores (sin copiar código); EOS gobierna cómo se construye y audita.
- **Dos reglas desde el primer commit:** (1) ningún número aparece sin poder responder quién lo publicó, de qué
  fecha y período es, a qué nivel geográfico, cómo se transformó y cuándo se descargó; (2) la interfaz distingue
  siempre dato oficial, dato en vivo de tercero, calculado, estimación, proyección e interpretación IA.
- **Límites éticos:** sin predicción ni ranking de personas; solo territorios y series agregadas.
- **Pendientes y riesgos:** ver `docs/ROADMAP.md` y `docs/eos/AUDIT-inicial.md` (claves en texto plano local,
  licencias de terceros antes de uso comercial, proveedores BYOK sin probar con claves reales, carpeta 3SL no encontrada).
- **Dirección visual:** `DESIGN.md` (espina temporal · pizarra + cian · Space Grotesk/Noto Sans/Space Mono · bloque).

---

## v0.3 — decisión, voz, patrones y contenedor (4 de octubre de 2026)

| Bloque | Resultado |
|---|---|
| Modos de trabajo | Barra superior **Mapa · Patrones · Rutas · El Niño**. Paneles replegables («, », ▾) y **vista amplia** (⛶ o tecla F; `[` y `]` repliegan capas y ficha). |
| Informador 360 | Clic en cualquier punto → ficha viva: territorio + H3, seguridad del distrito, servicios cercanos (≤ 1 y 5 km), emergencias INDECI y vías MTC, peligros INGEMMET (≤ 5 km), ambiente, estado ENFEN y titulares GDELT (señal no verificada). Botón **Escuchar**. |
| Observatorio de denuncias | Por territorio: año por año (▲ rojo sube · ▼ azul baja), % por modalidad, «¿hacia dónde se sesgó?», posición frente a vecinos y **proyección del año**. Al elegir una modalidad, el mapa se colorea con su **% del total**. **▶ Años** recorre 2018 → hoy en el mapa. |
| Colores | Paletas elegibles en la leyenda: **Espectral (azul → rojo, por defecto)**, Calor, Viridis (daltonismo) y Cian. **Focos**: contorno rojo discontinuo animado en el 10 % de territorios con valor más alto. Al acercarse (zoom ≥ 10) el coloreado se atenúa para leer calles. |
| Sedes y servicios | Comisarías (1 383), serenazgo (96), Ministerio Público (133) y Poder Judicial (244) desde OSM (aproximado); 19 970 establecimientos de salud RENIPRESS (oficial); 47 098 colegios, 1 135 universidades/institutos y 226 bomberos (OSM). |
| Emergencias | INDECI SINPAD 2015–2026 (149 765 con coordenadas) y emergencias en la Red Vial Nacional (MTC, 1 362). |
| Patrones | **Hotspots** Gi* con evolución (nuevo · persistente · intensificado · se disipa), **Secuencias** A → B en 14 días con lift, **Correlaciones** desfasadas, **Cambios** estructurales, **Anomalías** y **Proyección** con competencia de modelos (backtesting). Botón «Explicar con IA» verificado. |
| Rutas estratégicas | A → B (texto o clic en el mapa) con OSRM; tabla de decisión por criterios explícitos (tiempo, km en focos, vías afectadas, emergencias, sedes de apoyo, lluvia) y recomendación explicada. |
| Event Store | `data/parquet/eventos.parquet`: SIDPOL + INDECI + MTC en un esquema común con celda **H3 r7**. |
| El Niño | Estado ENFEN (Comunicado N.° 17-2026), ICEN 1950–hoy con eventos oficiales, NOAA CPC, comparación de magnitud, **historias animadas** (1982-83, 1997-98, 2017, 2023-24, 2026-27) con trazos ilustrativos y fuentes, y **corrientes animadas** (Open-Meteo Marine). |
| Clima animado | Sol que brilla con calor, lluvia, tormentas, nubes, viento, niebla y frío sobre una rejilla de modelo; el usuario elige qué fenómeno ver. |
| Vuelos | Tres redes ADS-B unidas (adsb.lol, airplanes.live, adsb.fi). |
| Cámaras (Vision Edge) | Botón **Cámaras**: búsqueda en la red (ONVIF + barrido de puertos 37777/554/80), prueba paso a paso del **Dahua DH-XVR5108HS-X** (CGI Digest), nombres de canal, ubicación de cada canal en el mapa, visor y mosaico (foto ~1 s o go2rtc), URLs RTSP y `go2rtc.yaml`. Contraseñas solo en el servidor. |
| AI Gateway | Según el manual EOS *AI Integration Port* (dev-funcy-agents): modos OFF · LOCAL · LOCAL_REMOTE · CLOUD_API · PRIVATE_CLOUD · HYBRID · AUTO; admisión por **intersección**; presupuesto con **reserva atómica**; circuitos; recursos; kill switch; auditoría. Administrador en **IA** (`/admin/engineering/ai`). |
| Asistente de voz | **🎙 Asistente** (Alt+V): «Ubica El Agustino y infórmame», «enciende las comisarías», «traza una ruta de Miraflores a Chosica», «reproduce la historia del Niño de 1998». Intérprete local sin modelo + modelo con herramientas; voz a texto y texto a voz locales (Whisper/Kokoro, navegador) o de pago (OpenAI, Groq, ElevenLabs); **voz a voz en tiempo real** (OpenAI Realtime, patrón GOdEyes). |
| Contenedor | `Dockerfile`, `docker-compose.yml` (perfiles `voz` y `camaras`), `INICIAR-CONTENEDOR.bat` y `scripts/exportar-contenedor.ps1` → un solo `.tar` para usar sin Internet. |

### Uso rápido v0.3

- **Clic en el mapa** = Informador 360 del punto. **Buscar** acepta distritos, lugares y direcciones (Nominatim con caché).
- **Patrones**: elige la vista (chips); el mapa muestra el z de Gi*. Acota a una provincia desde el Informador («Patrones aquí»).
- **Rutas**: escribe origen y destino o «Marcar en el mapa»; «Explicar la decisión con IA» redacta sobre la tabla y verifica cada cifra.
- **El Niño**: clic en una banda roja del ICEN o en una historia; «Corrientes del mar ahora» anima el océano.
- **Cámaras**: 1) «Buscar en mi red» o escribe la IP del XVR; 2) usuario y contraseña; 3) «Probar conexión»; 4) «Guardar»;
  5) «Ubicar» cada canal y haz clic en el mapa; 6) «Ver» o «Mosaico». Video fluido: «Generar go2rtc.yaml» y ejecuta go2rtc.
- **IA**: pestaña *Funciones* (modo y orden de proveedores por función), *Proveedores* (URL, modelo, voz, clave, probar),
  *Modelos locales* (cargar/descargar de memoria/descargar con Ollama), *Voz* (prueba y recetas locales), *Estado* (kill switch, pago, presupuesto).
  Los proveedores de pago **no se usan** hasta: habilitarlos + estado APPROVED + clave + «Permitir proveedores de pago» + presupuesto diario y mensual.

### Fuentes nuevas e instrucciones

```bash
python -m peru_intel ingest emergencias --download   # INDECI (ArcGIS) + MTC
python -m peru_intel ingest servicios --download     # RENIPRESS + colegios/bomberos OSM
python -m peru_intel ingest instituciones --download # comisarías, serenazgo, fiscalías, juzgados (OSM)
python -m peru_intel ingest enso --download          # ICEN, eventos, NOAA CPC
python -m peru_intel ingest eventos                  # reconstruye el Event Store
```

**datosabiertos.gob.pe bloquea descargas automáticas (HTTP 418).** No se suplanta un navegador: descarga el CSV con el
navegador (RENIPRESS, MTC), guárdalo con el nombre que indica el mensaje y ejecuta `ingest <fuente> --dir <carpeta>`.

**El Niño:** el estado ENFEN vive en `config/enso_eventos.json` (curado, con enlaces). Actualízalo con cada comunicado
quincenal (próximo: 15 oct 2026) y ejecuta `ingest enso --download` para el ICEN y NOAA.

**Contenedor:** con Docker Desktop abierto, doble clic en `INICIAR-CONTENEDOR.bat` (`voz` o `todo` como argumento para
servicios locales). Para otra PC sin Internet: `scripts/exportar-contenedor.ps1` → `mapa-peru-analitico-0.3.tar`.
Dentro del contenedor, Ollama del anfitrión se alcanza en `host.docker.internal:11434`; la búsqueda ONVIF por multicast
no atraviesa la red de Docker: escribe la IP del XVR a mano.

**Ajustes nuevos** (`data/config.local.json` o variables `PI_*`): `admin_pin` (exige PIN en el administrador de IA),
`osrm_url` (OSRM/Valhalla propio para rutas sin Internet), `go2rtc_url`, `vision_allow_public` (no recomendado),
`vision_allow_plates` (exige base legal), `vision_token` (token del nodo edge), `ai_key_<proveedor>` (lo escribe el administrador).

### Límites declarados

- SIDPOL ubica la denuncia por distrito: el mapa no sombrea calles dentro del distrito; los focos son territoriales.
- Sedes OSM son aproximadas; RENIPRESS es oficial. Colegios: reemplazables por el padrón ESCALE cuando se integre.
- La comparación de El Niño actual con eventos pasados es un cálculo de magnitud, no un pronóstico; el pronóstico es del ENFEN.
- Las proyecciones son univariadas con backtesting; las variables externas aparecen como correlaciones, no entran a la cifra.
- Siguiente fase: WorldPop/GHSL/VIIRS, COES, OSIPTEL, CDC-MINSA, Overture, SatNOGS/SDR y Valhalla offline.

## Registros de El Niño por período (v0.3.2)

`GET /api/v1/intel/enso/events/{historia}` devuelve todos los huaicos/quebradas activadas, desbordes de río,
inundaciones, lluvias intensas, deslizamientos y marejadas registrados entre el inicio y el fin oficial (ICEN) del evento.

- **SINPAD · INDECI** (2015 →): coordenada del registro. Antes de 2018 el SINPAD no distingue «desborde de río» de «inundación».
- **DesInventar · OSSO/LA RED** (1970–2015): fichas tomadas de prensa (columna `fuente`, p. ej. «ElC 18.03.98» = El Comercio),
  ubicadas en el centroide del territorio publicado (distrito, provincia o departamento). Ingesta: `python -m peru_intel ingest desinventar --download`.
- La caja de la historia es lateral, translúcida y plegable (▾); los tipos se filtran con los botones de color y cada punto abre su detalle.
- En el modo El Niño el mapa no cambia de modo al hacer clic. Los botones Departamento/Provincia/Distrito colorean el
  **conteo de registros visibles** (nunca denuncias), solo con registros publicados a ese nivel o más fino.
- Panel lateral: lugares con más registros de los tipos visibles y `GET /api/v1/intel/enso/compare/{tipo}` (conteo por Niño
  y lugares más activos). SINPAD no nombra la quebrada: el lugar es el distrito publicado.

## Análisis solar (v0.3.3)

Riel → Ambiente → **Análisis solar**. Con el mapa a nivel de casa (zoom ≥ 16) un clic fija el punto y `apps/web/js/sun.js`
calcula en el navegador (fórmulas de SunCalc, ~0,1°, sin API ni red): salida, puesta y sus azimuts, mediodía solar y altura
máxima, posición y sombra a la hora elegida (slider + altura del objeto), trayectoria del día, de los solsticios (21 dic verano,
21 jun invierno) y del equinoccio dibujadas alrededor del punto (más lejos = Sol más bajo), y horas de sol directo por fachada
(8 orientaciones; verano dic–feb, invierno jun–ago, año) con recomendación de ventanas. Hora del Perú (UTC−5).
No considera edificios vecinos, relieve ni nubosidad (naturaleza: calculado).

## El Niño 360 · ampliación territorial (14 de octubre de 2026)

Se amplió el módulo existente sin crear otra aplicación. Mantiene Python, MapLibre y los módulos ES sin compilación. Las imágenes del encargo se usaron como referencia de interacción; ninguna cifra ni trayectoria se extrajo de ellas.

### Uso

1. Abre **El Niño** y pulsa un punto del mapa o **Ampliar un territorio piloto**. El inspector consulta el Informador 360 existente, identifica el distrito publicado y muestra sus fuentes. Los marcadores `+` son referencias de navegación, no ubicaciones verificadas de quebradas.
2. En **Qué ocurrió**, escoge un episodio y pulsa **Reproducir episodio en el mapa**. La línea inferior permite seleccionar capítulo, avanzar, retroceder, pausar y cambiar la velocidad de lectura. Cada capítulo conserva sus fuentes. Los registros del mapa, ranking y coropleta se acumulan hasta el mes seleccionado; **Ver todo** muestra el período completo. La comparación entre episodios mantiene los totales del período de cada episodio.
3. El inspector filtra los registros disponibles por UBIGEO publicado. Un registro departamental no se distribuye entre distritos. Se advierte cuándo la posición es un centroide. Ausencia de registros no demuestra ausencia de emergencias.
4. En **Qué podría pasar**, ingresa lluvia total, duración y condición inicial del suelo. **Preparar escenario conceptual** abre seis fases de revisión. Son una secuencia explicativa; no simulan propagación hidrológica ni tiempos de llegada.
5. **Guardar localmente** conserva un escenario en este navegador (incluye ubicación). **Abrir guardado** lo recupera; **Exportar JSON** descarga parámetros, procedencia y método. **Fijar como A**, cambiar entradas y preparar B permite comparar los supuestos. No compara daños ni áreas inundadas.
6. **Qué se necesitaría** muestra requisitos de información y una guía cualitativa. No cuantifica recursos, costos ni personas damnificadas sin un método y cartografía compatibles.

### Cobertura y límites

- Se reutilizan los episodios y los registros de `/api/v1/intel/enso`, `/enso/events/<id>` y el contexto territorial. No se incorporó una fuente nueva ni se alteró `data/raw`.
- El reloj histórico representa el mes publicado; la cadencia 0,5×–4× es de lectura. No es velocidad física del fenómeno. Las capas NASA solo se sincronizan cuando existe cobertura del mismo mes; los meses antiguos sin cobertura no muestran imágenes actuales como si fueran históricas.
- Los escenarios son **hipótesis del usuario**. El único cálculo del motor es lluvia total / duración, con su fórmula y procedencia. No hay un pronóstico climático nuevo.
- Los seis pilotos son navegación orientativa (Costa/Lima Este, Sierra central, Sierra sur, Selva alta, Piura y Perú). No tienen modelos calibrados por cuenca, inventarios de exposición cruzados ni conectividad hidrológica aguas arriba/abajo.
- Pendientes de las etapas D–F: geometrías verificadas de cauces y amenazas, agrupamiento espacial de puntos a escala nacional, DEM y parámetros por cuenca, calibración/validación, propagación hidráulica, exposición, funciones de daño, logística y costos con precios documentados, pronósticos dentro de su vigencia e informes territoriales. La comparación actual es de entradas, no una simulación nacional validada.

### Decisiones de alcance y operación

Objetivo y usuarios: exploración territorial y preparación de decisiones en Perú (DICHO en el encargo). Primera entrega útil: inspector, navegación, reproducción histórica y escenarios conceptuales locales (IMPLEMENTADO). Se preserva la identidad existente y se evita exigir infraestructura adicional. El responsable del proyecto mantiene catálogo y modelos; esta entrega no implica contratación, publicación, gasto ni uso de APIs de pago. Se revisará el alcance al disponer de modelos y fuentes con granularidad compatible.

### Archivos y verificación reproducible

Entrada: `apps/web/js/enso.js`; inspector: `enso-workspace.js`; modelo puro: `enso-scenario.js`; fases: `enso-scenario-player.js`; filtros: `enso-history.js`. Integración de clics y limpieza en `main.js`; sincronización NASA en `enso-explain.js`. Estilos y tokens bajo `apps/web/css/`.

```powershell
$env:PYTHONIOENCODING='utf-8'
python -m unittest discover -s tests -q
node --test --experimental-test-coverage tests/enso-history.test.mjs tests/enso-scenario.test.mjs
# El E2E usa Google Chrome instalado y el módulo Playwright ya disponible:
$env:PLAYWRIGHT_MODULE='<ruta al módulo playwright>'
node tests/e2e/enso360.mjs
node 'C:\Users\oprbg\Documents\Claude\AI-Design-Harness\bin\design-lint.mjs' .
```

Las capturas del E2E se guardan en `output/e2e/enso360-*.png`. No se realizó despliegue remoto.

Validación local de esta entrega: 196/196 pruebas Python (con salida UTF-8 en Windows); 7/7 pruebas nuevas de lógica JS; cobertura de los dos módulos puros: 100 % de líneas y 88,46 % de ramas (no es cobertura global de la interfaz). Recorrido real en Chrome a 360/768/1280/1600 px: fases, comparación A/B, exportación, guardado/recuperación, episodios, ausencia de raster actual para 1982 y desbordamiento horizontal comprobados. Design-lint: APROBADO, 0/20. La suite Python inicialmente encontró el problema de codificación cp1252 del launcher preexistente; con PYTHONIOENCODING=utf-8 pasó sin modificar el launcher. Se conservó la eliminación ajena de INICIAR-CONTENEDOR.bat.

## Geocodificador local de RUC 10 (solo en esta PC)

`python scripts/geocode_ruc10.py` recorre el padrón local (`D:\databases\portal\empresas_full.db`, lectura) y ubica
la dirección fiscal de cada RUC 10 **activo con distrito y dirección** sobre OpenStreetMap local
(`D:\databases\people\osm-casas-v1.sqlite`, `osm-calles-v1.sqlite`). Tarda ~2 minutos (lectura secuencial de 24 GB).

- Salida: `data/local/ruc10_geo.sqlite` (ruc, ubigeo, lat, lng, precisión, calle encontrada). Está en `.gitignore`
  y `.dockerignore`: nunca se versiona ni se despliega. No copia nombres ni contactos; la ficha se lee al vuelo.
- Precisión: `puerta` (número exacto en OSM) · `interpolada` (entre dos números de la misma calle, mismo lado) ·
  `lote` (manzana y lote) · `calle` (punto sobre la vía, sin número) · `sector` (urbanización o AA.HH.).
  **Nunca** se usa el centroide del distrito. Si hay dos calles candidatas, no se adivina.
- Resultado del 2026-12-08: 4 930 RUC 10 activos con distrito y dirección (los demás 12,4 millones de activos
  naturales no traen ubigeo ni dirección en la base) → 3 463 ubicados (70,2 %): 285 puerta, 459 interpolada,
  12 lote, 2 641 calle, 66 sector.
- Se ejecuta solo si `is_local()` es verdadero (sin `PI_PUBLIC_ACCESS_PASSWORD` ni `RENDER`).
- Vuelve a ejecutarlo cuando actualices el padrón o el extracto de OSM.
