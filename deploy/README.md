# Despliegue en AWS

Guía completa para desplegar el sistema en **AWS Academy Learner Lab** (o una
cuenta AWS normal) usando:

- **EC2 Ubuntu 24.04** → backend FastAPI + frontend React + Nginx
- **RDS PostgreSQL** → base de datos con PostGIS
- **S3** → almacenamiento de archivos DEM
- **Elastic IP** → IP pública estable

```
                 Internet
                    │  :80 / :443
          ┌─────────▼──────────┐
          │  EC2 (Nginx)       │
          │  /        → React  │
          │  /api/    → :8000  │
          │  FastAPI (uvicorn) │
          └─────────┬──────────┘
                    │ :5432 (solo SG de EC2)
          ┌─────────▼──────────┐        ┌──────────────┐
          │ RDS PostgreSQL 16  │        │ S3 (DEM)     │
          │ + PostGIS          │        │ LabRole      │
          └────────────────────┘        └──────────────┘
```

---

## 1. Opción automática (recomendada)

### 1.1 Obtener credenciales del laboratorio

En **AWS Academy Learner Lab**:

1. Pulsa **Start Lab** y espera a que el indicador esté en verde.
2. Pulsa **AWS Details** → **AWS CLI** → **Show**.
3. Copia `aws_access_key_id`, `aws_secret_access_key` y `aws_session_token`.
4. En **AWS Details** → **SSH key** descarga `labsuser.pem` (opcional, solo para SSH).

Configura las credenciales en tu máquina (PowerShell):

```powershell
# Instala AWS CLI si no lo tienes: winget install Amazon.AWSCLI
aws configure set aws_access_key_id "ASIA..."
aws configure set aws_secret_access_key "..."
aws configure set aws_session_token "..."
aws configure set region us-east-1
aws sts get-caller-identity
```

> Las credenciales de Learner Lab caducan cada pocas horas. Si el despliegue
> se corta, vuelve a copiarlas y ejecuta de nuevo el script (es idempotente).

### 1.2 Ejecutar el aprovisionamiento

Desde la raíz del repositorio:

```powershell
backend\.venv\Scripts\python.exe deploy\aws\provision.py --yes
```

Opciones útiles:

```text
--instance-type t3.medium   # 2 vCPU / 4 GB (recomendado para compilar el frontend)
--db-class db.t3.micro      # instancia RDS económica
--db-mode rds               # rds = RDS gestionado | local = PostgreSQL+PostGIS en la EC2
--key-name vockey           # key pair del laboratorio
--ssh-cidr 203.0.113.10/32  # restringe SSH a tu IP
--branch main               # rama a desplegar
--no-wait                   # no esperar la verificación HTTP
```

El script:

1. Crea los Security Groups (80/443 públicos, 22 solo tu IP, 5432 solo EC2→RDS).
2. Crea el bucket S3 y configura CORS.
3. Crea RDS PostgreSQL 16 (`monitoreo_aire`).
4. Reserva una Elastic IP.
5. Lanza EC2 Ubuntu 24.04 con un **user-data** que instala todo y despliega.
6. Espera a que `http://<IP>/api/health` responda `"database": "ok"`.

Al final imprime y guarda en `deploy/aws/outputs.json`:

- URL de la app, Swagger y health.
- Endpoint/usuario/contraseña de RDS.
- Bucket S3, ID de EC2 y comando SSH.
- Credenciales demo por rol.

**Tiempo estimado:** 12–20 minutos (RDS es lo que más tarda).

> **Si el laboratorio bloquea RDS**, ejecuta con `--db-mode local`: se instala
> PostgreSQL 16 + PostGIS en la propia EC2 (misma URL, mismas credenciales demo,
> sin cambios en el backend). Es la opción más rápida y no consume RDS.

### 1.3 Verificar

```powershell
$ip = (Get-Content deploy\aws\outputs.json | ConvertFrom-Json).public_ip
curl "http://$ip/api/health"
curl "http://$ip/"
```

O ejecuta la prueba de humo completa (health, 4 logins, interpolación, reportes
PDF/CSV, frontend y Swagger):

```powershell
backend\.venv\Scripts\python.exe deploy\aws\smoke_test.py
```

- App: `http://<IP>/`
- Swagger: `http://<IP>/docs`
- Login: `admin@aire.mx` / `Admin123!`

La insignia de la barra superior debe decir **EN VIVO** (no "demo").

### 1.4 Actualizar la aplicación

Conéctate por SSH y ejecuta:

```bash
ssh -i labsuser.pem ubuntu@<IP>
cd /opt/monitoreo/repo
sudo bash deploy/ec2/deploy_app.sh
```

El script hace `git pull`, reinstala dependencias, recompila el frontend y
reinicia el backend.

### 1.5 Eliminar recursos (evitar cobros)

```powershell
backend\.venv\Scripts\python.exe deploy\aws\destroy.py --yes
```

---

## 2. Opción manual (consola AWS)

Si prefieres hacerlo desde la consola (útil para el video de despliegue):

### 2.1 RDS

1. **RDS → Create database → Standard create → PostgreSQL 16**.
2. Plantilla **Free tier** (o `db.t3.micro`).
3. Identificador `monitoreo-aire-db`, usuario `postgres`, contraseña segura.
4. **Public access: No**.
5. Security Group `monitoreo-aire-rds-sg`.
6. Crear y esperar `Available`.
7. En el SG de RDS: entrada TCP `5432` con origen **el SG de EC2**.
8. Copia el endpoint.

### 2.2 S3

1. **S3 → Create bucket** (nombre único, región `us-east-1`).
2. Bloquea acceso público.
3. Aplica el CORS de `database/s3_cors_policy.json`.

### 2.3 EC2

1. **EC2 → Launch instance → Ubuntu Server 24.04 LTS**, `t3.medium`, 30 GB gp3.
2. Key pair `vockey` (o el tuyo).
3. IAM instance profile **LabInstanceProfile** (Learner Lab) para que S3 funcione.
4. Security Group:
   - 22 desde tu IP
   - 80 y 443 desde `0.0.0.0/0`
5. Asocia una **Elastic IP**.
6. Conéctate:

```bash
ssh -i labsuser.pem ubuntu@<IP>
```

### 2.4 Desplegar la app

```bash
git clone https://github.com/ErnestoMG01/Sistema-de-monitoreo-de-contaminaci-n-de-aire.git /opt/monitoreo/repo
cd /opt/monitoreo/repo/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
nano .env    # DATABASE_URL, JWT_SECRET_KEY, S3_BUCKET_NAME, CORS_ORIGINS
cd /opt/monitoreo/repo
backend/.venv/bin/python database/init_db.py
```

Luego ejecuta el bootstrap completo (también instala Nginx, Node y el servicio):

```bash
sudo APP_DIR=/opt/monitoreo bash deploy/ec2/bootstrap.sh
```

Si el repo ya está clonado, el script lo reutiliza. El bootstrap es idempotente:
si `/opt/monitoreo/.bootstrap-done` existe, no vuelve a inicializar la base.

### 2.5 HTTPS opcional (nip.io + Let's Encrypt)

El sistema funciona por HTTP en un solo origen, por lo que no hay Mixed Content.
Si necesitas HTTPS:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo sed -i 's/server_name _;/server_name <IP>.nip.io;/' /etc/nginx/sites-available/monitoreo
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d <IP>.nip.io
```

Actualiza `CORS_ORIGINS` en `backend/.env` y reinicia:

```bash
sudo systemctl restart monitoreo-backend
```

---

## 3. Variables de entorno del backend

| Variable | Ejemplo | Obligatoria |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql://postgres:PASS@host:5432/monitoreo_aire?sslmode=require` | Sí |
| `JWT_SECRET_KEY` | cadena aleatoria de 48+ caracteres | Sí |
| `JWT_ALGORITHM` | `HS256` | No |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | No |
| `CORS_ORIGINS` | `http://1.2.3.4,https://miapp.com` | No |
| `AWS_REGION` | `us-east-1` | No |
| `S3_BUCKET_NAME` | `monitoreo-aire-dem-...` | No |
| `AWS_ACCESS_KEY_ID` | vacío si usas LabRole | No |
| `AWS_SECRET_ACCESS_KEY` | vacío si usas LabRole | No |
| `AWS_SESSION_TOKEN` | vacío si usas LabRole | No |

---

## 4. Solución de problemas

| Síntoma | Causa / solución |
| --- | --- |
| La app carga pero la insignia dice **demo** | El backend no responde. Revisa `sudo systemctl status monitoreo-backend` y `sudo journalctl -u monitoreo-backend -n 100`. |
| `database: degraded` en `/api/health` | RDS no accesible: verifica que el SG de RDS permita 5432 desde el SG de EC2 y que `DATABASE_URL` use `?sslmode=require`. |
| Error 502 en Nginx | El backend no está corriendo o falló al importar dependencias. Revisa el journal. |
| `npm run build` se queda sin memoria | Usa `t3.medium` o superior; `t3.micro`/`t3.small` pueden no alcanzar. |
| No puedo entrar por SSH | El SG solo permite tu IP; actualiza `--ssh-cidr` o la regla 22. |
| Credenciales AWS expiradas | Vuelve a copiarlas de **AWS Details** y repite `provision.py` (reutiliza recursos). |
| RDS tarda demasiado | Es normal (10–15 min). El user-data espera hasta 10 min a que esté lista. |

Logs del primer arranque:

```bash
sudo tail -f /var/log/monitoreo-bootstrap.log
sudo tail -f /var/log/cloud-init-output.log
```

---

## 5. Notas de seguridad

- No subas `backend/.env` ni `deploy/aws/outputs.json` a Git (ya están en `.gitignore`).
- Cambia las contraseñas demo antes de una entrega real.
- El SG de RDS **no** debe abrir 5432 a `0.0.0.0/0`.
- En Learner Lab las credenciales son temporales; el rol `LabInstanceProfile`
  es la forma recomendada de acceder a S3 desde EC2.
