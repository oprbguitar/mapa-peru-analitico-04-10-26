/**
 * Casos reales publicados en prensa, reconstruidos como ESCENARIOS SIMULADOS de operativos conjuntos.
 *
 * Qué es real (de la nota citada): fecha, organización investigada, entidades, efectivos totales, inmuebles,
 * detenidos y los lugares mencionados. Qué es supuesto: el punto exacto (la prensa no publica direcciones; se usa el
 * centroide del distrito o la sede OSM nombrada), la hora y la dotación por punto. Sin nombres de personas.
 * Coordenadas: centroides de distritos INEI del propio mapa o sedes OSM (penales, comisarías, municipalidades).
 */
const SRC = {
  titanic: 'https://caretas.pe/nacional/pnp-interviene-a-dos-bandas-criminales-en-la-libertad/',
  letales: 'https://diariocorreo.pe/edicion/lima/pnp-desarticula-organizacion-criminal-los-letales-del-norte-megaoperativo-en-lima-y-regiones-peru-noticia/',
  cuentas: 'https://diariocorreo.pe/edicion/lima/desarticulan-red-cuentas-del-miedo-que-reunio-mas-9-millones-de-soles-en-cupos-a-transportistas-en-lima-noticia/',
  gotas: 'https://rpp.pe/lima/policiales/pnp-y-ministerio-publico-desbarataron-en-megaoperativo-banda-criminal-los-gotas-del-callao-noticia-1690629',
  pataz: 'https://www.elperuano.pe/noticia/297542-detienen-a-26-personas-e-incautan-armamentos-en-operativo-contra-mineria-ilegal-en-pataz',
  limaeste: 'https://elperuano.pe/noticia/285730-policia-ejecuta-megaoperativo-con-el-despliegue-de-450-efectivos-en-puntos-criticos-de-lima-este',
}
// recursos por tipo de punto (supuesto de simulación, no dato de la nota)
const R = {
  allanamiento: [['unidad_especial', 1], ['patrullero', 2], ['fiscal', 1]],
  penal: [['unidad_especial', 1], ['agentes', 1], ['fiscal', 1]],
  sede: [['patrullero', 1], ['fiscal', 1]],
  mineria: [['ejercito', 2], ['unidad_especial', 2], ['helicoptero', 1], ['ambulancia', 1], ['fiscal', 1]],
  control: [['patrullero', 4], ['motorizado', 4], ['unidad_especial', 1], ['serenazgo', 1]],
}
const P = (name, lat, lon, tipo, origen) => ({ name, lat, lon, tipo, origen })

export const PRESS_CASES = [
  {
    id: 'titanic-2026', title: 'Operativo «Titanic 2026» · La Libertad', date: 'oct. 2026 (nota del 30/10/2026)', src: SRC.titanic, medio: 'Caretas',
    entidades: 'PNP (Diviac, Divicc, Región Policial La Libertad, UDEX, SUAT, DINOES) · Fiscalía contra la Criminalidad Organizada',
    reportado: { efectivos: 356, vehiculos: 45, inmuebles: 21, detenidos: 13 }, incident: 'intervencion', start_hour: 4,
    points: [P('Allanamientos · Trujillo', -8.1037, -79.0222, 'allanamiento', 'centroide distrito 130101'),
      P('Allanamientos · Virú', -8.3928, -78.751, 'allanamiento', 'centroide distrito 131201'),
      P('Penal El Milagro (EP Trujillo)', -8.02741, -79.05746, 'penal', 'sede OSM')],
  },
  {
    id: 'letales-2025', title: '«Los Letales del Norte» · Trujillo, Lima y Tacna', date: 'set. 2025 (nota del 30/09/2025)', src: SRC.letales, medio: 'Correo',
    entidades: 'PNP · Ministerio Público · Región Policial La Libertad · INPE · Defensa Pública',
    reportado: { efectivos: 532, inmuebles: 23, detenidos: 17 }, incident: 'intervencion', start_hour: 4,
    points: [P('Allanamientos · El Porvenir', -8.0347, -78.9847, 'allanamiento', 'centroide distrito 130102'),
      P('Allanamientos · Víctor Larco', -8.142, -79.0481, 'allanamiento', 'centroide distrito 130111'),
      P('Allanamientos · Florencia de Mora', -8.0828, -79.0279, 'allanamiento', 'centroide distrito 130103'),
      P('Celdas · Penal El Milagro', -8.02741, -79.05746, 'penal', 'sede OSM'),
      P('Celda · Penal de Challapalca', -17.23404, -69.79859, 'penal', 'sede OSM'),
      P('Gabinetes · Surquillo', -12.1189, -77.0043, 'sede', 'centroide distrito 150141')],
  },
  {
    id: 'cuentas-2026', title: 'Red «Cuentas del miedo» · cupos a transportistas, Lima', date: 'abr. 2026 (nota del 08/04/2026)', src: SRC.cuentas, medio: 'Correo',
    entidades: 'Fiscalía contra la Criminalidad Organizada (Equipo 4) · PNP · Dirección de Investigación Nacional',
    reportado: { inmuebles: 20, celdas: 3, detenidos: '16–18 (la nota da ambas cifras)' }, incident: 'intervencion', start_hour: 4,
    points: [P('San Juan de Miraflores', -12.1449, -76.9567, 'allanamiento', 'centroide 150133'),
      P('Villa María del Triunfo', -12.1767, -76.9168, 'allanamiento', 'centroide 150143'),
      P('Lurigancho', -11.9492, -76.7628, 'allanamiento', 'centroide 150118'),
      P('Ancón', -11.7101, -77.1043, 'allanamiento', 'centroide 150102'),
      P('Carabayllo', -11.791, -76.9553, 'allanamiento', 'centroide 150106'),
      P('San Martín de Porres', -11.9792, -77.0887, 'allanamiento', 'centroide 150135'),
      P('Miraflores', -12.1188, -77.0298, 'allanamiento', 'centroide 150122'),
      P('Cercado de Lima', -12.0567, -77.0452, 'allanamiento', 'centroide 150101'),
      P('Celdas · Penal de Chorrillos', -12.17335, -77.01922, 'penal', 'sede OSM'),
      P('Celda · Penal de Lurigancho', -11.99133, -76.99688, 'penal', 'sede OSM')],
  },
  {
    id: 'gotas-2026', title: '«Los Gotas del Callao» · extorsión', date: '29/05/2026', src: SRC.gotas, medio: 'RPP',
    entidades: 'PNP (Diviac) · Ministerio Público',
    reportado: { inmuebles: '8–12 (la nota da ambas cifras)', detenidos: '5–7' }, incident: 'intervencion', start_hour: 3,
    points: [P('Allanamientos · Callao (Ciudad Satélite y otros)', -11.9751, -77.1235, 'allanamiento', 'centroide distrito 070101: la nota no da direcciones')],
  },
  {
    id: 'pataz-2026', title: 'Operación «Centinela de Hierro» · minería ilegal, Pataz', date: 'jun. 2026 (nota del 08/06/2026)', src: SRC.pataz, medio: 'El Peruano',
    entidades: 'Comando Unificado Pataz (FFAA + PNP): FEC, Grecco, Dinoes, inteligencia militar, comisaría Alto Pataz',
    reportado: { viviendas: 2, detenidos: 26 }, incident: 'control', start_hour: 3,
    points: [P('Sector La Porfía · Pataz', -7.7428, -77.5771, 'mineria', 'centroide distrito 130809: el sector exacto no está georreferenciado')],
  },
  {
    id: 'limaeste-2025', title: 'Megaoperativo Lima Este · 450 efectivos', date: '24/12/2025', src: SRC.limaeste, medio: 'El Peruano',
    entidades: 'PNP (unidades especializadas, Depincri Ate) · Viceministerio de Seguridad Pública',
    reportado: { efectivos: 450, inmuebles: 'no indica', detenidos: 'no da un total' }, incident: 'orden_publico', start_hour: 20,
    points: [P('Óvalo de Santa Anita', -12.04346, -76.97146, 'control', 'municipalidad de Santa Anita (OSM)'),
      P('Huaycán · Ate', -12.01228, -76.82748, 'control', 'comisaría Huaycán (OSM)'),
      P('La Molina', -12.1037, -76.9266, 'control', 'centroide 150114')],
  },
]

/** Plan de operativos conjuntos a partir de un caso. */
export function pressPlan(c) {
  return {
    name: `Prensa · ${c.title}`,
    press: { id: c.id, src: c.src, medio: c.medio, date: c.date, reportado: c.reportado, entidades: c.entidades },
    hypothesis: { start_hour: c.start_hour, day: 'laboral', rain: 'ninguna', p_fail: 0.05, fail_delay: 25, return: true, seed: 11 },
    operations: c.points.map((p, i) => ({
      id: `press${i + 1}`, n: i + 1, name: p.name, incident: c.incident, lat: p.lat, lon: p.lon, start: p.tipo === 'penal' ? 0 : i * 2,
      priority: 'alta', links: [], press: true, origen: p.origen,
      resources: R[p.tipo].map(([kind, qty]) => ({ kind, qty })),
    })),
    tariff: {}, tariff_origin: 'usuario',
  }
}

export function pressHtml(esc) {
  return `<h3 class="jo-h">Casos reales de prensa <small>reconstrucción SIMULADA</small></h3>
    <p class="note">Fecha, entidades, efectivos, inmuebles, detenidos y lugares salen de la nota citada. El punto exacto, la hora y la dotación
    por punto son <b>supuestos</b>: la prensa no publica direcciones, así que se usa el centroide del distrito o la sede OSM nombrada. Sin nombres de personas.</p>
    <ul class="jo-press">${PRESS_CASES.map((c) => `<li><button type="button" class="jo-op" data-act="press" data-id="${c.id}">
      <span class="jo-op-main"><b>${esc(c.title)}</b><small>${esc(c.date)} · ${esc(c.medio)} · ${c.points.length} puntos</small>
      <small>${Object.entries(c.reportado).map(([k, v]) => `${esc(k)}: ${esc(String(v))}`).join(' · ')}</small></span></button>
      <a class="jo-link" href="${c.src}" target="_blank" rel="noopener noreferrer">Ver nota</a></li>`).join('')}</ul>`
}
