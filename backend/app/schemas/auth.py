from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

RolType = Literal["ADMIN", "TECNICO", "ANALISTA", "CONSULTA"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "admin@aire.mx",
                "password": "Admin123!",
            }
        }
    }


class UserSummary(BaseModel):
    id: int
    nombre: str
    email: EmailStr
    rol: RolType


class TokenResponse(BaseModel):
    token: str
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class UserMeResponse(UserSummary):
    activo: bool
    creado_en: datetime | None = None


class LogoutResponse(BaseModel):
    message: str
