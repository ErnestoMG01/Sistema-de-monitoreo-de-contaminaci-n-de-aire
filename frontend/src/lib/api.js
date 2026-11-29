// Capa de acceso al backend (FastAPI de Erick).
// Cada función intenta primero la API real (VITE_API_URL). Si no responde o el endpoint aún no existe,
// cae a datos simulados (modo demo) para que el frontend funcione y se pueda grabar sin esperar al backend.
import {
  ESTACIONES_SEED, ZONAS_SEED, USUARIOS_DEMO,
  generarSlots, generarMediciones, interpolarLocal
} from './mockData';
import { UMBRALES_DEFAULT } from './constants';

export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '');
const TIMEOUT_MS = 4000;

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
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } finally {
    clearTimeout(timer);
  }
}

/** Intenta la API real; si falla usa el fallback (demo). */
async function conFallback(path, options, fallback) {
  try {
    const data = await http(path, options);
    setModo('live');
    return data;
  } catch {
    setModo('demo');
    return fallback();
  }
}

// ---------- almacenes demo ----------
const SLOTS = generarSlots();
let BASE_MEDICIONES = null;
const baseMediciones = () => (BASE_MEDICIONES ??= generarMediciones(ESTACIONES_SEED, SLOTS));
const estacionesDemo = () => LS.get('aire.estaciones', ESTACIONES_SEED);
const zonasDemo = () => LS.get('aire.zonas', ZONAS_SEED);
const medicionesDemo = () => [...baseMediciones(), ...LS.get('aire.mediciones_extra', [])];

// ---------- API pública ----------
export async function login(email, password) {
  return conFallback('/api/auth/login', { method: 'POST', body: { email, password } }, () => {
    const u = USUARIOS_DEMO.find(x => x.email === email.trim().toLowerCase());
    if (!u || password !== 'demo123') throw new Error('Credenciales inválidas (en modo demo la contraseña es demo123)');
    return { user: u, token: null };
  });
}

export const getUmbrales = () =>
  conFallback('/api/umbrales', {}, () => UMBRALES_DEFAULT).then(d => (Array.isArray(d)
    ? Object.fromEntries(d.map(u => [u.contaminante, u]))
    : d));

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

export async function actualizarEstacion(id, cambios) {
  return conFallback(`/api/estaciones/${id}`, { method: 'PATCH', body: cambios }, () => {
    const lista = estacionesDemo().map(e => (e.id === id ? { ...e, ...cambios } : e));
    LS.set('aire.estaciones', lista);
    return lista.find(e => e.id === id);
  });
}

export const getZonas = () => conFallback('/api/zonas', {}, zonasDemo);

export async function crearZona(zona) {
  return conFallback('/api/zonas', { method: 'POST', body: zona }, () => {
    const lista = zonasDemo();
    const nueva = { ...zona, id: Math.max(0, ...lista.map(z => z.id)) + 1 };
    LS.set('aire.zonas', [...lista, nueva]);
    return nueva;
  });
}

export const getMediciones = () => conFallback('/api/mediciones', {}, medicionesDemo);

export async function crearMedicion(m) {
  return conFallback('/api/mediciones', { method: 'POST', body: m }, () => {
    const est = estacionesDemo().find(e => e.id === Number(m.estacion_id));
    const extra = LS.get('aire.mediciones_extra', []);
    const fila = { ...m, id: 100000 + extra.length, estacion_id: Number(m.estacion_id), estacion_codigo: est?.codigo };
    LS.set('aire.mediciones_extra', [...extra, fila]);
    return fila;
  });
}

/** Importa un lote ya validado. Con API real se sube el archivo original (multipart). */
export async function importarMediciones(filas, archivo) {
  const form = new FormData();
  if (archivo) form.append('archivo', archivo);
  return conFallback('/api/mediciones/importar', { method: 'POST', body: form }, () => {
    const estaciones = estacionesDemo();
    const extra = LS.get('aire.mediciones_extra', []);
    const nuevas = filas.map((f, i) => {
      const est = estaciones.find(e => e.codigo === f.estacion_codigo);
      return { ...f, id: 200000 + extra.length + i, estacion_id: est?.id, estacion_codigo: f.estacion_codigo };
    });
    LS.set('aire.mediciones_extra', [...extra, ...nuevas]);
    return { importadas: nuevas.length };
  });
}

/** Lista de fechas/horas con datos, ordenadas. */
export function fechasDisponibles(mediciones) {
  return [...new Set(mediciones.map(m => new Date(m.fecha_hora).toISOString()))].sort();
}

/**
 * Malla interpolada (IDW / Kriging) para un contaminante y una fecha-hora.
 * Contrato esperado del backend (a coordinar con Erick):
 *   GET /api/interpolacion?contaminante=pm25&metodo=idw|kriging&fecha_hora=ISO
 *   -> { malla: [{lng, lat, valor, elevacion}], cell_size_m: number, estaciones: [{id, valor}] }
 */
export async function getInterpolacion({ contaminante, metodo, fechaIso, estaciones, mediciones }) {
  const q = new URLSearchParams({ contaminante, metodo, fecha_hora: fechaIso });
  return conFallback(`/api/interpolacion?${q}`, {}, () => {
    const activas = estaciones.filter(e => e.activa);
    const valores = valoresEnFecha(mediciones, activas, contaminante, fechaIso);
    const puntos = valores.map(v => ({ lng: v.longitud, lat: v.latitud, valor: v.valor_actual, elevacion: v.elevacion_msnm }));
    const { malla, cellSizeM } = interpolarLocal(puntos, metodo);
    return { malla, cell_size_m: cellSizeM };
  });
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
