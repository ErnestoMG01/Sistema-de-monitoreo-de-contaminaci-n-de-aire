// Capa de acceso al backend (FastAPI de Erick, rama feat/backend).
// Cada función intenta primero la API real (VITE_API_URL). Si NO hay conexión (backend apagado, sin red,
// o la ruta no existe), cae a datos simulados (modo demo). Si el backend SÍ responde con un error
// (401, 403, 409, 422...), se muestra ese error: no se disfraza con datos falsos.
import {
  ESTACIONES_SEED, ZONAS_SEED, USUARIOS_DEMO,
  generarSlots, generarMediciones, interpolarLocal
} from './mockData';
import { UMBRALES_DEFAULT } from './constants';

export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '');
const TIMEOUT_MS = 15000; // consultas pesadas (muchas mediciones, Kriging en EC2)

// Contraseñas de los usuarios demo del backend (backend/scripts/init_demo_passwords.py)
const PASSWORDS_DEMO = {
  'admin@aire.mx': 'Admin123!',
  'tecnico@aire.mx': 'Tecnico123!',
  'analista@aire.mx': 'Analista123!',
  'consulta@aire.mx': 'Consulta123!'
};

// ---------- estado "demo / en vivo" (para la insignia de la barra superior) ----------
let modo = 'live';
function setModo(m) {
  if (m !== modo) {
    modo = m;
    window.dispatchEvent(new CustomEvent('api-mode', { detail: m }));
  }
}
export const getModo = () => modo;

// ---------- persistencia local del modo demo ----------
const LS = {
  get(k, def) {
    try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : def; } catch { return def; }
  },
  set(k, v) {
    try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* sin storage: seguimos en memoria */ }
  }
};
const mem = { token: null };
export const setToken = t => { mem.token = t; };

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function mensajeDeError(body, status) {
  const d = body?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map(x => `${(x.loc || []).slice(1).join('.')}: ${x.msg}`).join('; ');
  return `Error ${status} del servidor`;
}

async function http(path, options = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    const isForm = options.body instanceof FormData;
    const res = await fetch(API_URL + path, {
      ...options,
      signal: ctrl.signal,
      headers: {
        ...(isForm || !options.body ? {} : { 'Content-Type': 'application/json' }),
        ...(mem.token ? { Authorization: `Bearer ${mem.token}` } : {}),
        ...(options.headers || {})
      },
      body: options.body && !isForm && typeof options.body !== 'string' ? JSON.stringify(options.body) : options.body
    });
    if (!res.ok) {
      let body = null;
      try { body = await res.json(); } catch { /* sin cuerpo JSON */ }
      throw new ApiError(res.status, mensajeDeError(body, res.status));
    }
    return await res.json();
  } finally {
    clearTimeout(timer);
  }
}

/** ¿Hay que usar datos demo? Solo si no hay conexión o la ruta aún no existe en el backend. */
function debeUsarDemo(e) {
  if (!(e instanceof ApiError)) return true; // sin red, CORS, timeout
  return (e.status === 404 || e.status === 405) && /^(Not Found|Method Not Allowed)$/i.test(e.message);
}

function manejarError(e, fallback) {
  if (debeUsarDemo(e)) {
    setModo('demo');
    return fallback();
  }
  setModo('live'); // el servidor respondió: está en vivo, pero con un error
  if (e.status === 401) window.dispatchEvent(new CustomEvent('api-unauthorized'));
  throw e;
}

async function conFallback(path, options, fallback) {
  try {
    const data = await http(path, options);
    setModo('live');
    return data;
  } catch (e) {
    return manejarError(e, fallback);
  }
}

// ---------- almacenes demo ----------
const SLOTS = generarSlots();
let BASE_MEDICIONES = null;
const baseMediciones = () => (BASE_MEDICIONES ??= generarMediciones(ESTACIONES_SEED, SLOTS));
const estacionesDemo = () => LS.get('aire.estaciones', ESTACIONES_SEED);
const zonasDemo = () => LS.get('aire.zonas', ZONAS_SEED);
const medicionesDemo = () => [...baseMediciones(), ...LS.get('aire.mediciones_extra', [])];

// ---------- Autenticación ----------
export async function login(email, password) {
  const res = await conFallback('/api/auth/login', { method: 'POST', body: { email, password } }, () => {
    const mail = email.trim().toLowerCase();
    const u = USUARIOS_DEMO.find(x => x.email === mail);
    if (!u || ![password === 'demo123', password === PASSWORDS_DEMO[mail]].some(Boolean)) {
      throw new Error('Credenciales inválidas (modo demo: contraseña demo123)');
    }
    return { user: u, access_token: null };
  });
  // El backend responde { access_token, token_type, user }
  return { user: res.user, token: res.access_token ?? res.token ?? null };
}

/** Acceso rápido: inicia sesión real con el usuario demo del rol (o local si no hay backend). */
export function loginDemo(rol) {
  const u = USUARIOS_DEMO.find(x => x.rol === rol);
  return login(u.email, PASSWORDS_DEMO[u.email]);
}

// ---------- Umbrales ----------
export const getUmbrales = () =>
  conFallback('/api/umbrales', {}, () => UMBRALES_DEFAULT).then(d => (Array.isArray(d)
    ? { ...UMBRALES_DEFAULT, ...Object.fromEntries(d.map(u => [String(u.contaminante).toLowerCase(), u])) }
    : d));

// ---------- Estaciones ----------
export const getEstaciones = () => conFallback('/api/estaciones', {}, estacionesDemo);

export async function crearEstacion(est) {
  return conFallback('/api/estaciones', { method: 'POST', body: est }, () => {
    const lista = estacionesDemo();
    if (lista.some(e => e.codigo === est.codigo)) throw new Error(`El código ${est.codigo} ya existe`);
    const nueva = { ...est, id: Math.max(0, ...lista.map(e => e.id)) + 1, activa: true };
    LS.set('aire.estaciones', [...lista, nueva]);
    return nueva;
  });
}

export async function actualizarEstacion(id, { activa }) {
  return conFallback(`/api/estaciones/${id}/estado`, { method: 'PATCH', body: { activa } }, () => {
    const lista = estacionesDemo().map(e => (e.id === id ? { ...e, activa } : e));
    LS.set('aire.estaciones', lista);
    return lista.find(e => e.id === id);
  });
}

// ---------- Zonas (polígonos) ----------
// Backend: POST recibe { coordenadas: [[lng,lat],...] } y GET devuelve { poligono: <geometría GeoJSON> }.
// El frontend trabaja con { geojson: <Feature> }.
const zonaDesdeApi = z => {
  if (z.geojson) return z;
  const p = z.poligono;
  const geometry = p?.type === 'Feature' ? p.geometry : p;
  return { ...z, geojson: { type: 'Feature', properties: {}, geometry } };
};

export const getZonas = () =>
  conFallback('/api/zonas', {}, zonasDemo).then(l => l.map(zonaDesdeApi));

export async function crearZona(zona) {
  const body = {
    nombre: zona.nombre,
    descripcion: zona.descripcion || null,
    elevacion_promedio_msnm: zona.elevacion_promedio_msnm ?? null,
    coordenadas: zona.geojson.geometry.coordinates[0]
  };
  const r = await conFallback('/api/zonas', { method: 'POST', body }, () => {
    const lista = zonasDemo();
    const nueva = { ...zona, id: Math.max(0, ...lista.map(z => z.id)) + 1 };
    LS.set('aire.zonas', [...lista, nueva]);
    return nueva;
  });
  return zonaDesdeApi(r);
}

// ---------- Mediciones ----------
// Backend: GET /api/mediciones -> { total, limit, offset, items } (máx. 1000 por página)
export async function getMediciones() {
  try {
    const items = [];
    let offset = 0;
    for (let pagina = 0; pagina < 10; pagina++) {
      const d = await http(`/api/mediciones?limit=1000&offset=${offset}`);
      items.push(...d.items);
      offset += d.items.length;
      if (!d.items.length || items.length >= d.total) break;
    }
    setModo('live');
    return items;
  } catch (e) {
    return manejarError(e, medicionesDemo);
  }
}

export async function crearMedicion(m) {
  return conFallback('/api/mediciones', { method: 'POST', body: m }, () => {
    const est = estacionesDemo().find(e => e.id === Number(m.estacion_id));
    const extra = LS.get('aire.mediciones_extra', []);
    const fila = { ...m, id: 100000 + extra.length, estacion_id: Number(m.estacion_id), estacion_codigo: est?.codigo };
    LS.set('aire.mediciones_extra', [...extra, fila]);
    return fila;
  });
}

/**
 * Importa un archivo. Con backend se sube el archivo original (campo "archivo").
 * Devuelve { importadas, insertados, actualizados, errores_fila }.
 */
export async function importarMediciones(filas, archivo) {
  const form = new FormData();
  if (archivo) form.append('archivo', archivo);
  const r = await conFallback('/api/mediciones/importar', { method: 'POST', body: form }, () => {
    const estaciones = estacionesDemo();
    const extra = LS.get('aire.mediciones_extra', []);
    const nuevas = filas.map((f, i) => {
      const est = estaciones.find(e => e.codigo === f.estacion_codigo);
      return { ...f, id: 200000 + extra.length + i, estacion_id: est?.id, estacion_codigo: f.estacion_codigo };
    });
    LS.set('aire.mediciones_extra', [...extra, ...nuevas]);
    return { insertados: nuevas.length, actualizados: 0, errores_fila: [] };
  });
  return { ...r, importadas: (r.insertados ?? 0) + (r.actualizados ?? 0) };
}

/** Fechas/horas con datos, ordenadas (se conserva el texto original que manda el backend). */
export function fechasDisponibles(mediciones) {
  const porTiempo = new Map();
  mediciones.forEach(m => { const t = new Date(m.fecha_hora).getTime(); if (!porTiempo.has(t)) porTiempo.set(t, m.fecha_hora); });
  return [...porTiempo.entries()].sort((a, b) => a[0] - b[0]).map(([, iso]) => iso);
}

/**
 * Malla interpolada (IDW / Kriging).
 * Backend: GET /api/interpolacion?contaminante=&metodo=&fecha=  ->
 *   { malla_estimada:[{lat,lng,valor,elevacion,...}], estaciones_reales:[...], advertencia, metodo_aplicado }
 */
export async function getInterpolacion({ contaminante, metodo, fechaIso, estaciones, mediciones }) {
  const q = new URLSearchParams({ contaminante, metodo, fecha: fechaIso });
  const r = await conFallback(`/api/interpolacion?${q}`, {}, () => {
    const activas = estaciones.filter(e => e.activa);
    const valores = valoresEnFecha(mediciones, activas, contaminante, fechaIso);
    const puntos = valores.map(v => ({ lng: v.longitud, lat: v.latitud, valor: v.valor_actual, elevacion: v.elevacion_msnm }));
    return { malla: interpolarLocal(puntos, metodo).malla };
  });
  return {
    malla: r.malla ?? r.malla_estimada ?? r.puntos_malla ?? [],
    advertencia: r.advertencia || null,
    metodo_aplicado: r.metodo_aplicado || metodo
  };
}

/** Valor real de cada estación activa en una fecha-hora (omite estaciones sin dato). */
export function valoresEnFecha(mediciones, estaciones, contaminante, fechaIso) {
  const t = new Date(fechaIso).getTime();
  return estaciones
    .map(e => {
      const m = mediciones.find(x => x.estacion_id === e.id && new Date(x.fecha_hora).getTime() === t && x[contaminante] != null);
      return m ? { ...e, valor_actual: Number(m[contaminante]) } : null;
    })
    .filter(Boolean);
}

export function resetDemo() {
  ['aire.estaciones', 'aire.zonas', 'aire.mediciones_extra'].forEach(k => { try { localStorage.removeItem(k); } catch { /* noop */ } });
}

// ---------- Reportes oficiales (RF-09) ----------
function descargar(blob, nombre) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = nombre;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/**
 * Descarga el reporte oficial. Backend: GET /api/reportes/exportar?tipo=contaminante&formato=pdf|csv&contaminante=&inicio=&fin=
 * Si no hay backend, genera un reporte local con las filas que se le pasan (modo demo).
 * @param filasDemo [{codigo, nombre, promedio, maximo, nivel}] resumen por estación
 */
export async function descargarReporte({ formato, contaminante, etiqueta, unidad, dia, filasDemo }) {
  const q = new URLSearchParams({ tipo: 'contaminante', formato, contaminante });
  if (dia) { q.set('inicio', `${dia}T00:00:00`); q.set('fin', `${dia}T23:59:59`); }
  const nombreBase = `reporte_${contaminante}_${dia || 'general'}`;

  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 30000);
  try {
    const res = await fetch(`${API_URL}/api/reportes/exportar?${q}`, {
      signal: ctrl.signal,
      headers: mem.token ? { Authorization: `Bearer ${mem.token}` } : {}
    });
    if (!res.ok) {
      let body = null;
      try { body = await res.json(); } catch { /* sin JSON */ }
      throw new ApiError(res.status, mensajeDeError(body, res.status));
    }
    setModo('live');
    const cd = res.headers.get('Content-Disposition') || '';
    const nombre = (cd.match(/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i) || [])[1] || `${nombreBase}.${formato}`;
    descargar(await res.blob(), decodeURIComponent(nombre));
  } catch (e) {
    if (!debeUsarDemo(e)) { if (e.status === 401) window.dispatchEvent(new CustomEvent('api-unauthorized')); throw e; }
    setModo('demo');
    await reporteLocal({ formato, etiqueta, unidad, dia, filasDemo, nombreBase });
  } finally {
    clearTimeout(timer);
  }
}

async function reporteLocal({ formato, etiqueta, unidad, dia, filasDemo, nombreBase }) {
  const f = n => (n == null ? '' : Number(n).toFixed(2));
  if (formato === 'csv') {
    const lineas = [['codigo', 'estacion', `promedio_${unidad}`, `maximo_${unidad}`, 'nivel'].join(',')]
      .concat(filasDemo.map(r => [r.codigo, `"${r.nombre}"`, f(r.promedio), f(r.maximo), r.nivel || ''].join(',')));
    descargar(new Blob(['\uFEFF' + lineas.join('\n')], { type: 'text/csv;charset=utf-8' }), `${nombreBase}.csv`);
    return;
  }
  const { jsPDF } = await import('jspdf');
  const pdf = new jsPDF();
  pdf.setFontSize(16);
  pdf.text(`Reporte de calidad del aire - ${etiqueta}`, 14, 20);
  pdf.setFontSize(10);
  pdf.text(`Fecha: ${dia || 'general'}   |   Unidad: ${unidad}   |   (modo demo: datos simulados)`, 14, 28);
  let y = 42;
  pdf.setFont(undefined, 'bold');
  ['Código', 'Estación', 'Promedio', 'Máximo', 'Nivel'].forEach((h, i) => pdf.text(h, [14, 40, 110, 140, 168][i], y));
  pdf.setFont(undefined, 'normal');
  filasDemo.forEach(r => {
    y += 8;
    [r.codigo, r.nombre, f(r.promedio), f(r.maximo), r.nivel || ''].forEach((v, i) => pdf.text(String(v), [14, 40, 110, 140, 168][i], y));
  });
  pdf.save(`${nombreBase}.pdf`);
}
