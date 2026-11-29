import React, { useEffect } from 'react';
import { Loader2, X, Inbox } from 'lucide-react';

export function Spinner({ texto = 'Cargando...', className = '' }) {
  return (
    <div className={`flex items-center gap-3 text-sm text-slate-300 ${className}`} role="status">
      <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
      <span>{texto}</span>
    </div>
  );
}

export function Vacio({ titulo = 'Sin datos', detalle }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-12 text-center text-slate-400">
      <Inbox className="h-10 w-10 text-slate-600" />
      <p className="font-medium text-slate-300">{titulo}</p>
      {detalle && <p className="max-w-sm text-sm">{detalle}</p>}
    </div>
  );
}

export function Badge({ color = '#64748b', children, className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${className}`}
      style={{ borderColor: color + '88', background: color + '22', color }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: color }} />
      {children}
    </span>
  );
}

export function NivelBadge({ nivel }) {
  if (!nivel) return <Badge>Sin datos</Badge>;
  return <Badge color={nivel.hex}>{nivel.label}</Badge>;
}

export function PageHeader({ titulo, subtitulo, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold text-white">{titulo}</h1>
        {subtitulo && <p className="mt-1 text-sm text-slate-400">{subtitulo}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}

export function Modal({ abierto, onCerrar, titulo, children, ancho = 'max-w-2xl' }) {
  useEffect(() => {
    if (!abierto) return;
    const h = e => e.key === 'Escape' && onCerrar();
    window.addEventListener('keydown', h);
    return () => window.removeEventListener('keydown', h);
  }, [abierto, onCerrar]);

  if (!abierto) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm" onMouseDown={onCerrar}>
      <div
        className={`max-h-[92vh] w-full ${ancho} overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 shadow-2xl`}
        onMouseDown={e => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label={titulo}
      >
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-800 bg-slate-900 px-5 py-4">
          <h2 className="text-lg font-semibold text-white">{titulo}</h2>
          <button className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white" onClick={onCerrar} aria-label="Cerrar">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}
