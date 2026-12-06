from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.routers import (
    auth,
    dem,
    estaciones,
    estadisticas,
    interpolacion,
    mediciones,
    reportes,
    umbrales,
    usuarios,
    zonas,
)

app = FastAPI(
    title="API Monitoreo Contaminación del Aire",
    version="1.0.0",
    description=(
        "Backend GIS para el Sistema de Monitoreo de Contaminación del Aire "
        "(Tuxtla Gutiérrez / Zona Metropolitana)."
    ),
)

raw_cors_origins = settings.cors_origins_list
allow_wildcard_cors = "*" in raw_cors_origins
cors_origins = (
    ["*"]
    if allow_wildcard_cors
    else [origin.strip().rstrip("/") for origin in raw_cors_origins if origin.strip()]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=not allow_wildcard_cors,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(auth.router)
app.include_router(usuarios.router)
app.include_router(estaciones.router)
app.include_router(umbrales.router)
app.include_router(mediciones.router)
app.include_router(zonas.router)
app.include_router(dem.router)
app.include_router(interpolacion.router)
app.include_router(estadisticas.router)
app.include_router(reportes.router)


@app.get("/", tags=["Sistema"])
def root():
    """Endpoint raíz para comprobación rápida en plataformas de despliegue."""
    return {
        "servicio": "API Monitoreo Contaminación del Aire",
        "status": "ok",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["Sistema"])
def health_check(db: Session = Depends(get_db)):
    """Verifica el estado de la API y la conectividad con PostgreSQL."""
    db_status = "ok"
    db_detail = None
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = "error"
        db_detail = str(exc)

    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "servicio": "Backend GIS Contaminación",
        "database": db_status,
        **({"database_error": db_detail} if db_detail else {}),
    }
