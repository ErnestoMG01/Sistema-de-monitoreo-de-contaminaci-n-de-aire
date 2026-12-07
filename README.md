# Sistema Web de Monitoreo de Contaminación Atmosférica

Plataforma web para el monitoreo de calidad del aire en la Zona Metropolitana de
Tuxtla Gutiérrez / Chiapa de Corzo, con visualización geográfica 2D/3D sobre
Modelo Digital de Elevación (DEM), interpolación espacial **IDW** y **Kriging**,
gestión de estaciones y analítica temporal.

> **Estado:** aplicación completa, con backend real, base de datos PostGIS y
> despliegue automatizado en AWS (EC2 + RDS + S3).

---

## Funcionalidades

- **Explorador GIS 2D/3D**: mapa satelital, relieve 3D real (Terrarium DEM),
  estaciones georreferenciadas, malla interpolada IDW/Kriging, leyenda por
  niveles (BUENO/MODERADO/ALTO/CRÍTICO), series temporales y exportación
  PNG/PDF.
- **Estaciones y zonas**: alta de estaciones con geometría `PointZ`, activación,
  delimitación de polígonos de estudio con PostGIS (`GEOMETRY(Polygon,4326)`).
- **Mediciones**: captura manual, carga masiva CSV/Excel con UPSERT y validación,
  filtros y exportación.
- **Analítica**: comparativa entre fechas, estadísticas por estación, zonas
  críticas, correlación meteorológica y reportes oficiales PDF/CSV (RF-09).
- **Seguridad**: JWT + bcrypt, control de acceso por roles
  (`ADMIN`, `TECNICO`, `ANALISTA`, `CONSULTA`).

### Usuarios demo

| Rol | Correo | Contraseña |
| --- | --- | --- |
| ADMIN | `admin@aire.mx` | `Admin123!` |
| TECNICO | `tecnico@aire.mx` | `Tecnico123!` |
| ANALISTA | `analista@aire.mx` | `Analista123!` |
| CONSULTA | `consulta@aire.mx` | `Consulta123!` |

---

## Arquitectura

```
Frontend React (Vite + Tailwind + Deck.gl + MapLibre)
        │  mismo origen
        ▼
Nginx  ──/──────────────►  /var/www/monitoreo (build estático)
       └─/api/──────────►  FastAPI (uvicorn) :8000
                                  │
                                  ├── PostgreSQL + PostGIS (RDS)
                                  └── S3 (archivos DEM)
```

- **Un solo origen**: Nginx sirve el frontend y hace reverse proxy de `/api`,
  por lo que no hay CORS ni Mixed Content.
- **Modo demo**: el frontend incluye datos simulados como respaldo si el backend
  no responde; la insignia superior indica `EN VIVO` o `demo`.

---

## Estructura del repositorio

```
backend/            API FastAPI
  app/
    core/           configuración, conexión SQLAlchemy y seguridad JWT/bcrypt
    routers/        auth, estaciones, zonas, mediciones, interpolación, reportes...
    schemas/        modelos Pydantic
    services/       IDW/Kriging, reportes PDF/CSV, S3
  scripts/          utilidades (CSV de ejemplo, hashes demo)
database/           schema.sql, seed_data.sql, init_db.py, políticas S3
frontend/           React + Vite
deploy/             despliegue AWS automatizado
  aws/              provision.py / destroy.py
  ec2/              bootstrap.sh / deploy_app.sh
  nginx/            configuración de Nginx
  systemd/          unidad del backend
```

---

## Desarrollo local

### Requisitos

- Python 3.12+
- Node.js 20+
- PostgreSQL 15/16 con **PostGIS** (o Docker)

### 1. Base de datos

Con Docker:

```bash
docker run --name monitoreo-db -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=monitoreo_aire -p 5432:5432 -d postgis/postgis:16-3.4
```

O con una instancia PostgreSQL/PostGIS existente.

### 2. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edita DATABASE_URL y JWT_SECRET_KEY
cd ..
backend/.venv/bin/python database/init_db.py   # crea esquema + seed
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
```

API: <http://localhost:8000> · Swagger: <http://localhost:8000/docs>

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env          # VITE_API_URL=http://localhost:8000
npm run dev
```

App: <http://localhost:5173>

---

## Despliegue en AWS

Todo el proceso está documentado y automatizado en **[`deploy/README.md`](deploy/README.md)**.

Resumen:

```powershell
# 1. Credenciales de AWS Academy Learner Lab (AWS Details → AWS CLI)
aws configure set aws_access_key_id "ASIA..."
aws configure set aws_secret_access_key "..."
aws configure set aws_session_token "..."

# 2. Aprovisionar EC2 + RDS + S3 + EIP y desplegar
backend\.venv\Scripts\python.exe deploy\aws\provision.py --yes
```

El script imprime la URL pública, Swagger, endpoint de RDS y credenciales demo.

### Despliegue actual (laboratorio)

| Recurso | Valor |
| --- | --- |
| App | <http://100.28.193.13/> |
| Swagger | <http://100.28.193.13/docs> |
| Health | <http://100.28.193.13/api/health> |
| EC2 | `i-09c949a946fc9f78f` (`t3.medium`, Ubuntu 24.04) |
| RDS | `monitoreo-aire-db.crb1dieyuanw.us-east-1.rds.amazonaws.com` (PostgreSQL 18, privado) |
| S3 | `monitoreo-aire-dem-191570707449-us-east-1` |
| Elastic IP | `100.28.193.13` |

Verificación automática:

```powershell
backend\.venv\Scripts\python.exe deploy\aws\smoke_test.py
```

> Las credenciales de RDS y la URL quedan en `deploy/aws/outputs.json` (ignorado
> por Git). Las credenciales del Learner Lab son temporales; los recursos se
> conservan mientras el laboratorio esté activo.

---

## Endpoints principales

| Método | Ruta | Descripción |
| --- | --- | --- |
| POST | `/api/auth/login` | Login (JWT) |
| GET | `/api/estaciones` | Lista de estaciones |
| POST | `/api/estaciones` | Crear estación (ADMIN/TECNICO) |
| PATCH | `/api/estaciones/{id}/estado` | Activar/desactivar |
| GET/POST | `/api/zonas` | Zonas de estudio (GeoJSON/PostGIS) |
| GET/POST | `/api/mediciones` | Mediciones (paginadas) |
| POST | `/api/mediciones/importar` | Carga masiva CSV/Excel |
| GET | `/api/interpolacion` | Malla IDW/Kriging |
| GET | `/api/estadisticas/criticas` | Zonas/estaciones críticas |
| GET | `/api/comparativa` | Comparativa temporal |
| GET | `/api/reportes/exportar` | Reporte PDF/CSV |
| POST | `/api/dem/importar` | Subir DEM a S3 |
| GET | `/api/health` | Salud de API + base de datos |

La documentación interactiva completa está en `/docs`.

---

## Variables de entorno

### Backend (`backend/.env`)

| Variable | Descripción |
| --- | --- |
| `DATABASE_URL` | Cadena PostgreSQL (con `?sslmode=require` en RDS) |
| `JWT_SECRET_KEY` | Clave de firma JWT (48+ caracteres aleatorios) |
| `JWT_ALGORITHM` | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Vigencia del token (480 por defecto) |
| `CORS_ORIGINS` | Orígenes permitidos, separados por coma |
| `AWS_REGION` | Región de S3 |
| `S3_BUCKET_NAME` | Bucket para DEM |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` / `AWS_SESSION_TOKEN` | Vacíos si se usa `LabInstanceProfile` en EC2 |

### Frontend (`frontend/.env`)

| Variable | Descripción |
| --- | --- |
| `VITE_API_URL` | URL del backend. En local `http://localhost:8000`; en producción `/` (mismo origen) |

---

## Verificación rápida

```bash
curl http://<IP>/api/health
# {"status":"ok","servicio":"Backend GIS Contaminación","database":"ok"}
```

Checklist de entrega:

- [x] Frontend compila (`npm run build`).
- [x] Backend importa y expone 25 rutas OpenAPI.
- [x] Esquema PostGIS + seed (12 estaciones, 2,880 mediciones).
- [x] Login real con bcrypt/JWT y 4 roles.
- [x] CRUD de estaciones, zonas y mediciones.
- [x] Importación CSV/Excel con UPSERT.
- [x] IDW + Kriging con respaldo automático.
- [x] Reportes PDF/CSV.
- [x] Despliegue automatizado en AWS (EC2 + RDS + S3 + EIP).
