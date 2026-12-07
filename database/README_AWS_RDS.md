# Guía de Despliegue y Administración: Base de Datos (PostGIS) y AWS (RDS + S3)
**Responsable:** Ernesto (Base de Datos, Seguridad JWT/Roles y Arquitectura AWS)

---

## 1. Creación de AWS RDS (PostgreSQL + PostGIS) en Learner Lab

1. Inicia el laboratorio en **AWS Academy Learner Lab** (*Start Lab*) y abre la consola de AWS cuando el indicador esté en verde.
2. Dirígete a **RDS** → **Create database**:
   - **Creation method:** `Standard create`
   - **Engine options:** `PostgreSQL` (versión `PostgreSQL 15` o superior; en el laboratorio se creó `18.3`)
   - **Templates:** `Free tier` (o `Dev/Test` con instancia `db.t3.micro` si el sandbox restringe Free Tier)
   - **DB instance identifier:** `monitoreo-aire-db`
   - **Master username:** `postgres`
   - **Master password:** define una contraseña para el equipo (ej. `MonitoreoAire2026!`)
3. En la sección **Connectivity**:
   - Despliega *Additional configuration* y selecciona **Public access: No** (el backend corre en la misma VPC).
   - En **VPC security group (firewall)** selecciona `Create new` y nómbralo `monitoreo-aire-rds-sg`.
4. Haz clic en **Create database** y espera a que el estado cambie a `Available`.
5. Entra al Security Group asociado → pestaña **Inbound rules** → **Edit inbound rules** → **Add rule**:
   - **Type:** `PostgreSQL` (TCP `5432`)
   - **Source:** el Security Group de la instancia EC2 del backend (`monitoreo-aire-ec2-sg`).
   - **No** abras `0.0.0.0/0`: la base solo debe aceptar tráfico del backend.
   - Haz clic en **Save rules**.

---

## 2. Carga del Esquema PostGIS y Datos Semilla

Tienes dos formas de cargar `schema.sql` y `seed_data.sql` hacia tu Endpoint de RDS:

### Opción A (Recomendada en Windows - Sin instalar cliente `psql`)
Configura tu cadena `DATABASE_URL` en `backend/.env` y ejecuta el script automatizado en Python:

```bash
python database/init_db.py
```

El script realiza automáticamente los 4 pasos:
1. Se conecta al RDS y crea la base de datos `monitoreo_aire` si no existe.
2. Ejecuta `database/schema.sql` (activa `postgis`, crea tablas, triggers `PointZ`, índices `GIST` y vistas).
3. Ejecuta `database/seed_data.sql` (4 usuarios por rol, 6 umbrales, 4 polígonos de zonas, 12 estaciones y 2,880 mediciones de 30 días).
4. Imprime en consola el diagnóstico de verificación de PostGIS y conteo de filas.

### Opción B (Con cliente `psql` tradicional)
```bash
psql -h TU-ENDPOINT-RDS.rds.amazonaws.com -U postgres -d postgres -c "CREATE DATABASE monitoreo_aire;"
psql -h TU-ENDPOINT-RDS.rds.amazonaws.com -U postgres -d monitoreo_aire -f database/schema.sql
psql -h TU-ENDPOINT-RDS.rds.amazonaws.com -U postgres -d monitoreo_aire -f database/seed_data.sql
```

---

## 3. Configuración del Bucket AWS S3 (DEM y Reportes)

1. Ve a **S3** → **Create bucket**:
   - **Bucket name:** `monitoreo-aire-gis-2026` (o un nombre único en `us-east-1`).
   - Crea dentro del bucket las carpetas:
     - `dem-files/` (para modelos digitales de elevación GeoTIFF / Terrarium)
     - `reports/` (para reportes PDF/CSV exportados)
2. Ve a la pestaña **Permissions** del bucket → sección **Cross-origin resource sharing (CORS)** → **Edit** y pega el contenido de [`database/s3_cors_policy.json`](./s3_cors_policy.json).

---

## 4. Credenciales de Prueba por Rol (RF-10)

Cada usuario semilla tiene su propia contraseña (hashes bcrypt reales en `seed_data.sql`):

| Rol | Email | Contraseña | Permisos en el Sistema |
| :--- | :--- | :--- | :--- |
| `ADMIN` | `admin@aire.mx` | `Admin123!` | Control total: usuarios, umbrales, estaciones, polígonos, cargas y reportes |
| `TECNICO` | `tecnico@aire.mx` | `Tecnico123!` | Gestión de estaciones, registro manual y carga masiva CSV/Excel de mediciones |
| `ANALISTA` | `analista@aire.mx` | `Analista123!` | Ejecución de interpolación IDW/Kriging, zonas críticas, comparativas y exportación PDF/CSV |
| `CONSULTA` | `consulta@aire.mx` | `Consulta123!` | Visualización del explorador GIS 2D/3D y consulta de indicadores históricos |

> Si ejecutas `database/init_db.py`, este vuelve a generar los hashes bcrypt automáticamente
> (paso `[4/5]`) para garantizar compatibilidad con el backend.
