from pydantic import BaseModel, Field, model_validator


class UmbralUpdate(BaseModel):
    limite_bueno: float = Field(ge=0)
    limite_moderado: float = Field(ge=0)
    limite_alto: float = Field(ge=0)
    limite_critico: float = Field(ge=0)

    @model_validator(mode="after")
    def validar_orden_ascendente(self):
        if not (
            self.limite_bueno
            < self.limite_moderado
            < self.limite_alto
            < self.limite_critico
        ):
            raise ValueError(
                "Los límites deben estar en orden estrictamente ascendente: "
                "limite_bueno < limite_moderado < limite_alto < limite_critico"
            )
        return self

    model_config = {
        "json_schema_extra": {
            "example": {
                "limite_bueno": 12.0,
                "limite_moderado": 35.4,
                "limite_alto": 55.4,
                "limite_critico": 150.4,
            }
        }
    }


class UmbralOut(BaseModel):
    id: int
    contaminante: str
    unidad: str
    limite_bueno: float
    limite_moderado: float
    limite_alto: float
    limite_critico: float


class ClasificacionValor(BaseModel):
    nivel: str
    color_hex: str
    colorRgb: list[int]
