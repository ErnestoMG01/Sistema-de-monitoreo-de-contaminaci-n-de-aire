from datetime import datetime
import math
from typing import Literal

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.routers.umbrales import DEFAULT_UMBRALES, clasificar_valor
from app.schemas.interpolacion import (
    BoundsOut,
    EstacionRealInterpolacionOut,
    InterpolacionResponse,
    PuntoMallaEstimadoOut,
)
from app.services.interpolacion import calcular_idw, calcular_kriging

router = APIRouter(prefix="/api/interpolacion", tags=["Interpolación Espacial"])

CONTAMINANTES_PERMITIDOS = ("pm25", "pm10", "no2", "so2", "co", "o3")
UNIDADES_DEFAULT = {
    "pm25": "µg/m³",
    "pm10": "µg/m³",
    "no2": "µg/m³",
    "so2": "µg/m³",
    "co": "ppm",
    "o3": "µg/m³",
}


def _cargar_umbrales(db: Session, contaminante: str) -> tuple[dict[str, float], str]:
    row = (
        db.execute(
            text(
                """
                SELECT
                    unidad,
                    limite_bueno::float AS limite_bueno,
                    limite_moderado::float AS limite_moderado,
                    limite_alto::float AS limite_alto,
                    limite_critico::float AS limite_critico
                FROM umbrales_config
                WHERE LOWER(contaminante) = LOWER(:contaminante)
                """
            ),
            {"contaminante": contaminante},
        )
        .mappings()
        .first()
    )
    if row:
        return dict(row), str(row["unidad"])
    return DEFAULT_UMBRALES[contaminante], UNIDADES_DEFAULT.get(contaminante, "µg/m³")


@router.get("", response_model=InterpolacionResponse)
def obtener_interpolacion(
    contaminante: Literal["pm25", "pm10", "no2", "so2", "co", "o3"] = Query(
        "pm25",
        description="Contaminante a interpolar",
    ),
    fecha_hora: datetime | None = Query(
        None,
        description="Fecha/hora ISO objetivo (opcional). Si se omite, toma la medición más reciente por estación activa.",
    ),
    fecha: datetime | None = Query(
        None,
        description="Alias opcional de fecha_hora.",
    ),
    metodo: Literal["idw", "kriging"] = Query(
        "idw",
        description="Método de interpolación espacial: idw o kriging",
    ),
    resolucion: int = Query(
        30,
        ge=10,
        le=60,
        description="Resolución de la malla (entre 10 y 60 celdas en el eje mayor)",
    ),
    db: Session = Depends(get_db),
):
    """
    Genera una malla cuadrada en metros de interpolación espacial (IDW o Ordinary Kriging)
    diferenciando las estaciones reales (`is_estimated: false`) de los puntos estimados (`is_estimated: true`).
    """
    if contaminante not in CONTAMINANTES_PERMITIDOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Contaminante no válido. Permitidos: {', '.join(CONTAMINANTES_PERMITIDOS)}",
        )

    col = contaminante
    target_fecha = fecha_hora or fecha
    if target_fecha is not None:
        query_sql = f"""
            SELECT
                e.id,
                e.codigo,
                e.nombre,
                e.latitud::float AS latitud,
                e.longitud::float AS longitud,
                e.elevacion_msnm::float AS elevacion_msnm,
                m.valor,
                m.fecha_hora
            FROM estaciones e
            JOIN LATERAL (
                SELECT {col}::float AS valor, fecha_hora
                FROM mediciones
                WHERE estacion_id = e.id
                  AND {col} IS NOT NULL
                  AND (
                      fecha_hora BETWEEN (:fecha - INTERVAL '6 hours') AND (:fecha + INTERVAL '6 hours')
                      OR fecha_hora <= :fecha
                  )
                ORDER BY
                    CASE
                        WHEN fecha_hora BETWEEN (:fecha - INTERVAL '6 hours') AND (:fecha + INTERVAL '6 hours') THEN 0
                        ELSE 1
                    END ASC,
                    ABS(EXTRACT(EPOCH FROM (fecha_hora - :fecha))) ASC,
                    fecha_hora DESC
                LIMIT 1
            ) m ON TRUE
            WHERE e.activa = TRUE
            ORDER BY e.id ASC
        """
        rows = db.execute(text(query_sql), {"fecha": target_fecha}).mappings().all()
    else:
        query_sql = f"""
            SELECT
                e.id,
                e.codigo,
                e.nombre,
                e.latitud::float AS latitud,
                e.longitud::float AS longitud,
                e.elevacion_msnm::float AS elevacion_msnm,
                m.valor,
                m.fecha_hora
            FROM estaciones e
            JOIN LATERAL (
                SELECT {col}::float AS valor, fecha_hora
                FROM mediciones
                WHERE estacion_id = e.id
                  AND {col} IS NOT NULL
                ORDER BY fecha_hora DESC
                LIMIT 1
            ) m ON TRUE
            WHERE e.activa = TRUE
            ORDER BY e.id ASC
        """
        rows = db.execute(text(query_sql)).mappings().all()

    if len(rows) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Se requieren al menos 2 estaciones activas con mediciones válidas de '{contaminante}' "
                f"para ejecutar la interpolación espacial (encontradas: {len(rows)})."
            ),
        )

    umbral_cfg, unidad = _cargar_umbrales(db, contaminante)

    lons = [float(r["longitud"]) for r in rows]
    lats = [float(r["latitud"]) for r in rows]
    vals = [float(r["valor"]) for r in rows]
    elevs = [float(r["elevacion_msnm"]) for r in rows]

    min_lng, max_lng = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    lon_span = max(max_lng - min_lng, 0.02)
    lat_span = max(max_lat - min_lat, 0.02)
    pad_lon = lon_span * 0.15
    pad_lat = lat_span * 0.15

    bounds = BoundsOut(
        min_lng=round(min_lng - pad_lon, 6),
        max_lng=round(max_lng + pad_lon, 6),
        min_lat=round(min_lat - pad_lat, 6),
        max_lat=round(max_lat + pad_lat, 6),
    )

    # Malla cuadrada en metros según la latitud media (Tuxtla Gutiérrez ~16.75°)
    ref_lat = (bounds.min_lat + bounds.max_lat) / 2.0
    meters_per_deg_lat = 111320.0
    meters_per_deg_lon = max(111320.0 * math.cos(math.radians(ref_lat)), 1e-6)
    width_m = (bounds.max_lng - bounds.min_lng) * meters_per_deg_lon
    height_m = (bounds.max_lat - bounds.min_lat) * meters_per_deg_lat
    max_dim_m = max(width_m, height_m)
    raw_cell_size_m = max_dim_m / resolucion
    cell_size_m = round(raw_cell_size_m, 2)
    n_cols = max(2, int(round(width_m / raw_cell_size_m)))
    n_rows = max(2, int(round(height_m / raw_cell_size_m)))

    grid_lon = np.linspace(bounds.min_lng, bounds.max_lng, n_cols)
    grid_lat = np.linspace(bounds.min_lat, bounds.max_lat, n_rows)

    advertencia: str | None = None
    if metodo == "kriging":
        z_grid, metodo_aplicado, advertencia = calcular_kriging(
            lons, lats, vals, grid_lon, grid_lat
        )
    else:
        z_grid = calcular_idw(lons, lats, vals, grid_lon, grid_lat)
        metodo_aplicado = "idw"

    elev_grid = calcular_idw(lons, lats, elevs, grid_lon, grid_lat)

    estaciones_reales: list[EstacionRealInterpolacionOut] = []
    for r in rows:
        val = round(float(r["valor"]), 3)
        clasif = clasificar_valor(contaminante, val, umbral_cfg)
        estaciones_reales.append(
            EstacionRealInterpolacionOut(
                id=r["id"],
                codigo=r["codigo"],
                nombre=r["nombre"],
                lat=float(r["latitud"]),
                lng=float(r["longitud"]),
                longitud=float(r["longitud"]),
                latitud=float(r["latitud"]),
                elevacion_msnm=float(r["elevacion_msnm"]),
                valor=val,
                valor_actual=val,
                nivel=clasif["nivel"],
                color_hex=clasif["color_hex"],
                colorRgb=clasif["colorRgb"],
                is_estimated=False,
            )
        )

    malla_estimada: list[PuntoMallaEstimadoOut] = []
    for i, lat_val in enumerate(grid_lat):
        for j, lng_val in enumerate(grid_lon):
            est_val = round(float(z_grid[i, j]), 3)
            est_elev = round(float(elev_grid[i, j]), 2)
            clasif = clasificar_valor(contaminante, est_val, umbral_cfg)
            malla_estimada.append(
                PuntoMallaEstimadoOut(
                    lat=round(float(lat_val), 6),
                    lng=round(float(lng_val), 6),
                    valor=est_val,
                    elevacion=est_elev,
                    nivel=clasif["nivel"],
                    color_hex=clasif["color_hex"],
                    colorRgb=clasif["colorRgb"],
                    is_estimated=True,
                )
            )

    return InterpolacionResponse(
        contaminante=contaminante,
        unidad=unidad,
        metodo_solicitado=metodo,
        metodo_aplicado=metodo_aplicado,
        advertencia=advertencia,
        cell_size_m=cell_size_m,
        bounds=bounds,
        estaciones_reales=estaciones_reales,
        malla=malla_estimada,
        malla_estimada=malla_estimada,
        puntos_malla=malla_estimada,
    )
