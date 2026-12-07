#!/usr/bin/env python3
"""
Prueba de humo contra la app ya desplegada.

Lee deploy/aws/outputs.json y verifica:
  - /api/health con base de datos OK
  - login real de los 4 roles demo
  - listado de estaciones y una interpolación IDW
  - estadísticas críticas
  - reporte PDF y CSV (RF-09)
  - frontend y Swagger accesibles

Uso:
  backend\\.venv\\Scripts\\python.exe deploy\\aws\\smoke_test.py
  backend\\.venv\\Scripts\\python.exe deploy\\aws\\smoke_test.py --url http://1.2.3.4/
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ROOT / "deploy" / "aws" / "outputs.json"

DEMO = {
    "ADMIN": ("admin@aire.mx", "Admin123!"),
    "TECNICO": ("tecnico@aire.mx", "Tecnico123!"),
    "ANALISTA": ("analista@aire.mx", "Analista123!"),
    "CONSULTA": ("consulta@aire.mx", "Consulta123!"),
}


def request(
    url: str,
    method: str = "GET",
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 180,
) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, data=data, method=method)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, dict(res.headers), res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=None, help="URL base; por defecto la de outputs.json")
    args = parser.parse_args()

    base = (args.url or "").rstrip("/")
    if not base:
        if not OUTPUTS.exists():
            print(f"[smoke] No existe {OUTPUTS}; ejecuta provision.py o pasa --url")
            raise SystemExit(1)
        data = json.loads(OUTPUTS.read_text(encoding="utf-8"))
        base = data["app_url"].rstrip("/")
    if not base.startswith("http"):
        base = "http://" + base

    print(f"[smoke] Objetivo: {base}")
    failures: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        mark = "OK  " if condition else "FALLA"
        print(f"  [{mark}] {name}{(' - ' + detail) if detail else ''}")
        if not condition:
            failures.append(name)

    # 1. Health
    status, _, body = request(f"{base}/api/health", timeout=30)
    health = {}
    try:
        health = json.loads(body)
    except Exception:
        pass
    check("health HTTP 200", status == 200, str(status))
    check("health database ok", health.get("database") == "ok", str(health))

    # 2. Login de los 4 roles
    token = ""
    for rol, (email, password) in DEMO.items():
        payload = json.dumps({"email": email, "password": password}).encode()
        status, _, body = request(
            f"{base}/api/auth/login",
            method="POST",
            data=payload,
            headers={"Content-Type": "application/json"},
            timeout=60,
        )
        ok = status == 200
        user = {}
        if ok:
            user = json.loads(body).get("user", {})
            ok = user.get("rol") == rol
            if rol == "ADMIN":
                token = json.loads(body).get("access_token", "")
        check(f"login {rol}", ok, f"{status} {user.get('email', '')}")

    auth = {"Authorization": f"Bearer {token}"} if token else {}

    # 3. Estaciones
    status, _, body = request(f"{base}/api/estaciones")
    estaciones = json.loads(body) if status == 200 else []
    check("estaciones", status == 200 and len(estaciones) >= 1, f"{len(estaciones)} estaciones")

    # 4. Interpolación IDW
    status, _, body = request(
        f"{base}/api/interpolacion?contaminante=pm25&metodo=idw&resolucion=30"
    )
    malla = 0
    metodo = ""
    if status == 200:
        data = json.loads(body)
        malla = len(data.get("malla", []))
        metodo = data.get("metodo_aplicado", "")
    check("interpolacion IDW", status == 200 and malla > 0, f"{malla} puntos, {metodo}")

    # 5. Estadísticas críticas
    status, _, body = request(f"{base}/api/estadisticas/criticas")
    check("estadisticas criticas", status == 200, str(status))

    # 6. Reportes PDF y CSV
    for fmt in ("pdf", "csv"):
        status, headers, body = request(
            f"{base}/api/reportes/exportar?tipo=contaminante&formato={fmt}&contaminante=pm25",
            headers=auth,
        )
        check(
            f"reporte {fmt.upper()}",
            status == 200 and len(body) > 500,
            f"{status}, {len(body)} bytes",
        )

    # 7. Frontend y Swagger
    status, _, body = request(f"{base}/", timeout=60)
    check("frontend", status == 200 and b'id="root"' in body, str(status))
    status, _, _ = request(f"{base}/docs", timeout=60)
    check("swagger /docs", status == 200, str(status))

    print()
    if failures:
        print(f"[smoke] {len(failures)} comprobaciones fallaron: {', '.join(failures)}")
        raise SystemExit(1)
    print("[smoke] Todas las comprobaciones pasaron.")


if __name__ == "__main__":
    main()
