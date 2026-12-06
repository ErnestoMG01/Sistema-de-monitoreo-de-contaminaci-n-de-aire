// Datos simulados que imitan lo que devolverá el backend (mismas estaciones y rangos que database/seed_data.sql).
// Se usan SOLO cuando la API de Erick no responde (modo demo).

export const ESTACIONES_SEED = [
  { id: 1, codigo: 'EST-01', nombre: 'Centro Histórico', descripcion: 'Zona comercial alta densidad vehicular', ubicacion_texto: 'Parque Central, Tuxtla Gtz.', latitud: 16.753, longitud: -93.1156, elevacion_msnm: 530, activa: true },
  { id: 2, codigo: 'EST-02', nombre: 'Terán Poniente', descripcion: 'Zona residencial y acceso carretero', ubicacion_texto: 'Boulevard Belisario Domínguez', latitud: 16.7585, longitud: -93.152, elevacion_msnm: 565, activa: true },
  { id: 3, codigo: 'EST-03', nombre: 'Cañón del Sumidero Sur', descripcion: 'Estación de referencia ecológica elevada', ubicacion_texto: 'Mirador La Ceiba', latitud: 16.791, longitud: -93.095, elevacion_msnm: 890, activa: true },
  { id: 4, codigo: 'EST-04', nombre: 'Zona Industrial Oriente', descripcion: 'Corredor industrial y transporte pesado', ubicacion_texto: 'Libramiento Sur Oriente', latitud: 16.732, longitud: -93.071, elevacion_msnm: 510, activa: true },
  { id: 5, codigo: 'EST-05', nombre: 'Copoya Mirador', descripcion: 'Meseta sur de alta elevación', ubicacion_texto: 'Calzada a Copoya', latitud: 16.712, longitud: -93.121, elevacion_msnm: 845, activa: true },
  { id: 6, codigo: 'EST-06', nombre: 'Parque Joyyo Mayu', descripcion: 'Área verde urbana norte', ubicacion_texto: 'Prolongación 5a Norte', latitud: 16.766, longitud: -93.134, elevacion_msnm: 545, activa: true }
];

export const ZONAS_SEED = [
  {
    id: 1,
    nombre: 'Zona urbana Tuxtla',
    descripcion: 'Área de estudio principal',
    elevacion_promedio_msnm: 560,
    geojson: {
      type: 'Feature',
      properties: {},
      geometry: {
        type: 'Polygon',
        coordinates: [[[-93.165, 16.775], [-93.06, 16.775], [-93.06, 16.72], [-93.165, 16.72], [-93.165, 16.775]]]
      }
    }
  }
];

export const USUARIOS_DEMO = [
  { id: 1, nombre: 'Ernesto Montes', email: 'admin@aire.mx', rol: 'ADMIN' },
  { id: 2, nombre: 'Erick Técnico', email: 'tecnico@aire.mx', rol: 'TECNICO' },
  { id: 3, nombre: 'Barrientos Analista', email: 'analista@aire.mx', rol: 'ANALISTA' },
  { id: 4, nombre: 'Invitado Consulta', email: 'consulta@aire.mx', rol: 'CONSULTA' }
];

// ---------- Generador de mediciones sintéticas (determinista) ----------

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const r2 = n => Math.round(n * 100) / 100;
const HORAS = [0, 6, 12, 18];

/** Cada 6 h durante los últimos 7 días (igual que el seed SQL). */
export function generarSlots(dias = 7) {
  const slots = [];
  const hoy = new Date();
  hoy.setHours(0, 0, 0, 0);
  for (let d = dias - 1; d >= 0; d--) {
    for (const h of HORAS) {
      const t = new Date(hoy);
      t.setDate(hoy.getDate() - d);
      t.setHours(h, 0, 0, 0);
      slots.push(t.toISOString());
    }
  }
  return slots;
}

export function generarMediciones(estaciones = ESTACIONES_SEED, slots = generarSlots()) {
  const out = [];
  let n = 1;
  slots.forEach((iso, si) => {
    const t = new Date(iso);
    const h = t.getHours();
    const rush = { 0: 0.78, 6: 1.15, 12: 1.0, 18: 1.3 }[h] ?? 1;
    const o3f = { 0: 0.6, 6: 0.8, 12: 1.4, 18: 1.0 }[h] ?? 1;
    const dia = 0.85 + 0.3 * Math.abs(Math.sin(si / 5.5));
    estaciones.forEach(e => {
      const rnd = mulberry32(e.id * 100003 + Math.floor(t.getTime() / 3.6e6));
      const id = e.id;
      out.push({
        id: n++,
        estacion_id: id,
        estacion_codigo: e.codigo,
        fecha_hora: iso,
        pm25: r2((15 + id * 6.5 + rnd() * 18) * rush * dia),
        pm10: r2((30 + id * 11 + rnd() * 25) * rush * dia),
        no2: r2((18 + id * 4.2 + rnd() * 15) * rush * dia),
        so2: r2((5 + id * 1.8 + rnd() * 8) * dia),
        co: r2((0.8 + id * 0.4 + rnd() * 1.5) * rush),
        o3: r2((25 + id * 3.5 + rnd() * 20) * o3f),
        temperatura_c: r2(24 + rnd() * 9 + (h === 12 ? 3 : h === 0 ? -4 : 0)),
        viento_velocidad_ms: r2(1.5 + rnd() * 4.5),
        viento_direccion_deg: Math.floor(rnd() * 360)
      });
    });
  });
  return out;
}

// ---------- Interpolación local (solo modo demo) ----------
// En producción la hace el backend (scipy cKDTree para IDW y PyKrige para Kriging).

/**
 * @param puntos [{lng, lat, valor, elevacion}]
 * @param metodo 'idw' | 'kriging'
 * @returns {malla: [{lng, lat, valor, elevacion}], cellSizeM}
 */
export function interpolarLocal(puntos, metodo = 'idw', { celdas = 34, pad = 0.025 } = {}) {
  if (!puntos.length) return { malla: [], cellSizeM: 0 };
  const lngs = puntos.map(p => p.lng);
  const lats = puntos.map(p => p.lat);
  const minLng = Math.min(...lngs) - pad, maxLng = Math.max(...lngs) + pad;
  const minLat = Math.min(...lats) - pad, maxLat = Math.max(...lats) + pad;
  // Celdas cuadradas en metros (si no, las celdas se traslapan y se ven rayas)
  const mLat = 111320;
  const mLng = 111320 * Math.cos((((minLat + maxLat) / 2) * Math.PI) / 180);
  const anchoM = (maxLng - minLng) * mLng;
  const altoM = (maxLat - minLat) * mLat;
  const cellM = Math.max(anchoM, altoM) / (celdas - 1);
  const nx = Math.ceil(anchoM / cellM) + 1;
  const ny = Math.ceil(altoM / cellM) + 1;
  const dLng = cellM / mLng;
  const dLat = cellM / mLat;
  const malla = [];

  for (let i = 0; i < nx; i++) {
    for (let j = 0; j < ny; j++) {
      const lng = minLng + i * dLng;
      const lat = minLat + j * dLat;
      let sw = 0, sv = 0, se = 0;
      for (const p of puntos) {
        const d2 = (p.lng - lng) ** 2 + (p.lat - lat) ** 2;
        const d = Math.sqrt(d2) || 1e-10;
        // IDW: 1/d². "Kriging" demo: kernel gaussiano (variograma suave) para que se note la diferencia.
        const w = metodo === 'kriging' ? Math.exp(-((d / 0.045) ** 2)) + 1e-7 / d2 : 1 / (d2 || 1e-12);
        sw += w; sv += w * p.valor; se += w * (p.elevacion ?? 550);
      }
      malla.push({ lng, lat, valor: sv / sw, elevacion: se / sw });
    }
  }
  return { malla, cellSizeM: cellM };
}
