import React, { useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Plus, Search, History, Download, Loader2 } from 'lucide-react';
import { PageHeader, Badge, Modal, Spinner, Vacio } from '../components/ui';
import DibujaPoligono from '../components/DibujaPoligono';
import { useData } from '../context/DataContext';
import { crearEstacion, actualizarEstacion, crearZona } from '../lib/api';
import { fmtFecha } from '../lib/constants';

function Switch({ checked, onChange, disabled }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative h-6 w-11 rounded-full transition ${checked ? 'bg-emerald-500' : 'bg-slate-700'} disabled:opacity-50`}
    >
      <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white transition-all ${checked ? 'left-[22px]' : 'left-0.5'}`} />
    </button>
  );
}

function FormEstacion({ onGuardado }) {
  const { register, handleSubmit, formState: { errors, isSubmitting }, setError } = useForm({
    defaultValues: { codigo: '', nombre: '', descripcion: '', ubicacion_texto: '', latitud: '', longitud: '', elevacion_msnm: '' }
  });

  async function enviar(v) {
    try {
      await crearEstacion({
        codigo: v.codigo.trim().toUpperCase(),
        nombre: v.nombre.trim(),
        descripcion: v.descripcion.trim(),
        ubicacion_texto: v.ubicacion_texto.trim(),
        latitud: Number(v.latitud),
        longitud: Number(v.longitud),
        elevacion_msnm: Number(v.elevacion_msnm)
      });
      onGuardado();
    } catch (e) {
      setError('root', { message: e.message || 'No se pudo guardar la estación' });
    }
  }

  const num = (min, max, nombre) => ({
    required: 'Obligatorio',
    validate: v => (!Number.isNaN(Number(v)) && Number(v) >= min && Number(v) <= max) || `${nombre} debe estar entre ${min} y ${max}`
  });

  return (
    <form onSubmit={handleSubmit(enviar)} className="grid gap-4 sm:grid-cols-2" noValidate>
      <div>
        <label className="label" htmlFor="codigo">Código</label>
        <input id="codigo" className="input" placeholder="EST-07" {...register('codigo', { required: 'Obligatorio', maxLength: { value: 30, message: 'Máximo 30 caracteres' } })} />
        {errors.codigo && <p className="err">{errors.codigo.message}</p>}
      </div>
      <div>
        <label className="label" htmlFor="nombre">Nombre</label>
        <input id="nombre" className="input" placeholder="Ej. Plaza Norte" {...register('nombre', { required: 'Obligatorio' })} />
        {errors.nombre && <p className="err">{errors.nombre.message}</p>}
      </div>
      <div className="sm:col-span-2">
        <label className="label" htmlFor="descripcion">Descripción</label>
        <input id="descripcion" className="input" {...register('descripcion')} />
      </div>
      <div className="sm:col-span-2">
        <label className="label" htmlFor="ubicacion_texto">Ubicación (texto)</label>
        <input id="ubicacion_texto" className="input" placeholder="Calle, colonia, referencia" {...register('ubicacion_texto')} />
      </div>
      <div>
        <label className="label" htmlFor="latitud">Latitud</label>
        <input id="latitud" className="input" inputMode="decimal" placeholder="16.7530" {...register('latitud', num(-90, 90, 'La latitud'))} />
        {errors.latitud && <p className="err">{errors.latitud.message}</p>}
      </div>
      <div>
        <label className="label" htmlFor="longitud">Longitud</label>
        <input id="longitud" className="input" inputMode="decimal" placeholder="-93.1156" {...register('longitud', num(-180, 180, 'La longitud'))} />
        {errors.longitud && <p className="err">{errors.longitud.message}</p>}
      </div>
      <div>
        <label className="label" htmlFor="elevacion_msnm">Elevación (m.s.n.m.)</label>
        <input id="elevacion_msnm" className="input" inputMode="decimal" placeholder="530" {...register('elevacion_msnm', num(-500, 9000, 'La elevación'))} />
        {errors.elevacion_msnm && <p className="err">{errors.elevacion_msnm.message}</p>}
      </div>
      <div className="flex items-end sm:col-span-2">
        <div className="flex-1">{errors.root && <p className="err" role="alert">{errors.root.message}</p>}</div>
        <button className="btn-primary" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />} Guardar estación
        </button>
      </div>
    </form>
  );
}

function FormZona({ estaciones, onGuardado }) {
  const [feature, setFeature] = useState(null);
  const [nombre, setNombre] = useState('');
  const [descripcion, setDescripcion] = useState('');
  const [elev, setElev] = useState('');
  const [error, setError] = useState('');
  const [guardando, setGuardando] = useState(false);

  async function guardar() {
    setError('');
    if (!nombre.trim()) return setError('Escribe un nombre para la zona.');
    if (!feature) return setError('Dibuja al menos 3 vértices en el mapa.');
    setGuardando(true);
    try {
      await crearZona({
        nombre: nombre.trim(),
        descripcion: descripcion.trim(),
        elevacion_promedio_msnm: elev === '' ? null : Number(elev),
        geojson: feature
      });
      onGuardado();
    } catch (e) {
      setError(e.message || 'No se pudo guardar la zona');
    } finally {
      setGuardando(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="sm:col-span-2">
          <label className="label" htmlFor="zn">Nombre de la zona</label>
          <input id="zn" className="input" value={nombre} onChange={e => setNombre(e.target.value)} placeholder="Ej. Corredor industrial" />
        </div>
        <div>
          <label className="label" htmlFor="ze">Elevación prom. (m)</label>
          <input id="ze" className="input" inputMode="decimal" value={elev} onChange={e => setElev(e.target.value)} placeholder="560" />
        </div>
        <div className="sm:col-span-3">
          <label className="label" htmlFor="zd">Descripción</label>
          <input id="zd" className="input" value={descripcion} onChange={e => setDescripcion(e.target.value)} />
        </div>
      </div>
      <DibujaPoligono onChange={setFeature} estaciones={estaciones} />
      {error && <p className="err" role="alert">{error}</p>}
      <div className="flex justify-end">
        <button className="btn-primary" onClick={guardar} disabled={guardando}>
          {guardando && <Loader2 className="h-4 w-4 animate-spin" />} Guardar polígono (GeoJSON)
        </button>
      </div>
    </div>
  );
}

function descargarGeoJSON(zona) {
  const blob = new Blob([JSON.stringify({ ...zona.geojson, properties: { nombre: zona.nombre } }, null, 2)], { type: 'application/geo+json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `${zona.nombre.replace(/\s+/g, '_')}.geojson`;
  a.click();
  URL.revokeObjectURL(a.href);
}

export default function Estaciones() {
  const { estaciones, zonas, mediciones, cargando, recargar } = useData();
  const [busqueda, setBusqueda] = useState('');
  const [modal, setModal] = useState(null); // 'estacion' | 'zona' | null
  const [tab, setTab] = useState('manual');
  const [historial, setHistorial] = useState(null);
  const [trabajando, setTrabajando] = useState(null);
  const [errorEstado, setErrorEstado] = useState('');

  const filtradas = useMemo(() => {
    const q = busqueda.trim().toLowerCase();
    return estaciones.filter(e => !q || [e.codigo, e.nombre, e.ubicacion_texto].some(t => t?.toLowerCase().includes(q)));
  }, [estaciones, busqueda]);

  async function alternar(e, activa) {
    setTrabajando(e.id);
    setErrorEstado('');
    try { await actualizarEstacion(e.id, { activa }); await recargar(); } catch (err) { setErrorEstado(err.message || 'No se pudo cambiar el estado'); } finally { setTrabajando(null); }
  }

  const medsHistorial = useMemo(
    () => (historial ? mediciones.filter(m => m.estacion_id === historial.id).sort((a, b) => b.fecha_hora.localeCompare(a.fecha_hora)).slice(0, 20) : []),
    [historial, mediciones]
  );

  async function cerrarYRecargar() { setModal(null); await recargar(); }

  return (
    <div className="mx-auto max-w-6xl p-4 md:p-8">
      <PageHeader titulo="Gestión de estaciones y polígonos" subtitulo="Alta de estaciones, activación y delimitación de zonas de estudio.">
        <button className="btn-ghost" onClick={() => { setTab('poligono'); setModal('abierto'); }}>Dibujar polígono</button>
        <button className="btn-primary" onClick={() => { setTab('manual'); setModal('abierto'); }}><Plus className="h-4 w-4" /> Nueva estación</button>
      </PageHeader>

      {errorEstado && <p className="err mb-3" role="alert">{errorEstado}</p>}

      <div className="card !p-0 overflow-hidden">
        <div className="flex items-center gap-2 border-b border-slate-800 p-4">
          <Search className="h-4 w-4 text-slate-500" />
          <input className="w-full bg-transparent text-sm outline-none placeholder-slate-500" placeholder="Buscar por código, nombre o ubicación..." value={busqueda} onChange={e => setBusqueda(e.target.value)} aria-label="Buscar estaciones" />
        </div>
        {cargando && !estaciones.length ? (
          <div className="p-8"><Spinner texto="Cargando estaciones..." /></div>
        ) : filtradas.length === 0 ? (
          <Vacio titulo="No hay estaciones" detalle={busqueda ? 'Ninguna coincide con la búsqueda.' : 'Registra la primera estación con “Nueva estación”.'} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px]">
              <thead className="bg-slate-950/50">
                <tr>
                  <th className="th">Código</th><th className="th">Estación</th><th className="th">Lat / Lon</th>
                  <th className="th text-right">m.s.n.m.</th><th className="th">Estado</th><th className="th text-right">Activa</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {filtradas.map(e => (
                  <tr key={e.id} className="hover:bg-slate-800/40">
                    <td className="td font-mono text-xs">{e.codigo}</td>
                    <td className="td">
                      <p className="font-medium text-white">{e.nombre}</p>
                      <p className="text-xs text-slate-400">{e.ubicacion_texto}</p>
                    </td>
                    <td className="td font-mono text-xs">{Number(e.latitud).toFixed(4)}, {Number(e.longitud).toFixed(4)}</td>
                    <td className="td text-right">{e.elevacion_msnm}</td>
                    <td className="td">{e.activa ? <Badge color="#22c55e">Activa</Badge> : <Badge color="#94a3b8">Inactiva</Badge>}</td>
                    <td className="td">
                      <div className="flex items-center justify-end gap-3">
                        <button className="text-slate-400 hover:text-sky-300" title="Ver historial" onClick={() => setHistorial(e)}><History className="h-4 w-4" /></button>
                        <Switch checked={!!e.activa} disabled={trabajando === e.id} onChange={v => alternar(e, v)} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <h2 className="mb-3 mt-8 text-lg font-semibold text-white">Zonas de estudio (polígonos)</h2>
      {zonas.length === 0 ? (
        <div className="card"><Vacio titulo="Sin polígonos" detalle="Dibuja una zona sobre el mapa para delimitar el área de estudio." /></div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {zonas.map(z => (
            <div key={z.id} className="card flex flex-col justify-between gap-3">
              <div>
                <p className="font-medium text-white">{z.nombre}</p>
                <p className="text-xs text-slate-400">{z.descripcion || 'Sin descripción'}</p>
                <p className="mt-2 text-xs text-slate-400">{z.geojson.geometry.coordinates[0].length - 1} vértices{z.elevacion_promedio_msnm != null ? ` · ${z.elevacion_promedio_msnm} m.s.n.m.` : ''}</p>
              </div>
              <button className="btn-ghost !py-1.5" onClick={() => descargarGeoJSON(z)}><Download className="h-4 w-4" /> GeoJSON</button>
            </div>
          ))}
        </div>
      )}

      <Modal abierto={modal === 'abierto'} onCerrar={() => setModal(null)} titulo={tab === 'manual' ? 'Nueva estación' : 'Dibujar polígono de zona'} ancho="max-w-3xl">
        <div className="mb-5 flex gap-1 rounded-lg bg-slate-950 p-1">
          {[['manual', 'Alta manual'], ['poligono', 'Dibujar polígono']].map(([k, l]) => (
            <button key={k} onClick={() => setTab(k)} className={`flex-1 rounded-md py-1.5 text-sm font-medium ${tab === k ? 'bg-slate-700 text-white' : 'text-slate-400 hover:text-white'}`}>{l}</button>
          ))}
        </div>
        {tab === 'manual' ? <FormEstacion onGuardado={cerrarYRecargar} /> : <FormZona estaciones={estaciones} onGuardado={cerrarYRecargar} />}
      </Modal>

      <Modal abierto={!!historial} onCerrar={() => setHistorial(null)} titulo={`Historial · ${historial?.nombre || ''}`} ancho="max-w-4xl">
        {medsHistorial.length === 0 ? (
          <Vacio titulo="Sin mediciones" detalle="Esta estación aún no tiene registros." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px]">
              <thead><tr>{['Fecha', 'PM2.5', 'PM10', 'NO₂', 'SO₂', 'CO', 'O₃', '°C', 'Viento m/s'].map(h => <th key={h} className="th">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-slate-800">
                {medsHistorial.map(m => (
                  <tr key={m.id}>
                    <td className="td whitespace-nowrap">{fmtFecha(m.fecha_hora)}</td>
                    {['pm25', 'pm10', 'no2', 'so2', 'co', 'o3', 'temperatura_c', 'viento_velocidad_ms'].map(k => <td key={k} className="td">{m[k] ?? '—'}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-xs text-slate-500">Últimos {medsHistorial.length} registros.</p>
          </div>
        )}
      </Modal>
    </div>
  );
}
