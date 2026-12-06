// Lectura y validación de archivos CSV / Excel de mediciones (RF-04.8, RF-04.10).
import { CONTAMINANTES } from './constants';

export const RANGOS = {
  ...Object.fromEntries(CONTAMINANTES.map(c => [c.id, [c.min, c.max]])),
  temperatura_c: [-60, 65],
  viento_velocidad_ms: [0, 150],
  viento_direccion_deg: [0, 360]
};

export const COLUMNAS = ['estacion_codigo', 'fecha_hora', 'pm25', 'pm10', 'no2', 'so2', 'co', 'o3', 'temperatura_c', 'viento_velocidad_ms', 'viento_direccion_deg'];

const ALIAS = {
  estacion: 'estacion_codigo', codigo: 'estacion_codigo', codigo_estacion: 'estacion_codigo',
  fecha: 'fecha_hora', fechahora: 'fecha_hora', fecha_y_hora: 'fecha_hora',
  temperatura: 'temperatura_c', temp: 'temperatura_c',
  viento: 'viento_velocidad_ms', viento_velocidad: 'viento_velocidad_ms', velocidad_viento: 'viento_velocidad_ms',
  direccion: 'viento_direccion_deg', viento_direccion: 'viento_direccion_deg', direccion_viento: 'viento_direccion_deg'
};

function normalizarEncabezado(h) {
  const s = String(h ?? '')
    .toLowerCase()
    .replace(/₂/g, '2').replace(/₃/g, '3')
    .normalize('NFD').replace(/[̀-ͯ]/g, '')
    .replace(/[.\s-]+/g, m => (m === '.' ? '' : '_'))
    .replace(/[^a-z0-9_]/g, '')
    .replace(/^_+|_+$/g, '');
  return ALIAS[s] || s;
}

/** Parser CSV mínimo con comillas y separador , o ; */
function parseCSV(texto) {
  const limpio = texto.replace(/^﻿/, '');
  const primera = limpio.split(/\r?\n/)[0] || '';
  const sep = (primera.match(/;/g) || []).length > (primera.match(/,/g) || []).length ? ';' : ',';
  const filas = [];
  let fila = [], campo = '', comillas = false;
  for (let i = 0; i < limpio.length; i++) {
    const c = limpio[i];
    if (comillas) {
      if (c === '"' && limpio[i + 1] === '"') { campo += '"'; i++; }
      else if (c === '"') comillas = false;
      else campo += c;
    } else if (c === '"') comillas = true;
    else if (c === sep) { fila.push(campo); campo = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && limpio[i + 1] === '\n') i++;
      fila.push(campo); campo = '';
      if (fila.some(x => x.trim() !== '')) filas.push(fila);
      fila = [];
    } else campo += c;
  }
  fila.push(campo);
  if (fila.some(x => x.trim() !== '')) filas.push(fila);
  return filas;
}

async function leerFilas(archivo) {
  const nombre = archivo.name.toLowerCase();
  if (nombre.endsWith('.csv') || nombre.endsWith('.txt')) return parseCSV(await archivo.text());
  if (nombre.endsWith('.xlsx')) {
    const { default: readXlsxFile } = await import('read-excel-file');
    return readXlsxFile(archivo);
  }
  throw new Error('Formato no soportado. Usa un archivo .csv o .xlsx');
}

function aISO(v) {
  if (v instanceof Date) return Number.isNaN(v.getTime()) ? null : v.toISOString();
  const s = String(v ?? '').trim();
  if (!s) return null;
  // dd/mm/yyyy hh:mm  (formato común en México)
  const m = s.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?:[ T](\d{1,2}):(\d{2}))?/);
  const d = m ? new Date(+m[3], +m[2] - 1, +m[1], +(m[4] || 0), +(m[5] || 0)) : new Date(s);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

/**
 * Devuelve { filas: [{n, datos, errores[]}], validas, invalidas, columnasFaltantes }
 */
export async function leerYValidar(archivo, estaciones) {
  const crudo = await leerFilas(archivo);
  if (crudo.length < 2) throw new Error('El archivo está vacío o no tiene filas de datos.');
  const enc = crudo[0].map(normalizarEncabezado);
  const faltantes = ['estacion_codigo', 'fecha_hora'].filter(c => !enc.includes(c));
  const codigos = new Set(estaciones.map(e => e.codigo.toUpperCase()));

  const filas = crudo.slice(1).map((celdas, i) => {
    const obj = {};
    enc.forEach((h, k) => { if (COLUMNAS.includes(h)) obj[h] = celdas[k]; });
    const errores = [];
    const datos = {};

    const cod = String(obj.estacion_codigo ?? '').trim().toUpperCase();
    if (!cod) errores.push('Falta código de estación');
    else if (!codigos.has(cod)) errores.push(`Estación "${cod}" no existe`);
    datos.estacion_codigo = cod;

    const iso = aISO(obj.fecha_hora);
    if (!iso) errores.push('Fecha/hora inválida');
    datos.fecha_hora = iso;

    let algunValor = false;
    for (const [campo, [min, max]] of Object.entries(RANGOS)) {
      const bruto = obj[campo];
      if (bruto === undefined || bruto === null || String(bruto).trim() === '') { datos[campo] = null; continue; }
      const n = Number(String(bruto).replace(',', '.'));
      if (Number.isNaN(n)) errores.push(`${campo}: no es numérico`);
      else if (n < min || n > max) errores.push(`${campo}: fuera de rango (${min}–${max})`);
      else { datos[campo] = n; if (CONTAMINANTES.some(c => c.id === campo)) algunValor = true; }
    }
    if (!algunValor && !errores.length) errores.push('No trae ninguna concentración de contaminante');
    return { n: i + 2, datos, errores };
  });

  return {
    filas,
    columnasFaltantes: faltantes,
    validas: filas.filter(f => !f.errores.length).length,
    invalidas: filas.filter(f => f.errores.length).length
  };
}

export function plantillaCSV(estaciones) {
  const cod = estaciones[0]?.codigo || 'EST-01';
  const hoy = new Date();
  const f = h => { const d = new Date(hoy); d.setHours(h, 0, 0, 0); return d.toISOString().slice(0, 16).replace('T', ' '); };
  return [
    COLUMNAS.join(','),
    `${cod},${f(8)},21.4,48.2,30.1,9.5,1.2,38.0,27.5,2.8,140`,
    `${cod},${f(14)},25.9,55.0,34.8,10.2,1.5,52.3,31.0,3.4,95`
  ].join('\n');
}
