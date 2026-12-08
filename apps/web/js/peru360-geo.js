// Geometría de Perú 360: redes por cercanía (árbol mínimo / k vecinas), corredores ferroviarios simulados y línea de visión.
// Todo es cálculo local sobre coordenadas; nada se envía al servidor.

export const NETWORK_CATS = ['universidades', 'policia', 'penales', 'hospitales', 'bomberos', 'justicia', 'gobierno', 'municipios',
  'museos', 'huacas', 'aeropuertos', 'minas', 'represas', 'energia', 'partidos', 'institutos']

const R = 6371
export function hav(a, b) {
  const dLa = (b[1] - a[1]) * Math.PI / 180, dLo = (b[0] - a[0]) * Math.PI / 180
  const s = Math.sin(dLa / 2) ** 2 + Math.cos(a[1] * Math.PI / 180) * Math.cos(b[1] * Math.PI / 180) * Math.sin(dLo / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(s))
}

/** Árbol de expansión mínima (Prim, O(n²)); hasta ~3 000 nodos va bien en el navegador. */
export function mst(pts) {
  const n = pts.length
  if (n < 2) return []
  const inTree = new Uint8Array(n)
  const best = new Float64Array(n).fill(Infinity)
  const from = new Int32Array(n).fill(-1)
  best[0] = 0
  const edges = []
  for (let k = 0; k < n; k++) {
    let u = -1
    for (let i = 0; i < n; i++) if (!inTree[i] && (u < 0 || best[i] < best[u])) u = i
    inTree[u] = 1
    if (from[u] >= 0) edges.push([from[u], u])
    for (let v = 0; v < n; v++) {
      if (inTree[v]) continue
      const d = hav(pts[u], pts[v])
      if (d < best[v]) { best[v] = d; from[v] = u }
    }
  }
  return edges
}

/** Cada nodo con sus k vecinos más cercanos (enlaces sin duplicar). */
export function knnLinks(pts, k = 2) {
  const seen = new Set()
  const edges = []
  for (let i = 0; i < pts.length; i++) {
    const near = []
    for (let j = 0; j < pts.length; j++) if (j !== i) near.push([hav(pts[i], pts[j]), j])
    near.sort((a, b) => a[0] - b[0])
    for (const [, j] of near.slice(0, k)) {
      const key = i < j ? `${i}-${j}` : `${j}-${i}`
      if (!seen.has(key)) { seen.add(key); edges.push([i, j]) }
    }
  }
  return edges
}

/** Aeropuertos con código IATA (comerciales) como nodos de la red futura. */
export function airportNodes(rows) {
  const out = []
  const seen = new Set()
  for (const r of rows) {
    const m = /iata=([A-Z]{3})/.exec(r.detail || '')
    if (!m || seen.has(m[1])) continue
    seen.add(m[1])
    out.push({ name: r.name || m[1], iata: m[1], lon: r.lon, lat: r.lat })
  }
  return out.sort((a, b) => a.lat - b.lat)
}

/** Corredores simulados: árbol mínimo entre aeropuertos + enlace de cada aeropuerto a la estación ferroviaria existente más cercana (≤ 150 km). */
export function futureCorridors(nodes, stations) {
  const pts = nodes.map((n) => [n.lon, n.lat])
  const edges = mst(pts).map(([a, b]) => ({ a: pts[a], b: pts[b] }))
  for (const p of pts) {
    let best = null
    for (const s of stations) { const d = hav(p, [s.lon, s.lat]); if (!best || d < best.d) best = { d, s } }
    if (best && best.d > 2 && best.d <= 150) edges.push({ a: p, b: [best.s.lon, best.s.lat] })
  }
  const km = edges.reduce((s, e) => s + hav(e.a, e.b), 0)
  return { edges, km }
}

/** Línea de visión con el DEM del mapa (terreno activo). Devuelve tramos visibles/bloqueados. */
export function lineOfSight(map, a, b, eye = 1.7, n = 160) {
  if (!map.getTerrain()) return null
  const elev = (p) => map.queryTerrainElevation(p, { exaggerated: false })
  const hA = elev(a), hB = elev(b)
  if (hA == null || hB == null) return null
  const z0 = hA + eye, z1 = hB + eye
  const total = hav(a, b)
  const segments = []
  let blockedAt = null
  let prev = a
  let prevVis = 1
  for (let i = 1; i <= n; i++) {
    const t = i / n
    const p = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
    const ground = elev(p) ?? 0
    const sight = z0 + (z1 - z0) * t
    const vis = blockedAt == null && ground <= sight ? 1 : 0
    if (!vis && blockedAt == null) blockedAt = t * total
    if (vis !== prevVis || i === n) {
      segments.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: [prev, p] }, properties: { vis: prevVis } })
      prev = p
      prevVis = vis
    }
  }
  if (!segments.length) segments.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: [a, b] }, properties: { vis: 1 } })
  return { segments, visible: blockedAt == null, blockKm: blockedAt, km: total, hA, hB }
}
