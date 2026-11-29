from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.routers.interpolacion import CONTAMINANTES_PERMITIDOS, _cargar_umbrales
from app.routers.umbrales import clasificar_valor
from app.services.reportes import generar_csv_reporte, generar_pdf_reporte

router = APIRouter(prefix="/api/reportes", tags=["Reportes Oficiales"])


@router.get("/exportar")
def exportar_reporte(
    tipo: Literal["estacion", "contaminante"] = Query(
        "contaminante",
        description="Tipo de reporte: estacion (detalle cronológico) o contaminante (resumen por estación)",
    ),
    formato: Literal["pdf", "csv"] = Query(
        "pdf",
        description="Formato de exportación: pdf o csv",
    ),
    contaminante: Literal["pm25", "pm10", "no2", "so2", "co", "o3"] = Query(
        "pm25",
        description="Contaminante a reportar",
    ),
    estacion_id: int | None = Query(None, description="ID de estación opcional"),
    inicio: datetime | None = Query(None, description="Fecha/hora inicial ISO opcional"),
    fin: datetime | None = Query(None, description="Fecha/hora final ISO opcional"),
    db: Session = Depends(get_db),
):
    """Exporta reportes oficiales de calidad del aire en formato PDF (ReportLab) o CSV (UTF-8 BOM)."""
    if contaminante not in CONTAMINANTES_PERMITIDOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Contaminante no válido. Permitidos: {', '.join(CONTAMINANTES_PERMITIDOS)}",
        )

    col = contaminante
    umbral_cfg, unidad = _cargar_umbrales(db, contaminante)

    filtros_sql = [f"m.{col} IS NOT NULL"]
    params: dict[str, Any] = {}
    if estacion_id is not None:
        filtros_sql.append("m.estacion_id = :estacion_id")
        params["estacion_id"] = estacion_id
    if inicio is not None:
        filtros_sql.append("m.fecha_hora >= :inicio")
        params["inicio"] = inicio
    if fin is not None:
        filtros_sql.append("m.fecha_hora <= :fin")
        params["fin"] = fin

    where_clause = " AND ".join(filtros_sql)

    resumen_row = (
        db.execute(
            text(
                f"""
                SELECT
                    COUNT(*)::int AS total_mediciones,
                    AVG(m.{col})::float AS promedio,
                    MAX(m.{col})::float AS max_val,
                    MIN(m.{col})::float AS min_val
                FROM mediciones m
                WHERE {where_clause}
                """
            ),
            params,
        )
        .mappings()
        .first()
    )

    prom_global = (
        round(float(resumen_row["promedio"]), 3)
        if resumen_row and resumen_row["promedio"] is not None
        else None
    )
    clasif_global = clasificar_valor(contaminante, prom_global, umbral_cfg)
    resumen = {
        "total_mediciones": resumen_row["total_mediciones"] if resumen_row else 0,
        "promedio": prom_global,
        "max_val": (
            round(float(resumen_row["max_val"]), 3)
            if resumen_row and resumen_row["max_val"] is not None
            else None
        ),
        "min_val": (
            round(float(resumen_row["min_val"]), 3)
            if resumen_row and resumen_row["min_val"] is not None
            else None
        ),
        "nivel": clasif_global["nivel"],
    }

    filas: list[dict[str, Any]] = []
    if tipo == "estacion":
        detail_rows = (
            db.execute(
                text(
                    f"""
                    SELECT
                        e.id AS estacion_id,
                        e.codigo,
                        e.nombre,
                        m.fecha_hora,
                        m.{col}::float AS valor,
                        m.temperatura_c::float AS temperatura_c,
                        m.viento_velocidad_ms::float AS viento_velocidad_ms
                    FROM mediciones m
                    JOIN estaciones e ON e.id = m.estacion_id
                    WHERE {where_clause}
                    ORDER BY m.fecha_hora DESC, e.id ASC
                    LIMIT 1000
                    """
                ),
                params,
            )
            .mappings()
            .all()
        )
        for r in detail_rows:
            val = round(float(r["valor"]), 3)
            clasif = clasificar_valor(contaminante, val, umbral_cfg)
            filas.append(
                {
                    "estacion_id": r["estacion_id"],
                    "codigo": r["codigo"],
                    "nombre": r["nombre"],
                    "fecha_hora": r["fecha_hora"].isoformat() if r["fecha_hora"] else "",
                    "valor": val,
                    "nivel": clasif["nivel"],
                    "temperatura_c": r["temperatura_c"],
                    "viento_velocidad_ms": r["viento_velocidad_ms"],
                }
            )
    else:
        agg_rows = (
            db.execute(
                text(
                    f"""
                    SELECT
                        e.id AS estacion_id,
                        e.codigo,
                        e.nombre,
                        COUNT(*)::int AS total_mediciones,
                        AVG(m.{col})::float AS promedio,
                        MAX(m.{col})::float AS max_val,
                        MIN(m.{col})::float AS min_val
                    FROM mediciones m
                    JOIN estaciones e ON e.id = m.estacion_id
                    WHERE {where_clause}
                    GROUP BY e.id, e.codigo, e.nombre
                    ORDER BY promedio DESC
                    """
                ),
                params,
            )
            .mappings()
            .all()
        )
        for r in agg_rows:
            prom = round(float(r["promedio"]), 3)
            clasif = clasificar_valor(contaminante, prom, umbral_cfg)
            filas.append(
                {
                    "estacion_id": r["estacion_id"],
                    "codigo": r["codigo"],
                    "nombre": r["nombre"],
                    "total_mediciones": r["total_mediciones"],
                    "promedio": prom,
                    "max_val": round(float(r["max_val"]), 3),
                    "min_val": round(float(r["min_val"]), 3),
                    "nivel": clasif["nivel"],
                }
            )

    if formato == "csv":
        csv_stream = generar_csv_reporte(filas, tipo, contaminante, unidad)
        return StreamingResponse(
            csv_stream,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="reporte_contaminacion.csv"'
            },
        )

    pdf_stream = generar_pdf_reporte(
        resumen=resumen,
        filas=filas,
        filtros={
            "tipo": tipo,
            "contaminante": contaminante,
            "unidad": unidad,
            "estacion_id": estacion_id,
            "inicio": inicio.isoformat() if inicio else None,
            "fin": fin.isoformat() if fin else None,
        },
    )
    return StreamingResponse(
        pdf_stream,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="reporte_contaminacion.pdf"'
        },
    )
