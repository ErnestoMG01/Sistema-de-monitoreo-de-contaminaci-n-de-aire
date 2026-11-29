from datetime import datetime

from pydantic import BaseModel, Field


class UltimaMedicionOut(BaseModel):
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


class EstacionCreate(BaseModel):
    codigo: str = Field(min_length=2, max_length=30)
    nombre: str = Field(min_length=2, max_length=120)
    descripcion: str | None = None
    ubicacion_texto: str | None = Field(default=None, max_length=200)
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    elevacion_msnm: float = Field(ge=-500, le=9000)
    activa: bool = True

    model_config = {
        "json_schema_extra": {
            "example": {
                "codigo": "EST-07",
                "nombre": "Parque Caña Hueca",
                "descripcion": "Área recreativa y deportiva poniente",
                "ubicacion_texto": "Boulevard Belisario Domínguez s/n, Tuxtla Gtz.",
                "latitud": 16.7615,
                "longitud": -93.1412,
                "elevacion_msnm": 540.0,
                "activa": True,
            }
        }
    }


class EstacionUpdate(BaseModel):
    codigo: str | None = Field(default=None, min_length=2, max_length=30)
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    descripcion: str | None = None
    ubicacion_texto: str | None = Field(default=None, max_length=200)
    latitud: float | None = Field(default=None, ge=-90, le=90)
    longitud: float | None = Field(default=None, ge=-180, le=180)
    elevacion_msnm: float | None = Field(default=None, ge=-500, le=9000)
    activa: bool | None = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "codigo": "EST-01",
                "nombre": "Centro Histórico Tuxtla",
                "descripcion": "Zona comercial alta densidad vehicular",
                "ubicacion_texto": "Parque Central, Tuxtla Gtz.",
                "latitud": 16.7530,
                "longitud": -93.1156,
                "elevacion_msnm": 530.0,
                "activa": True,
            }
        }
    }


class EstacionEstadoUpdate(BaseModel):
    activa: bool

    model_config = {
        "json_schema_extra": {
            "example": {
                "activa": True,
            }
        }
    }


class EstacionOut(BaseModel):
    id: int
    codigo: str
    nombre: str
    descripcion: str | None = None
    ubicacion_texto: str | None = None
    lat: float
    lng: float
    latitud: float
    longitud: float
    elevacion: float
    elevacion_msnm: float
    activa: bool
    valor_actual: float | None = None
    ultima_medicion: UltimaMedicionOut | None = None
