"""Verificación completa con reintentos y medición de tiempos."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://100.28.193.13"
OUT = Path(r"C:\Users\Ernesto\Downloads\sistema-monitoreo-aire-repo\deploy\aws\verificacion.json")

DEMO = {
    "ADMIN": ("admin@aire.mx", "Admin123!"),
    "TECNICO": ("tecnico@aire.mx", "Tecnico123!"),
    "ANALISTA": ("analista@aire.mx", "Analista123!"),
    "CONSULTA": ("consulta@aire.mx", "Consulta123!"),
}

results: list[dict] = []


def call(path: str, method: str = "GET", data: bytes | None = None,
         headers: dict | None = None, timeout: int = 60) -> tuple[int, bytes, float]:
    for attempt in range(1, 4):
        req = urllib.request.Request(BASE + path, data=data, method=method)
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.status, res.read(), time.time() - t0
        except Exception:  # noqa: BLE001
            if attempt == 3:
                raise
            time.sleep(1.5)
    raise RuntimeError("inalcanzable")


def add(name: str, ok: bool, detail: str, elapsed: float | None = None) -> None:
    results.append({"prueba": name, "ok": ok, "detalle": detail,
                    "segundos": round(elapsed, 2) if elapsed else None})
    print(f"  [{'OK  ' if ok else 'FALLA'}] {name} - {detail}")


def main() -> None:
    status, body, t = call("/api/health", timeout=30)
    health = json.loads(body)
    add("Salud de la API", status == 200 and health.get("database") == "ok",
        f"HTTP {status} · database={health.get('database')}", t)

    token = ""
    for rol, (email, pwd) in DEMO.items():
        payload = json.dumps({"email": email, "password": pwd}).encode()
        status, body, t = call("/api/auth/login", "POST", payload,
                               {"Content-Type": "application/json"})
        user = json.loads(body).get("user", {}) if status == 200 else {}
        if rol == "ADMIN":
            token = json.loads(body).get("access_token", "")
        add(f"Inicio de sesión {rol}", status == 200 and user.get("rol") == rol,
            f"HTTP {status} · {user.get('email', '')}", t)

    auth = {"Authorization": f"Bearer {token}"}

    status, body, t = call("/api/estaciones")
    est = json.loads(body) if status == 200 else []
    add("Estaciones", status == 200 and len(est) >= 1, f"{len(est)} registradas", t)

    status, body, t = call("/api/interpolacion?contaminante=pm25&metodo=idw&resolucion=30", timeout=180)
    d = json.loads(body) if status == 200 else {}
    add("Interpolación IDW", status == 200 and len(d.get("malla", [])) > 0,
        f"{len(d.get('malla', []))} puntos", t)

    status, body, t = call("/api/interpolacion?contaminante=pm25&metodo=kriging&resolucion=25", timeout=240)
    d = json.loads(body) if status == 200 else {}
    add("Interpolación Kriging", status == 200 and len(d.get("malla", [])) > 0,
        f"{len(d.get('malla', []))} puntos", t)

    status, body, t = call("/api/estadisticas/criticas")
    add("Estadísticas críticas", status == 200, f"HTTP {status}", t)

    from datetime import date, timedelta

    hoy = date.today()
    fechas = f"{hoy - timedelta(days=7)},{hoy - timedelta(days=1)}"
    status, body, t = call(f"/api/comparativa?contaminante=pm25&fechas={fechas}")
    add("Comparativa temporal", status == 200, f"HTTP {status} · fechas {fechas}", t)

    status, body, t = call("/api/mediciones?limit=1")
    med = json.loads(body) if status == 200 else {}
    add("Mediciones", status == 200 and med.get("total", 0) > 0,
        f"{med.get('total')} registros", t)

    for fmt in ("pdf", "csv"):
        status, body, t = call(
            f"/api/reportes/exportar?tipo=contaminante&formato={fmt}&contaminante=pm25",
            headers=auth, timeout=120)
        add(f"Reporte {fmt.upper()}", status == 200 and len(body) > 500,
            f"HTTP {status} · {len(body)} bytes", t)

    status, body, t = call("/", timeout=60)
    add("Frontend React", status == 200 and b'id="root"' in body, f"HTTP {status}", t)

    status, _, t = call("/docs", timeout=60)
    add("Swagger /docs", status == 200, f"HTTP {status}", t)

    status, body, t = call("/openapi.json", timeout=60)
    rutas = len(json.loads(body).get("paths", {})) if status == 200 else 0
    add("OpenAPI", status == 200, f"{rutas} rutas documentadas", t)

    ok = sum(1 for r in results if r["ok"])
    print(f"\nResultado: {ok}/{len(results)} comprobaciones correctas")
    OUT.write_text(json.dumps({"base": BASE, "resultados": results,
                               "ok": ok, "total": len(results)}, indent=2,
                              ensure_ascii=False), encoding="utf-8")
    print("guardado en", OUT)


if __name__ == "__main__":
    main()
