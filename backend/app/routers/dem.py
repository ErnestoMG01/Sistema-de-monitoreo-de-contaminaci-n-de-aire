from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.core.security import require_roles
from app.services.s3_service import guardar_dem

router = APIRouter(prefix="/api/dem", tags=["Modelos Digitales de Elevación (DEM)"])

EXTENSIONES_DEM_PERMITIDAS = {".tif", ".tiff", ".asc", ".csv", ".json"}


@router.post("/importar", status_code=status.HTTP_201_CREATED)
async def importar_dem(
    archivo: UploadFile = File(
        ...,
        description="Archivo DEM (.tif, .tiff, .asc, .csv, .json)",
    ),
    _user: dict[str, Any] = Depends(require_roles(["ADMIN", "TECNICO"])),
):
    """
    Importa un Modelo Digital de Elevación (DEM) en AWS S3 (si hay credenciales reales)
    o en almacenamiento local (`backend/uploads/dem/`) para entornos de desarrollo.
    """
    if not archivo.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo debe tener un nombre válido.",
        )

    ext = Path(archivo.filename).suffix.lower()
    if ext not in EXTENSIONES_DEM_PERMITIDAS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Extensión '{ext or '(sin extensión)'}' no soportada. "
                f"Formatos permitidos: {', '.join(sorted(EXTENSIONES_DEM_PERMITIDAS))}"
            ),
        )

    content = await archivo.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo DEM está vacío.",
        )

    try:
        resultado = guardar_dem(
            filename=archivo.filename,
            content=content,
            content_type=archivo.content_type,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return resultado
