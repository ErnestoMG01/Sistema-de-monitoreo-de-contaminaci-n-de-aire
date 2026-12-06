from datetime import datetime, timezone
import logging
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, PartialCredentialsError

from app.core.config import settings

logger = logging.getLogger(__name__)

# Directorio base de backend/ (dos niveles arriba de app/services/s3_service.py)
_BACKEND_DIR = Path(__file__).resolve().parents[2]
LOCAL_DEM_DIR = _BACKEND_DIR / "uploads" / "dem"

_PLACEHOLDER_MARKERS = (
    "tu_",
    "your_",
    "placeholder",
    "changeme",
    "cambia_",
    "example",
    "fake",
    "dummy",
    "xxx",
    "<",
    ">",
)


def _is_real_config_value(value: str | None) -> bool:
    if not value:
        return False
    cleaned = value.strip()
    if not cleaned:
        return False
    lowered = cleaned.lower()
    return not any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def has_real_s3_credentials() -> bool:
    """Verifica si hay credenciales explícitas válidas y bucket S3 real configurado."""
    return (
        _is_real_config_value(settings.AWS_ACCESS_KEY_ID)
        and _is_real_config_value(settings.AWS_SECRET_ACCESS_KEY)
        and _is_real_config_value(settings.S3_BUCKET_NAME)
    )


def _build_s3_client(region: str) -> Any | None:
    """
    Construye el cliente boto3 S3 soportando:
    1) Credenciales explícitas en .env (incluyendo AWS_SESSION_TOKEN opcional de Learner Lab).
    2) Credenciales por defecto del entorno / IAM Role de EC2 (LabRole) si AWS_ACCESS_KEY_ID está vacío.
    Devuelve None si no hay configuración válida para usar S3.
    """
    if not _is_real_config_value(settings.S3_BUCKET_NAME):
        return None

    access_key = (settings.AWS_ACCESS_KEY_ID or "").strip()
    secret_key = (settings.AWS_SECRET_ACCESS_KEY or "").strip()
    session_token = (settings.AWS_SESSION_TOKEN or "").strip()

    # Modo 1: credenciales explícitas configuradas en .env
    if access_key:
        if not (_is_real_config_value(access_key) and _is_real_config_value(secret_key)):
            return None
        client_kwargs: dict[str, Any] = {
            "aws_access_key_id": access_key,
            "aws_secret_access_key": secret_key,
            "region_name": region,
        }
        if _is_real_config_value(session_token):
            client_kwargs["aws_session_token"] = session_token
        return boto3.client("s3", **client_kwargs)

    # Modo 2: credenciales por defecto del entorno o IAM Role de EC2 (LabRole)
    session = boto3.Session(region_name=region)
    if session.get_credentials() is None:
        return None
    return session.client("s3", region_name=region)


def _sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return sanitized or "dem_file"


def guardar_dem(
    filename: str,
    content: bytes,
    content_type: str | None = None,
) -> dict[str, Any]:
    """Almacena un archivo DEM en AWS S3 o en almacenamiento local de respaldo."""
    safe_name = _sanitize_filename(filename)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    unique_prefix = uuid4().hex[:8]
    stored_name = f"{timestamp}_{unique_prefix}_{safe_name}"

    region = (settings.AWS_REGION or "us-east-1").strip()
    client = _build_s3_client(region)
    if client is not None:
        s3_key = f"dem/{stored_name}"
        bucket = settings.S3_BUCKET_NAME.strip()
        try:
            extra_args: dict[str, Any] = {}
            if content_type:
                extra_args["ContentType"] = content_type
            client.put_object(
                Bucket=bucket,
                Key=s3_key,
                Body=content,
                **extra_args,
            )
            s3_url = f"https://{bucket}.s3.{region}.amazonaws.com/{s3_key}"
            return {
                "nombre_archivo": safe_name,
                "s3_key": s3_key,
                "s3_url": s3_url,
                "modo": "s3",
            }
        except (NoCredentialsError, PartialCredentialsError, BotoCoreError, ClientError) as exc:
            logger.warning(
                "No se pudo subir el archivo DEM a S3 (%s); usando almacenamiento local de respaldo.",
                exc,
            )

    LOCAL_DEM_DIR.mkdir(parents=True, exist_ok=True)
    target_path = LOCAL_DEM_DIR / stored_name
    target_path.write_bytes(content)

    return {
        "nombre_archivo": safe_name,
        "ruta_local": str(target_path),
        "modo": "local",
    }
