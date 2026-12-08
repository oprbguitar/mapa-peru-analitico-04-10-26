# DESIGN.md — Mapa Perú Analítico

## Leyendas, nubes y tráfico · 2 de noviembre de 2026

Divulgación progresiva: cada leyenda aparece solo con su capa visible y se pliega a su título. Nubes: velo blanco con
transparencia por brillo (GOdEyes) y fundido de 600 ms entre horas; tráfico: guiones cortos que avanzan con velocidad por
congestión, `--traffic-free/slow/jam` (convención vial, siempre rotulada); radios `--live-radio`, lanzamientos `--live-launch`.
Con `prefers-reduced-motion`: última hora de nubes fija y tráfico sin desplazamiento.

## Niño costero 2026–2027 · 2 de noviembre de 2026

design-pick (`Niño costero 2026-27`, dashboard) propuso bandas a sangre · hielo + magenta técnico · Public Sans/IBM Plex Mono · bloque
0 px · entrada escalonada. Se conserva la carcasa HUD (Space Grotesk/Noto Sans/Space Mono, radio 4 px) por continuidad entre modos y se
adopta del selector el **magenta técnico `--nc-accent`** como identidad y estado del modo y la **banda a sangre** con regla gruesa en
la ficha. Direcciones evaluadas: (a) modo nuevo separado de El Niño — descartada, duplica el observatorio; (b) **banda superior
replegable en la ficha + capas nativas sobre el mapa + letreros en el territorio** — elegida; (c) escena a pantalla completa con
reproducción automática — descartada, la animación debe depender de dónde mira la persona. Color: niveles `--nc-lv-2/3/4` siempre
rotulados con el nombre publicado por CENEPRED (no es una paleta normativa); cauces `--nc-flow` (Pacífico) frente a `--nc-amazon`;
lodo `--nc-mud`. Los tokens `--nc-*` no cambian con día/noche: el tema solo afecta la interfaz. Motion: guiones de flujo a ~18 fps
desde z7 y frente de huaico, lluvia y letrero desde z9; con `prefers-reduced-motion` no hay guiones ni frentes y la lluvia es estática.
Responsive: meses en 8 columnas, 4×2 bajo 768 px; 360 px sin desplazamiento horizontal.

## Operativos conjuntos · 12 de octubre de 2026

design-pick (`Operativos conjuntos`, operate) propuso command bar + tabla maestra · tinta + ámbar · Archivo/Public Sans/JetBrains
Mono · radio 4–6 px · motion mínimo. Se conserva la carcasa HUD y la tipografía del producto (continuidad entre modos) y se
adopta del selector: **ámbar `--ops-accent`** como acento de acción y estado del modo, **tabla densa** de recursos y
**cronograma** como segundo visor. Direcciones evaluadas: (a) tablero separado del mapa con mapa pequeño — descartada, el
usuario pidió «todo en el mapa»; (b) **escena sobre el mapa: plan a la izquierda, dos visores a la derecha y barra de
reproducción abajo** (como las referencias) — elegida; (c) pantalla completa tipo juego con HUD únicamente — disponible solo en
el video exportado. Color: cada recurso tiene `--ops-k-*` **y sigla** (P, M, UE, AP, D, S, A, B, F, E, N, H, L, X); cada apoyo
`--ops-f-*` **y glifo**; cada operativo `--ops-op-1…12` y número. La prioridad se codifica con radio y trazo del anillo
(continuo/rayado/punteado) y texto, **no** con un semáforo. Motion: solo datos (unidades, rastro, pulso de operativo activo,
destello de llegada); con `prefers-reduced-motion` no hay pulsos ni destellos. Responsive: ≥1024 tres zonas; <1024 selector
Plan · Mapa · Visores; 375 px sin desplazamiento horizontal.


## El Niño explicado, cobertura y paneles flotantes · 12 de octubre de 2026

Se conserva la identidad HUD (pizarra/cian, Space Grotesk/Noto Sans/Space Mono, radio 4 px). Direcciones evaluadas para
El Niño: (a) infografía estática en el panel — descartada, separa la explicación del mapa; (b) **tarjeta de 5 pasos +
rótulos numerados sobre el mapa + capa NASA con su paleta oficial** — elegida, sigue las referencias del usuario;
(c) recorrido automático a pantalla completa — disponible como «Recorrer los 5 pasos», no como único modo.
Color: la leyenda usa la **paleta publicada por NASA GIBS** (no una rampa propia) y `--enso-warm` solo para la identidad
del modo; los flujos usan `--fx-wind/--fx-rain/--fx-storm/--info`. Motion: cometas a ~20 fps sobre trazos ilustrativos,
evolución mensual a 1,3 s por fotograma; con `prefers-reduced-motion` no hay animación y la evolución va a 2,5 s.
Mapillary: verde de cobertura `--street-cov` (identidad del proveedor) y cian `--street-sel` para la secuencia elegida.
Paneles flotantes nuevos (`.enso-explain`, `.wx-dock`, `.cov-panel`, `.img`) evitan la pestaña «Capas» cuando el rail está
plegado y pasan a ancho completo en móvil. Simular: la altura medida de la barra (`--sim-top-h`) ordena la capa táctica.

## Simulador sobre el mapa · 11 de octubre de 2026

Pedido del usuario: la simulación debe vivir en el mapa, interactiva y con sensación de juego; el panel solo para datos.
design-pick (`Simulador`, dashboard) propuso portada tipográfica + índice · hielo/magenta · Work Sans/Manrope · bloque 0 px ·
escalonado. Se conserva la identidad HUD vigente (pizarra/cian, Space Grotesk/Noto Sans/Space Mono, radio 4 px): cambiarla
dentro de un modo rompería la continuidad del mapa. Del selector se adopta el **titular tipográfico grande** (marcador
hoy → hipótesis en mono display) y la **entrada escalonada** de 40 ms de las fichas.
Direcciones evaluadas: (a) formulario por pasos en el panel — descartada, obliga a mirar fuera del mapa;
(b) **escena sobre el mapa** con fichas de escenario, asas de zona, cortina y marcador — elegida;
(c) modo pantalla completa tipo juego con puntuación acumulada — diferida: sin calibración, una «puntuación» se leería
como validación. Colores: rampa secuencial existente para minutos, `--ok/--danger/--warn` solo para cambio y ocupación
(rotulados en la leyenda; no es un semáforo oficial). Motion: conteo del número B (700 ms), lluvia animada, fichas
escalonadas; con `prefers-reduced-motion` todo queda estático. Teclado: asas de zona y cortina con flechas.

## Refinamiento de rapidez y simplicidad · 11 de octubre de 2026

Mapa limpio como protagonista; comandos secundarios en «Herramientas», familias plegadas y comparador por dos fechas.
Selector: command bar + tabla maestra, acero/verde, Space Grotesk/Noto Sans/Space Mono, radio 4–6 px.
Se conserva pizarra/cian y canvas/inspector existente: cambiar identidad no resuelve el tiempo de arranque ni la confusión.
Alternativas evaluadas: tablero separado, visor con controles siempre expuestos y mapa con divulgación progresiva (elegido).
Tokens existentes de color, espacio, forma y tipografía; sin nuevas escalas. Giro suave solicitado, detenido al interactuar,
ocultar pestaña o activar movimiento reducido. Geolocalización voluntaria del navegador sin almacenamiento ni envío analítico.
El mapa no espera estadísticas; límites detallados y consultas temáticas se solicitan solo al usarlos.

## Ampliación territorial · 11 de octubre de 2026

Selector: command bar + tabla maestra · pizarra/cian · Space Grotesk/Noto Sans/Space Mono · radio funcional 4–6 px · continuidad espacial.
Se conserva el mapa HUD y sus tokens: una tabla separada como protagonista impediría comparar imágenes y capas en el territorio.
Los nuevos modos usan comandos, listas fechadas y un inspector contextual sobre el mismo mapa. Se evaluaron un visor separado,
un panel temporal sobre el mapa (elegido) y una galería de imágenes; la galería dificulta correlacionar antenas y vuelos.
Sin colores ni tipografías adicionales. Las fechas y las limitaciones permanecen visibles. Los controles reutilizan `.field`,
`.btn`, `.seg`, `.note` y la escala existente; movimiento solo para el vuelo solicitado por el usuario y cámara espacial.

## 1. Intención
- **Modo de superficie:** explore (mapa analítico) con componentes de operate (capas en vivo, claves).
- **Usuario principal:** analista territorial / planificador de seguridad ciudadana (Pierre y su equipo).
- **Tarea principal:** comparar territorios del Perú en el tiempo y entender por qué un territorio tiene su valor.
- **Decisiones que el usuario toma aquí:** dónde poner atención (territorios y períodos), qué fuente creer, qué pedir a la IA.
- **Densidad objetivo:** media-alta.

## 2. Dirección visual

**v0.3 (vigente) — HUD v0.2 + decisión.** design-pick (`Mapa Peru Analitico v0.3`, modo explore) propuso «command bar + tabla
maestra · petróleo + coral · motion seco». Se conserva la carcasa HUD que fijó el usuario y se adopta del selector:
**barra de modos** (Mapa · Patrones · Rutas · El Niño) como command bar, **tablas de decisión** en la ficha (rutas, patrones,
servicios), **coral** (`--hot`, `--enso-warm`) solo para focos y alerta, y motion seco en UI (la animación queda para datos:
clima, corrientes, focos, historias).
Tres direcciones consideradas: (a) tablero denso separado del mapa — descartado, rompe la lectura territorial;
(b) **modos sobre el mismo mapa con ficha contextual** — elegida; (c) narrativa scrollytelling a pantalla completa — solo
para las historias de El Niño (tarjeta inferior con capítulos).

**Desviación de color pedida por el usuario:** el coloreado ya no es solo cian. La paleta por defecto es **espectral
(azul → verde → amarillo → rojo)**, con Calor, Viridis (apta para daltonismo) y Cian elegibles en la leyenda. Se declara en
la leyenda «cuantiles · posición relativa»: es magnitud relativa, **no un semáforo oficial de riesgo**.

**v0.2 (vigente) — HUD táctico, a pedido del usuario, con referencia visual en God's Eye View (`GOdEyes`).**
Desviación declarada del selector: la referencia la fijó el usuario; se conservó del selector la espina temporal, la
tipografía y la rampa cian, y se adaptó lo que el harness prohíbe (sin Inter; vidrio solo con función).

- Arquetipo de layout: **mapa a pantalla completa con paneles HUD flotantes** + **espina temporal** inferior que gobierna el período.
- Tipografía: display **Space Grotesk** / cuerpo **Noto Sans** / mono **Space Mono** en mayúsculas espaciadas para rótulos HUD
  (God's Eye usa Inter + JetBrains Mono; Inter está prohibido por el harness).
- Paleta: **noche casi negra** `#05080C`, paneles `rgba(8,14,22,.80)`, acento **cian HUD `#00D4FF`** solo para selección,
  estado activo y marcos; resplandor únicamente en lo activo/en vivo. Variante «día» con `[data-theme="light"]`.
- Geometría: radio 4 px, **escuadras de esquina** cian (2 px) como marco HUD, sombras profundas solo para separar del mapa.
- Vidrio: translúcido + desenfoque **con función** — leer el panel sin perder el territorio de fondo. `prefers-reduced-transparency` lo vuelve opaco.
- Motion: pulso en indicadores en vivo, escalonado 40 ms en la ficha, cámara 3D con `easeTo`; `prefers-reduced-motion` lo anula.
- Mapa: base nocturna OpenFreeMap «dark» por defecto; satélite híbrido, Sentinel-2, topográfico e IGN; relieve 3D + cielo atmosférico.

**v0.1 (histórico) — salida de design-pick:** espina temporal · pizarra + cian · Space Grotesk/Noto Sans/Space Mono · bloque 0 px · escalonado.
- **Por qué encaja:** el dato de seguridad es temporal y territorial; la espina hace explícito el período (parcial o completo) y evita comparar meses distintos. El cian secuencial es neutro: no presenta una paleta decorativa como semáforo de riesgo regulado.
- **Cambios a propósito vs. proyecto anterior (RUC360 Territorio v18: plex · arena-índigo · rail-workspace):** otra familia tipográfica, paleta fría pizarra-cian, geometría de bloque sin radios y la espina temporal como estructura principal en lugar del rail.

## 3. Tokens
Ver `apps/web/css/tokens.css` (color, rampas secuencial/divergente, naturaleza del dato, tipografía, espacio 4–64, forma, motion). Noche por defecto; «día» con pasos propios bajo `[data-theme="light"]` (no inversión). Paleta categórica de naturaleza del
dato validada en ambos modos con `validate_palette.js` (PASS).

## 4. Componentes y variantes
| Componente | Variantes | Estados cubiertos |
|---|---|---|
| Opción de capa (`.opt`) | radio temático, casilla en vivo, deshabilitada | hover, checked (regla izquierda de acento), disabled, focus-visible |
| Selector de nivel | departamento/provincia/distrito | checked, disabled con motivo (no se reparten cifras), hover, focus |
| Presets de tiempo | AHORA, 24 H, 7 D, 30 D, 1 AÑO, 5 AÑOS | checked, hover, flechas de teclado |
| Leyenda | secuencial (cuantiles 7 clases) · divergente (cortes fijos ±5/15/30 %) | medida seleccionada |
| Distintivo de naturaleza (`.kind`) | oficial ■ · en vivo ◆ · calculado ▲ · estimación ◇ · proyección ▷ · IA ✱ | siempre glifo + texto |
| Ficha | nacional / territorio / clima en un punto | carga (spinner), vacío, error |
| Herramientas de vista | 3D · Relieve · Norte | pressed (resplandor), hover, focus |
| Panel HUD (`.hud.hud-frame`) | barra, riel, ficha, espina | escuadras de esquina; opaco con transparencia reducida |
| Tabla de proveedores de clima | ok · sin clave · cuota agotada · error · consenso | estado en texto, no solo color |
| Caja IA | — | busy (`aria-busy`), oraciones VERIFICADO / NO VERIFICADO |

## 5. Datos y gráficos
- **Choropleth** (no heatmap de puntos) por escalas; cuantiles para magnitud, divergente para cambio %.
- **Espina temporal**: área + línea con selección del período y del año de comparación; tooltip por mes.
- **Serie + proyección** en la ficha: línea sólida (oficial), discontinua (proyección) y banda 95 %.
- Barras horizontales para modalidades y para el aporte de cada variable al índice.
- Identidad nunca solo por color: glifos en la naturaleza del dato, texto en estados, ▲▼ en cambios.
- Paleta categórica de naturaleza del dato validada con `dataviz/validate_palette.js` (claro y oscuro: PASS).

## 6. Responsive
| Breakpoint | Cambio estructural |
|---|---|
| 360 | Mapa completo; riel y ficha como hojas flotantes con barra de pestañas (Capas · Mapa · Ficha); presets en una fila de 6 |
| 768 | Riel flotante + mapa; ficha deslizante |
| 1280 | Riel 264–296 · mapa · ficha 340–384 flotantes |
| 1600 | Riel 320, ficha 420 |

## 7. Accesibilidad
- Contraste de texto con tinta sobre superficie ≥ 12:1; textos secundarios `--ink-soft` ≥ 7:1.
- Foco visible 2 px cian con offset en todos los controles; enlace «saltar a la ficha».
- `prefers-reduced-motion` y `forced-colors` contemplados.
- Landmarks: header, nav (capas), main (mapa), aside (ficha), footer (tiempo); un solo h1.

## 8. Anti-patrones prohibidos en este proyecto
- Fila de KPIs decorativos sin relación con el período; métricas sin fuente.
- Presentar la rampa espectral como nivel oficial de riesgo (siempre «cuantiles · posición relativa»); degradados morado-azul; glass sin función; cards anidadas.
- Animación decorativa: todo lo que se mueve representa un dato (lluvia, calor, corrientes, focos) y respeta `prefers-reduced-motion`.
- Repartir una cifra regional entre distritos.

## 8b. Componentes v0.3
| Componente | Estados |
|---|---|
| Barra de modos (`.modes`) | seleccionado, hover, active, focus |
| Paneles replegables + pestañas de borde (`.edge-tab`) | abierto/replegado, vista amplia, teclas `[` `]` F Esc |
| Chips (`.chip`) | pressed (glow), hover, active, focus |
| Columnas por año (`.year-col`) | sube/baja/estable, parcial (rayado), proyección (rombo), seleccionado |
| Asistente (`.assistant`) | idle, listening (pulso rojo), busy, error |
| Historia (`.story`) | reproduciendo/pausa, capítulo actual, progreso |
| Visor de cámaras | ok, sin imagen, pausado, mosaico |

## 9. Auditoría
- `design-lint`: **0 / 20 — APROBADO** (v0.3, 30 archivos).
- E2E Playwright (`tests/e2e/smoke.mjs`): 19/19 a 1280, 1600, 768 y 360 px — incluye clima por punto, capas SENAMHI/GIBS,
  satélite + relieve 3D y cambio noche/día conservando capas.

## El Niño 360 · refinamiento territorial

Se evaluaron tres estructuras: inspector sobre mapa con tiempo inferior, página analítica de tablas y lienzo a pantalla completa con modales. Se elige inspector + tiempo inferior porque mantiene la cartografía como contexto y conserva la arquitectura existente. Design-pick (`Mapa Perú Analítico El Niño 360`, dashboard) sugirió rail-workspace/bloque/acero-verde; se conserva rail-workspace y geometría de bloque, adaptando paleta y tipografía a los tokens HUD existentes por tratarse de un refinamiento expresamente solicitado. No se introduce otra identidad visual.

Tipografía Space Grotesk / Noto Sans / Space Mono; superficies oscuras, cian para acciones y coral El Niño. Tokens de dimensiones temporales `--enso-*` en tokens.css antes de componer. Las fases no codifican un nivel oficial de riesgo. Las listas de episodios y eventos son desplazables; el inspector conserva navegación por teclado y estados selected/focus/disabled. En móvil el inspector tiene prioridad sobre la línea flotante para evitar interceptar sus controles; se vuelve al mapa mediante la pestaña Mapa. Movimiento reducido respetado. Cobertura visual requerida: 360, 768, 1280 y 1600 px. Capturas en output/e2e/enso360-*.png.

## Perú 360 · 8 de diciembre de 2026

- Módulo dentro de la identidad existente: tipografía Space Grotesk / Space Mono y fondo noche táctica.
- `design-pick` propuso Source y grafito-naranja; se descartó para no romper la coherencia del producto. Queda registrado en design-log.
- Acento `--p360-accent` (verde señal) y una familia `--p360-*` por categoría: cultura, Estado, seguridad, educación,
  salud, minería, agua, energía, transporte, emergencia, conflicto, partido, empresa, tren, metro y futuro.
  Máscara `--p360-mask` y alturas `--p360-bld-*`.
- Pestañas en rejilla compacta, filas con chip de color y conteo, KPIs con la etiqueta de naturaleza del dato.
- Estados hover, active y focus-visible. El barrido del radar y la animación de líneas se detienen con `prefers-reduced-motion`.
- Responsive: ≤767 px apila el panel y ≥1600 px amplía la tipografía.
- Objetivo simulado (Operativos): borde de acento y rótulo FICTICIO siempre visible.
