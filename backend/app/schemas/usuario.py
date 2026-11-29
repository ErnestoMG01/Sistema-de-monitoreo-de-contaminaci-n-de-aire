from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.auth import RolType


class UsuarioCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    rol: RolType
    activo: bool = True

    model_config = {
        "json_schema_extra": {
            "example": {
                "nombre": "Laura Méndez",
                "email": "laura.tecnico@aire.mx",
                "password": "Tecnico123!",
                "rol": "TECNICO",
                "activo": True,
            }
        }
    }


class UsuarioUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)
    rol: RolType | None = None
    activo: bool | None = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "nombre": "Laura Méndez Ruiz",
                "email": "laura.tecnico@aire.mx",
                "rol": "ANALISTA",
                "activo": True,
            }
        }
    }


class UsuarioEstadoUpdate(BaseModel):
    activo: bool

    model_config = {
        "json_schema_extra": {
            "example": {
                "activo": False,
            }
        }
    }


class UsuarioOut(BaseModel):
    id: int
    nombre: str
    email: EmailStr
    rol: RolType
    activo: bool
    creado_en: datetime | None = None
