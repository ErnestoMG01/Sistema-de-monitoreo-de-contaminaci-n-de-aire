// Catálogo de contaminantes, umbrales (mismos valores que database/seed_data.sql) y escala de color.

export const CONTAMINANTES = [
  { id: 'pm25', label: 'PM2.5', unidad: 'µg/m³', min: 0, max: 2000 },
  { id: 'pm10', label: 'PM10', unidad: 'µg/m³', min: 0, max: 3000 },
  { id: 'no2', label: 'NO₂', unidad: 'ppb', min: 0, max: 5000 },
  { id: 'so2', label: 'SO₂', unidad: 'ppb', min: 0, max: 5000 },
  { id: 'co', label: 'CO', unidad: 'ppm', min: 0, max: 1000 },
  { id: 'o3', label: 'O₃', unidad: 'ppb', min: 0, max: 2000 }
];

export const UMBRALES_DEFAULT = {
  pm25: { limite_bueno: 12.0, limite_moderado: 35.4, limite_alto: 55.4, limite_critico: 150.4 },
  pm10: { limite_bueno: 54, limite_moderado: 154, limite_alto: 254, limite_critico: 354 },
  no2: { limite_bueno: 53, limite_moderado: 100, limite_alto: 360, limite_critico: 649 },
  so2: { limite_bueno: 35, limite_moderado: 75, limite_alto: 185, limite_critico: 304 },
  co: { limite_bueno: 4.4, limite_moderado: 9.4, limite_alto: 12.4, limite_critico: 15.4 },
  o3: { limite_bueno: 54, limite_moderado: 70, limite_alto: 85, limite_critico: 105 }
};

// Escala tipo AQICN: verde, amarillo, naranja, rojo, morado
export const NIVELES = [
  { id: 'bueno', label: 'Bueno', hex: '#22c55e', rgb: [34, 197, 94] },
  { id: 'moderado', label: 'Moderado', hex: '#eab308', rgb: [234, 179, 8] },
  { id: 'alto', label: 'Alto', hex: '#f97316', rgb: [249, 115, 22] },
  { id: 'critico', label: 'Crítico', hex: '#ef4444', rgb: [239, 68, 68] },
  { id: 'peligroso', label: 'Peligroso', hex: '#a855f7', rgb: [168, 85, 247] }
];

export const ROLES = {
  ADMIN: 'Administrador',
  TECNICO: 'Técnico ambiental',
  ANALISTA: 'Analista ambiental',
  CONSULTA: 'Usuario de consulta'
};

export function getContaminante(id) {
  return CONTAMINANTES.find(c => c.id === id) || CONTAMINANTES[0];
}

/** Devuelve el índice de nivel (0..4) para un valor. */
export function nivelIndex(valor, contaminante, umbrales = UMBRALES_DEFAULT) {
  const u = umbrales[contaminante];
  if (valor == null || Number.isNaN(valor)) return -1;
  if (valor <= u.limite_bueno) return 0;
  if (valor <= u.limite_moderado) return 1;
  if (valor <= u.limite_alto) return 2;
  if (valor <= u.limite_critico) return 3;
  return 4;
}

export function nivelDe(valor, contaminante, umbrales) {
  const i = nivelIndex(valor, contaminante, umbrales);
  return i < 0 ? null : NIVELES[i];
}

/** Rango de la escala para la leyenda. */
export function escalaLeyenda(contaminante, umbrales = UMBRALES_DEFAULT) {
  const u = umbrales[contaminante];
  return [
    { ...NIVELES[0], rango: `0 – ${u.limite_bueno}` },
    { ...NIVELES[1], rango: `${u.limite_bueno} – ${u.limite_moderado}` },
    { ...NIVELES[2], rango: `${u.limite_moderado} – ${u.limite_alto}` },
    { ...NIVELES[3], rango: `${u.limite_alto} – ${u.limite_critico}` },
    { ...NIVELES[4], rango: `> ${u.limite_critico}` }
  ];
}

/** Color RGBA continuo entre niveles, para la malla interpolada. */
export function colorRgba(valor, contaminante, umbrales = UMBRALES_DEFAULT, alpha = 150) {
  const u = umbrales[contaminante];
  const stops = [0, u.limite_bueno, u.limite_moderado, u.limite_alto, u.limite_critico, u.limite_critico * 1.6];
  const cols = [NIVELES[0].rgb, NIVELES[0].rgb, NIVELES[1].rgb, NIVELES[2].rgb, NIVELES[3].rgb, NIVELES[4].rgb];
  const v = Math.max(0, valor);
  for (let i = 0; i < stops.length - 1; i++) {
    if (v <= stops[i + 1]) {
      const t = (v - stops[i]) / (stops[i + 1] - stops[i] || 1);
      const a = cols[i];
      const b = cols[i + 1];
      return [0, 1, 2].map(k => Math.round(a[k] + (b[k] - a[k]) * t)).concat(alpha);
    }
  }
  return [...NIVELES[4].rgb, alpha];
}

export const fmtFecha = iso => {
  const d = new Date(iso);
  return d.toLocaleString('es-MX', { dateStyle: 'medium', timeStyle: 'short' });
};

// Mapas base SIN API key (Esri). Se usan como textura del relieve 3D y como mapa 2D.
const ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services';
export const FONDOS = {
  satelite: { label: 'Satélite', tiles: `${ESRI}/World_Imagery/MapServer/tile/{z}/{y}/{x}`, opacidadCapa: 0.6 },
  topo: { label: 'Topográfico', tiles: `${ESRI}/World_Topo_Map/MapServer/tile/{z}/{y}/{x}`, opacidadCapa: 0.6 },
  oscuro: { label: 'Oscuro', tiles: `${ESRI}/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}`, opacidadCapa: 0.7 }
};

export const estiloMapa = fondo => ({
  version: 8,
  sources: { base: { type: 'raster', tiles: [FONDOS[fondo].tiles], tileSize: 256, maxzoom: 17, attribution: 'Esri, Maxar, HERE, Garmin' } },
  layers: [{ id: 'base', type: 'raster', source: 'base' }]
});

export const ESTILO_MAPA = estiloMapa('oscuro');
