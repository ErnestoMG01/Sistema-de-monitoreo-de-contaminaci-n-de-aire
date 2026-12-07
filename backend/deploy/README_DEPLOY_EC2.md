# Despliegue en AWS EC2 (guía manual)

> **Nota:** el despliegue oficial y automatizado está en
> [`deploy/README.md`](../../deploy/README.md). Esta guía se conserva para
> realizar el proceso paso a paso desde la consola (por ejemplo, para el video
> de despliegue).

La arquitectura final usa **una sola EC2 Ubuntu 24.04** que sirve el frontend
con Nginx y ejecuta el backend FastAPI, conectada a **RDS PostgreSQL + PostGIS**
y **S3** para archivos DEM.

---

## 1. Conectarse por SSH

```bash
chmod 400 labsuser.pem
ssh -i labsuser.pem ubuntu@<IP_PUBLICA_EC2>
```

## 2. Instalar dependencias

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip nginx git curl postgresql-client
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo bash -
sudo apt install -y nodejs
```

## 3. Clonar el repositorio y preparar el backend

```bash
sudo mkdir -p /opt/monitoreo && sudo chown ubuntu:ubuntu /opt/monitoreo
git clone https://github.com/ErnestoMG01/Sistema-de-monitoreo-de-contaminaci-n-de-aire.git /opt/monitoreo/repo
cd /opt/monitoreo/repo/backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
nano .env
```

Ejemplo de `.env`:

```env
DATABASE_URL=postgresql://postgres:TU_PASSWORD@TU-ENDPOINT-RDS.us-east-1.rds.amazonaws.com:5432/monitoreo_aire?sslmode=require

# Si la EC2 tiene el IAM Role LabInstanceProfile, deja estas tres vacías
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_SESSION_TOKEN=
AWS_REGION=us-east-1
S3_BUCKET_NAME=tu-bucket-dem

JWT_SECRET_KEY=genera_una_clave_larga_y_aleatoria
ACCESS_TOKEN_EXPIRE_MINUTES=480
CORS_ORIGINS=http://<IP_PUBLICA_EC2>,http://<IP_PUBLICA_EC2>.nip.io
```

Inicializa la base (crea esquema, seed y hashes bcrypt):

```bash
cd /opt/monitoreo/repo
backend/.venv/bin/python database/init_db.py
```

## 4. Compilar el frontend

```bash
cd /opt/monitoreo/repo/frontend
npm ci
VITE_API_URL=/ npm run build
sudo mkdir -p /var/www/monitoreo
sudo rm -rf /var/www/monitoreo/*
sudo cp -r dist/. /var/www/monitoreo/
sudo chown -R www-data:www-data /var/www/monitoreo
```

## 5. Configurar Nginx y systemd

```bash
cd /opt/monitoreo/repo
sudo cp deploy/nginx/monitoreo.conf /etc/nginx/sites-available/monitoreo
sudo ln -sf /etc/nginx/sites-available/monitoreo /etc/nginx/sites-enabled/monitoreo
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx

sudo sed "s|__APP_DIR__|/opt/monitoreo/repo|g" \
  deploy/systemd/monitoreo-backend.service \
  | sudo tee /etc/systemd/system/monitoreo-backend.service
sudo systemctl daemon-reload
sudo systemctl enable --now monitoreo-backend
```

## 6. Verificación

```bash
curl -i http://<IP_PUBLICA_EC2>/api/health
# {"status":"ok",...,"database":"ok"}

curl -I http://<IP_PUBLICA_EC2>/
# 200 OK (frontend)
```

Swagger: `http://<IP_PUBLICA_EC2>/docs`

## 7. Credenciales demo

| Rol | Correo | Contraseña |
| --- | --- | --- |
| ADMIN | `admin@aire.mx` | `Admin123!` |
| TECNICO | `tecnico@aire.mx` | `Tecnico123!` |
| ANALISTA | `analista@aire.mx` | `Analista123!` |
| CONSULTA | `consulta@aire.mx` | `Consulta123!` |

## 8. HTTPS opcional (nip.io + Certbot)

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo sed -i 's/server_name _;/server_name <IP>.nip.io;/' /etc/nginx/sites-available/monitoreo
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d <IP>.nip.io
```

Después actualiza `CORS_ORIGINS` con la URL HTTPS y reinicia:

```bash
sudo systemctl restart monitoreo-backend
```
