from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings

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
    """Verifica si las credenciales AWS S3 están configuradas y no son placeholders."""
    return (
        _is_real_config_value(settings.AWS_ACCESS_KEY_ID)
        and _is_real_config_value(settings.AWS_SECRET_ACCESS_KEY)
        and _is_real_config_value(settings.S3_BUCKET_NAME)
    )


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

    if has_real_s3_credentials():
        s3_key = f"dem/{stored_name}"
        bucket = settings.S3_BUCKET_NAME.strip()
        region = (settings.AWS_REGION or "us-east-1").strip()
        try:
            client = boto3.client(
                "s3",
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID.strip(),
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY.strip(),
                region_name=region,
            )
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
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError(f"Error al subir DEM a AWS S3: {exc}") from exc

    LOCAL_DEM_DIR.mkdir(parents=True, exist_ok=True)
    target_path = LOCAL_DEM_DIR / stored_name
    target_path.write_bytes(content)

    return {
        "nombre_archivo": safe_name,
        "ruta_local": str(target_path),
        "modo": "local",
    }
