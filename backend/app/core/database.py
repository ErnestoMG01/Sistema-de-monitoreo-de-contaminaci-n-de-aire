from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

def normalize_database_url(database_url: str) -> str:
    """Normaliza URLs con prefijo legacy postgres:// a postgresql:// para SQLAlchemy 2."""
    cleaned = database_url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned[len("postgres://") :]
    return cleaned


DATABASE_URL = normalize_database_url(settings.DATABASE_URL)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Provee una sesión de base de datos SQLAlchemy por petición."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
