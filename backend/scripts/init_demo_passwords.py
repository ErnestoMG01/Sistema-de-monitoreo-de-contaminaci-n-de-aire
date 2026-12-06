"""Script para actualizar los password_hash de prueba en la BD local a hashes bcrypt reales."""

from pathlib import Path
import sys

# Permite ejecutar el script desde backend/ o desde la raíz del proyecto
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env")
except ImportError:
    pass

from sqlalchemy import text  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402

DEMO_PASSWORDS: dict[str, str] = {
    "admin@aire.mx": "Admin123!",
    "tecnico@aire.mx": "Tecnico123!",
    "analista@aire.mx": "Analista123!",
    "consulta@aire.mx": "Consulta123!",
}


def main() -> None:
    db = SessionLocal()
    try:
        updated = 0
        for email, plain_password in DEMO_PASSWORDS.items():
            result = db.execute(
                text(
                    """
                    UPDATE usuarios
                    SET password_hash = :password_hash
                    WHERE LOWER(email) = LOWER(:email)
                    """
                ),
                {
                    "email": email,
                    "password_hash": hash_password(plain_password),
                },
            )
            updated += result.rowcount or 0
        db.commit()
        print(f"Hashes bcrypt actualizados correctamente para {updated} usuario(s) demo.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
