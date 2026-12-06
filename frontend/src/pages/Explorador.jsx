import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Box, Layers, Download, FileImage, FileText, Eye, EyeOff, Square, X } from 'lucide-react';
import Mapa3DContaminacion from '../components/Mapa3DContaminacion';
import { Spinner, NivelBadge } from '../components/ui';
import { useData } from '../context/DataContext';
import { getInterpolacion, fechasDisponibles, valoresEnFecha } from '../lib/api';
import { CONTAMINANTES, FONDOS, getContaminante, escalaLeyenda, nivelDe, fmtFecha } from '../lib/constants';

export default function Explorador() {
  const { estaciones, zonas, mediciones, umbrales, cargando, error } = useData();

  const [contaminante, setContaminante] = useState('pm25');
  const [metodo, setMetodo] = useState('idw');
  const [modo, setModo] = useState('3d');
  const [fondo, setFondo] = useState('satelite');
  const [mostrarMalla, setMostrarMalla] = useState(true);
  const [idx, setIdx] = useState(null);
  const [malla, setMalla] = useState({ malla: [], advertencia: null });
  const [calculando, setCalculando] = useState(false);
  const [errInterp, setErrInterp] = useState(null);
  const [seleccion, setSeleccion] = useState(null);
  const [menuExport, setMenuExport] = useState(false);
  const [exportando, setExportando] = useState(false);
  const exportRef = useRef(null);

  const info = getContaminante(contaminante);
  const fechas = useMemo(() => fechasDisponibles(mediciones), [mediciones]);
  const i = idx ?? fechas.length - 1;
  const fechaIso = fechas[i];

  const activas = useMemo(() => estaciones.filter(e => e.activa), [estaciones]);
  const conValor = useMemo(
    () => (fechaIso ? valoresEnFecha(mediciones, activas, contaminante, fechaIso) : []),
    [mediciones, activas, contaminante, fechaIso]
  );
  const sinDato = activas.length - conValor.length;

  // Pide la interpolación (con pequeña espera para no saturar mientras se mueve el slider)
  useEffect(() => {
    if (!fechaIso || conValor.length < 2) { setMalla({ malla: [], advertencia: null }); return; }
    let cancelado = false;
    setCalculando(true);
    setErrInterp(null);
    const t = setTimeout(async () => {
      try {
        const r = await getInterpolacion({ contaminante, metodo, fechaIso, estaciones, mediciones });
        if (!cancelado) setMalla(r);
      } catch (e) {
        if (!cancelado) setErrInterp(e.message || 'No se pudo calcular la interpolación');
      } finally {
        if (!cancelado) setCalculando(false);
      }
    }, 250);
    return () => { cancelado = true; clearTimeout(t); };
  }, [contaminante, metodo, fechaIso, estaciones, mediciones, conValor.length]);

  async function exportar(formato) {
    setMenuExport(false);
    if (!exportRef.current) return;
    setExportando(true);
    try {
      const { default: html2canvas } = await import('html2canvas');
      const canvas = await html2canvas(exportRef.current, {
        backgroundColor: '#020617',
        useCORS: true,
        scale: 1.5,
        ignoreElements: el => el.hasAttribute?.('data-export-ignore')
      });
      const nombre = `mapa_${contaminante}_${metodo}_${(fechaIso || '').slice(0, 10)}`;
      if (formato === 'png') {
        const a = document.createElement('a');
        a.href = canvas.toDataURL('image/png');
        a.download = `${nombre}.png`;
        a.click();
      } else {
        const { jsPDF } = await import('jspdf');
        const pdf = new jsPDF({ orientation: 'landscape', unit: 'pt', format: 'a4' });
        const W = pdf.internal.pageSize.getWidth();
        const H = pdf.internal.pageSize.getHeight();
        pdf.setFontSize(14);
        pdf.text(`Mapa de contaminación - ${info.label} (${metodo === 'idw' ? 'IDW' : 'Kriging'})`, 28, 30);
        pdf.setFontSize(10);
        pdf.text(`Fecha: ${fmtFecha(fechaIso)}   |   Estimación espacial sobre datos de ${conValor.length} estaciones`, 28, 46);
        const maxW = W - 56, maxH = H - 80;
        const ratio = Math.min(maxW / canvas.width, maxH / canvas.height);
        pdf.addImage(canvas.toDataURL('image/png'), 'PNG', 28, 56, canvas.width * ratio, canvas.height * ratio);
        pdf.save(`${nombre}.pdf`);
      }
    } catch (e) {
      alert('No se pudo exportar el mapa: ' + (e.message || e));
    } finally {
      setExportando(false);
    }
  }

  if (cargando && !estaciones.length) {
    return <div className="grid h-full place-items-center"><Spinner texto="Cargando estaciones y mediciones..." /></div>;
  }
  if (error) {
    return <div className="grid h-full place-items-center p-6 text-center text-red-300">No se pudieron cargar los datos: {error}</div>;
  }

  return (
    <div ref={exportRef} className="relative h-full min-h-[600px] overflow-hidden bg-slate-950">
      <Mapa3DContaminacion
        modo={modo}
        estaciones={conValor}
        mallaInterpolada={malla.malla}
        contaminante={contaminante}
        umbrales={umbrales}
        zonas={zonas}
        fondo={fondo}
        mostrarMalla={mostrarMalla}
        onSeleccionEstacion={setSeleccion}
      />

      {/* Panel flotante izquierdo */}
      <div data-export-ignore className="absolute left-4 top-4 z-10 w-[19rem] max-w-[calc(100%-2rem)] space-y-4 rounded-xl border border-slate-700 bg-slate-900/90 p-4 shadow-xl backdrop-blur">
        <div>
          <p className="label">Contaminante</p>
          <div className="grid grid-cols-3 gap-1.5">
            {CONTAMINANTES.map(c => (
              <button
                key={c.id}
                onClick={() => setContaminante(c.id)}
                className={`rounded-lg border px-2 py-1.5 text-sm font-medium transition ${
                  contaminante === c.id ? 'border-sky-500 bg-sky-500/20 text-sky-200' : 'border-slate-700 text-slate-300 hover:bg-slate-800'
                }`}
              >
                {c.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <p className="label">Método de interpolación</p>
          <div className="grid grid-cols-2 gap-1.5 rounded-lg bg-slate-950 p-1">
            {[['idw', 'IDW'], ['kriging', 'Kriging']].map(([v, l]) => (
              <button
                key={v}
                onClick={() => setMetodo(v)}
                className={`rounded-md py-1.5 text-sm font-medium transition ${metodo === v ? 'bg-slate-700 text-white' : 'text-slate-400 hover:text-white'}`}
              >
                {l}
              </button>
            ))}
          </div>
        </div>

        {malla.advertencia && <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">{malla.advertencia}</p>}

        <div>
          <div className="mb-1 flex items-baseline justify-between">
            <p className="label !mb-0">Fecha y hora</p>
            <span className="text-xs text-slate-400">{fechas.length ? `${i + 1}/${fechas.length}` : ''}</span>
          </div>
          {fechas.length ? (
            <>
              <input
                type="range"
                min={0}
                max={fechas.length - 1}
                value={i}
                onChange={e => setIdx(Number(e.target.value))}
                className="w-full accent-sky-500"
                aria-label="Fecha y hora"
              />
              <p className="mt-1 text-sm font-medium text-white">{fmtFecha(fechaIso)}</p>
            </>
          ) : (
            <p className="text-sm text-slate-400">No hay mediciones registradas.</p>
          )}
        </div>

        <div>
          <p className="label">Mapa base</p>
          <div className="grid grid-cols-3 gap-1 rounded-lg bg-slate-950 p-1">
            {Object.entries(FONDOS).map(([k, f]) => (
              <button key={k} onClick={() => setFondo(k)} className={`rounded-md py-1.5 text-xs font-medium transition ${fondo === k ? 'bg-slate-700 text-white' : 'text-slate-400 hover:text-white'}`}>{f.label}</button>
            ))}
          </div>
        </div>

        <button className="btn-ghost w-full !py-1.5" onClick={() => setMostrarMalla(v => !v)}>
          {mostrarMalla ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          {mostrarMalla ? 'Ocultar estimación' : 'Mostrar estimación'}
        </button>

        <div className="border-t border-slate-800 pt-3 text-xs text-slate-400">
          <p>
            <span className="font-medium text-slate-200">{conValor.length}</span> de {activas.length} estaciones activas con dato.
          </p>
          {sinDato > 0 && (
            <p className="mt-1 text-amber-300">
              {sinDato} estación(es) sin medición de {info.label} en esta fecha.
            </p>
          )}
        </div>
      </div>

      {/* Controles superiores derechos: 2D/3D + exportar */}
      <div data-export-ignore className="absolute right-4 top-4 z-10 flex items-center gap-2">
        <div className="flex rounded-xl border border-slate-700 bg-slate-900/90 p-1 shadow-xl backdrop-blur">
          <button onClick={() => setModo('2d')} className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${modo === '2d' ? 'bg-sky-500 text-slate-950' : 'text-slate-300 hover:text-white'}`}>
            <Layers className="h-4 w-4" /> Vista 2D
          </button>
          <button onClick={() => setModo('3d')} className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${modo === '3d' ? 'bg-sky-500 text-slate-950' : 'text-slate-300 hover:text-white'}`}>
            <Box className="h-4 w-4" /> Relieve 3D
          </button>
        </div>
        <div className="relative">
          <button className="btn-ghost border-slate-700 bg-slate-900/90 shadow-xl backdrop-blur" onClick={() => setMenuExport(v => !v)} disabled={exportando}>
            <Download className="h-4 w-4" /> {exportando ? 'Exportando...' : 'Exportar Mapa PNG/PDF'}
          </button>
          {menuExport && (
            <div className="absolute right-0 mt-2 w-44 overflow-hidden rounded-lg border border-slate-700 bg-slate-900 shadow-xl">
              <button className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-slate-800" onClick={() => exportar('png')}><FileImage className="h-4 w-4" /> Imagen PNG</button>
              <button className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-slate-800" onClick={() => exportar('pdf')}><FileText className="h-4 w-4" /> Documento PDF</button>
            </div>
          )}
        </div>
      </div>

      {/* Estado: cálculo / errores / sin datos (nunca pantalla en blanco) */}
      {calculando && (
        <div className="absolute left-1/2 top-4 z-10 -translate-x-1/2 rounded-full border border-slate-700 bg-slate-900/95 px-4 py-2 shadow-xl" data-export-ignore>
          <Spinner texto="Calculando interpolación espacial..." />
        </div>
      )}
      {errInterp && (
        <div className="absolute bottom-24 left-1/2 z-10 -translate-x-1/2 rounded-lg border border-red-500/50 bg-red-950/90 px-4 py-2 text-sm text-red-200">{errInterp}</div>
      )}
      {!calculando && conValor.length < 2 && (
        <div className="absolute inset-x-0 bottom-28 z-10 mx-auto w-fit max-w-md rounded-xl border border-amber-500/40 bg-slate-900/95 px-4 py-3 text-center text-sm text-amber-200">
          {conValor.length === 0
            ? `Ninguna estación tiene datos de ${info.label} en esta fecha.`
            : 'Se necesitan al menos 2 estaciones con dato para estimar la distribución espacial.'}
          <br /><span className="text-slate-400">Prueba con otra fecha u otro contaminante.</span>
        </div>
      )}

      {/* Estación seleccionada */}
      {seleccion && (
        <div className="absolute bottom-4 left-4 z-10 w-72 rounded-xl border border-slate-700 bg-slate-900/95 p-4 shadow-xl">
          <button className="absolute right-2 top-2 text-slate-400 hover:text-white" onClick={() => setSeleccion(null)} aria-label="Cerrar" data-export-ignore><X className="h-4 w-4" /></button>
          <p className="text-xs text-slate-400">{seleccion.codigo}</p>
          <p className="font-semibold text-white">{seleccion.nombre}</p>
          <p className="mt-1 text-xs text-slate-400">{seleccion.ubicacion_texto} · {seleccion.elevacion_msnm} m.s.n.m.</p>
          <div className="mt-3 flex items-end justify-between">
            <p className="text-2xl font-semibold text-white">{seleccion.valor_actual?.toFixed(1)} <span className="text-sm font-normal text-slate-400">{info.unidad}</span></p>
            <NivelBadge nivel={nivelDe(seleccion.valor_actual, contaminante, umbrales)} />
          </div>
        </div>
      )}

      {/* Leyenda inferior derecha */}
      <div className="absolute bottom-4 right-4 z-10 w-60 rounded-xl border border-slate-700 bg-slate-900/90 p-4 shadow-xl backdrop-blur">
        <p className="mb-2 text-sm font-semibold text-white">{info.label} <span className="font-normal text-slate-400">({info.unidad})</span></p>
        <ul className="space-y-1.5">
          {escalaLeyenda(contaminante, umbrales).map(n => (
            <li key={n.id} className="flex items-center gap-2 text-xs text-slate-200">
              <span className="h-3 w-5 rounded-sm" style={{ background: n.hex }} />
              <span className="w-16">{n.label}</span>
              <span className="text-slate-400">{n.rango}</span>
            </li>
          ))}
        </ul>
        <div className="mt-3 space-y-1.5 border-t border-slate-800 pt-3 text-xs">
          <p className="flex items-center gap-2 text-slate-200">
            <span className="grid h-4 w-4 place-items-center rounded-full border-2 border-white bg-sky-500" />
            Dato Real (Estación)
          </p>
          <p className="flex items-center gap-2 text-slate-200">
            <Square className="h-4 w-4 fill-amber-500/50 text-amber-300" /> Estimación Espacial ({metodo === 'idw' ? 'IDW' : 'Kriging'})
          </p>
        </div>
      </div>
    </div>
  );
}
