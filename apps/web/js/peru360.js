// Perú 360 — mapa operativo nacional. Capas de todo el país (huacas, museos, Estado, penales, partidos, universidades, minas,
// represas, trenes, aeropuertos…), capas oficiales por tesela (INGEMMET, MINAM, GFW, SoilGrids), delimitación de distrito con
// brechas, radar de entidades cercanas y selección de zonas, redes por categoría, rutas de evacuación y zona de impacto,
// trenes actuales y corredores futuros simulados, empresas (personas jurídicas), edificios 3D, línea de visión y CSV nacional.
// Cada cifra lleva su naturaleza: oficial · en vivo de tercero (OSM) · calculado · estimación. Nada se reparte entre distritos.
import { map, flyTo } from './map.js'
import { cssVar, esc, fmt, getJSON, kindBadge, toast } from './util.js'
import { NETWORK_CATS, airportNodes, futureCorridors, lineOfSight, mst, knnLinks } from './peru360-geo.js'

const BASE = 'data/peru360/'
const fc = (features) => ({ type: 'FeatureCollection', features })
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches
const km = (a, b) => {
  const R = 6371, dLa = (b[1] - a[1]) * Math.PI / 180, dLo = (b[0] - a[0]) * Math.PI / 180
  const s = Math.sin(dLa / 2) ** 2 + Math.cos(a[1] * Math.PI / 180) * Math.cos(b[1] * Math.PI / 180) * Math.sin(dLo / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(s))
}
const bearing = (a, b) => {
  const y = Math.sin((b[0] - a[0]) * Math.PI / 180) * Math.cos(b[1] * Math.PI / 180)
  const x = Math.cos(a[1] * Math.PI / 180) * Math.sin(b[1] * Math.PI / 180) - Math.sin(a[1] * Math.PI / 180) * Math.cos(b[1] * Math.PI / 180) * Math.cos((b[0] - a[0]) * Math.PI / 180)
  const d = (Math.atan2(y, x) * 180 / Math.PI + 360) % 360
  return ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO'][Math.round(d / 45) % 8]
}

// grupo → token de color
const GROUP_COLOR = { 'Cultura e historia': '--p360-cultura', Estado: '--p360-estado', Seguridad: '--p360-seguridad', Educación: '--p360-educacion',
  Salud: '--p360-salud', 'Minería y energía': '--p360-mineria', Transporte: '--p360-transporte', Emergencia: '--p360-emergencia' }
const LAYER_COLOR = { partidos: '--p360-partido', represas: '--p360-agua', energia: '--p360-energia', penales: '--p360-conflicto' }
const OFFICIAL_POINTS = {
  conflictos: { t: 'Conflictos sociales activos (Defensoría, oct. 2026)', g: 'Oficiales', color: '--p360-conflicto', kind: 'oficial' },
  proyectos_mineros: { t: 'Cartera de proyectos mineros (MINEM/INGEMMET)', g: 'Oficiales', color: '--p360-mineria', kind: 'oficial' },
  obras_paralizadas: { t: 'Obras públicas paralizadas por departamento (CGR, dic. 2025)', g: 'Oficiales', color: '--warn', kind: 'oficial' },
}
const TABS = [['capas', 'Capas'], ['oficial', 'Oficial'], ['distrito', 'Territorio'], ['radar', 'Radar y zonas'], ['redes', 'Redes'],
  ['evacuar', 'Evacuar'], ['trenes', 'Trenes'], ['empresas', 'Empresas'], ['d3', '3D'], ['exportar', 'Exportar']]

const st = {
  on: false, meta: null, api: null, data: {}, lines: null, active: new Set(), overlays: new Set(), opacity: {}, tab: 'capas',
  dist: null, distGeo: null, crime: null, empDist: undefined, radarPts: [], zone: [], zoneDone: true, tool: null,
  evac: null, net: null, trains: { current: true, future: false, cost: 25 }, comp: { on: false, items: [], timer: 0, sel: null },
  bld: false, sight: [], anim: 0, dash: 0, root: null,
  level: 'distrito', subColor: true, geo: {}, crimeLv: {}, terr: null, bldStyle: 'neon',
}

// ── datos ─────────────────────────────────────────────────────────────────────
async function meta() {
  if (!st.meta) st.meta = await getJSON(BASE + 'meta.json')
  if (!st.api) st.api = await getJSON('/api/v1/intel/peru360').catch(() => ({ overlays: [], companies: { available: false } }))
  if (st.local === undefined) st.local = await getJSON('/api/v1/local/people/status').then((x) => !!(x.local && x.available)).catch(() => false)
  return st.meta
}
async function layerRows(id) {
  if (st.data[id]) return st.data[id]
  if (OFFICIAL_POINTS[id]) {
    const d = await getJSON(BASE + id + '.json')
    st.data[id] = d
    return d
  }
  const d = await getJSON(BASE + id + '.json')
  st.data[id] = d.r.map((r) => ({ lon: r[0], lat: r[1], name: r[2], ubigeo: r[3], detail: r[4], osm: r[5], layer: id }))
  return st.data[id]
}
async function railLines() {
  if (!st.lines) st.lines = await getJSON(BASE + 'lineas.json')
  return st.lines
}
async function distGeo() {
  if (!st.distGeo) st.distGeo = await getJSON('/geo/distritos.geojson')
  return st.distGeo
}
const LEVEL_FILE = { departamento: 'departamentos', provincia: 'provincias', distrito: 'distritos' }
const CHILD = { departamento: 'provincia', provincia: 'distrito' }
const LEVEL_LABEL = { departamento: 'Departamento', provincia: 'Provincia', distrito: 'Distrito' }
async function geoLevel(lv) {
  if (lv === 'distrito') return distGeo()
  if (!st.geo[lv]) st.geo[lv] = await getJSON(`/geo/${LEVEL_FILE[lv]}.geojson`)
  return st.geo[lv]
}
async function crimeAt(lv) {
  if (lv === 'distrito') return crimeByDistrict()
  if (!st.crimeLv[lv]) {
    const d = await getJSON(`/api/v1/intel/crime/choropleth?level=${lv}`).catch(() => null)
    st.crimeLv[lv] = { period: d?.period?.label, rows: Object.fromEntries((d?.data || d?.rows || []).map((r) => [r.ubigeo || r.u, r])) }
  }
  return st.crimeLv[lv]
}
const SUB_COLORS = Array.from({ length: 10 }, (_, i) => `--p360-sub-${i + 1}`)
async function crimeByDistrict() {
  if (!st.crime) {
    const d = await getJSON('/api/v1/intel/crime/choropleth?level=distrito').catch(() => null)
    st.crime = { period: d?.period?.label, rows: Object.fromEntries((d?.data || d?.rows || []).map((r) => [r.ubigeo || r.u, r])) }
  }
  return st.crime
}
const colorOf = (id) => cssVar(LAYER_COLOR[id] || OFFICIAL_POINTS[id]?.color || GROUP_COLOR[st.meta?.capas?.[id]?.g] || '--accent')

// ── capas del mapa ────────────────────────────────────────────────────────────
function textFont() {
  return map.getStyle().layers.find((l) => l.layout?.['text-font'])?.layout['text-font'] || ['Noto Sans Regular']
}
function ensureLayers() {
  if (map.getSource('p360-pts')) return
  for (const s of ['p360-pts', 'p360-lines', 'p360-future', 'p360-net', 'p360-mask', 'p360-dist', 'p360-radar', 'p360-radar-links',
    'p360-zone', 'p360-evac', 'p360-impact', 'p360-comp', 'p360-sight', 'p360-dep', 'p360-sel', 'p360-sub']) map.addSource(s, { type: 'geojson', data: fc([]) })
  map.addLayer({ id: 'p360-mask', type: 'fill', source: 'p360-mask', paint: { 'fill-color': cssVar('--p360-mask'), 'fill-opacity': 1 } })
  // territorio elegido: relleno de color propio y, si se pide, cada subdivisión con un color distinto
  map.addLayer({ id: 'p360-sel-fill', type: 'fill', source: 'p360-sel', paint: { 'fill-color': cssVar('--p360-accent'), 'fill-opacity': 0.38 } })
  map.addLayer({ id: 'p360-sub-fill', type: 'fill', source: 'p360-sub', paint: { 'fill-color': ['match', ['%', ['get', 'ci'], SUB_COLORS.length],
    ...SUB_COLORS.flatMap((c, i) => [i, cssVar(c)]), cssVar('--p360-accent')], 'fill-opacity': ['case', ['boolean', ['feature-state', 'hover'], false], 0.85, 0.62] } })
  map.addLayer({ id: 'p360-sub-line', type: 'line', source: 'p360-sub', paint: { 'line-color': cssVar('--void'), 'line-width': 1.2, 'line-opacity': 0.8 } })
  map.addLayer({ id: 'p360-sub-label', type: 'symbol', source: 'p360-sub', minzoom: 5, layout: { 'text-field': ['get', 'n'], 'text-font': textFont(),
    'text-size': ['interpolate', ['linear'], ['zoom'], 5, 10, 10, 13], 'text-max-width': 8 }, paint: { 'text-color': cssVar('--ink'), 'text-halo-color': cssVar('--void'), 'text-halo-width': 1.6 } })
  map.addLayer({ id: 'p360-dep-c', type: 'circle', source: 'p360-dep', paint: { 'circle-color': cssVar('--warn'), 'circle-opacity': 0.28,
    'circle-radius': ['interpolate', ['linear'], ['get', 'v'], 0, 6, 400, 46], 'circle-stroke-color': cssVar('--warn'), 'circle-stroke-width': 1.5 } })
  map.addLayer({ id: 'p360-dist-line', type: 'line', source: 'p360-dist', paint: { 'line-color': cssVar('--p360-accent'), 'line-width': 3 } })
  map.addLayer({ id: 'p360-dist-glow', type: 'line', source: 'p360-dist', paint: { 'line-color': cssVar('--p360-accent'), 'line-width': 12, 'line-opacity': 0.18, 'line-blur': 6 } })
  map.addLayer({ id: 'p360-zone-fill', type: 'fill', source: 'p360-zone', filter: ['==', '$type', 'Polygon'], paint: { 'fill-color': cssVar('--p360-accent'), 'fill-opacity': 0.12 } })
  map.addLayer({ id: 'p360-zone-line', type: 'line', source: 'p360-zone', paint: { 'line-color': cssVar('--p360-accent'), 'line-width': 2, 'line-dasharray': [2, 1] } })
  map.addLayer({ id: 'p360-impact-fill', type: 'fill', source: 'p360-impact', paint: { 'fill-color': cssVar('--danger'), 'fill-opacity': 0.12 } })
  map.addLayer({ id: 'p360-impact-line', type: 'line', source: 'p360-impact', paint: { 'line-color': cssVar('--danger'), 'line-width': 1.5 } })
  map.addLayer({ id: 'p360-radar-fill', type: 'fill', source: 'p360-radar', filter: ['==', ['get', 'k'], 'sweep'], paint: { 'fill-color': cssVar('--p360-accent'), 'fill-opacity': 0.22 } })
  map.addLayer({ id: 'p360-radar-line', type: 'line', source: 'p360-radar', filter: ['==', ['get', 'k'], 'ring'], paint: { 'line-color': cssVar('--p360-accent'), 'line-width': 1.2, 'line-opacity': 0.8 } })
  map.addLayer({ id: 'p360-lines-l', type: 'line', source: 'p360-lines', layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': ['match', ['get', 'k'], 'metro', cssVar('--p360-metro'), 'represa', cssVar('--p360-agua'), cssVar('--p360-rail')],
      'line-width': ['interpolate', ['linear'], ['zoom'], 5, 1.6, 12, 4], 'line-opacity': ['match', ['get', 'k'], 'en desuso', 0.45, 'obra', 0.8, 'proyecto', 0.8, 0.95] } })
  map.addLayer({ id: 'p360-lines-flow', type: 'line', source: 'p360-lines', filter: ['in', ['get', 'k'], ['literal', ['ferrocarril', 'metro']]],
    layout: { 'line-cap': 'butt' }, paint: { 'line-color': cssVar('--ink'), 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 1, 12, 2.2], 'line-dasharray': [0, 4, 3] } })
  map.addLayer({ id: 'p360-future-l', type: 'line', source: 'p360-future', paint: { 'line-color': cssVar('--p360-future'), 'line-width': 3, 'line-dasharray': [2, 2], 'line-opacity': 0.9 } })
  map.addLayer({ id: 'p360-net-l', type: 'line', source: 'p360-net', paint: { 'line-color': ['get', 'color'], 'line-width': 1.4, 'line-opacity': 0.55 } })
  map.addLayer({ id: 'p360-net-pulse', type: 'line', source: 'p360-net', paint: { 'line-color': ['get', 'color'], 'line-width': 2.6, 'line-dasharray': [0, 4, 3] } })
  map.addLayer({ id: 'p360-radar-links-l', type: 'line', source: 'p360-radar-links', paint: { 'line-color': ['get', 'color'], 'line-width': 2, 'line-dasharray': [1, 1.5] } })
  map.addLayer({ id: 'p360-radar-links-p', type: 'circle', source: 'p360-radar-links', filter: ['==', '$type', 'Point'],
    paint: { 'circle-radius': ['match', ['get', 'k'], 'centro', 7, 'cruce', 6, 4], 'circle-color': ['coalesce', ['get', 'color'], cssVar('--p360-accent')], 'circle-stroke-color': cssVar('--void'), 'circle-stroke-width': 1.5 } })
  map.addLayer({ id: 'p360-radar-links-t', type: 'symbol', source: 'p360-radar-links', filter: ['all', ['==', '$type', 'Point'], ['has', 'name']], layout: { 'text-field': ['get', 'name'], 'text-font': textFont(),
    'text-size': 11, 'text-offset': [0, 1.1], 'text-anchor': 'top', 'symbol-placement': 'point', 'text-optional': true },
    paint: { 'text-color': cssVar('--ink'), 'text-halo-color': cssVar('--void'), 'text-halo-width': 1.5 } })
  map.addLayer({ id: 'p360-evac-l', type: 'line', source: 'p360-evac', layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': ['get', 'color'], 'line-width': 5, 'line-opacity': 0.9 } })
  map.addLayer({ id: 'p360-evac-flow', type: 'line', source: 'p360-evac', paint: { 'line-color': cssVar('--ink'), 'line-width': 2, 'line-dasharray': [0, 4, 3] } })
  map.addLayer({ id: 'p360-sight-l', type: 'line', source: 'p360-sight', paint: { 'line-color': ['match', ['get', 'vis'], 1, cssVar('--ok'), cssVar('--danger')], 'line-width': 4 } })
  map.addLayer({ id: 'p360-pts-c', type: 'circle', source: 'p360-pts', paint: {
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, ['match', ['get', 'big'], 1, 5, 2.4], 10, ['match', ['get', 'big'], 1, 8, 4.5], 15, 8],
    'circle-color': ['get', 'color'], 'circle-stroke-width': 1, 'circle-stroke-color': cssVar('--inst-ring'), 'circle-opacity': 0.92 } })
  map.addLayer({ id: 'p360-comp-c', type: 'circle', source: 'p360-comp', paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 11, 3, 16, 7],
    'circle-color': ['case', ['==', ['get', 'nat'], 1], cssVar('--p360-partido'), ['==', ['get', 'comex'], 1], cssVar('--p360-empresa'), cssVar('--ink-soft')], 'circle-stroke-width': 1, 'circle-stroke-color': cssVar('--inst-ring') } })
  map.addLayer({ id: 'p360-pts-t', type: 'symbol', source: 'p360-pts', minzoom: 11, layout: { 'text-field': ['get', 'name'], 'text-font': textFont(),
    'text-size': 11, 'text-offset': [0, 1.1], 'text-anchor': 'top', 'text-optional': true, 'text-max-width': 10 },
  paint: { 'text-color': cssVar('--ink'), 'text-halo-color': cssVar('--void'), 'text-halo-width': 1.4 } })
  for (const id of ['p360-pts-c', 'p360-comp-c', 'p360-dep-c']) {
    map.on('mouseenter', id, () => (map.getCanvas().style.cursor = 'pointer'))
    map.on('mouseleave', id, () => (map.getCanvas().style.cursor = ''))
  }
  map.on('click', 'p360-pts-c', (e) => { if (st.on && !st.tool) showFeature(e.features[0].properties) })
  map.on('click', 'p360-dep-c', (e) => { if (st.on && !st.tool) showObras(e.features[0].properties) })
  map.on('click', 'p360-comp-c', (e) => { if (st.on && !st.tool) showCompany(e.features[0].properties.ruc) })
  map.on('dblclick', (e) => onMapDblClick(e))
  map.on('moveend', () => { if (st.on && st.comp.on) { clearTimeout(st.comp.timer); st.comp.timer = setTimeout(loadCompanies, 350) } })
}
function setData(src, features) { map.getSource(src)?.setData(fc(features)) }

async function refreshPoints() {
  const feats = []
  const dep = []
  for (const id of st.active) {
    const d = await layerRows(id)
    const color = colorOf(id)
    if (id === 'conflictos') for (const c of d.items) feats.push({ type: 'Feature', geometry: { type: 'Point', coordinates: [c.lon, c.lat] }, properties: { layer: id, name: c.n, color, big: 1, json: JSON.stringify(c) } })
    else if (id === 'proyectos_mineros') for (const c of d.items) feats.push({ type: 'Feature', geometry: { type: 'Point', coordinates: [c.lon, c.lat] }, properties: { layer: id, name: c.n, color, big: 1, json: JSON.stringify(c) } })
    else if (id === 'obras_paralizadas') for (const c of d.items) dep.push({ type: 'Feature', geometry: { type: 'Point', coordinates: [c.lon, c.lat] }, properties: { ...c, v: c.obras } })
    else for (const r of d) feats.push({ type: 'Feature', geometry: { type: 'Point', coordinates: [r.lon, r.lat] }, properties: { layer: id, name: r.name, ubigeo: r.ubigeo, detail: r.detail, osm: r.osm, color, big: ['aeropuertos', 'penales', 'universidades', 'partidos', 'energia'].includes(id) ? 1 : 0 } })
  }
  setData('p360-pts', feats)
  setData('p360-dep', dep)
}

// overlays oficiales (ráster por tesela a través del servidor)
function setOverlay(id, on) {
  const o = st.api.overlays.find((x) => x.id === id)
  const lid = `p360-ov-${id}`
  if (on) {
    if (!map.getSource(lid)) map.addSource(lid, { type: 'raster', tiles: [location.origin + o.tiles], tileSize: 256, minzoom: Math.max(0, o.minzoom - 1), maxzoom: o.maxzoom })
    if (!map.getLayer(lid)) map.addLayer({ id: lid, type: 'raster', source: lid, paint: { 'raster-opacity': st.opacity[id] ?? o.opacity, 'raster-fade-duration': reduced() ? 0 : 250 } }, 'p360-mask')
    st.overlays.add(id)
    if (map.getZoom() < o.minzoom) toast(`«${o.title}» se ve desde el nivel ${o.minzoom}: acerca el mapa`)
  } else {
    if (map.getLayer(lid)) map.removeLayer(lid)
    st.overlays.delete(id)
  }
}

// ── animación (flujo de trenes, redes, evacuación, barrido de radar) ─────────
const DASH = [[0, 4, 3], [0.5, 4, 2.5], [1, 4, 2], [1.5, 4, 1.5], [2, 4, 1], [2.5, 4, 0.5], [3, 4, 0], [0, 0.5, 3, 3.5], [0, 1, 3, 3], [0, 1.5, 3, 2.5], [0, 2, 3, 2], [0, 2.5, 3, 1.5], [0, 3, 3, 1], [0, 3.5, 3, 0.5]]
function animate(t) {
  if (!st.on) return
  if (!reduced() && t - st.dash > 70) {
    st.dash = t
    const d = DASH[Math.floor(t / 70) % DASH.length]
    for (const id of ['p360-lines-flow', 'p360-net-pulse', 'p360-evac-flow']) if (map.getLayer(id)) map.setPaintProperty(id, 'line-dasharray', d)
    if (st.radarCenter) drawSweep(t)
  }
  st.anim = requestAnimationFrame(animate)
}

// ── panel ─────────────────────────────────────────────────────────────────────
export async function renderPeru360() {
  st.on = true
  const body = document.getElementById('panel-body')
  body.innerHTML = '<p class="note">Cargando Perú 360…</p>'
  await meta()
  ensureLayers()
  body.innerHTML = `<section class="p360" id="p360">
    <header class="p360-head"><h2>Perú 360 <small>mapa operativo nacional</small></h2>
      <p class="note">Elige una pestaña. Todas las cifras indican su naturaleza; los puntos OSM son ubicación aproximada.</p></header>
    <nav class="p360-tabs" role="tablist" aria-label="Herramientas de Perú 360">${TABS.map(([k, t]) => `<button type="button" role="tab" data-tab="${k}" aria-selected="${k === st.tab}">${t}</button>`).join('')}</nav>
    <div class="p360-body" id="p360-body"></div></section>`
  st.root = body.querySelector('#p360')
  st.root.querySelector('.p360-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-tab]'); if (b) setTab(b.dataset.tab) })
  st.root.addEventListener('click', onClick)
  st.root.addEventListener('change', onChange)
  st.root.addEventListener('input', onInput)
  cancelAnimationFrame(st.anim)
  st.anim = requestAnimationFrame(animate)
  setTab(st.tab)
}
export function hidePeru360() {
  st.on = false
  cancelAnimationFrame(st.anim)
  st.tool = null
  st.radarCenter = null
  for (const s of ['p360-pts', 'p360-lines', 'p360-future', 'p360-net', 'p360-mask', 'p360-dist', 'p360-radar', 'p360-radar-links', 'p360-zone', 'p360-evac', 'p360-impact', 'p360-comp', 'p360-sight', 'p360-dep', 'p360-sel', 'p360-sub']) setData(s, [])
  for (const id of [...st.overlays]) setOverlay(id, false)
  setBuildings(false)
  st.active.clear()
}

function setTab(t) {
  st.tab = t
  st.tool = { radar: 'radar', evacuar: 'evac', distrito: 'dist', d3: null }[t] || null
  for (const b of st.root.querySelectorAll('[data-tab]')) b.setAttribute('aria-selected', String(b.dataset.tab === t))
  const box = st.root.querySelector('#p360-body')
  box.innerHTML = ({ capas: tabCapas, oficial: tabOficial, distrito: tabDistrito, radar: tabRadar, redes: tabRedes, evacuar: tabEvacuar,
    trenes: tabTrenes, empresas: tabEmpresas, d3: tab3d, exportar: tabExportar })[t]()
  if (t === 'trenes') drawTrains()
  if (t === 'empresas') { st.comp.on = true; loadCompanies() }
}

function groupBy(items, key) { const m = new Map(); for (const it of items) { const k = key(it); if (!m.has(k)) m.set(k, []); m.get(k).push(it) } return m }

function tabCapas() {
  const caps = Object.entries(st.meta.capas).filter(([id]) => id !== 'colegios')
  const groups = groupBy(caps, ([, v]) => v.g)
  return `<p class="note">${kindBadge('vivo_tercero', 'OSM')} ${esc(st.meta.fuente)} · archivo del ${esc(st.meta.archivo_fecha)} · ${esc(st.meta.licencia)}.</p>
    ${[...groups].map(([g, list]) => `<fieldset class="p360-group"><legend><span class="p360-sw" style="--c:${cssVar(GROUP_COLOR[g] || '--accent')}"></span>${esc(g)}</legend>
      ${list.map(([id, v]) => `<label class="p360-row"><input type="checkbox" data-layer="${id}" ${st.active.has(id) ? 'checked' : ''}>
        <span class="p360-sw" style="--c:${colorOf(id)}"></span><span>${esc(v.t)}</span><b>${fmt(v.n)}</b>
        <button type="button" class="p360-mini" data-list="${id}" title="Ver el listado">≡</button></label>`).join('')}</fieldset>`).join('')}
    <fieldset class="p360-group"><legend>Oficiales en puntos</legend>
      ${Object.entries(OFFICIAL_POINTS).map(([id, v]) => `<label class="p360-row"><input type="checkbox" data-layer="${id}" ${st.active.has(id) ? 'checked' : ''}>
        <span class="p360-sw" style="--c:${cssVar(v.color)}"></span><span>${esc(v.t)}</span>${kindBadge('oficial', 'oficial')}</label>`).join('')}</fieldset>
    <div class="p360-list" id="p360-list"></div>`
}

function tabOficial() {
  const groups = groupBy(st.api.overlays || [], (o) => o.group)
  if (!groups.size) return '<p class="note">El servidor no ofrece capas oficiales en este momento.</p>'
  return `<p class="note">Imágenes servidas en vivo por las entidades (con copia de 7 días en el servidor). Se ven desde el nivel indicado.</p>
    ${[...groups].map(([g, list]) => `<fieldset class="p360-group"><legend>${esc(g)}</legend>${list.map((o) => `<div class="p360-ov">
      <label class="p360-row"><input type="checkbox" data-ov="${o.id}" ${st.overlays.has(o.id) ? 'checked' : ''}><span>${esc(o.title)}</span>
      <small>z${o.minzoom}+</small></label>
      <input type="range" min="0.1" max="1" step="0.05" value="${st.opacity[o.id] ?? o.opacity}" data-ovop="${o.id}" aria-label="Opacidad de ${esc(o.title)}"></div>`).join('')}</fieldset>`).join('')}
    <p class="note">${kindBadge('oficial', 'oficial')} INGEMMET · MINAM · ${kindBadge('vivo_tercero', 'tercero')} GFW/UMD · ${kindBadge('estimacion', 'estimación')} SoilGrids (modelo global, no reemplaza estudio de suelos).</p>`
}

// ── distrito: delimitación y brechas ───────────────────────────────────────────
function tabDistrito() {
  setTimeout(fillPicker, 0)
  return `<p class="note">Elige el <b>nivel</b> y haz clic en el mapa, o escoge en las listas. Se colorea solo el territorio elegido
    (y, si quieres, cada una de sus provincias o distritos con un color distinto) y se arma su ficha.</p>
    <div class="p360-seg" role="group" aria-label="Nivel a seleccionar">${Object.entries(LEVEL_LABEL).map(([lv, l]) =>
      `<button type="button" class="btn ${st.level === lv ? '' : 'btn-ghost'}" data-act="lv" data-lv="${lv}" aria-pressed="${st.level === lv}">${l}</button>`).join('')}</div>
    <div class="p360-tpick" id="p360-tpick"><p class="loading">Cargando límites</p></div>
    <label class="p360-row"><input type="checkbox" data-subcolor ${st.subColor ? 'checked' : ''}><span>Colorear sus subdivisiones con colores distintos</span></label>
    <div id="p360-dist">${st.terr ? terrHtml(st.terr) : st.dist ? distHtml(st.dist) : ''}</div>`
}
const byName = (a, b) => a.properties.n.localeCompare(b.properties.n, 'es')
async function fillPicker() {
  const box = st.root?.querySelector('#p360-tpick')
  if (!box) return
  const [dep, prov, dist] = await Promise.all(['departamento', 'provincia', 'distrito'].map(geoLevel))
  const sel = st.terr?.u || st.dist?.u || ''
  const d2 = sel.slice(0, 2), p4 = sel.length >= 4 ? sel.slice(0, 4) : ''
  const opts = (list, cur) => list.map((f) => `<option value="${f.properties.u}" ${f.properties.u === cur ? 'selected' : ''}>${esc(f.properties.n)}</option>`).join('')
  box.innerHTML = `<label class="field"><span>Departamento</span><select data-tsel="departamento"><option value="">—</option>${opts([...dep.features].sort(byName), d2)}</select></label>
    <label class="field"><span>Provincia</span><select data-tsel="provincia" ${d2 ? '' : 'disabled'}><option value="">—</option>${d2 ? opts(prov.features.filter((f) => f.properties.u.startsWith(d2)).sort(byName), p4) : ''}</select></label>
    <label class="field"><span>Distrito</span><select data-tsel="distrito" ${p4 ? '' : 'disabled'}><option value="">—</option>${p4 ? opts(dist.features.filter((f) => f.properties.u.startsWith(p4)).sort(byName), sel.length === 6 ? sel : '') : ''}</select></label>`
}
async function selectAt(lngLat) {
  const g = await geoLevel(st.level)
  const f = g.features.find((x) => inGeom([lngLat.lng, lngLat.lat], x.geometry))
  if (!f) return toast(`Ese punto no cae en un ${st.level} del Perú`)
  return selectTerritory(st.level, f)
}
async function selectByUbigeo(lv, u) {
  const f = (await geoLevel(lv)).features.find((x) => x.properties.u === u)
  if (f) return selectTerritory(lv, f)
}
async function selectTerritory(lv, f) {
  if (lv === 'distrito') { st.terr = null; setData('p360-sub', []); await selectDistrict(null, f); paintSel(f, null); fillPicker(); return }
  st.dist = null
  const u = f.properties.u
  const childLv = CHILD[lv]
  const kids = (await geoLevel(childLv)).features.filter((x) => x.properties.u.startsWith(u)).sort(byName)
  const [counts, crime, kidCrime, emp] = await Promise.all([getJSON(BASE + 'distritos.json').then((d) => (st.countsAll = d)), crimeAt(lv), crimeAt(childLv), empDistrito()])
  // suma ascendente de distritos (nunca se reparte hacia abajo)
  const c = {}
  for (const [k, v] of Object.entries(counts)) if (k.startsWith(u)) for (const [id, n] of Object.entries(v)) c[id] = (c[id] || 0) + n
  let empTot = null
  if (emp?.distritos) { empTot = { total: 0, comex: 0, rubros: {} }; for (const [k, v] of Object.entries(emp.distritos)) if (k.startsWith(u)) { empTot.total += v.total; empTot.comex += v.comex; for (const [r, n] of Object.entries(v.rubros)) empTot.rubros[r] = (empTot.rubros[r] || 0) + n } }
  const conf = (await layerRows('conflictos')).items.filter((x) => (x.ubigeo || '').startsWith(u))
  st.terr = { lv, f, u, c, crime: crime.rows[u], period: crime.period, kids: kids.map((k, i) => ({ u: k.properties.u, n: k.properties.n, ci: i, cr: kidCrime.rows[k.properties.u] })), emp: empTot, conf }
  paintSel(f, kids)
  const b = bbox(f.geometry)
  map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 50, duration: reduced() ? 0 : 900, pitch: 0 })
  const box = st.root?.querySelector('#p360-dist')
  if (box) box.innerHTML = terrHtml(st.terr)
  fillPicker()
}
function paintSel(f, kids) {
  setData('p360-dist', [f])
  setData('p360-mask', [maskFeature(f.geometry)])
  const sub = kids && st.subColor
  setData('p360-sel', sub ? [] : [f])
  setData('p360-sub', sub ? kids.map((k, i) => ({ ...k, properties: { ...k.properties, ci: i } })) : [])
}
function terrHtml(t) {
  const p = t.f.properties
  const cr = t.crime
  const rows = Object.entries(st.meta.capas).filter(([id]) => t.c[id]).sort((a, b) => t.c[b[0]] - t.c[a[0]])
  const childL = LEVEL_LABEL[CHILD[t.lv]]
  return `<article class="p360-card"><h3>${esc(p.n)} <small>${LEVEL_LABEL[t.lv]}${t.lv === 'provincia' ? ` · ${esc(p.d || '')}` : ''} · UBIGEO ${esc(t.u)}</small></h3>
    <div class="p360-kpis">
      <div><span class="label">Población</span><b>${cr?.population ? fmt(cr.population) : '—'}</b>${kindBadge('estimacion', 'proyección')}</div>
      <div><span class="label">Denuncias ${esc(t.period || '')}</span><b>${cr?.count != null ? fmt(cr.count) : '—'}</b>${kindBadge('oficial', 'SIDPOL')}</div>
      <div><span class="label">Tasa x 100 mil</span><b>${cr?.rate != null ? fmt(cr.rate, 0) : '—'}</b>${kindBadge('calculado', 'calc.')}</div>
      <div><span class="label">Empresas activas</span><b>${t.emp ? fmt(t.emp.total) : '—'}</b>${kindBadge('oficial', 'SUNAT')}</div>
    </div>
    <h4>${childL === 'Provincia' ? 'Provincias' : 'Distritos'} (${t.kids.length}) · clic para entrar</h4>
    <ul class="p360-kids">${t.kids.map((k) => `<li><button type="button" data-act="tgo" data-lv="${CHILD[t.lv]}" data-u="${k.u}">
      <span class="p360-sw" style="--c:var(${SUB_COLORS[k.ci % SUB_COLORS.length]})"></span><span>${esc(k.n)}</span>
      <small>${k.cr?.count != null ? `${fmt(k.cr.count)} den.` : ''}</small></button></li>`).join('')}</ul>
    <h4>Inventario ${kindBadge('vivo_tercero', 'OSM')} <small>suma de sus distritos</small></h4>
    <table class="p360-table"><tbody>${rows.map(([id, v]) => `<tr><td>${esc(v.t)}</td><td>${fmt(t.c[id])}</td></tr>`).join('') || '<tr><td colspan="2">Sin elementos cartografiados</td></tr>'}</tbody></table>
    ${t.emp ? `<h4>Empresas por rubro ${kindBadge('oficial', 'SUNAT')}</h4><table class="p360-table"><tbody>${Object.entries(t.emp.rubros).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([r, n]) => `<tr><td>${esc(r)}</td><td>${fmt(n)}</td></tr>`).join('')}
      <tr><td>Con comercio exterior</td><td>${fmt(t.emp.comex)}</td></tr></tbody></table>` : ''}
    ${t.conf.length ? `<h4>Conflictos sociales ${kindBadge('oficial', 'Defensoría')} (${t.conf.length})</h4><ul class="p360-gaps">${t.conf.slice(0, 12).map((c) => `<li><b>${esc(c.n)}</b> · ${esc(c.tipo)} · ${esc(c.fase)}</li>`).join('')}</ul>` : ''}
    <div class="p360-actions"><button class="btn" type="button" data-act="terr-csv">Exportar CSV</button>
      <button class="btn btn-ghost" type="button" data-act="dist-clear">Quitar selección</button></div></article>`
}
const BRECHAS = [['policia', 'comisaría'], ['hospitales', 'establecimiento de salud'], ['bomberos', 'compañía de bomberos'], ['colegios', 'colegio'],
  ['municipios', 'municipalidad'], ['refugios', 'punto de reunión ante sismos']]
async function selectDistrict(lngLat, feat = null) {
  const g = await distGeo()
  const f = feat || g.features.find((x) => inGeom([lngLat.lng, lngLat.lat], x.geometry))
  if (!f) return toast('Ese punto no cae en un distrito del Perú')
  const [counts, crime, emp] = await Promise.all([getJSON(BASE + 'distritos.json').then((d) => (st.countsAll = d)), crimeByDistrict(), empDistrito()])
  const u = f.properties.u
  const c = counts[u] || {}
  const center = centroid(f.geometry)
  const nearest = {}
  for (const [id] of BRECHAS) {
    if (id === 'colegios' || c[id]) continue
    const rows = await layerRows(id)
    let best = null
    for (const r of rows) { const d = km(center, [r.lon, r.lat]); if (!best || d < best.d) best = { d, r } }
    nearest[id] = best
  }
  const conf = (await layerRows('conflictos')).items.filter((x) => x.ubigeo === u)
  st.dist = { f, u, c, crime: crime.rows[u], period: crime.period, emp: emp?.distritos?.[u], nearest, conf, center }
  setData('p360-dist', [f])
  setData('p360-mask', [maskFeature(f.geometry)])
  const b = bbox(f.geometry)
  map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 60, duration: reduced() ? 0 : 900, pitch: 40 })
  const box = st.root?.querySelector('#p360-dist')
  if (box) box.innerHTML = distHtml(st.dist)
  const extra = (await localDistrictHtml(u)) + (await ruc10Html(f.properties))
  if (extra && st.dist?.u === u) { st.dist.local = extra; const b2 = st.root?.querySelector('#p360-dist .p360-actions'); b2?.insertAdjacentHTML('beforebegin', extra) }
}
function distHtml(d) {
  const p = d.f.properties
  const gaps = BRECHAS.filter(([id]) => !d.c[id])
  const cr = d.crime
  const rows = Object.entries(st.meta.capas).filter(([id]) => d.c[id]).sort((a, b) => d.c[b[0]] - d.c[a[0]])
  return `<article class="p360-card"><h3>${esc(p.n)} <small>${esc(p.p || '')} · ${esc(p.d || '')} · UBIGEO ${esc(d.u)}</small></h3>
    <div class="p360-kpis">
      <div><span class="label">Población</span><b>${cr?.population ? fmt(cr.population) : '—'}</b>${kindBadge('estimacion', 'proyección')}</div>
      <div><span class="label">Denuncias ${esc(d.period || '')}</span><b>${cr?.count != null ? fmt(cr.count) : '—'}</b>${kindBadge('oficial', 'SIDPOL')}</div>
      <div><span class="label">Tasa x 100 mil</span><b>${cr?.rate != null ? fmt(cr.rate, 0) : '—'}</b>${kindBadge('calculado', 'calc.')}</div>
      <div><span class="label">Empresas activas</span><b>${d.emp ? fmt(d.emp.total) : '—'}</b>${kindBadge('oficial', 'SUNAT')}</div>
    </div>
    <h4>Brechas de servicio ${kindBadge('calculado', 'calculado')}</h4>
    ${gaps.length ? `<ul class="p360-gaps">${gaps.map(([id, t]) => {
    const n = d.nearest[id]
    return `<li><b>Sin ${esc(t)} registrado</b>${n ? ` · el más cercano: <a href="#" data-fly="${n.r.lon},${n.r.lat}">${esc(n.r.name || t)}</a> a ${fmt(n.d, 1)} km en línea recta` : ''}</li>`
  }).join('')}</ul><p class="note">Cierre de brechas: priorizar lo que falta según distancia y población. «Sin registro» puede ser falta de cartografía OSM: validar en campo.</p>`
    : '<p class="note">Tiene registrados todos los servicios básicos revisados.</p>'}
    <h4>Inventario en el distrito ${kindBadge('vivo_tercero', 'OSM')}</h4>
    <table class="p360-table"><tbody>${rows.map(([id, v]) => `<tr><td>${esc(v.t)}</td><td>${fmt(d.c[id])}</td></tr>`).join('') || '<tr><td colspan="2">Sin elementos cartografiados</td></tr>'}</tbody></table>
    ${d.emp ? `<h4>Empresas por rubro ${kindBadge('oficial', 'SUNAT')}</h4><table class="p360-table"><tbody>${Object.entries(d.emp.rubros).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([r, n]) => `<tr><td>${esc(r)}</td><td>${fmt(n)}</td></tr>`).join('')}
      <tr><td>Con comercio exterior</td><td>${fmt(d.emp.comex)}</td></tr></tbody></table>` : ''}
    ${d.conf.length ? `<h4>Conflictos sociales ${kindBadge('oficial', 'Defensoría')}</h4><ul class="p360-gaps">${d.conf.map((c) => `<li><b>${esc(c.n)}</b> · ${esc(c.tipo)} · ${esc(c.fase)}</li>`).join('')}</ul>` : ''}
    ${d.local || ''}
    <div class="p360-actions"><button class="btn" type="button" data-act="dist-csv">Exportar CSV del distrito</button>
      <button class="btn btn-ghost" type="button" data-act="dist-clear">Quitar delimitación</button></div></article>`
}
async function empDistrito() {
  if (st.empDist === false) return null
  if (!st.empDist) st.empDist = await getJSON(BASE + 'empresas_distrito.json').catch(() => false)
  return st.empDist || null
}

// ── proximidad de calle (solo instalación local: OSM derivado + agregados del padrón) ──
async function streetAt(lngLat) {
  const box = st.root.querySelector('#p360-street-out')
  if (box) box.innerHTML = '<p class="loading">Analizando la calle</p>'
  const d = await getJSON(`/api/v1/local/street?lat=${lngLat.lat.toFixed(6)}&lon=${lngLat.lng.toFixed(6)}&r=250`).catch((e) => ({ error: e.message }))
  if (!box) return
  if (d.error || !d.available) { box.innerHTML = `<p class="note">${esc(d.error || 'Sin datos de calles en esta instalación.')}</p>`; return }
  box.innerHTML = streetHtml(d)
  const feats = [{ type: 'Feature', geometry: { type: 'Point', coordinates: [d.lon, d.lat] }, properties: { k: 'centro', name: 'Punto', color: cssVar('--p360-accent') } }]
  for (const v of d.vias.slice(0, 4)) feats.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: [[d.lon, d.lat], v.punto] }, properties: { k: 'via', name: `${v.nombre} · ${fmt(v.m, 0)} m`, color: cssVar('--p360-sub-4') } })
  if (d.cruce) feats.push({ type: 'Feature', geometry: { type: 'Point', coordinates: d.cruce.punto }, properties: { k: 'cruce', name: `Cruce con ${d.cruce.con}`, color: cssVar('--p360-sub-2') } })
  for (const h of d.casas.slice(0, 6)) feats.push({ type: 'Feature', geometry: { type: 'Point', coordinates: h.punto }, properties: { k: 'casa', name: `N.° ${h.numero}`, color: cssVar('--p360-sub-8') } })
  setData('p360-radar-links', feats)
  map.easeTo({ center: [d.lon, d.lat], zoom: Math.max(map.getZoom(), 17), duration: reduced() ? 0 : 600 })
}
export function streetHtml(d) {
  const f = d.frente, c = d.calle_padron, ml = d.manzana_lote
  return `<article class="p360-card"><h3>${f ? `${esc(f.calle)} ${esc(f.numero)}` : esc(d.vias[0]?.nombre || 'Sin vía cercana')}
      <small>${f ? esc(f.metodo) : ''}${d.postal ? ` · código postal ${esc(d.postal)}` : ''}</small></h3>
    <table class="p360-table"><tbody>
      ${d.vias.map((v) => `<tr><td>${esc(v.nombre)} <small>${esc(v.clase)}</small></td><td>${fmt(v.m, 0)} m</td></tr>`).join('')}
      ${d.cruce ? `<tr><td>Cruce más cercano: con ${esc(d.cruce.con)}</td><td>${fmt(d.cruce.m, 0)} m</td></tr>` : ''}
      ${ml ? `<tr><td>Manzana ${esc(ml.manzana)} · lote ${esc(ml.lote)} ${ml.sector ? `· ${esc(ml.sector)}` : ''}</td><td>${fmt(ml.m, 0)} m</td></tr>` : ''}
    </tbody></table>
    ${d.casas.length ? `<h4>Puertas numeradas cerca ${kindBadge('vivo_tercero', 'OSM')}</h4><p class="note">${d.casas.map((h) => `${esc(h.calle)} ${esc(String(h.numero))} (${fmt(h.m, 0)} m)`).join(' · ')}</p>` : ''}
    ${c ? `<h4>Calle en el padrón local ${kindBadge('calculado', 'agregado')}</h4><p class="note">${esc(c.nombre)}: ${esc(String(c.registros))} registros en ${esc(String(c.direcciones))} direcciones${c.numeracion ? `, numeración ${c.numeracion[0]}–${c.numeracion[1]}` : ''}. ${esc(c.nota)}</p>` : ''}
    <p class="note">${esc(d.fuente)} · solo en esta PC.</p></article>`
}
async function ruc10Html(p) {
  if (!st.local) return ''
  const d = await getJSON(`/api/v1/local/people/ruc10?dep=${encodeURIComponent(p.d || '')}&prov=${encodeURIComponent(p.p || '')}&dist=${encodeURIComponent(p.n || '')}&limit=60`).catch(() => null)
  if (!d) return ''
  const tot = Object.values(d.por_estado).reduce((a, b) => a + b, 0)
  return `<h4>RUC 10 · personas naturales con negocio ${kindBadge('oficial', 'SUNAT')} <small>solo en esta PC</small></h4>
    <p class="note">${fmt(tot)} con distrito asignado (${Object.entries(d.por_estado).slice(0, 4).map(([k, v]) => `${esc(k)}: ${fmt(v)}`).join(' · ')}). ${esc(d.nota)}</p>
    ${d.activos.length ? `<table class="p360-table"><tbody>${d.activos.slice(0, 25).map((r) => `<tr><td>${esc(r.nombre_comercial || r.nombre)}<small> · ${esc(r.actividad || r.rubro || 'sin rubro')}</small><br><small>${esc(r.direccion_fiscal || '')}</small></td><td>${esc(r.ruc)}</td></tr>`).join('')}</tbody></table>` : ''}`
}
async function localDistrictHtml(u) {
  if (!st.local) return ''
  const d = await getJSON(`/api/v1/local/people/district?ubigeo=${u}`).catch(() => null)
  if (!d?.found) return ''
  const pyr = Object.entries(d.piramide_provincia.por_decada_nacimiento).filter(([k]) => +k.slice(0, 4) >= 1930)
  const mx = Math.max(1, ...pyr.map(([, v]) => Math.max(v.hombres, v.mujeres)))
  return `<h4>Padrón local ${kindBadge('calculado', 'agregado')} <small>solo en esta PC</small></h4>
    <div class="p360-kpis"><div><span class="label">Registros con domicilio aquí</span><b>${typeof d.registros === 'number' ? fmt(d.registros) : esc(String(d.registros))}</b></div>
      <div><span class="label">Calles</span><b>${fmt(d.calles)}</b></div><div><span class="label">Direcciones</span><b>${typeof d.direcciones === 'number' ? fmt(d.direcciones) : esc(String(d.direcciones))}</b></div></div>
    <p class="note">Calles con más registros: ${d.calles_top.slice(0, 6).map((c) => `${esc(c.nombre)} (${esc(String(c.registros))})`).join(' · ')}</p>
    <h4>Nacimientos por década · provincia ${esc(d.piramide_provincia.provincia)}</h4>
    <table class="p360-table p360-pyr"><tbody>${pyr.map(([k, v]) => `<tr><td>${esc(k)}</td><td><span class="p360-bar m" style="--w:${(v.hombres / mx * 100).toFixed(1)}%"></span>${fmt(v.hombres)}</td><td><span class="p360-bar f" style="--w:${(v.mujeres / mx * 100).toFixed(1)}%"></span>${fmt(v.mujeres)}</td></tr>`).join('')}</tbody></table>
    <p class="note">${esc(d.nota)} La pirámide es de la provincia: el agregado no baja a distrito y no se reparte.</p>`
}

// ── radar de entidades cercanas y selección de zonas ──────────────────────────
function tabRadar() {
  const cats = Object.entries(st.meta.capas).filter(([id]) => id !== 'colegios')
  return `<p class="note"><b>Clic en el mapa</b>: radar con anillos y la entidad más cercana de cada tipo marcado (distancia y rumbo).
    <b>Zona</b>: dibuja un polígono (clic por vértice, doble clic para cerrar) y obtén el inventario de lo que queda dentro.</p>
    <div class="p360-seg" role="group" aria-label="Herramienta"><button type="button" class="btn ${st.tool === 'radar' ? '' : 'btn-ghost'}" data-act="tool-radar">◎ Radar</button>
      <button type="button" class="btn ${st.tool === 'zone' ? '' : 'btn-ghost'}" data-act="tool-zone">⬠ Zona</button>
      ${st.local ? `<button type="button" class="btn ${st.tool === 'street' ? '' : 'btn-ghost'}" data-act="tool-street" title="Calle, cruce, número de puerta, manzana, lote y código postal">▦ Calle</button>` : ''}
      <button type="button" class="btn btn-ghost" data-act="radar-clear">Limpiar</button></div>
    <div id="p360-street-out"></div>
    <label class="field"><span>Radio máximo (km)</span><input type="number" id="p360-rmax" min="1" max="200" value="${st.rmax || 10}"></label>
    <fieldset class="p360-group"><legend>Tipos a buscar</legend><div class="p360-chips">${cats.map(([id, v]) => `<label class="p360-chip"><input type="checkbox" data-rcat="${id}" ${(st.rcats || new Set(['policia', 'hospitales', 'bomberos', 'justicia', 'gobierno', 'municipios', 'penales', 'universidades'])).has(id) ? 'checked' : ''}><span style="--c:${colorOf(id)}">${esc(v.t.split(' (')[0])}</span></label>`).join('')}</div></fieldset>
    <div id="p360-radar-out"></div>`
}
function rcats() { if (!st.rcats) st.rcats = new Set(['policia', 'hospitales', 'bomberos', 'justicia', 'gobierno', 'municipios', 'penales', 'universidades']); return st.rcats }
async function radarAt(lngLat) {
  const c = [lngLat.lng, lngLat.lat]
  const rmax = Number(st.root.querySelector('#p360-rmax')?.value) || 10
  st.rmax = rmax
  st.radarCenter = c
  const rings = [rmax / 4, rmax / 2, rmax].map((r) => circle(c, r, { k: 'ring' }))
  st.radarRings = rings
  setData('p360-radar', rings)
  const out = []
  const links = []
  for (const id of rcats()) {
    const rows = await layerRows(id)
    const near = rows.map((r) => ({ r, d: km(c, [r.lon, r.lat]) })).filter((x) => x.d <= rmax).sort((a, b) => a.d - b.d)
    if (near[0]) links.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: [c, [near[0].r.lon, near[0].r.lat]] }, properties: { color: colorOf(id) } })
    out.push({ id, n: near.length, top: near.slice(0, 3) })
  }
  setData('p360-radar-links', links)
  const box = st.root.querySelector('#p360-radar-out')
  box.innerHTML = `<h4>Radar · ${c[1].toFixed(5)}, ${c[0].toFixed(5)} · ${rmax} km ${kindBadge('calculado', 'calculado')}</h4>
    <table class="p360-table"><thead><tr><th>Tipo</th><th>En radio</th><th>Más cercana</th></tr></thead><tbody>${out.map((o) => `<tr>
      <td><span class="p360-sw" style="--c:${colorOf(o.id)}"></span>${esc(st.meta.capas[o.id].t.split(' (')[0])}</td><td>${o.n}</td>
      <td>${o.top.map((x) => `<a href="#" data-fly="${x.r.lon},${x.r.lat}">${esc(x.r.name || 'sin nombre')}</a> ${fmt(x.d, 2)} km ${bearing(c, [x.r.lon, x.r.lat])}`).join('<br>') || '—'}</td></tr>`).join('')}</tbody></table>
    <p class="note">Distancias en línea recta (geodésicas). Ubicaciones OpenStreetMap aproximadas: no es jurisdicción oficial.</p>`
}
function drawSweep(t) {
  const c = st.radarCenter
  const a = (t / 1600) % (Math.PI * 2)
  const r = st.rmax || 10
  const ring = [c]
  for (let i = 0; i <= 14; i++) { const ang = a - (i / 14) * 0.7; ring.push([c[0] + (r / (111.32 * Math.cos(c[1] * Math.PI / 180))) * Math.cos(ang), c[1] + (r / 110.574) * Math.sin(ang)]) }
  ring.push(c)
  setData('p360-radar', [...(st.radarRings || []), { type: 'Feature', properties: { k: 'sweep' }, geometry: { type: 'Polygon', coordinates: [ring] } }])
}
async function zoneSummary(poly) {
  const g = { type: 'Polygon', coordinates: [[...poly, poly[0]]] }
  const box = st.root.querySelector('#p360-radar-out')
  const rows = []
  for (const id of rcats()) {
    const inside = (await layerRows(id)).filter((r) => inGeom([r.lon, r.lat], g))
    rows.push({ id, inside })
  }
  st.zoneRows = rows
  const areaKm = Math.abs(ringArea([...poly, poly[0]]))
  box.innerHTML = `<h4>Zona seleccionada · ${fmt(areaKm, 2)} km² ${kindBadge('calculado', 'calculado')}</h4>
    <table class="p360-table"><tbody>${rows.map((o) => `<tr><td><span class="p360-sw" style="--c:${colorOf(o.id)}"></span>${esc(st.meta.capas[o.id].t.split(' (')[0])}</td><td>${o.inside.length}</td></tr>`).join('')}</tbody></table>
    <div class="p360-actions"><button class="btn" type="button" data-act="zone-csv">Exportar CSV de la zona</button></div>`
}

// ── redes ─────────────────────────────────────────────────────────────────────
function tabRedes() {
  return `<p class="note">Une cada entidad con sus vecinas más cercanas para ver cómo se reparte la red en el territorio
    (universidades, comisarías, penales, hospitales…). Es una red geométrica por cercanía, no un convenio ni un enlace real.</p>
    <label class="field"><span>Red de</span><select id="p360-netcat">${NETWORK_CATS.map((id) => `<option value="${id}" ${st.net?.id === id ? 'selected' : ''}>${esc(st.meta.capas[id]?.t || id)}</option>`).join('')}</select></label>
    <label class="field"><span>Modo</span><select id="p360-netmode"><option value="mst">Árbol mínimo (columna vertebral)</option><option value="knn">Vecinas más cercanas (k = 2)</option></select></label>
    <div class="p360-actions"><button class="btn" type="button" data-act="net-draw">Dibujar red</button><button class="btn btn-ghost" type="button" data-act="net-clear">Quitar</button></div>
    <div id="p360-net-out">${st.net ? netHtml() : ''}</div>`
}
async function drawNetwork() {
  const id = st.root.querySelector('#p360-netcat').value
  const mode = st.root.querySelector('#p360-netmode').value
  const rows = (await layerRows(id)).filter((r) => r.name)
  const pts = rows.map((r) => [r.lon, r.lat])
  const edges = mode === 'mst' ? mst(pts) : knnLinks(pts, 2)
  const color = colorOf(id)
  setData('p360-net', edges.map(([a, b]) => ({ type: 'Feature', geometry: { type: 'LineString', coordinates: [pts[a], pts[b]] }, properties: { color } })))
  st.active.add(id)
  await refreshPoints()
  const total = edges.reduce((s, [a, b]) => s + km(pts[a], pts[b]), 0)
  st.net = { id, rows, edges: edges.length, total, mode }
  st.root.querySelector('#p360-net-out').innerHTML = netHtml()
}
function netHtml() {
  const n = st.net
  const byDep = groupBy(n.rows, (r) => (r.ubigeo || '').slice(0, 2))
  const depName = (u) => st.depNames?.[u] || u
  return `<p class="note">${fmt(n.rows.length)} nodos con nombre · ${fmt(n.edges)} enlaces · ${fmt(n.total, 0)} km de red ${kindBadge('calculado', 'calculado')}</p>
    <div class="p360-scroll">${[...byDep].sort((a, b) => b[1].length - a[1].length).map(([u, list]) => `<details><summary>${esc(depName(u))} <b>${list.length}</b></summary>
      <ul>${list.slice(0, 200).map((r) => `<li><a href="#" data-fly="${r.lon},${r.lat}">${esc(r.name)}</a></li>`).join('')}</ul></details>`).join('')}</div>`
}

// ── evacuación y zona de impacto ───────────────────────────────────────────────
function tabEvacuar() {
  return `<p class="note"><b>Clic en el mapa</b> para el punto de partida. Se buscan los 3 destinos seguros más cercanos (puntos de reunión,
    hospitales, parques y colegios no se usan como refugio) y se trazan rutas a pie por calles (OSRM).</p>
    <label class="field"><span>Destinos</span><select id="p360-evdest"><option value="refugios,parques">Puntos de reunión y parques</option><option value="hospitales">Hospitales y clínicas</option><option value="bomberos,policia">Bomberos y comisarías</option></select></label>
    <label class="field"><span>Perfil</span><select id="p360-evprof"><option value="foot">A pie</option><option value="car">Vehículo</option></select></label>
    <label class="field"><span>Zona de impacto (radio en km)</span><input type="number" id="p360-imp" min="0" max="50" step="0.1" value="${st.imp ?? 1}"></label>
    <div id="p360-evac-out"></div>`
}
async function evacuateFrom(lngLat) {
  const c = [lngLat.lng, lngLat.lat]
  const dests = st.root.querySelector('#p360-evdest').value.split(',')
  const prof = st.root.querySelector('#p360-evprof').value
  const imp = Number(st.root.querySelector('#p360-imp').value) || 0
  st.imp = imp
  const box = st.root.querySelector('#p360-evac-out')
  box.innerHTML = '<p class="note">Calculando rutas…</p>'
  let cands = []
  for (const id of dests) cands.push(...(await layerRows(id)).map((r) => ({ r, id, d: km(c, [r.lon, r.lat]) })))
  cands = cands.filter((x) => x.d > (imp || 0.05)).sort((a, b) => a.d - b.d).slice(0, 3)
  if (!cands.length) { box.innerHTML = '<p class="note">No hay destinos cartografiados cerca de ese punto.</p>'; return }
  const colors = ['--ok', '--info', '--warn'].map(cssVar)
  const routes = await Promise.all(cands.map((x) => getJSON(`/api/v1/intel/peru360/route?a=${c[0].toFixed(6)},${c[1].toFixed(6)}&b=${x.r.lon},${x.r.lat}&profile=${prof}`).catch(() => null)))
  setData('p360-evac', routes.map((r, i) => r && { type: 'Feature', geometry: { type: 'LineString', coordinates: r.coords }, properties: { color: colors[i] } }).filter(Boolean))
  let exposed = []
  if (imp > 0) {
    setData('p360-impact', [circle(c, imp, {})])
    for (const id of ['hospitales', 'policia', 'bomberos', 'universidades', 'huacas', 'museos', 'gobierno', 'municipios', 'penales', 'represas', 'minas']) {
      const n = (await layerRows(id)).filter((r) => km(c, [r.lon, r.lat]) <= imp).length
      if (n) exposed.push([id, n])
    }
  } else setData('p360-impact', [])
  box.innerHTML = `<h4>Rutas de evacuación ${kindBadge('calculado', 'calculado')}</h4><ol class="p360-routes">${cands.map((x, i) => {
    const r = routes[i]
    return `<li style="--c:${colors[i]}"><a href="#" data-fly="${x.r.lon},${x.r.lat}">${esc(x.r.name || st.meta.capas[x.id].t)}</a>
      ${r ? `· ${fmt(r.km, 2)} km · ${fmt(r.min, 0)} min ${r.kind === 'estimacion' ? kindBadge('estimacion', 'línea recta') : ''}` : '· sin ruta'}</li>`
  }).join('')}</ol>
    ${imp > 0 ? `<h4>Expuestos en la zona de impacto (${fmt(imp, 1)} km)</h4><table class="p360-table"><tbody>${exposed.map(([id, n]) => `<tr><td>${esc(st.meta.capas[id].t)}</td><td>${n}</td></tr>`).join('') || '<tr><td>Ninguno cartografiado</td></tr>'}</tbody></table>` : ''}
    <p class="note">Tiempos de OSRM sin congestión ni pánico; el radio de impacto es un escenario elegido por ti, no un peligro modelado.
    Valida con los planes de evacuación oficiales de INDECI y la municipalidad.</p>`
}

// ── trenes: red actual y corredores futuros simulados ────────────────────────
function tabTrenes() {
  const t = st.trains
  return `<label class="p360-row"><input type="checkbox" data-tr="current" ${t.current ? 'checked' : ''}><span class="p360-sw" style="--c:${cssVar('--p360-rail')}"></span>
      <span>Ferrocarriles, metro de Lima y represas (OSM)</span></label>
    <label class="p360-row"><input type="checkbox" data-tr="future" ${t.future ? 'checked' : ''}><span class="p360-sw" style="--c:${cssVar('--p360-future')}"></span>
      <span>Corredores futuros simulados: aeropuertos ↔ red actual</span></label>
    <label class="field"><span>Costo supuesto (millones US$ por km) · ejemplo editable</span><input type="number" id="p360-railcost" min="1" max="200" value="${t.cost}"></label>
    <div id="p360-tr-out"></div>
    <p class="note">La simulación une los aeropuertos con código IATA mediante un árbol de expansión mínima y los conecta a la estación
    existente más cercana. Es un <b>escenario geométrico</b> ${kindBadge('proyeccion', 'proyección')}: no considera relieve, expropiaciones ni
    demanda. Referencias oficiales en cartera (sin trazo publicado en datos abiertos): Tren Lima–Ica, Tren Lima–Chosica y Líneas 3 y 4 del Metro.</p>`
}
async function drawTrains() {
  const lines = await railLines()
  setData('p360-lines', st.trains.current ? lines.map((l) => ({ type: 'Feature', geometry: { type: 'LineString', coordinates: l.c }, properties: { k: l.k, n: l.n, o: l.o } })) : [])
  const out = st.root?.querySelector('#p360-tr-out')
  const kms = {}
  for (const l of lines) { let s = 0; for (let i = 1; i < l.c.length; i++) s += km(l.c[i - 1], l.c[i]); kms[l.k] = (kms[l.k] || 0) + s }
  let fut = ''
  if (st.trains.future) {
    const air = await layerRows('aeropuertos')
    const est = await layerRows('estaciones')
    const nodes = airportNodes(air)
    const corr = futureCorridors(nodes, est)
    setData('p360-future', corr.edges.map((e) => ({ type: 'Feature', geometry: { type: 'LineString', coordinates: [e.a, e.b] }, properties: {} })))
    st.active.add('aeropuertos')
    await refreshPoints()
    fut = `<h4>Corredores simulados ${kindBadge('proyeccion', 'proyección')}</h4><p>${corr.edges.length} tramos · ${fmt(corr.km, 0)} km en línea recta ·
      costo ilustrativo ≈ US$ ${fmt(corr.km * st.trains.cost / 1000, 1)} mil millones (${st.trains.cost} M/km, supuesto).</p>
      <ul class="p360-gaps">${nodes.slice(0, 40).map((n) => `<li><a href="#" data-fly="${n.lon},${n.lat}">${esc(n.name)}</a> ${esc(n.iata)}</li>`).join('')}</ul>`
  } else setData('p360-future', [])
  if (out) out.innerHTML = `<table class="p360-table"><tbody>${Object.entries(kms).map(([k, v]) => `<tr><td>${esc(k)}</td><td>${fmt(v, 0)} km</td></tr>`).join('')}</tbody></table>${fut}`
}

// ── empresas ──────────────────────────────────────────────────────────────────
function tabEmpresas() {
  const s = st.api.companies || {}
  const nat = st.comp.naturalAllowed
  return `<p class="note">${s.available ? `Origen: base ${esc(s.origin)}. ` : 'Base de empresas no disponible en este servidor. '}Contribuyentes activos
    geolocalizados por su domicilio fiscal (padrón SUNAT). ${nat ? 'En esta PC: RUC 20 y RUC 10 (elige abajo).' : 'En línea solo personas jurídicas (RUC 20).'}
    Nunca teléfonos, correos ni representantes. Acerca el mapa (nivel 12+) para cargar.</p>
    ${nat ? `<label class="p360-row"><span>Tipo</span><select id="p360-ctipo">
      ${[['juridica', 'RUC 20 · personas jurídicas'], ['natural', 'RUC 10 · personas naturales con negocio'], ['todas', 'Ambos']].map(([v, l]) => `<option value="${v}"${(st.comp.tipo || 'juridica') === v ? ' selected' : ''}>${l}</option>`).join('')}</select></label>
      <p class="note">Los <b>RUC 10</b> se ubican con el geocodificador local (solo en esta PC) sobre calles y números de OSM.
      Precisión: <b>puerta</b> exacta · <b>interpolada</b> entre números · <b>lote</b> · <b>calle</b> (punto de la vía, sin número) · <b>sector</b>. ${kindBadge('calculado', 'calculado')}</p>` : ''}
    <label class="p360-row"><input type="checkbox" id="p360-comex"><span>Solo con comercio exterior (importa/exporta)</span></label>
    <div id="p360-comp-out"></div><div id="p360-comp-card"></div>`
}
async function loadCompanies() {
  if (!st.comp.on || st.tab !== 'empresas') return
  const out = st.root.querySelector('#p360-comp-out')
  if (map.getZoom() < 12) { setData('p360-comp', []); if (out) out.innerHTML = '<p class="note">Acerca el mapa para ver empresas.</p>'; return }
  const b = map.getBounds()
  const comex = st.root.querySelector('#p360-comex')?.checked ? '&comex=1' : ''
  const tipo = `&tipo=${st.comp.tipo || 'juridica'}`
  const d = await getJSON(`/api/v1/intel/companies?bbox=${b.getWest().toFixed(4)},${b.getSouth().toFixed(4)},${b.getEast().toFixed(4)},${b.getNorth().toFixed(4)}${comex}${tipo}`).catch(() => null)
  if (!d?.available) { if (out) out.innerHTML = '<p class="note">Sin base de empresas en este servidor.</p>'; return }
  if (d.natural_allowed && !st.comp.naturalAllowed) { st.comp.naturalAllowed = true; if (st.tab === 'empresas') { setTab('empresas'); return } }
  st.comp.items = d.items
  setData('p360-comp', d.items.map((e) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [e.longitud, e.latitud] }, properties: { ruc: e.ruc, comex: e.comercio_exterior ? 1 : 0, nat: e.tipo === 'natural' ? 1 : 0, name: e.razon_social } })))
  const rub = groupBy(d.items, (e) => e.rubro_normalizado || 'Sin rubro')
  const nNat = d.items.filter((e) => e.tipo === 'natural')
  const prec = groupBy(nNat, (e) => e.precision || '—')
  const geo = d.natural_geo
  const natNote = d.tipo !== 'juridica'
    ? (geo?.available
      ? `<p class="note">${fmt(nNat.length)} RUC 10 en la vista · ${[...prec].map(([k, l]) => `${esc(k)} ${l.length}`).join(' · ')}. Geocodificado ${esc((geo.generado || '').slice(0, 10))}.</p>`
      : `<p class="note">${esc(geo?.note || 'RUC 10 sin geocodificar.')}</p>`)
    : ''
  if (out) out.innerHTML = `<p class="note">${fmt(d.items.length)} contribuyentes en la vista${d.truncated ? ' (tope alcanzado: acerca más)' : ''} ${kindBadge('oficial', 'SUNAT')}</p>${natNote}
    <table class="p360-table"><tbody>${[...rub].sort((a, b) => b[1].length - a[1].length).slice(0, 10).map(([r, l]) => `<tr><td>${esc(r)}</td><td>${l.length}</td></tr>`).join('')}</tbody></table>`
}
async function showCompany(ruc) {
  setPanelTab('empresas')
  const card = st.root.querySelector('#p360-comp-card')
  card.innerHTML = '<p class="note">Cargando ficha…</p>'
  const e = await getJSON(`/api/v1/intel/companies/${ruc}`).catch((err) => ({ error: err.message }))
  if (e.error) { card.innerHTML = `<p class="note">${esc(e.error)}</p>`; return }
  card.innerHTML = `<article class="p360-card"><h3>${esc(e.razon_social)} <small>RUC ${esc(e.ruc)}</small></h3>
    <dl class="p360-dl"><dt>Nombre comercial</dt><dd>${esc(e.nombre_comercial || '—')}</dd>
      <dt>Rubro</dt><dd>${esc(e.rubro_normalizado || '—')}</dd><dt>Actividad CIIU</dt><dd>${esc(e.ciiu_codigo || '')} ${esc(e.ciiu_descripcion || '—')}</dd>
      <dt>Comercio exterior</dt><dd>${esc(e.comercio_exterior || 'No registra')}</dd><dt>Trabajadores</dt><dd>${e.num_trabajadores ? fmt(e.num_trabajadores) : '—'}</dd>
      <dt>Domicilio fiscal</dt><dd>${esc(e.direccion_fiscal || '—')}</dd>
      ${e.geo !== undefined ? `<dt>Ubicación en el mapa</dt><dd>${e.geo ? `${esc(e.geo.precision)} · ${esc(e.geo.via || '')} ${kindBadge('calculado', 'OSM')}` : 'No se pudo ubicar su dirección'}</dd>` : ''}<dt>Condición</dt><dd>${esc(e.condicion_domicilio || '—')}</dd>
      <dt>Contratos con el Estado</dt><dd>${e.num_contratos ? `${fmt(e.num_contratos)} · S/ ${fmt(e.monto_contratado, 0)}` : '—'}</dd>
      <dt>Productos / servicios</dt><dd>${esc(e.productos_servicios || '—')}</dd><dt>Web declarada</dt><dd>${esc(e.sitio_web || '—')}</dd></dl>
    <div class="p360-actions"><button class="btn" type="button" data-web="${esc(e.ruc)}">Contrastar con su web</button>
      <a class="btn btn-ghost" href="${esc(e.enlaces.buscar_web)}" target="_blank" rel="noopener">Buscar en internet</a>
      <a class="btn btn-ghost" href="${esc(e.enlaces.oece)}" target="_blank" rel="noopener">Contratos OECE</a></div><div id="p360-web"></div></article>`
}
async function webContrast(ruc) {
  const box = st.root.querySelector('#p360-web')
  box.innerHTML = '<p class="note">Leyendo la portada pública…</p>'
  const r = await getJSON(`/api/v1/intel/companies/${ruc}/web`).catch((e) => ({ veredicto: 'error', nota: e.message }))
  const label = { coincide: 'La web coincide con el rubro declarado', parcial: 'Coincidencia parcial', no_coincide: 'La web no coincide con el rubro', sin_web: 'Sin web declarada', no_responde: 'La web no respondió', error: 'Error' }[r.veredicto] || r.veredicto
  box.innerHTML = `<h4>${esc(label)} ${kindBadge('calculado', 'calculado')}</h4>${r.titulo ? `<p><b>${esc(r.titulo)}</b></p>` : ''}${r.descripcion ? `<p class="note">${esc(r.descripcion)}</p>` : ''}
    ${r.coincidencias ? `<p class="note">Palabras en común: ${esc(r.coincidencias.join(', ') || 'ninguna')} · menciona a la empresa: ${r.menciona_empresa ? 'sí' : 'no'} · RUC en la web: ${r.ruc_en_web ? 'sí' : 'no'}</p>` : ''}
    <p class="note">${esc(r.nota || '')}</p>`
}

// ── 3D: edificios y línea de visión ───────────────────────────────────────────
function tab3d() {
  const styles = [['neon', 'Neón por altura'], ['arcoiris', 'Arcoíris (cada edificio un color)'], ['sobrio', 'Sobrio azul']]
  return `<label class="p360-row"><input type="checkbox" data-bld ${st.bld ? 'checked' : ''}><span>Edificios 3D extruidos de todo el Perú (desde nivel 14)</span></label>
    <label class="field"><span>Estilo</span><select data-bldstyle>${styles.map(([v, l]) => `<option value="${v}" ${st.bldStyle === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
    <div class="p360-actions"><button class="btn btn-ghost" type="button" data-act="bld-grow">▲ Hacerlos crecer</button>
      <button class="btn btn-ghost" type="button" data-act="bld-orbit">⟳ Vuelo en órbita</button></div>
    <p class="note">${kindBadge('vivo_tercero', 'VIDA')} Huellas Google Open Buildings V3 + Microsoft + OSM. Altura <b>estimada</b> en pisos de 3 m según el área de la huella
    (no medida). Se cargan solo las teselas que miras y quedan en caché.</p>
    <h4>Línea de visión sobre el relieve</h4>
    <p class="note">Activa la herramienta y marca observador y objetivo: verde = visible, rojo = bloqueado por el terreno (DEM, 1,7 m de altura de ojo;
    no considera edificios).</p>
    <div class="p360-actions"><button class="btn ${st.tool === 'sight' ? '' : 'btn-ghost'}" type="button" data-act="tool-sight">⌖ Línea de visión</button>
      <button class="btn btn-ghost" type="button" data-act="sight-clear">Limpiar</button></div><div id="p360-sight-out"></div>`
}
const BLD_AREA = ['coalesce', ['get', 'area_in_meters'], ['get', 'area'], 80]
// pisos estimados de 3 m: ≈ 1 piso por cada 6 m de lado de la huella (100 m² → 2 pisos, 2 500 m² → 9), tope de 30 pisos
const BLD_H = ['*', 3, ['min', 30, ['max', 1, ['ceil', ['/', ['sqrt', BLD_AREA], 6]]]]]
function bldColor() {
  if (st.bldStyle === 'sobrio') return ['interpolate', ['linear'], BLD_H, 3, cssVar('--p360-bld-low'), 18, cssVar('--p360-bld-mid'), 45, cssVar('--p360-bld-high')]
  if (st.bldStyle === 'arcoiris') return ['match', ['%', ['floor', BLD_AREA], SUB_COLORS.length], ...SUB_COLORS.flatMap((c, i) => [i, cssVar(c)]), cssVar('--p360-accent')]
  return ['interpolate', ['linear'], BLD_H, 3, cssVar('--p360-neon-1'), 9, cssVar('--p360-neon-2'), 15, cssVar('--p360-neon-3'), 27, cssVar('--p360-neon-4'), 45, cssVar('--p360-neon-5')]
}
let growRaf = 0
/** Los edificios brotan desde el suelo (1,4 s, desaceleración); con movimiento reducido aparecen a su altura. */
function growBuildings() {
  cancelAnimationFrame(growRaf)
  if (!map.getLayer('p360-bld-x')) return
  const set = (k) => map.setPaintProperty('p360-bld-x', 'fill-extrusion-height', ['*', k, BLD_H])
  if (reduced()) return set(1)
  const t0 = performance.now()
  const tick = (now) => { const x = Math.min(1, (now - t0) / 1400); set(1 - (1 - x) ** 3); if (x < 1) growRaf = requestAnimationFrame(tick) }
  growRaf = requestAnimationFrame(tick)
}
let orbitRaf = 0
function orbit(on) {
  cancelAnimationFrame(orbitRaf)
  st.orbit = on
  if (!on || reduced()) return
  const tick = () => { if (!st.orbit) return; map.setBearing(map.getBearing() + 0.15); orbitRaf = requestAnimationFrame(tick) }
  map.once('mousedown', () => orbit(false))
  orbitRaf = requestAnimationFrame(tick)
}
function setBuildings(on) {
  st.bld = on
  if (on) {
    if (!map.getSource('p360-bld')) map.addSource('p360-bld', { type: 'vector', tiles: [location.origin + '/api/v1/intel/buildings/{z}/{x}/{y}.pbf'], minzoom: 14, maxzoom: 15 })
    if (!map.getLayer('p360-bld-x')) {
      map.addLayer({ id: 'p360-bld-x', type: 'fill-extrusion', source: 'p360-bld', 'source-layer': 'PER', minzoom: 14,
        paint: { 'fill-extrusion-color': bldColor(), 'fill-extrusion-height': ['*', 0, BLD_H], 'fill-extrusion-opacity': 0.92, 'fill-extrusion-vertical-gradient': true } })
      map.setLight({ anchor: 'viewport', position: [1.3, 210, 35], intensity: 0.45, color: '#ffffff' })
    }
    if (map.getZoom() < 14) toast('Acerca a nivel 14 o más para ver los edificios 3D')
    if (map.getPitch() < 30) map.easeTo({ pitch: 60, bearing: map.getBearing() || -20, duration: reduced() ? 0 : 700 })
    growBuildings()
  } else {
    cancelAnimationFrame(growRaf)
    orbit(false)
    if (map.getLayer('p360-bld-x')) map.removeLayer('p360-bld-x')
  }
}
async function sightClick(lngLat) {
  st.sight.push([lngLat.lng, lngLat.lat])
  if (st.sight.length < 2) return toast('Ahora marca el objetivo')
  const [a, b] = st.sight.slice(-2)
  st.sight = []
  const res = lineOfSight(map, a, b, 1.7)
  const box = st.root.querySelector('#p360-sight-out')
  if (!res) { box.innerHTML = '<p class="note">Activa «3D» (relieve) en la barra del mapa y vuelve a intentar.</p>'; return }
  setData('p360-sight', res.segments)
  box.innerHTML = `<p>${res.visible ? '<b>Visible</b>' : `<b>Bloqueado</b> a ${fmt(res.blockKm, 2)} km del observador`} · distancia ${fmt(res.km, 2)} km ·
    altitudes ${fmt(res.hA, 0)} → ${fmt(res.hB, 0)} m ${kindBadge('calculado', 'calculado')}</p>`
}

// ── exportación ───────────────────────────────────────────────────────────────
function tabExportar() {
  return `<p class="note">Descarga en CSV (UTF‑8, separador coma; abre en Excel). Cada archivo incluye columnas de fuente y naturaleza.</p>
    <div class="p360-actions p360-col">
      <button class="btn" type="button" data-act="csv-national">Todo el Perú por distrito (1 874 filas)</button>
      <button class="btn btn-ghost" type="button" data-act="csv-active">Capas activas (puntos con nombre, ubigeo y detalle)</button>
      <button class="btn btn-ghost" type="button" data-act="csv-obras">Obras paralizadas por departamento (CGR)</button>
      <button class="btn btn-ghost" type="button" data-act="csv-conflictos">Conflictos sociales (Defensoría)</button>
      <button class="btn btn-ghost" type="button" data-act="csv-mineros">Proyectos mineros (MINEM)</button></div>`
}
function download(name, rows) {
  const csv = '﻿' + rows.map((r) => r.map((v) => { const s = v == null ? '' : String(v); return /[",\n;]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s }).join(',')).join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 4000)
}
async function csvNational() {
  toast('Preparando el CSV nacional…')
  const [g, counts, crime, emp] = await Promise.all([distGeo(), getJSON(BASE + 'distritos.json'), crimeByDistrict(), empDistrito()])
  const conf = (await layerRows('conflictos')).items
  const confBy = {}
  for (const c of conf) confBy[c.ubigeo] = (confBy[c.ubigeo] || 0) + 1
  const layers = Object.keys(st.meta.capas)
  const head = ['ubigeo', 'departamento', 'provincia', 'distrito', 'poblacion_proyectada', `denuncias_${crime.period || ''}`, 'tasa_100mil',
    ...layers.map((l) => `n_${l}`), 'empresas_activas', 'empresas_comex', 'conflictos_oct2026', 'brechas_basicas',
    'fuente', 'naturaleza']
  const rows = [head]
  for (const f of g.features) {
    const u = f.properties.u
    const c = counts[u] || {}
    const cr = crime.rows[u] || {}
    const e = emp?.distritos?.[u]
    const gaps = BRECHAS.filter(([id]) => !c[id]).map(([, t]) => t).join(' | ')
    rows.push([u, f.properties.d, f.properties.p, f.properties.n, cr.population, cr.count, cr.rate != null ? Math.round(cr.rate) : '',
      ...layers.map((l) => c[l] || 0), e?.total ?? '', e?.comex ?? '', confBy[u] || 0, gaps,
      'INEI (límites, población) · MININTER-SIDPOL · OSM Geofabrik · SUNAT · Defensoría', 'conteos calculados por punto-en-polígono; cifras oficiales sin repartir'])
  }
  download('peru360_distritos.csv', rows)
}
async function csvActive() {
  const rows = [['capa', 'nombre', 'lon', 'lat', 'ubigeo', 'detalle', 'osm_id', 'fuente', 'naturaleza']]
  for (const id of st.active) {
    if (OFFICIAL_POINTS[id]) continue
    for (const r of await layerRows(id)) rows.push([id, r.name, r.lon, r.lat, r.ubigeo, r.detail, r.osm, 'OpenStreetMap (ODbL)', 'en vivo de tercero'])
  }
  if (rows.length < 2) return toast('Activa al menos una capa en «Capas»')
  download('peru360_capas.csv', rows)
}

// ── fichas ────────────────────────────────────────────────────────────────────
function setPanelTab(t) { if (st.tab !== t) setTab(t) }
function showFeature(p) {
  if (p.layer === 'conflictos' || p.layer === 'proyectos_mineros') return showOfficial(p.layer, JSON.parse(p.json))
  const box = st.root.querySelector('#p360-list') || st.root.querySelector('#p360-body')
  const v = st.meta.capas[p.layer]
  const osm = p.osm ? `https://www.openstreetmap.org/${{ n: 'node', w: 'way', r: 'relation' }[p.osm[0]]}/${p.osm.slice(1)}` : null
  box.insertAdjacentHTML('afterbegin', `<article class="p360-card"><h3>${esc(p.name || 'Sin nombre en OSM')} <small>${esc(v?.t || p.layer)}</small></h3>
    <p class="note">${esc(p.detail || '')}</p><p class="note">UBIGEO ${esc(p.ubigeo || '—')} ${kindBadge('vivo_tercero', 'OSM')} ${osm ? `<a href="${osm}" target="_blank" rel="noopener">ver en OSM</a>` : ''}</p></article>`)
}
function showOfficial(layer, c) {
  const box = st.root.querySelector('#p360-list') || st.root.querySelector('#p360-body')
  const html = layer === 'conflictos'
    ? `<h3>${esc(c.n)} <small>${esc(c.dep)} · ${esc(c.codigo)}</small></h3><dl class="p360-dl"><dt>Tipo</dt><dd>${esc(c.tipo)}</dd><dt>Ubicación</dt><dd>${esc(c.ubicacion)}</dd>
       <dt>Fase</dt><dd>${esc(c.fase)}</dd><dt>Competencia</dt><dd>${esc(c.competencia)}</dd><dt>Ingreso</dt><dd>${esc(c.ingreso)}</dd></dl><p class="note">${esc(c.caso)}</p>
       <p class="note">${kindBadge('oficial', 'Defensoría')} RCS N.° 272 · punto en el centroide del ${esc(c.nivel)}</p>`
    : `<h3>${esc(c.n)} <small>${esc(c.tipo)} · ${esc(c.estado)}</small></h3><dl class="p360-dl"><dt>Elementos</dt><dd>${esc(c.elementos || '—')}</dd>
       <dt>Categoría</dt><dd>${esc(c.categoria || '—')}</dd><dt>Altitud</dt><dd>${c.altitud ? fmt(c.altitud) + ' m' : '—'}</dd><dt>Cartera</dt><dd>${esc(c.cartera || '—')}</dd>
       <dt>Inversión (MUS$)</dt><dd>${Object.entries(c.inversion_musd || {}).map(([y, v]) => `${y}: ${fmt(v)}`).join(' · ') || '—'}</dd></dl><p class="note">${esc(c.comentario)}</p>
       <p class="note">${kindBadge('oficial', 'MINEM/INGEMMET')} ${c.ficha ? `<a href="${esc(c.ficha)}" target="_blank" rel="noopener">ficha GEOCATMIN</a>` : ''}</p>`
  box.insertAdjacentHTML('afterbegin', `<article class="p360-card">${html}</article>`)
}
function showObras(p) {
  const box = st.root.querySelector('#p360-list') || st.root.querySelector('#p360-body')
  box.insertAdjacentHTML('afterbegin', `<article class="p360-card"><h3>${esc(p.departamento)} <small>obras públicas paralizadas</small></h3>
    <div class="p360-kpis"><div><span class="label">Obras</span><b>${fmt(p.obras)}</b></div><div><span class="label">Costo actualizado</span><b>S/ ${fmt(p.costo_actualizado_soles / 1e6, 0)} M</b></div>
    <div><span class="label">Saldo por ejecutar</span><b>S/ ${fmt(p.saldo_por_ejecutar_soles / 1e6, 0)} M</b></div></div>
    <p class="note">${kindBadge('oficial', 'CGR')} Corte 31/12/2025 · nivel departamental (no se reparte a provincias ni distritos).</p></article>`)
}
async function showList(id) {
  const rows = (await layerRows(id)).filter((r) => r.name).sort((a, b) => a.name.localeCompare(b.name, 'es'))
  const box = st.root.querySelector('#p360-list')
  box.innerHTML = `<h4>${esc(st.meta.capas[id].t)} · ${fmt(rows.length)} con nombre</h4><input type="search" class="p360-filter" data-filter="${id}" placeholder="Filtrar por nombre…" aria-label="Filtrar listado">
    <ul class="p360-scroll" id="p360-ul">${listItems(rows)}</ul>`
  st.listRows = rows
}
const listItems = (rows) => rows.slice(0, 400).map((r) => `<li><a href="#" data-fly="${r.lon},${r.lat}">${esc(r.name)}</a> <small>${esc(r.ubigeo || '')}</small></li>`).join('')

// ── eventos ───────────────────────────────────────────────────────────────────
async function onClick(e) {
  const fly = e.target.closest('[data-fly]')
  if (fly) { e.preventDefault(); const [x, y] = fly.dataset.fly.split(',').map(Number); return flyTo(x, y, 15) }
  const list = e.target.closest('[data-list]')
  if (list) { e.preventDefault(); return showList(list.dataset.list) }
  const web = e.target.closest('[data-web]')
  if (web) return webContrast(web.dataset.web)
  const b = e.target.closest('[data-act]')
  const act = b?.dataset.act
  if (!act) return
  if (act === 'tool-radar') { st.tool = 'radar'; setTab('radar'); st.tool = 'radar' }
  if (act === 'tool-zone') { map.doubleClickZoom.disable(); st.tool = 'zone'; st.zone = []; st.zoneDone = false; setData('p360-zone', []); toast('Clic en cada vértice; doble clic para cerrar la zona'); setTab('radar'); st.tool = 'zone' }
  if (act === 'radar-clear') { st.radarCenter = null; st.zone = []; for (const s of ['p360-radar', 'p360-radar-links', 'p360-zone']) setData(s, []); st.root.querySelector('#p360-radar-out').innerHTML = '' }
  if (act === 'net-draw') return drawNetwork()
  if (act === 'net-clear') { st.net = null; setData('p360-net', []); st.root.querySelector('#p360-net-out').innerHTML = '' }
  if (act === 'dist-clear') { st.dist = null; st.terr = null; for (const s of ['p360-dist', 'p360-mask', 'p360-sel', 'p360-sub']) setData(s, []); st.root.querySelector('#p360-dist').innerHTML = ''; fillPicker() }
  if (act === 'lv') { st.level = b.dataset.lv; setTab('distrito'); toast(`Clic en el mapa para elegir un ${st.level}`) }
  if (act === 'tgo') return selectByUbigeo(b.dataset.lv, b.dataset.u)
  if (act === 'terr-csv' && st.terr) {
    const t = st.terr, n = t.f.properties.n
    const rows = [['ubigeo', 'territorio', 'nivel', 'indicador', 'valor', 'naturaleza']]
    for (const [id, v] of Object.entries(st.meta.capas)) rows.push([t.u, n, t.lv, v.t, t.c[id] || 0, 'calculado (OSM, suma de distritos)'])
    if (t.crime) rows.push([t.u, n, t.lv, `denuncias ${t.period}`, t.crime.count, 'oficial (SIDPOL)'], [t.u, n, t.lv, 'población proyectada', t.crime.population, 'estimación (INEI)'])
    if (t.emp) rows.push([t.u, n, t.lv, 'empresas activas', t.emp.total, 'oficial (SUNAT)'])
    for (const k of t.kids) rows.push([k.u, k.n, CHILD[t.lv], `denuncias ${t.period}`, k.cr?.count ?? '', 'oficial (SIDPOL)'])
    download(`peru360_${t.u}.csv`, rows)
  }
  if (act === 'dist-csv' && st.dist) {
    const d = st.dist
    const rows = [['ubigeo', 'distrito', 'indicador', 'valor', 'naturaleza']]
    for (const [id, v] of Object.entries(st.meta.capas)) rows.push([d.u, d.f.properties.n, v.t, d.c[id] || 0, 'calculado (OSM)'])
    if (d.crime) rows.push([d.u, d.f.properties.n, `denuncias ${d.period}`, d.crime.count, 'oficial (SIDPOL)'], [d.u, d.f.properties.n, 'población proyectada', d.crime.population, 'estimación (INEI)'])
    if (d.emp) rows.push([d.u, d.f.properties.n, 'empresas activas', d.emp.total, 'oficial (SUNAT)'], [d.u, d.f.properties.n, 'empresas con comercio exterior', d.emp.comex, 'oficial (SUNAT)'])
    for (const [id, t] of BRECHAS) if (!d.c[id]) rows.push([d.u, d.f.properties.n, `brecha: sin ${t}`, d.nearest[id] ? `más cercano a ${d.nearest[id].d.toFixed(1)} km` : 'sí', 'calculado'])
    download(`peru360_${d.u}.csv`, rows)
  }
  if (act === 'zone-csv' && st.zoneRows) {
    const rows = [['capa', 'nombre', 'lon', 'lat', 'ubigeo', 'detalle']]
    for (const o of st.zoneRows) for (const r of o.inside) rows.push([o.id, r.name, r.lon, r.lat, r.ubigeo, r.detail])
    download('peru360_zona.csv', rows)
  }
  if (act === 'bld-grow') { if (!st.bld) { setBuildings(true); setTab('d3') } else growBuildings() }
  if (act === 'bld-orbit') { if (!st.bld) { setBuildings(true); setTab('d3') } orbit(!st.orbit) }
  if (act === 'tool-street') { st.tool = 'street'; setTab('radar'); st.tool = 'street'; toast('Clic en el punto exacto: se describe la calle con detalle') }
  if (act === 'tool-sight') { st.tool = 'sight'; st.sight = []; toast('Marca el observador en el mapa'); if (!map.getTerrain()) document.getElementById('btn-3d')?.click() }
  if (act === 'sight-clear') { st.sight = []; setData('p360-sight', []) }
  if (act === 'csv-national') return csvNational()
  if (act === 'csv-active') return csvActive()
  if (act === 'csv-obras') { const d = await layerRows('obras_paralizadas'); download('cgr_obras_paralizadas_dic2025.csv', [['departamento', 'ubigeo', 'obras', 'costo_actualizado_soles', 'saldo_por_ejecutar_soles', 'fuente', 'corte'], ...d.items.map((r) => [r.departamento, r.ubigeo, r.obras, r.costo_actualizado_soles, r.saldo_por_ejecutar_soles, d.fuente, d.corte])]) }
  if (act === 'csv-conflictos') { const d = await layerRows('conflictos'); download('defensoria_conflictos_oct2026.csv', [['codigo', 'caso', 'departamento', 'tipo', 'ubicacion', 'ubigeo', 'fase', 'competencia', 'ingreso', 'lat_centroide', 'lon_centroide', 'nivel_punto'], ...d.items.map((c) => [c.codigo, c.n, c.dep, c.tipo, c.ubicacion, c.ubigeo, c.fase, c.competencia, c.ingreso, c.lat, c.lon, c.nivel])]) }
  if (act === 'csv-mineros') { const d = await layerRows('proyectos_mineros'); download('minem_cartera_minera.csv', [['unidad', 'tipo', 'estado', 'categoria', 'elementos', 'ubigeo', 'lat', 'lon', 'inversion_musd', 'ficha'], ...d.items.map((c) => [c.n, c.tipo, c.estado, c.categoria, c.elementos, c.ubigeo, c.lat, c.lon, JSON.stringify(c.inversion_musd), c.ficha])]) }
}
async function onChange(e) {
  const t = e.target
  if (t.dataset.layer) { t.checked ? st.active.add(t.dataset.layer) : st.active.delete(t.dataset.layer); await refreshPoints() }
  if (t.dataset.ov) setOverlay(t.dataset.ov, t.checked)
  if (t.dataset.rcat) t.checked ? rcats().add(t.dataset.rcat) : rcats().delete(t.dataset.rcat)
  if (t.dataset.tr) { st.trains[t.dataset.tr] = t.checked; drawTrains() }
  if (t.id === 'p360-railcost') { st.trains.cost = Number(t.value) || 25; drawTrains() }
  if (t.id === 'p360-comex') loadCompanies()
  if (t.id === 'p360-ctipo') { st.comp.tipo = t.value; loadCompanies() }
  if ('bld' in t.dataset) setBuildings(t.checked)
  if (t.dataset.bldstyle) { st.bldStyle = t.value; if (st.bld) { setBuildings(false); setBuildings(true) } }
  if (t.dataset.tsel) { if (t.value) selectByUbigeo(t.dataset.tsel, t.value); else if (t.dataset.tsel !== 'departamento') selectByUbigeo(t.dataset.tsel === 'distrito' ? 'provincia' : 'departamento', (st.terr?.u || st.dist?.u || '').slice(0, t.dataset.tsel === 'distrito' ? 4 : 2)) }
  if ('subcolor' in t.dataset) { st.subColor = t.checked; if (st.terr) paintSel(st.terr.f, (await geoLevel(CHILD[st.terr.lv])).features.filter((x) => x.properties.u.startsWith(st.terr.u)).sort(byName)) }
}
function onInput(e) {
  const t = e.target
  if (t.dataset.ovop) { st.opacity[t.dataset.ovop] = Number(t.value); const lid = `p360-ov-${t.dataset.ovop}`; if (map.getLayer(lid)) map.setPaintProperty(lid, 'raster-opacity', Number(t.value)) }
  if (t.dataset.filter && st.listRows) { const q = t.value.toLowerCase(); st.root.querySelector('#p360-ul').innerHTML = listItems(st.listRows.filter((r) => r.name.toLowerCase().includes(q))) }
}

/** Clic en el mapa mientras el modo está activo. Devuelve true si lo atendió. */
export function onMapClick(e) {
  if (!st.on) return false
  const hit = map.queryRenderedFeatures(e.point, { layers: ['p360-pts-c', 'p360-comp-c', 'p360-dep-c'].filter((l) => map.getLayer(l)) })
  if (st.tool === 'radar') { radarAt(e.lngLat); return true }
  if (st.tool === 'zone' && !st.zoneDone) {
    st.zone.push([e.lngLat.lng, e.lngLat.lat])
    setData('p360-zone', st.zone.length > 2 ? [{ type: 'Feature', geometry: { type: 'Polygon', coordinates: [[...st.zone, st.zone[0]]] }, properties: {} }]
      : [{ type: 'Feature', geometry: { type: 'LineString', coordinates: st.zone.length > 1 ? st.zone : [st.zone[0], st.zone[0]] }, properties: {} }])
    return true
  }
  if (st.tool === 'evac') { evacuateFrom(e.lngLat); return true }
  if (st.tool === 'sight') { sightClick(e.lngLat); return true }
  if (st.tool === 'street') { streetAt(e.lngLat); return true }
  if (hit.length) return true
  if (st.tool === 'dist' || st.tab === 'capas' || st.tab === 'oficial') { selectAt(e.lngLat); if (st.tab !== 'distrito') setTab('distrito'); return true }
  return true
}
export function onMapDblClick(e) {
  if (!st.on || st.tool !== 'zone' || st.zone.length < 3) return false
  e.preventDefault()
  setTimeout(() => map.doubleClickZoom.enable(), 300)
  st.zone = st.zone.filter((p, i, a) => !i || Math.abs(p[0] - a[i - 1][0]) + Math.abs(p[1] - a[i - 1][1]) > 1e-6)
  st.zoneDone = true
  st.tool = 'radar'
  zoneSummary(st.zone)
  return true
}
export const isPeru360On = () => st.on
export function setDepNames(list) { st.depNames = Object.fromEntries(list.filter((r) => r.nivel === 'departamento').map((r) => [r.ubigeo, r.nombre])) }

// ── geometría ─────────────────────────────────────────────────────────────────
function ringContains(pt, ring) {
  let inside = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i]; const [xj, yj] = ring[j]
    if ((yi > pt[1]) !== (yj > pt[1]) && pt[0] < (xj - xi) * (pt[1] - yi) / ((yj - yi) || 1e-12) + xi) inside = !inside
  }
  return inside
}
function inGeom(pt, g) {
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates
  return polys.some((p) => ringContains(pt, p[0]) && !p.slice(1).some((h) => ringContains(pt, h)))
}
function bbox(g) {
  const b = [180, 90, -180, -90]
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates
  for (const p of polys) for (const [x, y] of p[0]) { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y) }
  return b
}
function centroid(g) { const b = bbox(g); return [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2] }
function signed(ring) { let s = 0; for (let i = 1; i < ring.length; i++) s += (ring[i][0] - ring[i - 1][0]) * (ring[i][1] + ring[i - 1][1]); return s }
function maskFeature(g) {
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates
  const outer = [[-90, -25], [-90, 5], [-60, 5], [-60, -25], [-90, -25]]
  const holes = polys.map((p) => (signed(p[0]) > 0) === (signed(outer) > 0) ? [...p[0]].reverse() : p[0])
  return { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [outer, ...holes] } }
}
function circle(c, r, props) {
  const ring = []
  for (let i = 0; i <= 72; i++) { const a = (i / 72) * Math.PI * 2; ring.push([c[0] + (r / (111.32 * Math.cos(c[1] * Math.PI / 180))) * Math.cos(a), c[1] + (r / 110.574) * Math.sin(a)]) }
  return { type: 'Feature', properties: props, geometry: { type: 'Polygon', coordinates: [ring] } }
}
function ringArea(ring) {
  const lat0 = ring[0][1] * Math.PI / 180
  let s = 0
  for (let i = 1; i < ring.length; i++) s += (ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1])
  return s / 2 * 111.32 * 110.574 * Math.cos(lat0)
}
