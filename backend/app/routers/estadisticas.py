from datetime import date, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.routers.interpolacion import CONTAMINANTES_PERMITIDOS, _cargar_umbrales
from app.routers.umbrales import clasificar_valor
from app.schemas.estadistica import (
    ComparativaEstacionOut,
    ComparativaResponse,
    EstacionRankingOut,
    EstadisticasCriticasResponse,
    SerieComparativaOut,
    ZonaRiesgoOut,
)

router = APIRouter(tags=["Estadísticas y Comparativa"])


@router.get("/api/estadisticas/criticas", response_model=EstadisticasCriticasResponse)
def obtener_estadisticas_criticas(
    contaminante: Literal["pm25", "pm10", "no2", "so2", "co", "o3"] = Query(
        "pm25",
        description="Contaminante a analizar",
    ),
    inicio: datetime | None = Query(None, description="Fecha/hora inicial ISO (opcional)"),
    fin: datetime | None = Query(None, description="Fecha/hora final ISO (opcional)"),
    db: Session = Depends(get_db),
):
    """
    Calcula estadísticas críticas globales (máximo, mínimo, promedio), ranking de estaciones
    y cruce espacial PostGIS con zonas de estudio (`zonas_riesgo`).
    """
    if contaminante not in CONTAMINANTES_PERMITIDOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Contaminante no válido. Permitidos: {', '.join(CONTAMINANTES_PERMITIDOS)}",
        )

    col = contaminante
    umbral_cfg, unidad = _cargar_umbrales(db, contaminante)

    filtros = [f"m.{col} IS NOT NULL"]
    params: dict[str, Any] = {}
    if inicio is not None:
        filtros.append("m.fecha_hora >= :inicio")
        params["inicio"] = inicio
    if fin is not None:
        filtros.append("m.fecha_hora <= :fin")
        params["fin"] = fin

    where_clause = " AND ".join(filtros)

    resumen = (
        db.execute(
            text(
                f"""
                SELECT
                    COUNT(*)::int AS total_mediciones,
                    MAX(m.{col})::float AS max_val,
                    MIN(m.{col})::float AS min_val,
                    AVG(m.{col})::float AS avg_val
                FROM mediciones m
                WHERE {where_clause}
                """
            ),
            params,
        )
        .mappings()
        .first()
    )

    ranking_rows = (
        db.execute(
            text(
                f"""
                SELECT
                    e.id AS estacion_id,
                    e.codigo,
                    e.nombre,
                    AVG(m.{col})::float AS promedio,
                    MAX(m.{col})::float AS max_val,
                    MIN(m.{col})::float AS min_val,
                    COUNT(*)::int AS total_mediciones
                FROM mediciones m
                JOIN estaciones e ON e.id = m.estacion_id
                WHERE {where_clause}
                GROUP BY e.id, e.codigo, e.nombre
                ORDER BY promedio DESC, max_val DESC
                """
            ),
            params,
        )
        .mappings()
        .all()
    )

    ranking_estaciones: list[EstacionRankingOut] = []
    for r in ranking_rows:
        prom = round(float(r["promedio"]), 3)
        clasif = clasificar_valor(contaminante, prom, umbral_cfg)
        ranking_estaciones.append(
            EstacionRankingOut(
                estacion_id=r["estacion_id"],
                codigo=r["codigo"],
                nombre=r["nombre"],
                promedio=prom,
                max=round(float(r["max_val"]), 3),
                min=round(float(r["min_val"]), 3),
                total_mediciones=r["total_mediciones"],
                nivel=clasif["nivel"],
                color_hex=clasif["color_hex"],
                colorRgb=clasif["colorRgb"],
            )
        )

    zonas_rows = (
        db.execute(
            text(
                f"""
                SELECT
                    z.id AS zona_id,
                    z.nombre,
                    z.descripcion,
                    z.elevacion_promedio_msnm::float AS elevacion_promedio_msnm,
                    COUNT(DISTINCT e.id)::int AS estaciones_en_zona,
                    COUNT(m.id)::int AS total_mediciones,
                    AVG(m.{col})::float AS promedio,
                    MAX(m.{col})::float AS max_val,
                    MIN(m.{col})::float AS min_val
                FROM zonas_estudio z
                LEFT JOIN estaciones e
                    ON ST_Intersects(
                        z.poligono,
                        ST_SetSRID(ST_MakePoint(e.longitud::float, e.latitud::float), 4326)
                    )
                LEFT JOIN mediciones m
                    ON m.estacion_id = e.id
                    AND {where_clause}
                GROUP BY z.id, z.nombre, z.descripcion, z.elevacion_promedio_msnm
                ORDER BY promedio DESC NULLS LAST, z.id ASC
                """
            ),
            params,
        )
        .mappings()
        .all()
    )

    zonas_riesgo: list[ZonaRiesgoOut] = []
    for zr in zonas_rows:
        prom_z = round(float(zr["promedio"]), 3) if zr["promedio"] is not None else None
        max_z = round(float(zr["max_val"]), 3) if zr["max_val"] is not None else None
        min_z = round(float(zr["min_val"]), 3) if zr["min_val"] is not None else None
        clasif_z = clasificar_valor(contaminante, prom_z, umbral_cfg)
        zonas_riesgo.append(
            ZonaRiesgoOut(
                zona_id=zr["zona_id"],
                nombre=zr["nombre"],
                descripcion=zr["descripcion"],
                elevacion_promedio_msnm=zr["elevacion_promedio_msnm"],
                estaciones_en_zona=zr["estaciones_en_zona"],
                total_mediciones=zr["total_mediciones"],
                promedio=prom_z,
                max=max_z,
                min=min_z,
                nivel=clasif_z["nivel"],
                color_hex=clasif_z["color_hex"],
                colorRgb=clasif_z["colorRgb"],
            )
        )

    return EstadisticasCriticasResponse(
        contaminante=contaminante,
        unidad=unidad,
        total_mediciones=resumen["total_mediciones"] if resumen else 0,
        max=round(float(resumen["max_val"]), 3) if resumen and resumen["max_val"] is not None else None,
        min=round(float(resumen["min_val"]), 3) if resumen and resumen["min_val"] is not None else None,
        promedio=round(float(resumen["avg_val"]), 3) if resumen and resumen["avg_val"] is not None else None,
        ranking_estaciones=ranking_estaciones,
        zonas_riesgo=zonas_riesgo,
    )


@router.get("/api/comparativa", response_model=ComparativaResponse)
def obtener_comparativa_temporal(
    contaminante: Literal["pm25", "pm10", "no2", "so2", "co", "o3"] = Query(
        "pm25",
        description="Contaminante a comparar",
    ),
    fechas: str = Query(
        ...,
        description="Lista de 2 o más fechas (YYYY-MM-DD) separadas por coma. Ej: 2026-11-23,2026-11-28",
        examples=["2026-11-23,2026-11-28"],
    ),
    estacion_id: int | None = Query(None, description="ID de estación opcional"),
    db: Session = Depends(get_db),
):
    """
    Compara niveles de contaminación entre 2 o más fechas (`YYYY-MM-DD`),
    devolviendo series por fecha, desglose por estación y variación porcentual.
    """
    if contaminante not in CONTAMINANTES_PERMITIDOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Contaminante no válido. Permitidos: {', '.join(CONTAMINANTES_PERMITIDOS)}",
        )

    raw_dates = [item.strip() for item in fechas.split(",") if item.strip()]
    if len(raw_dates) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Debes proporcionar al menos 2 fechas separadas por coma en formato YYYY-MM-DD.",
        )

    parsed_dates: list[date] = []
    for d_str in raw_dates:
        try:
            parsed_dates.append(date.fromisoformat(d_str))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Fecha inválida '{d_str}'. Usa el formato YYYY-MM-DD.",
            ) from exc

    col = contaminante
    umbral_cfg, unidad = _cargar_umbrales(db, contaminante)
    series_comparativas: list[SerieComparativaOut] = []

    for d_obj in parsed_dates:
        params: dict[str, Any] = {"fecha_dia": d_obj}
        est_filter = ""
        if estacion_id is not None:
            est_filter = "AND m.estacion_id = :estacion_id"
            params["estacion_id"] = estacion_id

        agg_row = (
            db.execute(
                text(
                    f"""
                    SELECT
                        COUNT(*)::int AS total_mediciones,
                        AVG(m.{col})::float AS promedio,
                        MAX(m.{col})::float AS max_val,
                        MIN(m.{col})::float AS min_val
                    FROM mediciones m
                    WHERE DATE(m.fecha_hora) = :fecha_dia
                      AND m.{col} IS NOT NULL
                      {est_filter}
                    """
                ),
                params,
            )
            .mappings()
            .first()
        )

        est_rows = (
            db.execute(
                text(
                    f"""
                    SELECT
                        e.id AS estacion_id,
                        e.codigo,
                        e.nombre,
                        AVG(m.{col})::float AS promedio,
                        MAX(m.{col})::float AS max_val,
                        MIN(m.{col})::float AS min_val,
                        COUNT(*)::int AS total_mediciones
                    FROM mediciones m
                    JOIN estaciones e ON e.id = m.estacion_id
                    WHERE DATE(m.fecha_hora) = :fecha_dia
                      AND m.{col} IS NOT NULL
                      {est_filter}
                    GROUP BY e.id, e.codigo, e.nombre
                    ORDER BY promedio DESC
                    """
                ),
                params,
            )
            .mappings()
            .all()
        )

        prom_dia = (
            round(float(agg_row["promedio"]), 3)
            if agg_row and agg_row["promedio"] is not None
            else None
        )
        max_dia = (
            round(float(agg_row["max_val"]), 3)
            if agg_row and agg_row["max_val"] is not None
            else None
        )
        min_dia = (
            round(float(agg_row["min_val"]), 3)
            if agg_row and agg_row["min_val"] is not None
            else None
        )
        clasif_dia = clasificar_valor(contaminante, prom_dia, umbral_cfg)

        desglose_estaciones: list[ComparativaEstacionOut] = []
        for er in est_rows:
            prom_e = round(float(er["promedio"]), 3)
            clasif_e = clasificar_valor(contaminante, prom_e, umbral_cfg)
            desglose_estaciones.append(
                ComparativaEstacionOut(
                    estacion_id=er["estacion_id"],
                    codigo=er["codigo"],
                    nombre=er["nombre"],
                    promedio=prom_e,
                    max=round(float(er["max_val"]), 3),
                    min=round(float(er["min_val"]), 3),
                    total_mediciones=er["total_mediciones"],
                    nivel=clasif_e["nivel"],
                    color_hex=clasif_e["color_hex"],
                )
            )

        series_comparativas.append(
            SerieComparativaOut(
                fecha=d_obj.isoformat(),
                promedio=prom_dia,
                max=max_dia,
                min=min_dia,
                total_mediciones=agg_row["total_mediciones"] if agg_row else 0,
                nivel=clasif_dia["nivel"],
                color_hex=clasif_dia["color_hex"],
                estaciones=desglose_estaciones,
            )
        )

    primero = series_comparativas[0].promedio
    ultimo = series_comparativas[-1].promedio
    variacion_porcentual: float | None = None
    if primero is not None and ultimo is not None and primero != 0:
        variacion_porcentual = round(((ultimo - primero) / primero) * 100.0, 2)

    return ComparativaResponse(
        contaminante=contaminante,
        unidad=unidad,
        estacion_id=estacion_id,
        fechas=[d.isoformat() for d in parsed_dates],
        series_comparativas=series_comparativas,
        variacion_porcentual=variacion_porcentual,
    )
