from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class MedicionBase(BaseModel):
    pm25: float | None = Field(default=None, ge=0, le=2000)
    pm10: float | None = Field(default=None, ge=0, le=3000)
    no2: float | None = Field(default=None, ge=0, le=5000)
    so2: float | None = Field(default=None, ge=0, le=5000)
    co: float | None = Field(default=None, ge=0, le=1000)
    o3: float | None = Field(default=None, ge=0, le=2000)
    temperatura_c: float | None = Field(default=None, ge=-60, le=65)
    viento_velocidad_ms: float | None = Field(default=None, ge=0, le=150)
    viento_velocidad_kmh: float | None = Field(
        default=None,
        ge=0,
        le=540,
        description="Opcional: si se envía en km/h sin viento_velocidad_ms, se convierte automáticamente a m/s.",
    )
    viento_direccion_deg: int | None = Field(default=None, ge=0, le=360)

    @model_validator(mode="after")
    def convertir_viento_kmh_a_ms(self):
        if self.viento_velocidad_ms is None and self.viento_velocidad_kmh is not None:
            converted = round(self.viento_velocidad_kmh / 3.6, 2)
            if converted > 150:
                raise ValueError("La velocidad del viento convertida excede 150 m/s")
            self.viento_velocidad_ms = converted
        return self


class MedicionCreate(MedicionBase):
    estacion_id: int = Field(gt=0)
    fecha_hora: datetime

    model_config = {
        "json_schema_extra": {
            "example": {
                "estacion_id": 1,
                "fecha_hora": "2026-11-29T12:00:00",
                "pm25": 24.8,
                "pm10": 48.2,
                "no2": 29.5,
                "so2": 8.4,
                "co": 1.3,
                "o3": 38.0,
                "temperatura_c": 29.4,
                "viento_velocidad_ms": 3.2,
                "viento_direccion_deg": 135,
            }
        }
    }


class MedicionUpdate(MedicionBase):
    fecha_hora: datetime | None = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "pm25": 26.1,
                "pm10": 51.0,
                "temperatura_c": 30.1,
                "viento_velocidad_kmh": 14.4,
                "viento_direccion_deg": 140,
            }
        }
    }


class MedicionOut(BaseModel):
    id: int
    estacion_id: int
    estacion_codigo: str | None = None
    estacion_nombre: str | None = None
    fecha_hora: datetime
    pm25: float | None = None
    pm10: float | None = None
    no2: float | None = None
    so2: float | None = None
    co: float | None = None
    o3: float | None = None
    temperatura_c: float | None = None
    viento_velocidad_ms: float | None = None
    viento_direccion_deg: int | None = None
    registrado_por: int | None = None


class MedicionListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[MedicionOut]


class ImportErrorRow(BaseModel):
    fila: int
    error: str


class ImportResultResponse(BaseModel):
    importadas: int
    insertados: int
    actualizados: int
    errores_fila: list[ImportErrorRow]


class CorrelacionItem(BaseModel):
    estacion_id: int
    codigo: str
    nombre: str
    latitud: float
    longitud: float
    elevacion_msnm: float
    fecha_hora: datetime
    contaminante: str
    valor: float | None = None
    nivel: str
    color_hex: str
    colorRgb: list[int]
    temperatura_c: float | None = None
    viento_velocidad_ms: float | None = None
    viento_direccion_deg: int | None = None


class CorrelacionResponse(BaseModel):
    contaminante: str
    total: int
    items: list[CorrelacionItem]
