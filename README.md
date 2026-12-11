# Sistema Web de Monitoreo de Contaminación Atmosférica

Plataforma web para el monitoreo de la calidad del aire en la Zona Metropolitana
de Tuxtla Gutiérrez / Chiapa de Corzo. Integra visualización geográfica 2D/3D
sobre un Modelo Digital de Elevación (DEM), interpolación espacial **IDW** y
**Kriging**, administración de estaciones y zonas de estudio, y analítica
temporal con reportes oficiales.

> **Estado:** aplicación completa y desplegada en AWS, con backend real, base de
> datos PostgreSQL + PostGIS, almacenamiento S3 y verificación funcional de
> extremo a extremo.

---

## Funcionalidades

- **Explorador GIS 2D/3D**: mapa satelital, relieve 3D real (Terrarium DEM),
  estaciones georreferenciadas, malla interpolada IDW/Kriging, leyenda por
  niveles (BUENO / MODERADO / ALTO / CRÍTICO), series temporales y exportación
  PNG/PDF.
- **Estaciones y zonas**: geometría `PointZ` para estaciones, activación y
  desactivación, y polígonos de estudio con PostGIS
  (`GEOMETRY(Polygon,4326)`).
- **Mediciones**: captura manual, carga masiva CSV/Excel con UPSERT y
  validación, filtros y exportación.
- **Analítica**: comparativa entre fechas, estadísticas por estación, zonas
  críticas, correlación meteorológica y reportes PDF/CSV (RF-09).
- **Seguridad**: autenticación JWT, contraseñas con bcrypt y control de acceso
  por roles (`ADMIN`, `TECNICO`, `ANALISTA`, `CONSULTA`).
- **Modo de respaldo**: el frontend conserva datos simulados para funcionar sin
  backend; la insignia superior distingue `EN VIVO` de `demo`.

---

## Arquitectura

```text
Frontend React (Vite + Tailwind + Deck.gl + MapLibre)
        │  mismo origen
        ▼
Nginx  ──/──────────────►  /var/www/monitoreo (build estático)
       └─/api/──────────►  FastAPI (uvicorn) :8000
                                  │
                                  ├── PostgreSQL + PostGIS (RDS)
                                  └── S3 (archivos DEM)
```

- **Un solo origen**: Nginx sirve el frontend y hace reverse proxy de `/api`, de
  modo que no existen CORS ni Mixed Content.
- **Base de datos privada**: RDS no es públicamente accesible; el puerto 5432
  solo se acepta desde el security group de la EC2.
- **Credenciales de AWS**: la EC2 usa el instance profile `LabInstanceProfile`,
  por lo que no almacena claves de acceso a S3.

---

## Tecnologías

| Capa | Componentes |
| --- | --- |
| Frontend | React 18, Vite 5, Tailwind CSS, Deck.gl, MapLibre GL, Recharts |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Uvicorn, Pandas, OpenPyXL, PyKrige, ReportLab |
| Base de datos | PostgreSQL 18 con PostGIS (SRID 4326) |
| Infraestructura | AWS EC2 (Ubuntu 24.04), RDS, S3, Elastic IP, Nginx, systemd |
| Seguridad | JWT (HS256), bcrypt, RBAC de cuatro roles |

---

## Estructura del repositorio

```text
backend/            API FastAPI
  app/
    core/           configuración, conexión SQLAlchemy y seguridad JWT/bcrypt
    routers/        auth, estaciones, zonas, mediciones, interpolación, reportes…
    schemas/        modelos Pydantic
    services/       IDW/Kriging, reportes PDF/CSV, S3
  scripts/          CSV de ejemplo y actualización de hashes demo
database/           schema.sql, seed_data.sql, init_db.py, políticas S3
frontend/           React + Vite
deploy/             infraestructura y despliegue en AWS
  aws/              provision.py, destroy.py, smoke_test.py
  ec2/              bootstrap.sh, deploy_app.sh
  nginx/            configuración de Nginx
  systemd/          unidad del backend
.github/            integración continua (backend y frontend)
```

---

## Modelo de datos

- `usuarios`: cuentas con rol y estado, contraseñas almacenadas con bcrypt.
- `estaciones`: 12 estaciones georreferenciadas con altitud y geometría
  `PointZ`.
- `zonas_estudio`: polígonos de la zona metropolitana con geometría PostGIS.
- `mediciones`: series cada 3 horas con PM2.5, PM10, NO₂, SO₂, CO, O₃ y variables
  meteorológicas; el seed contiene 2,880 registros de 30 días.
- `umbrales_config`: límites normativos por contaminante.
- Vistas y funciones: últimas mediciones por estación, estaciones con zona y
  clasificación de niveles.

El esquema se define en `database/schema.sql` y los datos iniciales en
`database/seed_data.sql`; `database/init_db.py` crea el esquema, carga el seed y
regenera los hashes bcrypt.

---

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| POST | `/api/auth/login` | Inicio de sesión (JWT) |
| GET | `/api/auth/me` | Datos del usuario autenticado |
| POST | `/api/auth/logout` | Cierre de sesión |
| GET | `/api/estaciones` | Listado de estaciones |
| POST | `/api/estaciones` | Alta de estación (ADMIN/TECNICO) |
| GET | `/api/estaciones/{id}/historial` | Historial de una estación |
| PATCH | `/api/estaciones/{id}/estado` | Activación/desactivación |
| GET/POST | `/api/zonas` | Zonas de estudio (GeoJSON/PostGIS) |
| GET/POST | `/api/mediciones` | Mediciones paginadas y captura manual |
| POST | `/api/mediciones/importar` | Carga masiva CSV/Excel con UPSERT |
| GET | `/api/interpolacion` | Malla IDW o Kriging |
| GET | `/api/estadisticas/criticas` | Zonas y estaciones críticas |
| GET | `/api/comparativa` | Comparativa temporal |
| GET | `/api/meteorologia/correlacion` | Correlación meteorológica |
| GET | `/api/reportes/exportar` | Reporte PDF/CSV |
| GET/POST | `/api/umbrales` | Consulta y actualización de umbrales |
| GET/PATCH | `/api/usuarios` | Administración de usuarios |
| POST | `/api/dem/importar` | Carga de DEM a S3 |
| GET | `/api/health` | Estado de la API y de la base de datos |

La especificación interactiva está disponible en `/docs` (Swagger UI) y
`/redoc`.

---

## Seguridad y roles

| Rol | Alcance |
| --- | --- |
| `ADMIN` | Control total: usuarios, umbrales, estaciones, zonas, cargas y reportes |
| `TECNICO` | Estaciones, captura manual y carga masiva de mediciones |
| `ANALISTA` | Interpolación, zonas críticas, comparativas y exportación |
| `CONSULTA` | Visualización del explorador GIS y consulta de indicadores |

Las contraseñas se almacenan como hashes bcrypt. El token JWT tiene una vigencia
de 480 minutos y se envía en la cabecera `Authorization: Bearer`.

### Usuarios de demostración

| Rol | Correo | Contraseña |
| --- | --- | --- |
| ADMIN | `admin@aire.mx` | `Admin123!` |
| TECNICO | `tecnico@aire.mx` | `Tecnico123!` |
| ANALISTA | `analista@aire.mx` | `Analista123!` |
| CONSULTA | `consulta@aire.mx` | `Consulta123!` |

---

## Configuración

### Backend (`backend/.env`)

| Variable | Descripción |
| --- | --- |
| `DATABASE_URL` | Cadena PostgreSQL; en RDS incluye `?sslmode=require` |
| `JWT_SECRET_KEY` | Clave de firma del token |
| `JWT_ALGORITHM` | Algoritmo de firma (`HS256`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Vigencia del token (480 por defecto) |
| `CORS_ORIGINS` | Orígenes permitidos, separados por coma |
| `AWS_REGION` | Región de S3 |
| `S3_BUCKET_NAME` | Bucket de archivos DEM |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` / `AWS_SESSION_TOKEN` | Vacías cuando se usa el instance profile de la EC2 |

### Frontend (`frontend/.env`)

| Variable | Descripción |
| --- | --- |
| `VITE_API_URL` | URL de la API; en producción se usa `/` para el mismo origen |

---

## Despliegue

La infraestructura se aprovisiona con `deploy/aws/provision.py`, que crea los
security groups, el bucket S3, la instancia RDS, la Elastic IP y la EC2, y
ejecuta el bootstrap de la aplicación. El script es idempotente y admite dos
modos de base de datos: RDS gestionado o PostgreSQL + PostGIS en la propia EC2.

La guía técnica de despliegue y la de base de datos están en
[`deploy/README.md`](deploy/README.md) y
[`database/README_AWS_RDS.md`](database/README_AWS_RDS.md).

### Entorno desplegado

| Recurso | Valor |
| --- | --- |
| Aplicación | <http://monitoreo-aire-tuxtla-gutierrez.duckdns.org/> |
| Swagger | <http://monitoreo-aire-tuxtla-gutierrez.duckdns.org/docs> |
| ReDoc | <http://monitoreo-aire-tuxtla-gutierrez.duckdns.org/redoc> |
| Salud | <http://monitoreo-aire-tuxtla-gutierrez.duckdns.org/api/health> |
| EC2 | `i-09c949a946fc9f78f` · `t3.medium` · Ubuntu 24.04 |
| RDS | `monitoreo-aire-db.crb1dieyuanw.us-east-1.rds.amazonaws.com` · PostgreSQL 18 · privado |
| S3 | `monitoreo-aire-dem-191570707449-us-east-1` |
| Elastic IP | `100.28.193.13` |
| Dominio | `monitoreo-aire-tuxtla-gutierrez.duckdns.org` (DuckDNS, apunta a la Elastic IP) |

La cadena de conexión, la contraseña de RDS y los identificadores se guardan en
`deploy/aws/outputs.json`, que no forma parte del repositorio.

> El despliegue corresponde a una sesión de AWS Academy Learner Lab. Los
> recursos permanecen disponibles mientras el laboratorio esté activo.

---

## Estado de verificación

| Comprobación | Resultado |
| --- | --- |
| Compilación del frontend | Correcta (Vite, build de producción) |
| Carga del backend | 34 rutas, 25 rutas OpenAPI |
| Base de datos | Esquema PostGIS y seed cargados |
| Autenticación | Login válido para los cuatro roles |
| Estaciones | 12 registradas |
| Interpolación | IDW y Kriging operativos |
| Carga CSV/Excel | UPSERT funcional |
| Reportes | PDF y CSV generados |
| Almacenamiento DEM | Carga real a S3 |
| Frontend y Swagger | Accesibles por HTTP |
| Salud de la API | `{"status":"ok","database":"ok"}` |
| Verificación automática | 16 de 16 comprobaciones correctas (`deploy/aws/verificacion.py`) |

---

## Consideraciones

- El frontend y la API comparten origen, por lo que el despliegue funciona por
  HTTP sin problemas de CORS ni contenido mixto.
- La base de datos no es públicamente accesible: solo la EC2 del backend puede
  conectarse al puerto 5432.
- Las credenciales del laboratorio son temporales; los recursos de AWS se
  conservan mientras la sesión del Learner Lab esté activa.
