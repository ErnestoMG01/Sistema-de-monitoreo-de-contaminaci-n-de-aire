"""
Módulo de Conexión a Base de Datos PostgreSQL + PostGIS (AWS RDS)
Responsable: Ernesto (Base de Datos, Seguridad y Despliegue AWS)
"""

import os
from pathlib import Path
from typing import Generator, Optional

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

# Cargar variables de entorno desde backend/.env
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV_PATH)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/monitoreo_aire",
)

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None


def get_engine() -> Engine:
    """Inicializa de forma diferida (lazy) el pool de conexiones SQLAlchemy hacia AWS RDS."""
    global _engine, _SessionLocal
    if _engine is None:
        _engine = create_engine(
            DATABASE_URL,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
    return _engine


def get_db() -> Generator[Optional[Session], None, None]:
    """Dependencia FastAPI para inyectar sesión de base de datos por petición."""
    db: Optional[Session] = None
    try:
        get_engine()
        if _SessionLocal is not None:
            db = _SessionLocal()
        yield db
    except Exception:
        yield None
    finally:
        if db is not None:
            db.close()


def verificar_conexion_postgis() -> dict:
    """Verifica el estado de conexión con RDS y la versión activa de PostGIS."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            version_pg = conn.execute(text("SELECT version();")).scalar()
            version_postgis = conn.execute(text("SELECT PostGIS_Version();")).scalar()
            total_estaciones = conn.execute(text("SELECT COUNT(*) FROM estaciones WHERE activa = TRUE;")).scalar()
            return {
                "conectado": True,
                "motor": version_pg.split(",")[0] if version_pg else "PostgreSQL",
                "postgis": version_postgis,
                "estaciones_activas": total_estaciones,
            }
    except Exception as exc:
        return {
            "conectado": False,
            "detalle": str(exc),
        }
