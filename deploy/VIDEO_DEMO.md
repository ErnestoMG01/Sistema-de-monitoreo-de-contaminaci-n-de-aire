# Guion para el video de despliegue

> **Importante:** el despliegue lo ejecuta el agente/terminal, pero **la
> grabación de pantalla la tienes que hacer tú** (no hay captura de pantalla ni
> cámara disponible en el entorno del agente). Este documento es el guion listo
> para grabar, con comandos y qué mostrar en cada momento.

Duración objetivo: **5–8 minutos**.

---

## 0. Antes de grabar

1. **Start Lab** en AWS Academy y espera el indicador verde.
2. Copia las credenciales de **AWS Details → AWS CLI** (caducan en pocas horas).
3. Ten abiertas estas pestañas:
   - GitHub del repositorio (`main`).
   - Consola AWS en `us-east-1`.
   - Una terminal en `C:\Users\Ernesto\Downloads\sistema-monitoreo-aire-repo`.
4. Herramienta de grabación: **OBS Studio**, **Windows Game Bar** (`Win + G`) o
   la grabadora de pantalla de tu preferencia. Graba a 1080p si puedes.
5. **No muestres** en cámara: `aws_session_token`, `backend/.env`,
   `deploy/aws/outputs.json` ni contraseñas de RDS.

---

## 1. Presentación (30 s)

Muestra el `README.md` del repositorio y di:

> "Sistema web de monitoreo de contaminación del aire para Tuxtla Gutiérrez.
> Arquitectura: React + Vite servido por Nginx, API FastAPI, PostgreSQL con
> PostGIS en RDS, archivos DEM en S3 y una Elastic IP. Todo el despliegue está
> automatizado en `deploy/aws/provision.py`."

Enseña la carpeta `deploy/`:

```text
deploy/
  aws/provision.py     # crea EC2 + RDS + S3 + EIP y despliega
  aws/destroy.py       # limpieza de recursos
  ec2/bootstrap.sh     # instalación y arranque en la instancia
  ec2/deploy_app.sh    # actualización de la app
  nginx/monitoreo.conf # frontend + /api en un solo origen
  systemd/…            # servicio del backend
```

---

## 2. Verificar credenciales (15 s)

```powershell
aws sts get-caller-identity
```

Salida esperada (cuenta del laboratorio):

```json
{
  "UserId": "AROA...:user...",
  "Account": "191570707449",
  "Arn": "arn:aws:sts::191570707449:assumed-role/voclabs/..."
}
```

> Si el comando `aws` no existe en una terminal nueva, usa la ruta completa:
> `& 'C:\Program Files\Amazon\AWSCLIV2\aws.exe' sts get-caller-identity`

---

## 3. Despliegue en vivo (2–4 min)

### Opción A — rehecho idempotente (recomendado para el video)

Reutiliza RDS/S3 y **reemplaza solo la EC2**. Es un despliegue real y visible:

```powershell
backend\.venv\Scripts\python.exe deploy\aws\provision.py --yes --db-mode rds `
  --instance-type t3.medium --db-class db.t3.micro --key-name vockey `
  --recreate-ec2
```

Qué se verá en pantalla (narra cada bloque):

1. `Cuenta AWS: 191570707449 | Región: us-east-1`
2. `Security Group existente…`
3. `Bucket S3 existente…`
4. `RDS existente: monitoreo-aire-db (available)`
5. `Elastic IP reutilizada: <IP>`
6. `AMI Ubuntu 24.04: ami-…`
7. `Lanzando EC2 t3.medium…`
8. `EC2 en ejecución: i-…`
9. `Esperando a que responda http://<IP>/api/health…`
10. `API en línea: {"status":"ok",...,"database":"ok"}`

> La primera vez tarda 12–20 min porque crea RDS. Con `--recreate-ec2` son
> ~6–10 min (solo EC2 + instalación). Si ya está desplegado y no quieres
> esperar, la Opción B es inmediata.

### Opción B — verificación rápida (1 min)

Sin recrear nada, solo comprueba el estado:

```powershell
$o = Get-Content deploy\aws\outputs.json | ConvertFrom-Json
$o.app_url
curl "$($o.app_url)api/health"
```

---

## 4. Consola AWS (1–2 min)

En `us-east-1`, muestra y explica:

| Servicio | Qué enseñar |
| --- | --- |
| **EC2 → Instances** | Instancia `monitoreo-aire-app`, `t3.medium`, running, con la Elastic IP |
| **EC2 → Security Groups** | `monitoreo-aire-ec2-sg` (22 solo tu IP, 80/443 público) y `monitoreo-aire-rds-sg` (5432 solo desde EC2) |
| **EC2 → Elastic IPs** | IP estable asociada a la instancia |
| **RDS → Databases** | `monitoreo-aire-db` en estado `Available`, PostgreSQL, **Public access: No** |
| **S3 → Buckets** | Bucket `monitoreo-aire-dem-…`, bloqueo de acceso público activo |
| **IAM → Instance profile** | `LabInstanceProfile` adjunto a la EC2 (acceso a S3 sin claves) |

Frase sugerida:

> "La base de datos no es pública: solo acepta el puerto 5432 desde el security
> group de la EC2. La instancia usa LabInstanceProfile, así que no hay claves
> AWS dentro del servidor."

---

## 5. La aplicación en vivo (2–3 min)

Abre `http://<IP>/` (la URL está en `deploy/aws/outputs.json`).

1. **Login** con `admin@aire.mx` / `Admin123!`.
2. Señala la insignia **EN VIVO** (no "demo") en la barra superior.
3. **Explorador GIS**: mapa satelital, relieve 3D, 12 estaciones.
4. **Interpolación**: ejecuta IDW y Kriging; cambia el contaminante.
5. **Mediciones**: muestra la tabla y filtra por estación/fecha.
6. **Carga masiva**: sube `backend/scripts/ejemplo_mediciones.csv` (o muestra
   que la ruta existe) y explica el UPSERT.
7. **Analítica**: comparativa y zonas críticas.
8. **Reportes**: descarga el **PDF** y el **CSV** (RF-09).
9. **Swagger**: abre `http://<IP>/docs` y muestra los endpoints.
10. **Health**: `http://<IP>/api/health` → `"database":"ok"`.

Cierre:

> "El sistema quedó desplegado en AWS, con frontend y API en el mismo origen,
> base PostGIS en RDS y respaldos en S3. El repositorio incluye el
> aprovisionamiento y la destrucción de recursos para reproducirlo."

---

## 6. Comandos útiles (para copiar mientras grabas)

```powershell
# Estado de credenciales
aws sts get-caller-identity

# Despliegue / actualización completa (idempotente)
backend\.venv\Scripts\python.exe deploy\aws\provision.py --yes --db-mode rds

# Recrear solo la EC2 (para mostrar el proceso en el video)
backend\.venv\Scripts\python.exe deploy\aws\provision.py --yes --db-mode rds --recreate-ec2

# URL y credenciales guardadas
Get-Content deploy\aws\outputs.json

# Salud de la API
curl "http://<IP>/api/health"

# Actualizar la app dentro de la EC2
ssh -i labsuser.pem ubuntu@<IP> "sudo bash /opt/monitoreo/repo/deploy/ec2/deploy_app.sh"

# Destruir todo al terminar (evita cobros)
backend\.venv\Scripts\python.exe deploy\aws\destroy.py --yes
```

---

## 7. Plan B si el laboratorio bloquea RDS

Si `provision.py` falla con `AccessDenied` al crear RDS, graba el despliegue
con base de datos local en la EC2 (mismo backend y mismas credenciales demo):

```powershell
backend\.venv\Scripts\python.exe deploy\aws\provision.py --yes --db-mode local
```

La app funciona igual; en la explicación indica que PostgreSQL 16 + PostGIS se
instaló en la propia instancia por restricciones del sandbox.
