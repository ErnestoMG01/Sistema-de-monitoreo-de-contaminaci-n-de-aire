import React, { useMemo, useState, useEffect } from 'react';
import Map, { Source, Layer, Marker } from 'react-map-gl/maplibre';
import { Undo2, Trash2 } from 'lucide-react';

import { ESTILO_MAPA } from '../lib/constants';

/**
 * Dibujo de polígonos sobre el mapa (RF-01.5): clic para agregar vértices.
 * Emite un Feature GeoJSON (Polygon) cuando hay al menos 3 vértices.
 */
export default function DibujaPoligono({ onChange, estaciones = [], centro = [-93.1167, 16.7516] }) {
  const [puntos, setPuntos] = useState([]);

  useEffect(() => {
    if (puntos.length >= 3) {
      onChange?.({
        type: 'Feature',
        properties: {},
        geometry: { type: 'Polygon', coordinates: [[...puntos, puntos[0]]] }
      });
    } else {
      onChange?.(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [puntos]);

  const poligono = useMemo(() => ({
    type: 'FeatureCollection',
    features: [
      ...(puntos.length >= 3
        ? [{ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [[...puntos, puntos[0]]] } }]
        : []),
      ...(puntos.length >= 2
        ? [{ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: puntos } }]
        : [])
    ]
  }), [puntos]);

  return (
    <div>
      <div className="relative h-80 overflow-hidden rounded-xl border border-slate-700">
        <Map
          initialViewState={{ longitude: centro[0], latitude: centro[1], zoom: 11.3 }}
          mapStyle={ESTILO_MAPA}
          cursor="crosshair"
          onClick={e => setPuntos(p => [...p, [Number(e.lngLat.lng.toFixed(6)), Number(e.lngLat.lat.toFixed(6))]])}
        >
          <Source id="poligono" type="geojson" data={poligono}>
            <Layer id="poligono-relleno" type="fill" filter={['==', '$type', 'Polygon']} paint={{ 'fill-color': '#38bdf8', 'fill-opacity': 0.25 }} />
            <Layer id="poligono-borde" type="line" paint={{ 'line-color': '#38bdf8', 'line-width': 2 }} />
          </Source>
          {estaciones.map(e => (
            <Marker key={e.id} longitude={e.longitud} latitude={e.latitud}>
              <div title={e.nombre} className="h-3 w-3 rounded-full border-2 border-white bg-amber-400" />
            </Marker>
          ))}
          {puntos.map((p, i) => (
            <Marker key={i} longitude={p[0]} latitude={p[1]}>
              <div className="grid h-5 w-5 -translate-y-0.5 place-items-center rounded-full bg-sky-500 text-[10px] font-bold text-slate-950">{i + 1}</div>
            </Marker>
          ))}
        </Map>
        <p className="pointer-events-none absolute left-3 top-3 rounded-md bg-slate-900/90 px-2 py-1 text-xs text-slate-300">
          Haz clic en el mapa para marcar los vértices (mínimo 3)
        </p>
      </div>
      <div className="mt-2 flex items-center justify-between">
        <span className="text-xs text-slate-400">{puntos.length} vértice(s){puntos.length >= 3 ? ' · polígono válido' : ''}</span>
        <div className="flex gap-2">
          <button type="button" className="btn-ghost !px-3 !py-1.5" onClick={() => setPuntos(p => p.slice(0, -1))} disabled={!puntos.length}>
            <Undo2 className="h-4 w-4" /> Deshacer
          </button>
          <button type="button" className="btn-ghost !px-3 !py-1.5" onClick={() => setPuntos([])} disabled={!puntos.length}>
            <Trash2 className="h-4 w-4" /> Limpiar
          </button>
        </div>
      </div>
    </div>
  );
}
