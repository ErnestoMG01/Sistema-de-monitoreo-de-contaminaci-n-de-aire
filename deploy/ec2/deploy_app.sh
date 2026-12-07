#!/usr/bin/env bash
# =============================================================================
# Actualización de la aplicación en una EC2 ya desplegada.
# Uso (en la instancia):  sudo bash deploy/ec2/deploy_app.sh
# =============================================================================
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

APP_DIR="${APP_DIR:-/opt/monitoreo}"
REPO_DIR="$APP_DIR/repo"
BRANCH="${BRANCH:-main}"
WEB_ROOT="/var/www/monitoreo"
SKIP_FRONTEND="${SKIP_FRONTEND:-0}"

echo "[deploy] $(date -Is) Actualizando desde origin/$BRANCH"

runuser -u ubuntu -- git -C "$REPO_DIR" fetch --depth 1 origin "$BRANCH"
runuser -u ubuntu -- git -C "$REPO_DIR" reset --hard "origin/$BRANCH"

runuser -u ubuntu -- "$REPO_DIR/backend/.venv/bin/pip" install -q -r "$REPO_DIR/backend/requirements.txt"

if [ "$SKIP_FRONTEND" != "1" ]; then
  runuser -u ubuntu -- bash -lc "cd '$REPO_DIR/frontend' && npm ci --no-audit --no-fund"
  runuser -u ubuntu -- bash -lc "cd '$REPO_DIR/frontend' && VITE_API_URL=/ npm run build"
  mkdir -p "$WEB_ROOT"
  rm -rf "${WEB_ROOT:?}/"*
  cp -r "$REPO_DIR/frontend/dist/." "$WEB_ROOT/"
  chown -R www-data:www-data "$WEB_ROOT"
fi

systemctl restart monitoreo-backend
nginx -t
systemctl reload nginx

echo "[deploy] Listo. $(curl -fsS http://127.0.0.1:8000/api/health || echo 'API sin respuesta')"
