#!/usr/bin/env bash
# =============================================================================
# Bootstrap de producción para EC2 Ubuntu 24.04
# Instala dependencias, despliega backend (venv + systemd), compila frontend
# y configura Nginx como reverse proxy en un solo origen.
#
# Variables esperadas (las inyecta deploy/aws/provision.py en el user-data):
#   REPO_URL, BRANCH, APP_DIR, ENV_B64 (backend/.env en base64), INIT_DB
# =============================================================================
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

APP_DIR="${APP_DIR:-/opt/monitoreo}"
REPO_DIR="$APP_DIR/repo"
REPO_URL="${REPO_URL:-https://github.com/ErnestoMG01/Sistema-de-monitoreo-de-contaminaci-n-de-aire.git}"
BRANCH="${BRANCH:-main}"
WEB_ROOT="/var/www/monitoreo"

exec > >(tee -a /var/log/monitoreo-bootstrap.log) 2>&1
echo "[bootstrap] $(date -Is) Iniciando despliegue en $APP_DIR (rama $BRANCH)"

if [ -f "$APP_DIR/.bootstrap-done" ]; then
  echo "[bootstrap] El servidor ya fue desplegado. Usa deploy/ec2/deploy_app.sh para actualizar."
  exit 0
fi

# --------------------------------------------------------------------------
# 1. Dependencias del sistema
# --------------------------------------------------------------------------
apt-get update -y
apt-get install -y \
  python3 python3-venv python3-pip \
  nginx git curl ca-certificates postgresql-client unzip

if ! command -v node >/dev/null 2>&1 || [ "$(node -v | sed 's/^v//' | cut -d. -f1)" -lt 20 ]; then
  echo "[bootstrap] Instalando Node.js 20..."
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y nodejs
fi

# --------------------------------------------------------------------------
# 2. Código fuente
# --------------------------------------------------------------------------
mkdir -p "$APP_DIR"
chown ubuntu:ubuntu "$APP_DIR"

if [ ! -d "$REPO_DIR/.git" ]; then
  runuser -u ubuntu -- git clone --branch "$BRANCH" --depth 1 "$REPO_URL" "$REPO_DIR"
else
  runuser -u ubuntu -- git -C "$REPO_DIR" fetch --depth 1 origin "$BRANCH"
  runuser -u ubuntu -- git -C "$REPO_DIR" reset --hard "origin/$BRANCH"
fi

# --------------------------------------------------------------------------
# 3. Variables de entorno del backend
# --------------------------------------------------------------------------
if [ -n "${ENV_B64:-}" ]; then
  echo "$ENV_B64" | base64 -d > "$REPO_DIR/backend/.env"
  chown ubuntu:ubuntu "$REPO_DIR/backend/.env"
  chmod 600 "$REPO_DIR/backend/.env"
fi

DB_URL="$(grep -E '^DATABASE_URL=' "$REPO_DIR/backend/.env" | head -n1 | cut -d= -f2-)"

# --------------------------------------------------------------------------
# 4. Backend: entorno virtual + dependencias
# --------------------------------------------------------------------------
runuser -u ubuntu -- python3 -m venv "$REPO_DIR/backend/.venv"
runuser -u ubuntu -- "$REPO_DIR/backend/.venv/bin/python" -m pip install --upgrade pip
runuser -u ubuntu -- "$REPO_DIR/backend/.venv/bin/pip" install -r "$REPO_DIR/backend/requirements.txt"

# --------------------------------------------------------------------------
# 4b. PostgreSQL + PostGIS local (solo si DB_MODE=local)
# --------------------------------------------------------------------------
if [ "${DB_MODE:-rds}" = "local" ]; then
  echo "[bootstrap] Instalando PostgreSQL + PostGIS en la EC2..."
  apt-get install -y postgresql postgresql-contrib postgresql-16-postgis-3
  systemctl enable --now postgresql

  for _ in $(seq 1 30); do
    runuser -u postgres -- pg_isready >/dev/null 2>&1 && break
    sleep 2
  done

  runuser -u postgres -- psql -v ON_ERROR_STOP=1 <<SQL
ALTER USER postgres WITH PASSWORD '${LOCAL_DB_PASSWORD}';
SELECT 'CREATE DATABASE monitoreo_aire'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'monitoreo_aire')\gexec
SQL
  echo "[bootstrap] PostgreSQL local listo (base monitoreo_aire)."
fi

# --------------------------------------------------------------------------
# 5. Esperar a PostgreSQL y cargar el esquema solo la primera vez
# --------------------------------------------------------------------------
if [ -n "$DB_URL" ]; then
  echo "[bootstrap] Esperando a PostgreSQL..."
  for _ in $(seq 1 240); do
    if pg_isready -d "$DB_URL" -t 5 >/dev/null 2>&1; then
      echo "[bootstrap] PostgreSQL disponible."
      break
    fi
    sleep 5
  done

  if [ "${INIT_DB:-1}" = "1" ]; then
    if ! psql "$DB_URL" -tAc "SELECT 1 FROM usuarios LIMIT 1" >/dev/null 2>&1; then
      echo "[bootstrap] Base vacía: ejecutando database/init_db.py..."
      runuser -u ubuntu -- bash -lc "cd '$REPO_DIR' && '$REPO_DIR/backend/.venv/bin/python' database/init_db.py"
    else
      echo "[bootstrap] La base ya contiene datos; se omite init_db.py."
    fi
  fi

  # Garantiza hashes bcrypt compatibles (idempotente)
  runuser -u ubuntu -- bash -lc "cd '$REPO_DIR' && '$REPO_DIR/backend/.venv/bin/python' backend/scripts/init_demo_passwords.py" || true
fi

# --------------------------------------------------------------------------
# 6. Frontend: build con mismo origen (/api)
# --------------------------------------------------------------------------
runuser -u ubuntu -- bash -lc "cd '$REPO_DIR/frontend' && npm ci --no-audit --no-fund"
runuser -u ubuntu -- bash -lc "cd '$REPO_DIR/frontend' && VITE_API_URL=/ npm run build"

mkdir -p "$WEB_ROOT"
rm -rf "${WEB_ROOT:?}/"*
cp -r "$REPO_DIR/frontend/dist/." "$WEB_ROOT/"
chown -R www-data:www-data "$WEB_ROOT"

# --------------------------------------------------------------------------
# 7. Nginx
# --------------------------------------------------------------------------
install -m 644 "$REPO_DIR/deploy/nginx/monitoreo.conf" /etc/nginx/sites-available/monitoreo
ln -sf /etc/nginx/sites-available/monitoreo /etc/nginx/sites-enabled/monitoreo
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable nginx
systemctl restart nginx

# --------------------------------------------------------------------------
# 8. Servicio systemd del backend
# --------------------------------------------------------------------------
sed "s|__APP_DIR__|$REPO_DIR|g" \
  "$REPO_DIR/deploy/systemd/monitoreo-backend.service" \
  > /etc/systemd/system/monitoreo-backend.service
systemctl daemon-reload
systemctl enable monitoreo-backend
systemctl restart monitoreo-backend

# --------------------------------------------------------------------------
# 9. Verificación
# --------------------------------------------------------------------------
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    echo "[bootstrap] API respondiendo correctamente."
    break
  fi
  sleep 2
done

touch "$APP_DIR/.bootstrap-done"
echo "[bootstrap] $(date -Is) Despliegue completado."
echo "[bootstrap] App: http://$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4 || echo localhost)/"
