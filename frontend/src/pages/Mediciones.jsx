import React, { useCallback, useMemo, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';
import { CheckCircle2, FileSpreadsheet, Loader2, UploadCloud, Download, AlertTriangle } from 'lucide-react';
import { PageHeader, Spinner } from '../components/ui';
import { useData } from '../context/DataContext';
import { crearMedicion, importarMediciones } from '../lib/api';
import { CONTAMINANTES } from '../lib/constants';
import { RANGOS, leerYValidar, plantillaCSV } from '../lib/importar';

const aLocalInput = (d = new Date()) => {
  const p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
};

const CAMPOS_MET = [
  { id: 'temperatura_c', label: 'Temperatura', unidad: '°C' },
  { id: 'viento_velocidad_ms', label: 'Velocidad del viento', unidad: 'm/s' },
  { id: 'viento_direccion_deg', label: 'Dirección del viento', unidad: '° (0–360)' }
];

function FormularioRapido({ estaciones, onGuardado }) {
  const activas = estaciones.filter(e => e.activa);
  const { register, handleSubmit, reset, formState: { errors, isSubmitting }, setError } = useForm({
    defaultValues: { estacion_id: '', fecha_hora: aLocalInput() }
  });
  const [ok, setOk] = useState(false);

  const regla = campo => ({
    validate: v => {
      if (v === '' || v == null) return true;
      const n = Number(v);
      if (Number.isNaN(n)) return 'Debe ser numérico';
      const [min, max] = RANGOS[campo];
      return (n >= min && n <= max) || `Rango permitido: ${min} a ${max}`;
    }
  });

  async function enviar(v) {
    setOk(false);
    if (!CONTAMINANTES.some(c => v[c.id] !== '' && v[c.id] != null)) {
      return setError('root', { message: 'Captura al menos una concentración de contaminante.' });
    }
    const body = { estacion_id: Number(v.estacion_id), fecha_hora: v.fecha_hora.length === 16 ? `${v.fecha_hora}:00` : v.fecha_hora };
    [...CONTAMINANTES.map(c => c.id), ...CAMPOS_MET.map(c => c.id)].forEach(k => { body[k] = v[k] === '' || v[k] == null ? null : Number(v[k]); });
    try {
      await crearMedicion(body);
      await onGuardado();
      setOk(true);
      reset({ estacion_id: v.estacion_id, fecha_hora: aLocalInput() });
    } catch (e) {
      setError('root', { message: e.message || 'No se pudo guardar la medición' });
    }
  }

  return (
    <form onSubmit={handleSubmit(enviar)} className="space-y-6" noValidate>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="estacion_id">Estación</label>
          <select id="estacion_id" className="input" {...register('estacion_id', { required: 'Selecciona una estación' })}>
            <option value="">— Selecciona —</option>
            {activas.map(e => <option key={e.id} value={e.id}>{e.codigo} · {e.nombre}</option>)}
          </select>
          {errors.estacion_id && <p className="err">{errors.estacion_id.message}</p>}
        </div>
        <div>
          <label className="label" htmlFor="fecha_hora">Fecha y hora</label>
          <input id="fecha_hora" type="datetime-local" className="input" {...register('fecha_hora', { required: 'Obligatorio' })} />
          {errors.fecha_hora && <p className="err">{errors.fecha_hora.message}</p>}
        </div>
      </div>

      <fieldset>
        <legend className="mb-2 text-sm font-semibold text-white">Contaminantes</legend>
        <div className="grid gap-4 sm:grid-cols-3">
          {CONTAMINANTES.map(c => (
            <div key={c.id}>
              <label className="label" htmlFor={c.id}>{c.label} <span className="normal-case text-slate-500">({c.unidad})</span></label>
              <input id={c.id} inputMode="decimal" className="input" placeholder="0.0" {...register(c.id, regla(c.id))} />
              {errors[c.id] && <p className="err">{errors[c.id].message}</p>}
            </div>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-sm font-semibold text-white">Meteorología</legend>
        <div className="grid gap-4 sm:grid-cols-3">
          {CAMPOS_MET.map(c => (
            <div key={c.id}>
              <label className="label" htmlFor={c.id}>{c.label} <span className="normal-case text-slate-500">({c.unidad})</span></label>
              <input id={c.id} inputMode="decimal" className="input" placeholder="0.0" {...register(c.id, regla(c.id))} />
              {errors[c.id] && <p className="err">{errors[c.id].message}</p>}
            </div>
          ))}
        </div>
      </fieldset>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          {errors.root && <p className="err" role="alert">{errors.root.message}</p>}
          {ok && <p className="flex items-center gap-1.5 text-sm text-emerald-400"><CheckCircle2 className="h-4 w-4" /> Medición guardada correctamente.</p>}
        </div>
        <button className="btn-primary" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />} Guardar medición
        </button>
      </div>
    </form>
  );
}

function ImportarArchivo({ estaciones, onGuardado }) {
  const [arrastrando, setArrastrando] = useState(false);
  const [archivo, setArchivo] = useState(null);
  const [leyendo, setLeyendo] = useState(false);
  const [resultado, setResultado] = useState(null);
  const [error, setError] = useState('');
  const [importando, setImportando] = useState(false);
  const [listo, setListo] = useState(null);
  const inputRef = useRef(null);

  const procesar = useCallback(async f => {
    if (!f) return;
    setError(''); setResultado(null); setListo(null); setArchivo(f); setLeyendo(true);
    try {
      setResultado(await leerYValidar(f, estaciones));
    } catch (e) {
      setError(e.message || 'No se pudo leer el archivo');
    } finally {
      setLeyendo(false);
    }
  }, [estaciones]);

  async function importar() {
    const validas = resultado.filas.filter(f => !f.errores.length).map(f => f.datos);
    setImportando(true);
    try {
      const r = await importarMediciones(validas, archivo);
      await onGuardado();
      setListo({ n: r.importadas ?? validas.length, errores: r.errores_fila || [] });
      setResultado(null); setArchivo(null);
    } catch (e) {
      setError(e.message || 'No se pudo importar');
    } finally {
      setImportando(false);
    }
  }

  function bajarPlantilla() {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([plantillaCSV(estaciones)], { type: 'text/csv' }));
    a.download = 'plantilla_mediciones.csv';
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const conError = useMemo(() => resultado?.filas.filter(f => f.errores.length) ?? [], [resultado]);

  return (
    <div className="space-y-5">
      <div
        onDragOver={e => { e.preventDefault(); setArrastrando(true); }}
        onDragLeave={() => setArrastrando(false)}
        onDrop={e => { e.preventDefault(); setArrastrando(false); procesar(e.dataTransfer.files?.[0]); }}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={e => (e.key === 'Enter' || e.key === ' ') && inputRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-6 py-10 text-center transition ${
          arrastrando ? 'border-sky-400 bg-sky-500/10' : 'border-slate-700 hover:border-slate-500 hover:bg-slate-800/40'
        }`}
      >
        <UploadCloud className="h-10 w-10 text-sky-400" />
        <p className="font-medium text-white">Arrastra aquí tu archivo CSV o Excel (.xlsx)</p>
        <p className="text-sm text-slate-400">o haz clic para seleccionarlo</p>
        <input ref={inputRef} type="file" accept=".csv,.txt,.xlsx" className="hidden" onChange={e => { procesar(e.target.files?.[0]); e.target.value = ''; }} />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-slate-400">
        <p>Columnas: <span className="font-mono text-xs text-slate-300">estacion_codigo, fecha_hora, pm25, pm10, no2, so2, co, o3, temperatura_c, viento_velocidad_ms, viento_direccion_deg</span></p>
        <button className="btn-ghost !py-1.5" onClick={bajarPlantilla}><Download className="h-4 w-4" /> Plantilla CSV</button>
      </div>

      {leyendo && <Spinner texto="Leyendo y validando archivo..." />}
      {error && <p className="err flex items-center gap-1.5" role="alert"><AlertTriangle className="h-4 w-4" /> {error}</p>}
      {listo != null && (
        <p className="flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          <CheckCircle2 className="h-4 w-4" /> Se importaron {listo.n} mediciones.{listo.errores.length > 0 && ` El servidor rechazó ${listo.errores.length} fila(s).`}
        </p>
      )}

      {resultado && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3 rounded-lg bg-slate-950 p-4">
            <FileSpreadsheet className="h-5 w-5 text-sky-400" />
            <span className="text-sm font-medium text-white">{archivo?.name}</span>
            <span className="text-sm text-emerald-400">{resultado.validas} válidas</span>
            <span className={`text-sm ${resultado.invalidas ? 'text-red-400' : 'text-slate-500'}`}>{resultado.invalidas} con errores</span>
          </div>

          {resultado.columnasFaltantes.length > 0 && (
            <p className="err">Faltan columnas obligatorias: {resultado.columnasFaltantes.join(', ')}</p>
          )}

          {conError.length > 0 && (
            <div className="max-h-48 overflow-y-auto rounded-lg border border-red-500/30 bg-red-950/20 p-3 text-sm">
              <p className="mb-1 font-medium text-red-300">Filas que no se importarán:</p>
              <ul className="space-y-0.5 text-xs text-red-200/90">
                {conError.slice(0, 50).map(f => <li key={f.n}>Fila {f.n}: {f.errores.join('; ')}</li>)}
              </ul>
            </div>
          )}

          <div className="overflow-x-auto rounded-lg border border-slate-800">
            <table className="w-full min-w-[640px]">
              <thead className="bg-slate-950/50">
                <tr>{['Fila', 'Estación', 'Fecha', 'PM2.5', 'PM10', 'NO₂', 'SO₂', 'CO', 'O₃', 'Estado'].map(h => <th key={h} className="th">{h}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {resultado.filas.slice(0, 15).map(f => (
                  <tr key={f.n} className={f.errores.length ? 'bg-red-950/20' : ''}>
                    <td className="td">{f.n}</td>
                    <td className="td font-mono text-xs">{f.datos.estacion_codigo}</td>
                    <td className="td whitespace-nowrap text-xs">{f.datos.fecha_hora ? new Date(f.datos.fecha_hora).toLocaleString('es-MX') : '—'}</td>
                    {['pm25', 'pm10', 'no2', 'so2', 'co', 'o3'].map(k => <td key={k} className="td">{f.datos[k] ?? '—'}</td>)}
                    <td className="td">{f.errores.length ? <span className="text-red-400">Error</span> : <span className="text-emerald-400">OK</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {resultado.filas.length > 15 && <p className="text-xs text-slate-500">Mostrando 15 de {resultado.filas.length} filas.</p>}

          <div className="flex justify-end">
            <button className="btn-primary" onClick={importar} disabled={importando || resultado.validas === 0 || resultado.columnasFaltantes.length > 0}>
              {importando && <Loader2 className="h-4 w-4 animate-spin" />} Importar {resultado.validas} filas válidas
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function Mediciones() {
  const { estaciones, cargando, recargar } = useData();
  const [tab, setTab] = useState('form');

  return (
    <div className="mx-auto max-w-4xl p-4 md:p-8">
      <PageHeader titulo="Carga de mediciones y meteorología" subtitulo="Captura manual o importación masiva desde Excel / CSV." />
      <div className="card">
        <div className="mb-6 flex gap-1 rounded-lg bg-slate-950 p-1">
          {[['form', 'Formulario Rápido'], ['importar', 'Importar Excel/CSV']].map(([k, l]) => (
            <button key={k} onClick={() => setTab(k)} className={`flex-1 rounded-md py-2 text-sm font-medium transition ${tab === k ? 'bg-slate-700 text-white' : 'text-slate-400 hover:text-white'}`}>{l}</button>
          ))}
        </div>
        {cargando && !estaciones.length ? <Spinner texto="Cargando estaciones..." /> : tab === 'form'
          ? <FormularioRapido estaciones={estaciones} onGuardado={recargar} />
          : <ImportarArchivo estaciones={estaciones} onGuardado={recargar} />}
      </div>
    </div>
  );
}
