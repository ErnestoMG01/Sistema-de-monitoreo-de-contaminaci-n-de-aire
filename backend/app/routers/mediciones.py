from datetime import datetime
from io import BytesIO
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.routers.umbrales import clasificar_valor
from app.schemas.medicion import (
    CorrelacionItem,
    CorrelacionResponse,
    ImportErrorRow,
    ImportResultResponse,
    MedicionCreate,
    MedicionListResponse,
    MedicionOut,
    MedicionUpdate,
)

router = APIRouter(tags=["Mediciones y Meteorología"])

CONTAMINANTES_PERMITIDOS = ("pm25", "pm10", "no2", "so2", "co", "o3")


def _clean_cell(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    return value


def _get_medicion_or_404(db: Session, medicion_id: int) -> MedicionOut:
    row = (
        db.execute(
            text(
                """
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
                WHERE m.id = :id
                """
            ),
            {"id": medicion_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medición no encontrada",
        )
    return MedicionOut(**dict(row))


@router.post(
    "/api/mediciones",
    response_model=MedicionOut,
    status_code=status.HTTP_201_CREATED,
)
def crear_medicion(
    payload: MedicionCreate,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(require_roles(["ADMIN", "TECNICO"])),
):
    """Registra manualmente una medición de contaminantes y meteorología (ADMIN o TECNICO)."""
    estacion = db.execute(
        text("SELECT id FROM estaciones WHERE id = :id"),
        {"id": payload.estacion_id},
    ).first()
    if not estacion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Estación no encontrada",
        )

    try:
        inserted = (
            db.execute(
                text(
                    """
                    INSERT INTO mediciones (
                        estacion_id, fecha_hora,
                        pm25, pm10, no2, so2, co, o3,
                        temperatura_c, viento_velocidad_ms, viento_direccion_deg,
                        registrado_por
                    )
                    VALUES (
                        :estacion_id, :fecha_hora,
                        :pm25, :pm10, :no2, :so2, :co, :o3,
                        :temperatura_c, :viento_velocidad_ms, :viento_direccion_deg,
                        :registrado_por
                    )
                    RETURNING id
                    """
                ),
                {
                    "estacion_id": payload.estacion_id,
                    "fecha_hora": payload.fecha_hora,
                    "pm25": payload.pm25,
                    "pm10": payload.pm10,
                    "no2": payload.no2,
                    "so2": payload.so2,
                    "co": payload.co,
                    "o3": payload.o3,
                    "temperatura_c": payload.temperatura_c,
                    "viento_velocidad_ms": payload.viento_velocidad_ms,
                    "viento_direccion_deg": payload.viento_direccion_deg,
                    "registrado_por": current_user["id"],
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
            detail="Ya existe una medición para esa estación y fecha_hora",
        ) from exc

    return _get_medicion_or_404(db, inserted["id"])


@router.get("/api/mediciones", response_model=MedicionListResponse)
def listar_mediciones(
    estacion_id: int | None = Query(None),
    fecha_inicio: datetime | None = Query(None),
    fecha_fin: datetime | None = Query(None),
    limit: int = Query(1000, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Consulta mediciones con filtros por estación y rango de fechas."""
    filters: list[str] = []
    params: dict[str, Any] = {"limit": limit, "offset": offset}

    if estacion_id is not None:
        filters.append("m.estacion_id = :estacion_id")
        params["estacion_id"] = estacion_id
    if fecha_inicio is not None:
        filters.append("m.fecha_hora >= :fecha_inicio")
        params["fecha_inicio"] = fecha_inicio
    if fecha_fin is not None:
        filters.append("m.fecha_hora <= :fecha_fin")
        params["fecha_fin"] = fecha_fin

    where_sql = (" WHERE " + " AND ".join(filters)) if filters else ""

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
                ORDER BY m.fecha_hora DESC, m.id DESC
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


@router.put("/api/mediciones/{medicion_id}", response_model=MedicionOut)
def actualizar_medicion(
    medicion_id: int,
    payload: MedicionUpdate,
    db: Session = Depends(get_db),
    _user: dict[str, Any] = Depends(require_roles(["ADMIN", "TECNICO"])),
):
    """Edita o corrige una medición existente (ADMIN o TECNICO)."""
    existing = (
        db.execute(
            text(
                """
                SELECT
                    id, estacion_id, fecha_hora,
                    pm25::float AS pm25,
                    pm10::float AS pm10,
                    no2::float AS no2,
                    so2::float AS so2,
                    co::float AS co,
                    o3::float AS o3,
                    temperatura_c::float AS temperatura_c,
                    viento_velocidad_ms::float AS viento_velocidad_ms,
                    viento_direccion_deg
                FROM mediciones
                WHERE id = :id
                """
            ),
            {"id": medicion_id},
        )
        .mappings()
        .first()
    )
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medición no encontrada",
        )

    updates = payload.model_dump(exclude_unset=True, exclude={"viento_velocidad_kmh"})
    if "viento_velocidad_ms" not in updates and payload.viento_velocidad_ms is not None:
        updates["viento_velocidad_ms"] = payload.viento_velocidad_ms

    params = {
        "id": medicion_id,
        "fecha_hora": updates.get("fecha_hora", existing["fecha_hora"]),
        "pm25": updates.get("pm25", existing["pm25"]),
        "pm10": updates.get("pm10", existing["pm10"]),
        "no2": updates.get("no2", existing["no2"]),
        "so2": updates.get("so2", existing["so2"]),
        "co": updates.get("co", existing["co"]),
        "o3": updates.get("o3", existing["o3"]),
        "temperatura_c": updates.get("temperatura_c", existing["temperatura_c"]),
        "viento_velocidad_ms": updates.get(
            "viento_velocidad_ms", existing["viento_velocidad_ms"]
        ),
        "viento_direccion_deg": updates.get(
            "viento_direccion_deg", existing["viento_direccion_deg"]
        ),
    }

    try:
        db.execute(
            text(
                """
                UPDATE mediciones
                SET fecha_hora = :fecha_hora,
                    pm25 = :pm25,
                    pm10 = :pm10,
                    no2 = :no2,
                    so2 = :so2,
                    co = :co,
                    o3 = :o3,
                    temperatura_c = :temperatura_c,
                    viento_velocidad_ms = :viento_velocidad_ms,
                    viento_direccion_deg = :viento_direccion_deg
                WHERE id = :id
                """
            ),
            params,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conflicto de fecha_hora duplicada para la misma estación",
        ) from exc

    return _get_medicion_or_404(db, medicion_id)


@router.post("/api/mediciones/importar", response_model=ImportResultResponse)
async def importar_mediciones(
    archivo: UploadFile | None = File(default=None),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(require_roles(["ADMIN", "TECNICO"])),
):
    """Carga masiva de mediciones desde archivo .csv o .xlsx con UPSERT."""
    upload = archivo or file
    if upload is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Debes adjuntar un archivo .csv o .xlsx en el campo 'archivo' o 'file'.",
        )

    filename = (upload.filename or "").lower()
    if not (filename.endswith(".csv") or filename.endswith(".xlsx")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato no soportado. Sube un archivo .csv o .xlsx",
        )

    content = await upload.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo está vacío",
        )

    try:
        if filename.endswith(".csv"):
            df = pd.read_csv(BytesIO(content))
        else:
            df = pd.read_excel(BytesIO(content), engine="openpyxl")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No se pudo leer el archivo: {exc}",
        ) from exc

    if df.empty:
        return ImportResultResponse(
            importadas=0,
            insertados=0,
            actualizados=0,
            errores_fila=[],
        )

    df.columns = [str(col).strip().lower() for col in df.columns]

    estaciones_rows = (
        db.execute(text("SELECT id, codigo FROM estaciones")).mappings().all()
    )
    id_set = {int(r["id"]) for r in estaciones_rows}
    codigo_to_id = {str(r["codigo"]).strip().upper(): int(r["id"]) for r in estaciones_rows}

    insertados = 0
    actualizados = 0
    errores_fila: list[ImportErrorRow] = []

    upsert_sql = text(
        """
        INSERT INTO mediciones (
            estacion_id, fecha_hora,
            pm25, pm10, no2, so2, co, o3,
            temperatura_c, viento_velocidad_ms, viento_direccion_deg,
            registrado_por
        )
        VALUES (
            :estacion_id, :fecha_hora,
            :pm25, :pm10, :no2, :so2, :co, :o3,
            :temperatura_c, :viento_velocidad_ms, :viento_direccion_deg,
            :registrado_por
        )
        ON CONFLICT (estacion_id, fecha_hora) DO UPDATE SET
            pm25 = COALESCE(EXCLUDED.pm25, mediciones.pm25),
            pm10 = COALESCE(EXCLUDED.pm10, mediciones.pm10),
            no2 = COALESCE(EXCLUDED.no2, mediciones.no2),
            so2 = COALESCE(EXCLUDED.so2, mediciones.so2),
            co = COALESCE(EXCLUDED.co, mediciones.co),
            o3 = COALESCE(EXCLUDED.o3, mediciones.o3),
            temperatura_c = COALESCE(EXCLUDED.temperatura_c, mediciones.temperatura_c),
            viento_velocidad_ms = COALESCE(EXCLUDED.viento_velocidad_ms, mediciones.viento_velocidad_ms),
            viento_direccion_deg = COALESCE(EXCLUDED.viento_direccion_deg, mediciones.viento_direccion_deg),
            registrado_por = EXCLUDED.registrado_por
        RETURNING (xmax = 0) AS inserted
        """
    )

    for idx, raw_row in df.iterrows():
        fila_num = int(idx) + 2  # +1 por índice base 0, +1 por encabezado
        row = {col: _clean_cell(raw_row[col]) for col in df.columns}

        # Resolver estacion_id por estacion_id o codigo
        resolved_estacion_id: int | None = None
        if row.get("estacion_id") is not None:
            try:
                candidate_id = int(row["estacion_id"])
                if candidate_id in id_set:
                    resolved_estacion_id = candidate_id
            except (TypeError, ValueError):
                pass
        elif row.get("codigo") is not None or row.get("estacion_codigo") is not None:
            raw_code = row.get("codigo") if row.get("codigo") is not None else row.get("estacion_codigo")
            code_key = str(raw_code).strip().upper()
            resolved_estacion_id = codigo_to_id.get(code_key)

        if resolved_estacion_id is None:
            errores_fila.append(
                ImportErrorRow(fila=fila_num, error="Estación inexistente o no especificada (estacion_id/codigo)")
            )
            continue

        raw_fecha = row.get("fecha_hora")
        if raw_fecha is None:
            errores_fila.append(ImportErrorRow(fila=fila_num, error="fecha_hora es obligatoria"))
            continue

        parsed_fecha = pd.to_datetime(raw_fecha, errors="coerce")
        if pd.isna(parsed_fecha):
            errores_fila.append(ImportErrorRow(fila=fila_num, error=f"fecha_hora inválida: {raw_fecha}"))
            continue

        try:
            med_data = MedicionCreate(
                estacion_id=resolved_estacion_id,
                fecha_hora=parsed_fecha.to_pydatetime(),
                pm25=row.get("pm25"),
                pm10=row.get("pm10"),
                no2=row.get("no2"),
                so2=row.get("so2"),
                co=row.get("co"),
                o3=row.get("o3"),
                temperatura_c=row.get("temperatura_c"),
                viento_velocidad_ms=row.get("viento_velocidad_ms"),
                viento_velocidad_kmh=row.get("viento_velocidad_kmh"),
                viento_direccion_deg=(
                    int(round(float(row["viento_direccion_deg"])))
                    if row.get("viento_direccion_deg") is not None
                    else None
                ),
            )
        except (ValidationError, TypeError, ValueError) as exc:
            errores_fila.append(ImportErrorRow(fila=fila_num, error=str(exc)))
            continue

        result = (
            db.execute(
                upsert_sql,
                {
                    "estacion_id": med_data.estacion_id,
                    "fecha_hora": med_data.fecha_hora,
                    "pm25": med_data.pm25,
                    "pm10": med_data.pm10,
                    "no2": med_data.no2,
                    "so2": med_data.so2,
                    "co": med_data.co,
                    "o3": med_data.o3,
                    "temperatura_c": med_data.temperatura_c,
                    "viento_velocidad_ms": med_data.viento_velocidad_ms,
                    "viento_direccion_deg": med_data.viento_direccion_deg,
                    "registrado_por": current_user["id"],
                },
            )
            .mappings()
            .first()
        )
        if result and result["inserted"]:
            insertados += 1
        else:
            actualizados += 1

    db.commit()
    return ImportResultResponse(
        importadas=insertados + actualizados,
        insertados=insertados,
        actualizados=actualizados,
        errores_fila=errores_fila,
    )


@router.get("/api/meteorologia/correlacion", response_model=CorrelacionResponse)
def correlacion_meteorologica(
    contaminante: str = Query("pm25", description="pm25, pm10, no2, so2, co u o3"),
    fecha_inicio: datetime | None = Query(None),
    fecha_fin: datetime | None = Query(None),
    estacion_id: int | None = Query(None),
    limit: int = Query(200, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    """Devuelve registros cruzados de concentración + temperatura + vectores de viento por estación."""
    cont_key = contaminante.strip().lower()
    if cont_key not in CONTAMINANTES_PERMITIDOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Contaminante inválido. Permitidos: {', '.join(CONTAMINANTES_PERMITIDOS)}",
        )

    filters: list[str] = []
    params: dict[str, Any] = {"limit": limit}
    if estacion_id is not None:
        filters.append("m.estacion_id = :estacion_id")
        params["estacion_id"] = estacion_id
    if fecha_inicio is not None:
        filters.append("m.fecha_hora >= :fecha_inicio")
        params["fecha_inicio"] = fecha_inicio
    if fecha_fin is not None:
        filters.append("m.fecha_hora <= :fecha_fin")
        params["fecha_fin"] = fecha_fin

    where_sql = (" WHERE " + " AND ".join(filters)) if filters else ""

    umbrales_rows = (
        db.execute(
            text(
                """
                SELECT
                    contaminante,
                    limite_bueno::float AS limite_bueno,
                    limite_moderado::float AS limite_moderado,
                    limite_alto::float AS limite_alto,
                    limite_critico::float AS limite_critico
                FROM umbrales_config
                """
            )
        )
        .mappings()
        .all()
    )
    umbrales_map = {str(r["contaminante"]).lower(): dict(r) for r in umbrales_rows}

    rows = (
        db.execute(
            text(
                f"""
                SELECT
                    e.id AS estacion_id,
                    e.codigo,
                    e.nombre,
                    e.latitud::float AS latitud,
                    e.longitud::float AS longitud,
                    e.elevacion_msnm::float AS elevacion_msnm,
                    m.fecha_hora,
                    m.{cont_key}::float AS valor,
                    m.temperatura_c::float AS temperatura_c,
                    m.viento_velocidad_ms::float AS viento_velocidad_ms,
                    m.viento_direccion_deg
                FROM mediciones m
                JOIN estaciones e ON e.id = m.estacion_id
                {where_sql}
                ORDER BY m.fecha_hora DESC, e.id ASC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )

    items: list[CorrelacionItem] = []
    for r in rows:
        clasif = clasificar_valor(cont_key, r["valor"], umbrales_map)
        items.append(
            CorrelacionItem(
                estacion_id=r["estacion_id"],
                codigo=r["codigo"],
                nombre=r["nombre"],
                latitud=r["latitud"],
                longitud=r["longitud"],
                elevacion_msnm=r["elevacion_msnm"],
                fecha_hora=r["fecha_hora"],
                contaminante=cont_key,
                valor=r["valor"],
                nivel=clasif["nivel"],
                color_hex=clasif["color_hex"],
                colorRgb=clasif["colorRgb"],
                temperatura_c=r["temperatura_c"],
                viento_velocidad_ms=r["viento_velocidad_ms"],
                viento_direccion_deg=r["viento_direccion_deg"],
            )
        )

    return CorrelacionResponse(
        contaminante=cont_key,
        total=len(items),
        items=items,
    )
