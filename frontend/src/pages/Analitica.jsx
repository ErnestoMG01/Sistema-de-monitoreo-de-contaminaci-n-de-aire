import React, { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, TrendingDown, TrendingUp, Gauge, ShieldCheck, FileText, FileSpreadsheet, Loader2 } from 'lucide-react';
import {
  ResponsiveContainer, LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend
} from 'recharts';
import { PageHeader, Spinner, NivelBadge, Vacio } from '../components/ui';
import { useData } from '../context/DataContext';
import { descargarReporte } from '../lib/api';
import { CONTAMINANTES, getContaminante, nivelDe, nivelIndex } from '../lib/constants';

const COLOR_A = '#38bdf8';
const COLOR_B = '#f59e0b';

const dayKey = iso => {
  const d = new Date(iso);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
const etiquetaDia = k => {
  const [y, m, d] = k.split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString('es-MX', { weekday: 'short', day: 'numeric', month: 'short' });
};
const hora = iso => `${String(new Date(iso).getHours()).padStart(2, '0')}:00`;
const prom = a => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : null);
const f1 = n => (n == null ? '—' : n.toFixed(1));

/** Estadísticas de un día para un contaminante, solo estaciones activas. */
function estadisticasDia(mediciones, activasIds, estaciones, dia, c) {
  const filas = mediciones.filter(m => activasIds.has(m.estacion_id) && dayKey(m.fecha_hora) === dia && m[c] != null);
  if (!filas.length) return null;
  const vals = filas.map(m => Number(m[c]));
  const max = filas.reduce((a, b) => (Number(b[c]) > Number(a[c]) ? b : a));
  const min = filas.reduce((a, b) => (Number(b[c]) < Number(a[c]) ? b : a));
  const porEstacion = estaciones
    .filter(e => activasIds.has(e.id))
    .map(e => {
      const v = filas.filter(m => m.estacion_id === e.id);
      const nums = v.map(m => Number(m[c]));
      const pico = v.length ? v.reduce((a, b) => (Number(b[c]) > Number(a[c]) ? b : a)) : null;
      return { id: e.id, codigo: e.codigo, nombre: e.nombre, promedio: prom(nums), maximo: nums.length ? Math.max(...nums) : null, horaPico: pico ? hora(pico.fecha_hora) : null };
    });
  return {
    max: Math.max(...vals), min: Math.min(...vals), promedio: prom(vals),
    estMax: estaciones.find(e => e.id === max.estacion_id), estMin: estaciones.find(e => e.id === min.estacion_id),
    n: filas.length, filas, porEstacion
  };
}

function Kpi({ titulo, valor, unidad, detalle, icono: Icon, color, delta }) {
  return (
    <div className="card">
      <div className="mb-3 flex items-center justify-between">
        <p className="text-sm text-slate-400">{titulo}</p>
        <span className="grid h-9 w-9 place-items-center rounded-lg" style={{ background: color + '22', color }}><Icon className="h-5 w-5" /></span>
      </div>
      <p className="text-3xl font-semibold text-white">{f1(valor)} <span className="text-base font-normal text-slate-400">{unidad}</span></p>
      <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
        <span className="truncate">{detalle}</span>
        {delta != null && (
          <span className={`flex items-center gap-0.5 font-medium ${delta > 0 ? 'text-red-400' : delta < 0 ? 'text-emerald-400' : 'text-slate-400'}`}>
            {delta > 0 ? <ArrowUp className="h-3 w-3" /> : delta < 0 ? <ArrowDown className="h-3 w-3" /> : null}
            {Math.abs(delta).toFixed(1)} vs fecha B
          </span>
        )}
      </div>
    </div>
  );
}

const tooltipStyle = { background: '#0f172a', border: '1px solid #334155', borderRadius: 8, color: '#e2e8f0', fontSize: 12 };

export default function Analitica() {
  const { estaciones, mediciones, umbrales, cargando } = useData();
  const [contaminante, setContaminante] = useState('pm25');
  const [fa, setFa] = useState(null);
  const [fb, setFb] = useState(null);
  const [soloAlerta, setSoloAlerta] = useState(true);
  const [descargando, setDescargando] = useState(null);
  const [errReporte, setErrReporte] = useState('');
  const info = getContaminante(contaminante);

  const dias = useMemo(() => [...new Set(mediciones.map(m => dayKey(m.fecha_hora)))].sort(), [mediciones]);
  const A = fa ?? dias[dias.length - 1];
  const B = fb ?? dias[dias.length - 2] ?? dias[dias.length - 1];

  const activas = useMemo(() => new Set(estaciones.filter(e => e.activa).map(e => e.id)), [estaciones]);
  const sA = useMemo(() => (A ? estadisticasDia(mediciones, activas, estaciones, A, contaminante) : null), [mediciones, activas, estaciones, A, contaminante]);
  const sB = useMemo(() => (B ? estadisticasDia(mediciones, activas, estaciones, B, contaminante) : null), [mediciones, activas, estaciones, B, contaminante]);

  const serieHoras = useMemo(() => {
    const horas = new Set();
    const mapa = d => {
      const o = {};
      (d?.filas || []).forEach(m => { (o[hora(m.fecha_hora)] ||= []).push(Number(m[contaminante])); horas.add(hora(m.fecha_hora)); });
      return o;
    };
    const a = mapa(sA), b = mapa(sB);
    return [...horas].sort().map(h => ({ hora: h, A: a[h] ? Number(prom(a[h]).toFixed(2)) : null, B: b[h] ? Number(prom(b[h]).toFixed(2)) : null }));
  }, [sA, sB, contaminante]);

  const serieEstaciones = useMemo(() => {
    const idxB = Object.fromEntries((sB?.porEstacion || []).map(e => [e.id, e]));
    return (sA?.porEstacion || []).map(e => ({
      estacion: e.codigo,
      A: e.promedio != null ? Number(e.promedio.toFixed(2)) : null,
      B: idxB[e.id]?.promedio != null ? Number(idxB[e.id].promedio.toFixed(2)) : null
    }));
  }, [sA, sB]);

  const criticas = useMemo(() => {
    const lista = (sA?.porEstacion || [])
      .filter(e => e.maximo != null)
      .map(e => ({ ...e, idx: nivelIndex(e.maximo, contaminante, umbrales), nivel: nivelDe(e.maximo, contaminante, umbrales) }))
      .sort((x, y) => y.maximo - x.maximo);
    return soloAlerta ? lista.filter(e => e.idx >= 2) : lista;
  }, [sA, contaminante, umbrales, soloAlerta]);

  async function bajarReporte(formato) {
    setErrReporte('');
    setDescargando(formato);
    try {
      await descargarReporte({
        formato, contaminante, etiqueta: info.label, unidad: info.unidad, dia: A,
        filasDemo: (sA?.porEstacion || []).filter(e => e.maximo != null).map(e => ({
          codigo: e.codigo, nombre: e.nombre, promedio: e.promedio, maximo: e.maximo,
          nivel: nivelDe(e.maximo, contaminante, umbrales)?.label
        }))
      });
    } catch (e) {
      setErrReporte(e.message || 'No se pudo descargar el reporte');
    } finally {
      setDescargando(null);
    }
  }

  if (cargando && !mediciones.length) {
    return <div className="grid h-full place-items-center"><Spinner texto="Cargando datos de analítica..." /></div>;
  }
  if (!dias.length) {
    return <div className="p-8"><Vacio titulo="Sin mediciones" detalle="Aún no hay datos para analizar. Un técnico debe registrar mediciones." /></div>;
  }

  const delta = (a, b) => (a != null && b != null ? a - b : null);

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-4 md:p-8">
      <PageHeader titulo="Analítica, zonas críticas y comparativa" subtitulo="Estadísticas por contaminante y comparación entre dos fechas.">
        <select className="input !w-auto" value={contaminante} onChange={e => setContaminante(e.target.value)} aria-label="Contaminante">
          {CONTAMINANTES.map(c => <option key={c.id} value={c.id}>{c.label} ({c.unidad})</option>)}
        </select>
        <button className="btn-ghost" onClick={() => bajarReporte('pdf')} disabled={!!descargando || !sA}>
          {descargando === 'pdf' ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />} Reporte PDF
        </button>
        <button className="btn-ghost" onClick={() => bajarReporte('csv')} disabled={!!descargando || !sA}>
          {descargando === 'csv' ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSpreadsheet className="h-4 w-4" />} Reporte CSV
        </button>
      </PageHeader>
      {errReporte && <p className="err -mt-3" role="alert">{errReporte}</p>}

      <div className="card grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="fa"><span className="mr-1.5 inline-block h-2 w-2 rounded-full" style={{ background: COLOR_A }} />Fecha A (principal)</label>
          <select id="fa" className="input" value={A} onChange={e => setFa(e.target.value)}>{dias.map(d => <option key={d} value={d}>{etiquetaDia(d)}</option>)}</select>
        </div>
        <div>
          <label className="label" htmlFor="fb"><span className="mr-1.5 inline-block h-2 w-2 rounded-full" style={{ background: COLOR_B }} />Fecha B (comparar)</label>
          <select id="fb" className="input" value={B} onChange={e => setFb(e.target.value)}>{dias.map(d => <option key={d} value={d}>{etiquetaDia(d)}</option>)}</select>
        </div>
      </div>

      {!sA ? (
        <div className="card"><Vacio titulo={`Sin datos de ${info.label} el ${etiquetaDia(A)}`} detalle="Elige otra fecha u otro contaminante." /></div>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <Kpi titulo="Concentración máxima" valor={sA.max} unidad={info.unidad} icono={TrendingUp} color="#ef4444" detalle={sA.estMax?.nombre} delta={delta(sA.max, sB?.max)} />
            <Kpi titulo="Concentración mínima" valor={sA.min} unidad={info.unidad} icono={TrendingDown} color="#22c55e" detalle={sA.estMin?.nombre} delta={delta(sA.min, sB?.min)} />
            <Kpi titulo="Promedio" valor={sA.promedio} unidad={info.unidad} icono={Gauge} color="#38bdf8" detalle={`${sA.n} mediciones`} delta={delta(sA.promedio, sB?.promedio)} />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="card">
              <p className="mb-3 font-medium text-white">Promedio por hora del día</p>
              <div className="h-72">
                <ResponsiveContainer>
                  <LineChart data={serieHoras} margin={{ top: 5, right: 10, left: -10, bottom: 0 }}>
                    <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                    <XAxis dataKey="hora" stroke="#64748b" fontSize={12} />
                    <YAxis stroke="#64748b" fontSize={12} />
                    <Tooltip contentStyle={tooltipStyle} formatter={v => `${v} ${info.unidad}`} />
                    <Legend formatter={v => (v === 'A' ? etiquetaDia(A) : etiquetaDia(B))} />
                    <Line type="monotone" dataKey="A" stroke={COLOR_A} strokeWidth={2.5} dot={{ r: 3 }} connectNulls />
                    <Line type="monotone" dataKey="B" stroke={COLOR_B} strokeWidth={2.5} dot={{ r: 3 }} connectNulls />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card">
              <p className="mb-3 font-medium text-white">Promedio por estación</p>
              <div className="h-72">
                <ResponsiveContainer>
                  <BarChart data={serieEstaciones} margin={{ top: 5, right: 10, left: -10, bottom: 0 }}>
                    <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                    <XAxis dataKey="estacion" stroke="#64748b" fontSize={12} />
                    <YAxis stroke="#64748b" fontSize={12} />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: '#1e293b' }} formatter={v => `${v} ${info.unidad}`} />
                    <Legend formatter={v => (v === 'A' ? etiquetaDia(A) : etiquetaDia(B))} />
                    <Bar dataKey="A" fill={COLOR_A} radius={[4, 4, 0, 0]} />
                    <Bar dataKey="B" fill={COLOR_B} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card !p-0 overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 p-4">
              <div>
                <p className="font-medium text-white">Zonas críticas · {etiquetaDia(A)}</p>
                <p className="text-xs text-slate-400">Estaciones ordenadas por su concentración máxima de {info.label}.</p>
              </div>
              <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-300">
                <input type="checkbox" className="accent-sky-500" checked={soloAlerta} onChange={e => setSoloAlerta(e.target.checked)} />
                Solo en alerta (Alto o peor)
              </label>
            </div>
            {criticas.length === 0 ? (
              <div className="flex flex-col items-center gap-2 py-10 text-center text-slate-400">
                <ShieldCheck className="h-9 w-9 text-emerald-500" />
                <p className="font-medium text-slate-200">Ninguna estación en alerta</p>
                <p className="text-sm">Todas las estaciones están en nivel Bueno o Moderado para {info.label}.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px]">
                  <thead className="bg-slate-950/50"><tr><th className="th">#</th><th className="th">Estación</th><th className="th text-right">Máximo</th><th className="th text-right">Promedio</th><th className="th">Hora pico</th><th className="th">Nivel</th></tr></thead>
                  <tbody className="divide-y divide-slate-800">
                    {criticas.map((e, i) => (
                      <tr key={e.id} className="hover:bg-slate-800/40">
                        <td className="td text-slate-500">{i + 1}</td>
                        <td className="td"><p className="font-medium text-white">{e.nombre}</p><p className="font-mono text-xs text-slate-500">{e.codigo}</p></td>
                        <td className="td text-right font-medium">{f1(e.maximo)} <span className="text-xs text-slate-500">{info.unidad}</span></td>
                        <td className="td text-right">{f1(e.promedio)}</td>
                        <td className="td">{e.horaPico}</td>
                        <td className="td"><NivelBadge nivel={e.nivel} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
