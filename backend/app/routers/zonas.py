import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.schemas.zona import ZonaCreate, ZonaOut

router = APIRouter(prefix="/api/zonas", tags=["Zonas de Estudio"])


@router.get("", response_model=list[ZonaOut])
def listar_zonas(db: Session = Depends(get_db)):
    """Lista las zonas de estudio registradas con su polígono en formato GeoJSON."""
    rows = (
        db.execute(
            text(
                """
                SELECT
                    id,
                    nombre,
                    descripcion,
                    elevacion_promedio_msnm::float AS elevacion_promedio_msnm,
                    ST_AsGeoJSON(poligono)::json AS poligono,
                    creado_por
                FROM zonas_estudio
                ORDER BY id ASC
                """
            )
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.post("", response_model=ZonaOut, status_code=status.HTTP_201_CREATED)
def crear_zona(
    payload: ZonaCreate,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(require_roles(["ADMIN", "ANALISTA"])),
):
    """Crea una nueva zona de estudio poligonal en PostGIS (ADMIN o ANALISTA)."""
    geojson_str = json.dumps(
        {
            "type": "Polygon",
            "coordinates": [payload.coordenadas],
        }
    )

    try:
        row = (
            db.execute(
                text(
                    """
                    INSERT INTO zonas_estudio (
                        nombre,
                        descripcion,
                        poligono,
                        elevacion_promedio_msnm,
                        creado_por
                    )
                    VALUES (
                        :nombre,
                        :descripcion,
                        ST_SetSRID(ST_GeomFromGeoJSON(:geojson), 4326),
                        :elevacion_promedio_msnm,
                        :creado_por
                    )
                    RETURNING
                        id,
                        nombre,
                        descripcion,
                        elevacion_promedio_msnm::float AS elevacion_promedio_msnm,
                        ST_AsGeoJSON(poligono)::json AS poligono,
                        creado_por
                    """
                ),
                {
                    "nombre": payload.nombre.strip(),
                    "descripcion": payload.descripcion,
                    "geojson": geojson_str,
                    "elevacion_promedio_msnm": payload.elevacion_promedio_msnm,
                    "creado_por": current_user["id"],
                },
            )
            .mappings()
            .first()
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No se pudo registrar el polígono en PostGIS: {exc}",
        ) from exc

    return dict(row)


@router.delete("/{zona_id}")
def eliminar_zona(
    zona_id: int,
    db: Session = Depends(get_db),
    _user: dict[str, Any] = Depends(require_roles(["ADMIN"])),
):
    """Elimina una zona de estudio por ID (solo ADMIN)."""
    deleted = (
        db.execute(
            text("DELETE FROM zonas_estudio WHERE id = :id RETURNING id, nombre"),
            {"id": zona_id},
        )
        .mappings()
        .first()
    )
    if not deleted:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Zona de estudio no encontrada",
        )
    db.commit()
    return {
        "detail": "Zona de estudio eliminada correctamente",
        "id": deleted["id"],
        "nombre": deleted["nombre"],
    }
