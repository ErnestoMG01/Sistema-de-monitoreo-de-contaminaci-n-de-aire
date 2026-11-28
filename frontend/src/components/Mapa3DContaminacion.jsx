import React, { useState } from 'react';
import DeckGL from '@deck.gl/react';
import { TerrainLayer } from '@deck.gl/geo-layers';
import { ColumnLayer, ScatterplotLayer } from '@deck.gl/layers';
import Map from 'react-map-gl/maplibre';

const TERRAIN_IMAGE = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png';
const SURFACE_IMAGE = 'https://basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png';

export default function Mapa3DContaminacion({ estaciones = [], mallaInterpolada = [] }) {
  const [viewState, setViewState] = useState({
    longitude: -93.1167,
    latitude: 16.7516,
    zoom: 11.5,
    pitch: 55,
    bearing: 20
  });

  const layers = [
    new TerrainLayer({
      id: 'terreno-3d',
      elevationData: TERRAIN_IMAGE,
      texture: SURFACE_IMAGE,
      elevationDecoder: { rScaler: 256, gScaler: 1, bScaler: 1 / 256, offset: -32768 },
      wireframe: false
    }),
    new ScatterplotLayer({
      id: 'capa-interpolacion',
      data: mallaInterpolada,
      getPosition: d => [d.lng, d.lat, (d.elevacion || 550) + 15],
      getFillColor: d => d.colorRgb || [239, 68, 68, 110],
      getRadius: 450,
      pickable: true
    }),
    new ColumnLayer({
      id: 'estaciones-reales-3d',
      data: estaciones,
      diskResolution: 12,
      radius: 180,
      extruded: true,
      elevationScale: 25,
      getPosition: d => [d.longitud, d.latitud, d.elevacion_msnm],
      getElevation: d => d.valor_actual || 40,
      getFillColor: [56, 189, 248, 255],
      pickable: true
    })
  ];

  return (
    <div className="relative w-full h-[82vh] rounded-xl overflow-hidden border border-slate-700">
      <DeckGL
        initialViewState={viewState}
        controller={true}
        layers={layers}
        onViewStateChange={e => setViewState(e.viewState)}
        getTooltip={({ object }) =>
          object && `${object.nombre || 'Estimación Espacial'}: ${object.valor_actual || object.valor} µg/m³`
        }
      >
        <Map mapStyle="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json" />
      </DeckGL>
    </div>
  );
}
