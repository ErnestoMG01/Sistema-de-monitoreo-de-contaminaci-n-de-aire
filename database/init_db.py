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


def obtener_database_url() -> str:
    db_url = os.getenv("DATABASE_URL")
    if not db_url or "TU-ENDPOINT-RDS" in db_url:
        print("[ERROR] No se encontró una DATABASE_URL válida configurada.")
        print("Configura la variable DATABASE_URL en 'backend/.env' con tu Endpoint de AWS RDS:")
        print("Ejemplo: DATABASE_URL=postgresql://postgres:TuPassword@monitoreo-aire-db.xxxx.us-east-1.rds.amazonaws.com:5432/monitoreo_aire")
        sys.exit(1)
    return db_url


def asegurar_base_de_datos(db_url: str) -> str:
    """Conecta a la base por defecto 'postgres' en RDS y crea 'monitoreo_aire' si aún no existe."""
    parsed = urlparse(db_url)
    target_db = (parsed.path or "/monitoreo_aire").lstrip("/") or "monitoreo_aire"
    admin_url = urlunparse(parsed._replace(path="/postgres"))

    print(f"[1/4] Conectando al servidor RDS ({parsed.hostname}:{parsed.port or 5432})...")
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


def verificar_despliegue(conn) -> None:
    print("[4/4] Verificando instalación de PostGIS y conteo de tablas...")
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
    asegurar_base_de_datos(db_url)

    conn = psycopg2.connect(db_url, connect_timeout=15)
    try:
        ejecutar_script_sql(conn, BASE_DIR / "schema.sql", "[2/4]")
        ejecutar_script_sql(conn, BASE_DIR / "seed_data.sql", "[3/4]")
        verificar_despliegue(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
