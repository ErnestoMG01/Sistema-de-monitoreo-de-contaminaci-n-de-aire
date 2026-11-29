from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.schemas.estacion import (
    EstacionCreate,
    EstacionEstadoUpdate,
    EstacionOut,
    EstacionUpdate,
    UltimaMedicionOut,
)
from app.schemas.medicion import MedicionListResponse, MedicionOut

router = APIRouter(prefix="/api/estaciones", tags=["Estaciones"])

_SELECT_ESTACION_WITH_LAST = """
SELECT
    e.id,
    e.codigo,
    e.nombre,
    e.descripcion,
    e.ubicacion_texto,
    e.latitud::float AS latitud,
    e.longitud::float AS longitud,
    e.elevacion_msnm::float AS elevacion_msnm,
    e.activa,
    m.fecha_hora AS m_fecha_hora,
    m.pm25::float AS m_pm25,
    m.pm10::float AS m_pm10,
    m.no2::float AS m_no2,
    m.so2::float AS m_so2,
    m.co::float AS m_co,
    m.o3::float AS m_o3,
    m.temperatura_c::float AS m_temperatura_c,
    m.viento_velocidad_ms::float AS m_viento_velocidad_ms,
    m.viento_direccion_deg AS m_viento_direccion_deg
FROM estaciones e
LEFT JOIN LATERAL (
    SELECT
        fecha_hora,
        pm25,
        pm10,
        no2,
        so2,
        co,
        o3,
        temperatura_c,
        viento_velocidad_ms,
        viento_direccion_deg
    FROM mediciones
    WHERE estacion_id = e.id
    ORDER BY fecha_hora DESC
    LIMIT 1
) m ON TRUE
"""


def _map_estacion_row(row: dict[str, Any]) -> EstacionOut:
    ultima_medicion = None
    if row["m_fecha_hora"] is not None:
        ultima_medicion = UltimaMedicionOut(
            fecha_hora=row["m_fecha_hora"],
            pm25=row["m_pm25"],
            pm10=row["m_pm10"],
            no2=row["m_no2"],
            so2=row["m_so2"],
            co=row["m_co"],
            o3=row["m_o3"],
            temperatura_c=row["m_temperatura_c"],
            viento_velocidad_ms=row["m_viento_velocidad_ms"],
            viento_direccion_deg=row["m_viento_direccion_deg"],
        )

    return EstacionOut(
        id=row["id"],
        codigo=row["codigo"],
        nombre=row["nombre"],
        descripcion=row["descripcion"],
        ubicacion_texto=row["ubicacion_texto"],
        lat=row["latitud"],
        lng=row["longitud"],
        latitud=row["latitud"],
        longitud=row["longitud"],
        elevacion=row["elevacion_msnm"],
        elevacion_msnm=row["elevacion_msnm"],
        activa=row["activa"],
        valor_actual=row["m_pm25"],
        ultima_medicion=ultima_medicion,
    )


def _get_estacion_or_404(db: Session, estacion_id: int) -> EstacionOut:
    row = (
        db.execute(
            text(_SELECT_ESTACION_WITH_LAST + " WHERE e.id = :id"),
            {"id": estacion_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Estación no encontrada",
        )
    return _map_estacion_row(dict(row))


@router.get("", response_model=list[EstacionOut])
def listar_estaciones(
    solo_activas: bool = Query(False, description="Filtrar únicamente estaciones activas"),
    db: Session = Depends(get_db),
):
    """Lista las estaciones de monitoreo con su última medición registrada."""
    where_clause = " WHERE e.activa = TRUE" if solo_activas else ""
    rows = (
        db.execute(text(_SELECT_ESTACION_WITH_LAST + where_clause + " ORDER BY e.id ASC"))
        .mappings()
        .all()
    )
    return [_map_estacion_row(dict(r)) for r in rows]


@router.get("/{estacion_id}/historial", response_model=MedicionListResponse)
def historial_estacion(
    estacion_id: int,
    fecha_inicio: datetime | None = Query(None),
    fecha_fin: datetime | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Obtiene el historial paginado y filtrable por fechas de una estación."""
    estacion = (
        db.execute(
            text("SELECT id, codigo, nombre FROM estaciones WHERE id = :id"),
            {"id": estacion_id},
        )
        .mappings()
        .first()
    )
    if not estacion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Estación no encontrada",
        )

    filters = ["m.estacion_id = :estacion_id"]
    params: dict[str, Any] = {
        "estacion_id": estacion_id,
        "limit": limit,
        "offset": offset,
    }
    if fecha_inicio is not None:
        filters.append("m.fecha_hora >= :fecha_inicio")
        params["fecha_inicio"] = fecha_inicio
    if fecha_fin is not None:
        filters.append("m.fecha_hora <= :fecha_fin")
        params["fecha_fin"] = fecha_fin

    where_sql = " WHERE " + " AND ".join(filters)

    total = db.execute(
        text(f"SELECT COUNT(*) FROM mediciones m {where_sql}"),
        params,
    ).scalar_one()

    rows = (
        db.execute(
            text(
                f"""
                SELECT
                    m.id,
                    m.estacion_id,
                    e.codigo AS estacion_codigo,
                    e.nombre AS estacion_nombre,
                    m.fecha_hora,
                    m.pm25::float AS pm25,
                    m.pm10::float AS pm10,
                    m.no2::float AS no2,
                    m.so2::float AS so2,
                    m.co::float AS co,
                    m.o3::float AS o3,
                    m.temperatura_c::float AS temperatura_c,
                    m.viento_velocidad_ms::float AS viento_velocidad_ms,
                    m.viento_direccion_deg,
                    m.registrado_por
                FROM mediciones m
                JOIN estaciones e ON e.id = m.estacion_id
                {where_sql}
                ORDER BY m.fecha_hora DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            params,
        )
        .mappings()
        .all()
    )

    return MedicionListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[MedicionOut(**dict(r)) for r in rows],
    )


@router.post("", response_model=EstacionOut, status_code=status.HTTP_201_CREATED)
def crear_estacion(
    payload: EstacionCreate,
    db: Session = Depends(get_db),
    _user: dict[str, Any] = Depends(require_roles(["ADMIN", "TECNICO"])),
):
    """Registra una nueva estación de monitoreo con geometría PointZ PostGIS (ADMIN o TECNICO)."""
    try:
        inserted = (
            db.execute(
                text(
                    """
                    INSERT INTO estaciones (
                        codigo, nombre, descripcion, ubicacion_texto,
                        latitud, longitud, elevacion_msnm, geom, activa
                    )
                    VALUES (
                        :codigo, :nombre, :descripcion, :ubicacion_texto,
                        :lat, :lng, :elev,
                        ST_SetSRID(ST_MakePoint(:lng, :lat, :elev), 4326),
                        :activa
                    )
                    RETURNING id
                    """
                ),
                {
                    "codigo": payload.codigo.strip(),
                    "nombre": payload.nombre.strip(),
                    "descripcion": payload.descripcion,
                    "ubicacion_texto": payload.ubicacion_texto,
                    "lat": payload.latitud,
                    "lng": payload.longitud,
                    "elev": payload.elevacion_msnm,
                    "activa": payload.activa,
                },
            )
            .mappings()
            .first()
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una estación con ese código",
        ) from exc

    return _get_estacion_or_404(db, inserted["id"])


@router.put("/{estacion_id}", response_model=EstacionOut)
@router.patch("/{estacion_id}", response_model=EstacionOut)
def actualizar_estacion(
    estacion_id: int,
    payload: EstacionUpdate,
    db: Session = Depends(get_db),
    _user: dict[str, Any] = Depends(require_roles(["ADMIN", "TECNICO"])),
):
    """Actualiza total o parcialmente los datos de una estación (incluido `activa`) y recalcula su geometría PostGIS (ADMIN o TECNICO)."""
    existing = (
        db.execute(
            text(
                """
                SELECT
                    id, codigo, nombre, descripcion, ubicacion_texto,
                    latitud::float AS latitud,
                    longitud::float AS longitud,
                    elevacion_msnm::float AS elevacion_msnm,
                    activa
                FROM estaciones
                WHERE id = :id
                """
            ),
            {"id": estacion_id},
        )
        .mappings()
        .first()
    )
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Estación no encontrada",
        )

    lat = payload.latitud if payload.latitud is not None else existing["latitud"]
    lng = payload.longitud if payload.longitud is not None else existing["longitud"]
    elev = (
        payload.elevacion_msnm
        if payload.elevacion_msnm is not None
        else existing["elevacion_msnm"]
    )

    try:
        db.execute(
            text(
                """
                UPDATE estaciones
                SET codigo = :codigo,
                    nombre = :nombre,
                    descripcion = :descripcion,
                    ubicacion_texto = :ubicacion_texto,
                    latitud = :lat,
                    longitud = :lng,
                    elevacion_msnm = :elev,
                    geom = ST_SetSRID(ST_MakePoint(:lng, :lat, :elev), 4326),
                    activa = :activa
                WHERE id = :id
                """
            ),
            {
                "id": estacion_id,
                "codigo": payload.codigo.strip() if payload.codigo is not None else existing["codigo"],
                "nombre": payload.nombre.strip() if payload.nombre is not None else existing["nombre"],
                "descripcion": (
                    payload.descripcion
                    if payload.descripcion is not None
                    else existing["descripcion"]
                ),
                "ubicacion_texto": (
                    payload.ubicacion_texto
                    if payload.ubicacion_texto is not None
                    else existing["ubicacion_texto"]
                ),
                "lat": lat,
                "lng": lng,
                "elev": elev,
                "activa": payload.activa if payload.activa is not None else existing["activa"],
            },
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El código ya pertenece a otra estación",
        ) from exc

    return _get_estacion_or_404(db, estacion_id)


@router.patch("/{estacion_id}/estado", response_model=EstacionOut)
def cambiar_estado_estacion(
    estacion_id: int,
    payload: EstacionEstadoUpdate,
    db: Session = Depends(get_db),
    _user: dict[str, Any] = Depends(require_roles(["ADMIN", "TECNICO"])),
):
    """Activa o desactiva una estación de monitoreo (ADMIN o TECNICO)."""
    updated = (
        db.execute(
            text(
                """
                UPDATE estaciones
                SET activa = :activa
                WHERE id = :id
                RETURNING id
                """
            ),
            {"id": estacion_id, "activa": payload.activa},
        )
        .mappings()
        .first()
    )
    if not updated:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Estación no encontrada",
        )
    db.commit()
    return _get_estacion_or_404(db, estacion_id)
