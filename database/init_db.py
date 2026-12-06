"""
Script de Inicialización y Verificación de Base de Datos PostgreSQL + PostGIS (AWS RDS / Local)
Responsable: Ernesto (Base de Datos, Seguridad y Despliegue AWS)

Uso:
  1. Configurar DATABASE_URL en backend/.env (o pasarla como variable de entorno)
  2. Ejecutar desde la raíz del proyecto:
       python database/init_db.py
"""

import os
import sys
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

# Cargar variables desde backend/.env o .env en la raíz si existen
load_dotenv(ROOT_DIR / "backend" / ".env")
load_dotenv(ROOT_DIR / ".env")


DEMO_PASSWORDS: dict[str, str] = {
    "admin@aire.mx": "Admin123!",
    "tecnico@aire.mx": "Tecnico123!",
    "analista@aire.mx": "Analista123!",
    "consulta@aire.mx": "Consulta123!",
}


def obtener_database_url() -> str:
    db_url = (os.getenv("DATABASE_URL") or "").strip()
    if not db_url or "TU-ENDPOINT-RDS" in db_url:
        print("[ERROR] No se encontró una DATABASE_URL válida configurada.")
        print("Configura la variable DATABASE_URL en 'backend/.env' con tu Endpoint de PostgreSQL:")
        print("Ejemplo: DATABASE_URL=postgresql://postgres:TuPassword@host.neon.tech:5432/monitoreo_aire?sslmode=require")
        sys.exit(1)
    if db_url.startswith("postgres://"):
        db_url = "postgresql://" + db_url[len("postgres://") :]
    return db_url


def asegurar_base_de_datos(db_url: str) -> str:
    """Conecta a la base por defecto 'postgres' en RDS y crea 'monitoreo_aire' si aún no existe."""
    parsed = urlparse(db_url)
    target_db = (parsed.path or "/monitoreo_aire").lstrip("/") or "monitoreo_aire"
    admin_url = urlunparse(parsed._replace(path="/postgres"))

    print(f"[1/5] Conectando al servidor PostgreSQL ({parsed.hostname}:{parsed.port or 5432})...")
    conn = psycopg2.connect(admin_url, connect_timeout=15)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (target_db,))
        existe = cur.fetchone() is not None
        if not existe:
            print(f"      Creando base de datos '{target_db}'...")
            cur.execute(f'CREATE DATABASE "{target_db}";')
        else:
            print(f"      La base de datos '{target_db}' ya existe.")
    conn.close()
    return target_db


def ejecutar_script_sql(conn, ruta_sql: Path, paso: str) -> None:
    print(f"{paso} Ejecutando '{ruta_sql.name}'...")
    sql_content = ruta_sql.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql_content)
    conn.commit()


def actualizar_passwords_bcrypt(conn) -> None:
    print("[4/5] Actualizando contraseñas de usuarios demo con hashes bcrypt reales...")
    try:
        import bcrypt
    except ImportError:
        print(
            "[AVISO] El paquete 'bcrypt' no está instalado en este entorno Python. "
            "Se omitió la actualización automática de hashes bcrypt; ejecuta "
            "'python backend/scripts/init_demo_passwords.py' con el entorno virtual del backend."
        )
        return

    updated = 0
    with conn.cursor() as cur:
        for email, plain_password in DEMO_PASSWORDS.items():
            hashed = bcrypt.hashpw(
                plain_password.encode("utf-8"),
                bcrypt.gensalt(),
            ).decode("utf-8")
            cur.execute(
                """
                UPDATE usuarios
                SET password_hash = %s
                WHERE LOWER(email) = LOWER(%s);
                """,
                (hashed, email),
            )
            updated += cur.rowcount or 0
    conn.commit()
    print(f"      Hashes bcrypt actualizados para {updated} usuario(s) demo.")


def verificar_despliegue(conn) -> None:
    print("[5/5] Verificando instalación de PostGIS y conteo de tablas...")
    with conn.cursor() as cur:
        cur.execute("SELECT PostGIS_Full_Version();")
        postgis_ver = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM usuarios;")
        total_usuarios = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM zonas_estudio;")
        total_zonas = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM estaciones WHERE activa = TRUE;")
        total_estaciones = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM mediciones;")
        total_mediciones = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM vw_ultimas_mediciones_estacion;")
        total_vista = cur.fetchone()[0]

    print("\n" + "=" * 68)
    print("RESUMEN DE VERIFICACIÓN EN AWS RDS (PostgreSQL + PostGIS)")
    print("=" * 68)
    print(f"  PostGIS activo         : {postgis_ver.split()[0]}")
    print(f"  Usuarios registrados   : {total_usuarios} (ADMIN, TECNICO, ANALISTA, CONSULTA)")
    print(f"  Zonas de estudio (GIS) : {total_zonas} polígonos SRID 4326")
    print(f"  Estaciones 3D (PointZ) : {total_estaciones} estaciones activas")
    print(f"  Mediciones históricas  : {total_mediciones} registros cargados")
    print(f"  Vista tiempo real      : {total_vista} estaciones listas para API/Mapa 3D")
    print("=" * 68)


def main() -> None:
    db_url = obtener_database_url()
    try:
        conn = psycopg2.connect(db_url, connect_timeout=15)
        print("[1/5] Conexión directa exitosa a la base de datos objetivo (se omite creación de BD).")
    except psycopg2.OperationalError as exc:
        err_msg = str(exc).lower()
        if (
            "does not exist" in err_msg
            or "no existe" in err_msg
            or getattr(exc, "pgcode", None) == "3D000"
        ):
            asegurar_base_de_datos(db_url)
            conn = psycopg2.connect(db_url, connect_timeout=15)
        else:
            raise

    try:
        ejecutar_script_sql(conn, BASE_DIR / "schema.sql", "[2/5]")
        ejecutar_script_sql(conn, BASE_DIR / "seed_data.sql", "[3/5]")
        actualizar_passwords_bcrypt(conn)
        verificar_despliegue(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
