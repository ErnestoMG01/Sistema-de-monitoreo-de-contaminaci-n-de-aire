from pydantic import BaseModel, Field


class BoundsOut(BaseModel):
    min_lng: float
    max_lng: float
    min_lat: float
    max_lat: float


class EstacionRealInterpolacionOut(BaseModel):
    id: int
    codigo: str
    nombre: str
    lat: float
    lng: float
    longitud: float
    latitud: float
    elevacion_msnm: float
    valor: float
    valor_actual: float
    nivel: str
    color_hex: str
    colorRgb: list[int]
    is_estimated: bool = False


class PuntoMallaEstimadoOut(BaseModel):
    lat: float
    lng: float
    valor: float
    elevacion: float
    nivel: str
    color_hex: str
    colorRgb: list[int]
    is_estimated: bool = True


class InterpolacionResponse(BaseModel):
    contaminante: str
    unidad: str
    metodo_solicitado: str
    metodo_aplicado: str
    advertencia: str | None = None
    cell_size_m: float
    bounds: BoundsOut
    estaciones_reales: list[EstacionRealInterpolacionOut]
    malla: list[PuntoMallaEstimadoOut]
    malla_estimada: list[PuntoMallaEstimadoOut]
    puntos_malla: list[PuntoMallaEstimadoOut] = Field(
        description="Alias de malla para compatibilidad con Mapa3DContaminacion.jsx"
    )
