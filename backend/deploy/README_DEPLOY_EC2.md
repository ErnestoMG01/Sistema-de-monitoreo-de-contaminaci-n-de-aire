# Guía rápida de despliegue en AWS EC2 (Ubuntu 24.04 + Python 3.12)

Esta guía resume los pasos para desplegar `backend/` en una instancia **EC2 Ubuntu 24.04** conectada a **AWS RDS (PostgreSQL + PostGIS)** y **AWS S3** (compatible con **AWS Academy Learner Lab**).

---

## 1. Conectarse por SSH a la instancia EC2

```bash
chmod 400 labsuser.pem
ssh -i labsuser.pem ubuntu@<IP_PUBLICA_EC2>
```

---

## 2. Instalar dependencias del sistema y preparar `.venv`

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip nginx git postgresql-client
```

Clona el repositorio (o actualiza tu copia) y crea el entorno virtual dentro de `backend/`:

```bash
git clone <URL_DEL_REPOSITORIO>
cd Sistema-de-monitoreo-de-contaminaci-n-de-aire/backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 3. Configurar `.env` (RDS + S3 + CORS)

Copia la plantilla y edita tus valores reales:

```bash
cp .env.example .env
nano .env
```

Ejemplo de configuración para producción en AWS:

```env
DATABASE_URL=postgresql://postgres:TU_PASSWORD@TU-ENDPOINT-RDS.us-east-1.rds.amazonaws.com:5432/monitoreo_aire

# Opción A (recomendada en EC2): deja estas 3 vacías si la instancia tiene asociado el IAM Role LabRole
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_SESSION_TOKEN=

# Opción B (Learner Lab temporal): rellena Access Key, Secret Key y Session Token
AWS_REGION=us-east-1
S3_BUCKET_NAME=tu-bucket-dem-monitoreo

JWT_SECRET_KEY=genera_una_clave_larga_y_aleatoria
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480

# Lista explícita de orígenes permitidos (sin barra final)
CORS_ORIGINS=http://localhost:5173,https://tu-frontend.vercel.app
```

---

## 4. Inicializar contraseñas demo en RDS

Con la base de datos y tablas creadas en RDS, actualiza los hashes `bcrypt` de los usuarios demo:

```bash
source .venv/bin/activate
python scripts/init_demo_passwords.py
```

---

## 5. Configurar servicio `systemd`

Copia la plantilla, recarga `systemd` y habilita el servicio:

```bash
sudo cp deploy/monitoreo-backend.service /etc/systemd/system/monitoreo-backend.service
sudo systemctl daemon-reload
sudo systemctl enable --now monitoreo-backend
sudo systemctl status monitoreo-backend
```

Para ver logs en vivo:

```bash
journalctl -u monitoreo-backend -f
```

---

## 6. Configurar Nginx como Reverse Proxy

```bash
sudo cp deploy/nginx-monitoreo.conf /etc/nginx/sites-available/monitoreo-backend
sudo ln -sf /etc/nginx/sites-available/monitoreo-backend /etc/nginx/sites-enabled/monitoreo-backend
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

> Asegúrate de abrir los puertos **80** (HTTP) y **443** (HTTPS) en el **Security Group** de EC2.

---

## 7. HTTPS opcional con Certbot + `<IP>.nip.io`

Si tu frontend corre en HTTPS (ej. Vercel/CloudFront/Amplify), evita errores de *Mixed Content* habilitando HTTPS en tu EC2 usando un dominio gratuito `nip.io`:

1. Edita `/etc/nginx/sites-available/monitoreo-backend` y cambia `server_name _;` por `server_name <IP_PUBLICA_EC2>.nip.io;` (reemplazando puntos si prefieres guiones o tal cual `<IP>.nip.io`, por ejemplo `54.123.45.67.nip.io`).
2. Recarga Nginx y emite el certificado con Certbot:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d <IP_PUBLICA_EC2>.nip.io
```

---

## 8. Verificación final (para pruebas y video AWS)

1. Health check desde terminal:
   ```bash
   curl -i http://<IP_PUBLICA_EC2>/api/health
   ```
   Debe responder `200 OK` con `"database": "ok"`.
2. Documentación interactiva Swagger UI en el navegador:
   - HTTP: `http://<IP_PUBLICA_EC2>/docs`
   - HTTPS: `https://<IP_PUBLICA_EC2>.nip.io/docs`
