from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, get_current_user, verify_password
from app.schemas.auth import (
    LoginRequest,
    LogoutResponse,
    TokenResponse,
    UserMeResponse,
    UserSummary,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Autentica un usuario activo por correo y contraseña y devuelve un JWT."""
    user = (
        db.execute(
            text(
                """
                SELECT id, nombre, email, password_hash, rol, activo
                FROM usuarios
                WHERE LOWER(email) = LOWER(:email)
                  AND activo = TRUE
                """
            ),
            {"email": payload.email},
        )
        .mappings()
        .first()
    )

    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        data={
            "sub": str(user["id"]),
            "email": user["email"],
            "rol": user["rol"],
        }
    )

    return TokenResponse(
        token=access_token,
        access_token=access_token,
        token_type="bearer",
        user=UserSummary(
            id=user["id"],
            nombre=user["nombre"],
            email=user["email"],
            rol=user["rol"],
        ),
    )


@router.get("/me", response_model=UserMeResponse)
def me(current_user: dict[str, Any] = Depends(get_current_user)):
    """Devuelve la información del usuario autenticado actual."""
    return current_user


@router.post("/logout", response_model=LogoutResponse)
def logout():
    """Cierra la sesión del cliente (el token JWT debe descartarse en el cliente)."""
    return LogoutResponse(message="Sesión cerrada correctamente")
