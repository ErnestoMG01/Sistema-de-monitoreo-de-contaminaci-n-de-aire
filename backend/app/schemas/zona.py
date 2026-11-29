from typing import Any

from pydantic import BaseModel, Field, model_validator


def _validar_y_cerrar_anillo(ring: list[Any]) -> list[list[float]]:
    if not isinstance(ring, list) or len(ring) < 3:
        raise ValueError("El polígono debe tener al menos 3 vértices.")

    parsed: list[list[float]] = []
    for idx, pt in enumerate(ring):
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            raise ValueError(
                f"El vértice en índice {idx} debe tener al menos 2 valores: [lng, lat]."
            )
        lng, lat = float(pt[0]), float(pt[1])
        if not (-180.0 <= lng <= 180.0):
            raise ValueError(f"Longitud fuera de rango [-180, 180] en índice {idx}: {lng}")
        if not (-90.0 <= lat <= 90.0):
            raise ValueError(f"Latitud fuera de rango [-90, 90] en índice {idx}: {lat}")
        parsed.append([lng, lat])

    unique_pts = {(pt[0], pt[1]) for pt in parsed}
    if len(unique_pts) < 3:
        raise ValueError("El polígono debe contener al menos 3 vértices distintos.")

    if parsed[0][0] != parsed[-1][0] or parsed[0][1] != parsed[-1][1]:
        parsed.append([parsed[0][0], parsed[0][1]])

    return parsed


class ZonaCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    descripcion: str | None = None
    elevacion_promedio_msnm: float | None = Field(default=None, ge=-500, le=9000)
    coordenadas: list[list[float]] | None = Field(
        default=None,
        description="Lista de coordenadas [[lng, lat], ...] que delimitan el polígono.",
    )
    geojson: dict[str, Any] | None = Field(
        default=None,
        description="Objeto GeoJSON (Feature o Geometry de tipo Polygon).",
    )

    @model_validator(mode="after")
    def validar_geometria(self):
        if self.geojson is not None:
            geom = self.geojson
            if geom.get("type") == "Feature":
                geom = geom.get("geometry") or {}
            if geom.get("type") != "Polygon":
                raise ValueError("El campo 'geojson' debe ser un Feature o Geometry de tipo Polygon.")
            coords = geom.get("coordinates")
            if not isinstance(coords, list) or not coords:
                raise ValueError("El polígono GeoJSON debe incluir 'coordinates' no vacío.")
            rings = [_validar_y_cerrar_anillo(ring) for ring in coords]
            self.geojson = {"type": "Polygon", "coordinates": rings}
            return self

        if self.coordenadas is not None:
            ring = _validar_y_cerrar_anillo(self.coordenadas)
            self.coordenadas = ring
            self.geojson = {"type": "Polygon", "coordinates": [ring]}
            return self

        raise ValueError("Debes proporcionar 'geojson' o 'coordenadas' para definir el polígono.")

    model_config = {
        "json_schema_extra": {
            "example": {
                "nombre": "Zona Centro - Tuxtla Gutiérrez",
                "descripcion": "Polígono prioritario de monitoreo vehicular en zona centro",
                "elevacion_promedio_msnm": 530.5,
                "coordenadas": [
                    [-93.1300, 16.7450],
                    [-93.1050, 16.7450],
                    [-93.1050, 16.7620],
                    [-93.1300, 16.7620],
                    [-93.1300, 16.7450],
                ],
            }
        }
    }


class ZonaOut(BaseModel):
    id: int
    nombre: str
    descripcion: str | None = None
    elevacion_promedio_msnm: float | None = None
    geojson: dict[str, Any]
    creado_por: int | None = None
