from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.schemas.umbral import UmbralOut, UmbralUpdate

router = APIRouter(prefix="/api/umbrales", tags=["Umbrales"])

DEFAULT_UMBRALES: dict[str, dict[str, float]] = {
    "pm25": {"limite_bueno": 12.0, "limite_moderado": 35.4, "limite_alto": 55.4, "limite_critico": 150.4},
    "pm10": {"limite_bueno": 54.0, "limite_moderado": 154.0, "limite_alto": 254.0, "limite_critico": 354.0},
    "no2": {"limite_bueno": 53.0, "limite_moderado": 100.0, "limite_alto": 360.0, "limite_critico": 649.0},
    "so2": {"limite_bueno": 35.0, "limite_moderado": 75.0, "limite_alto": 185.0, "limite_critico": 304.0},
    "co": {"limite_bueno": 4.4, "limite_moderado": 9.4, "limite_alto": 12.4, "limite_critico": 15.4},
    "o3": {"limite_bueno": 54.0, "limite_moderado": 70.0, "limite_alto": 85.0, "limite_critico": 105.0},
}


def _resolve_umbral(
    contaminante: str,
    umbrales: dict[str, Any] | list[dict[str, Any]] | None,
) -> dict[str, float]:
    key = (contaminante or "pm25").lower()

    if isinstance(umbrales, dict):
        if "limite_bueno" in umbrales:
            return umbrales
        if key in umbrales:
            return umbrales[key]
    elif isinstance(umbrales, list):
        for item in umbrales:
            if str(item.get("contaminante", "")).lower() == key:
                return item

    return DEFAULT_UMBRALES.get(key, DEFAULT_UMBRALES["pm25"])


def clasificar_valor(
    contaminante: str,
    valor: float | None,
    umbrales: dict[str, Any] | list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Clasifica una medición según umbrales y devuelve nivel, color_hex y colorRgb."""
    if valor is None:
        return {
            "nivel": "Sin datos",
            "color_hex": "#94A3B8",
            "colorRgb": [148, 163, 184, 120],
        }

    cfg = _resolve_umbral(contaminante, umbrales)
    bueno = float(cfg["limite_bueno"])
    moderado = float(cfg["limite_moderado"])
    alto = float(cfg["limite_alto"])

    if valor <= bueno:
        return {
            "nivel": "Bueno",
            "color_hex": "#22C55E",
            "colorRgb": [34, 197, 94, 140],
        }
    if valor <= moderado:
        return {
            "nivel": "Moderado",
            "color_hex": "#EAB308",
            "colorRgb": [234, 179, 8, 150],
        }
    if valor <= alto:
        return {
            "nivel": "Alto",
            "color_hex": "#F97316",
            "colorRgb": [249, 115, 22, 165],
        }
    return {
        "nivel": "Crítico",
        "color_hex": "#EF4444",
        "colorRgb": [239, 68, 68, 180],
    }


@router.get("", response_model=list[UmbralOut])
def listar_umbrales(db: Session = Depends(get_db)):
    """Lista la configuración vigente de umbrales por contaminante."""
    rows = (
        db.execute(
            text(
                """
                SELECT
                    id,
                    contaminante,
                    unidad,
                    limite_bueno::float AS limite_bueno,
                    limite_moderado::float AS limite_moderado,
                    limite_alto::float AS limite_alto,
                    limite_critico::float AS limite_critico
                FROM umbrales_config
                ORDER BY id ASC
                """
            )
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.put("/{contaminante}", response_model=UmbralOut)
def actualizar_umbral(
    contaminante: str,
    payload: UmbralUpdate,
    db: Session = Depends(get_db),
    _user: dict[str, Any] = Depends(require_roles(["ADMIN"])),
):
    """Actualiza los límites de clasificación para un contaminante (solo ADMIN)."""
    updated = (
        db.execute(
            text(
                """
                UPDATE umbrales_config
                SET limite_bueno = :limite_bueno,
                    limite_moderado = :limite_moderado,
                    limite_alto = :limite_alto,
                    limite_critico = :limite_critico
                WHERE LOWER(contaminante) = LOWER(:contaminante)
                RETURNING
                    id,
                    contaminante,
                    unidad,
                    limite_bueno::float AS limite_bueno,
                    limite_moderado::float AS limite_moderado,
                    limite_alto::float AS limite_alto,
                    limite_critico::float AS limite_critico
                """
            ),
            {
                "contaminante": contaminante.strip(),
                "limite_bueno": payload.limite_bueno,
                "limite_moderado": payload.limite_moderado,
                "limite_alto": payload.limite_alto,
                "limite_critico": payload.limite_critico,
            },
        )
        .mappings()
        .first()
    )
    if not updated:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contaminante '{contaminante}' no encontrado en umbrales_config",
        )
    db.commit()
    return dict(updated)
