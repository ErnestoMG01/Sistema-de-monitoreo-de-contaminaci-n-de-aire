from pydantic import BaseModel


class EstacionRankingOut(BaseModel):
    estacion_id: int
    codigo: str
    nombre: str
    promedio: float
    max: float
    min: float
    total_mediciones: int
    nivel: str
    color_hex: str
    colorRgb: list[int]


class ZonaRiesgoOut(BaseModel):
    zona_id: int
    nombre: str
    descripcion: str | None = None
    elevacion_promedio_msnm: float | None = None
    estaciones_en_zona: int
    total_mediciones: int
    promedio: float | None = None
    max: float | None = None
    min: float | None = None
    nivel: str
    color_hex: str
    colorRgb: list[int]


class EstadisticasCriticasResponse(BaseModel):
    contaminante: str
    unidad: str
    total_mediciones: int
    max: float | None = None
    min: float | None = None
    promedio: float | None = None
    ranking_estaciones: list[EstacionRankingOut]
    zonas_riesgo: list[ZonaRiesgoOut]


class ComparativaEstacionOut(BaseModel):
    estacion_id: int
    codigo: str
    nombre: str
    promedio: float
    max: float
    min: float
    total_mediciones: int
    nivel: str
    color_hex: str


class SerieComparativaOut(BaseModel):
    fecha: str
    promedio: float | None = None
    max: float | None = None
    min: float | None = None
    total_mediciones: int
    nivel: str
    color_hex: str
    estaciones: list[ComparativaEstacionOut]


class ComparativaResponse(BaseModel):
    contaminante: str
    unidad: str
    estacion_id: int | None = None
    fechas: list[str]
    series_comparativas: list[SerieComparativaOut]
    variacion_porcentual: float | None = None
