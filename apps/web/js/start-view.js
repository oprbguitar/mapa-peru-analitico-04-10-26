// Vista de inicio: departamentos con colores territoriales (no codifican cifras) y su nombre,
// visible solo en «Mapa» mientras no haya una capa temática activa.
import { map } from './map.js'
import { cssVar, getJSON } from './util.js'

const N = 10
let ready = null

async function ensure() {
  if (ready) return ready
  ready = (async () => {
    const g = await getJSON('/geo/departamentos.geojson')
    g.features.forEach((f, i) => { f.properties.ci = i })
    if (!map.getSource('start-dep')) map.addSource('start-dep', { type: 'geojson', data: g })
    const colors = Array.from({ length: N }, (_, i) => [i, cssVar(`--p360-sub-${i + 1}`)]).flat()
    const font = map.getStyle().layers.find((l) => l.layout?.['text-font'])?.layout['text-font'] || ['Noto Sans Regular']
    map.addLayer({ id: 'start-dep-fill', type: 'fill', source: 'start-dep', layout: { visibility: 'none' },
      paint: { 'fill-color': ['match', ['%', ['get', 'ci'], N], ...colors, cssVar('--accent')], 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 4, 0.42, 8, 0.18] } })
    map.addLayer({ id: 'start-dep-line', type: 'line', source: 'start-dep', layout: { visibility: 'none' },
      paint: { 'line-color': cssVar('--ink'), 'line-width': 1, 'line-opacity': 0.55 } })
    map.addLayer({ id: 'start-dep-label', type: 'symbol', source: 'start-dep', maxzoom: 8, layout: { visibility: 'none', 'text-field': ['get', 'n'],
      'text-font': font, 'text-size': ['interpolate', ['linear'], ['zoom'], 4, 10, 7, 14], 'text-max-width': 7 },
      paint: { 'text-color': cssVar('--ink'), 'text-halo-color': cssVar('--void'), 'text-halo-width': 1.6 } })
  })().catch(() => { ready = null })
  return ready
}

export async function showStart(on) {
  if (on) await ensure()
  for (const id of ['start-dep-fill', 'start-dep-line', 'start-dep-label']) if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none')
}
