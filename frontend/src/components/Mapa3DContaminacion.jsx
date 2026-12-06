import React, { useState } from 'react';
import DeckGL from '@deck.gl/react';
import { TerrainLayer } from '@deck.gl/geo-layers';
<<<<<<< Updated upstream
import { ColumnLayer, ScatterplotLayer } from '@deck.gl/layers';
=======
import { _TerrainExtension as TerrainExtension } from '@deck.gl/extensions';
import { ColumnLayer, ScatterplotLayer, SolidPolygonLayer, GeoJsonLayer } from '@deck.gl/layers';
>>>>>>> Stashed changes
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

<<<<<<< Updated upstream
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
=======
/**
 * Mapa de contaminación 2D / relieve 3D.
 * - 3D: TerrainLayer (DEM real) + malla interpolada + columnas de estaciones.
 * - 2D: mapa base oscuro + malla interpolada + estaciones como círculos.
 * La malla (IDW/Kriging) es una ESTIMACIÓN; las estaciones son DATO REAL.
 */
export default function Mapa3DContaminacion({
  modo = '3d',
  estaciones = [],           // [{id, codigo, nombre, longitud, latitud, elevacion_msnm, valor_actual}]
  mallaInterpolada = [],     // [{lng, lat, valor, elevacion}]
  contaminante = 'pm25',
  umbrales = UMBRALES_DEFAULT,
  zonas = [],
  fondo = 'satelite',
  mostrarMalla = true,
  onSeleccionEstacion
}) {
  const [viewState, setViewState] = useState(modo === '3d' ? VISTA_3D : VISTA_2D);
  const info = getContaminante(contaminante);

  // Al cambiar 2D/3D movemos la cámara
  useEffect(() => {
    setViewState(vs => ({ ...vs, ...(modo === '3d' ? VISTA_3D : VISTA_2D) }));
  }, [modo]);

  // Tamaño de celda a partir de la propia malla (funciona con la malla del backend y con la demo)
  const celda = useMemo(() => {
    const uniq = k => [...new Set(mallaInterpolada.map(d => d[k]))].sort((a, b) => a - b);
    const lngs = uniq('lng');
    const lats = uniq('lat');
    return {
      dLng: lngs.length > 1 ? lngs[1] - lngs[0] : 0.004,
      dLat: lats.length > 1 ? lats[1] - lats[0] : 0.004
    };
  }, [mallaInterpolada]);

  const layers = useMemo(() => {
    const es3d = modo === '3d';
    const lista = [];

    if (es3d) {
      lista.push(new TerrainLayer({
        id: 'terreno-3d',
        elevationData: TERRAIN_IMAGE,
        texture: FONDOS[fondo].tiles,
        operation: 'terrain+draw',
        elevationDecoder: { rScaler: 256, gScaler: 1, bScaler: 1 / 256, offset: -32768 },
        wireframe: false,
        maxZoom: 15,
        color: [255, 255, 255]
      }));
    }

    if (mostrarMalla && mallaInterpolada.length) {
      lista.push(new SolidPolygonLayer({
        id: es3d ? 'capa-interpolacion-3d' : 'capa-interpolacion-2d',
        data: mallaInterpolada,
        extruded: false,
        pickable: true,
        opacity: FONDOS[fondo].opacidadCapa,
        // Se "pega" (drape) sobre el relieve real gracias a TerrainExtension
        extensions: es3d ? [TERRAIN_EXT] : [],
        terrainDrawMode: 'drape',
        getPolygon: d => [
          [d.lng - celda.dLng / 2, d.lat - celda.dLat / 2],
          [d.lng + celda.dLng / 2, d.lat - celda.dLat / 2],
          [d.lng + celda.dLng / 2, d.lat + celda.dLat / 2],
          [d.lng - celda.dLng / 2, d.lat + celda.dLat / 2]
        ],
        getFillColor: d => colorRgba(d.valor, contaminante, umbrales, 200),
        updateTriggers: { getFillColor: [contaminante, umbrales] }
      }));
    }

    if (zonas.length) {
      lista.push(new GeoJsonLayer({
        id: es3d ? 'zonas-estudio-3d' : 'zonas-estudio-2d',
        data: zonas.map(z => z.geojson),
        stroked: true,
        filled: false,
        getLineColor: [56, 189, 248, 220],
        getLineWidth: 2,
        lineWidthUnits: 'pixels',
        extensions: es3d ? [TERRAIN_EXT] : [],
        terrainDrawMode: 'drape',
        pickable: false
      }));
    }

    if (es3d) {
      lista.push(new ColumnLayer({
        id: 'estaciones-reales-3d',
        data: estaciones,
        diskResolution: 14,
        radius: 170,
        extruded: true,
        elevationScale: 12,
        extensions: [TERRAIN_EXT],
        getPosition: d => [d.longitud, d.latitud, 0],
        getElevation: d => d.valor_actual || 40,
        getFillColor: d => [...(nivelDe(d.valor_actual, contaminante, umbrales)?.rgb || [56, 189, 248]), 255],
        getLineColor: [255, 255, 255, 255],
        pickable: true,
        onClick: ({ object }) => object && onSeleccionEstacion?.(object),
        updateTriggers: { getFillColor: [contaminante, umbrales] }
      }));
    } else {
      lista.push(new ScatterplotLayer({
        id: 'estaciones-reales-2d',
        data: estaciones,
        getPosition: d => [d.longitud, d.latitud],
        getRadius: 9,
        radiusUnits: 'pixels',
        stroked: true,
        lineWidthUnits: 'pixels',
        getLineWidth: 2.5,
        getLineColor: [255, 255, 255, 255],
        getFillColor: d => [...(nivelDe(d.valor_actual, contaminante, umbrales)?.rgb || [56, 189, 248]), 255],
        pickable: true,
        onClick: ({ object }) => object && onSeleccionEstacion?.(object),
        updateTriggers: { getFillColor: [contaminante, umbrales] }
      }));
    }
    return lista;
  }, [modo, fondo, estaciones, mallaInterpolada, celda, contaminante, umbrales, zonas, mostrarMalla, onSeleccionEstacion]);

  const getTooltip = ({ object, layer }) => {
    if (!object) return null;
    const esEstacion = layer?.id?.startsWith('estaciones');
    const valor = esEstacion ? object.valor_actual : object.valor;
    const nivel = nivelDe(valor, contaminante, umbrales);
    return {
      html: esEstacion
        ? `<div><b>${object.nombre}</b> <span style="opacity:.6">(${object.codigo})</span><br/>${info.label}: <b>${valor?.toFixed?.(1) ?? 's/d'}</b> ${info.unidad}<br/>${nivel?.label || ''} · <i>Dato real (estación)</i><br/>${object.elevacion_msnm} m.s.n.m.</div>`
        : `<div>${info.label}: <b>${valor.toFixed(1)}</b> ${info.unidad}<br/>${nivel?.label || ''} · <i>Estimación espacial</i></div>`,
      style: { background: '#0f172a', color: '#e2e8f0', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px', padding: '8px 10px' }
    };
  };
>>>>>>> Stashed changes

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
