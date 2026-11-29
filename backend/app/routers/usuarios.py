from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password, require_roles
from app.schemas.usuario import (
    UsuarioCreate,
    UsuarioEstadoUpdate,
    UsuarioOut,
    UsuarioUpdate,
)

router = APIRouter(
    prefix="/api/usuarios",
    tags=["Usuarios"],
    dependencies=[Depends(require_roles(["ADMIN"]))],
)


@router.get("", response_model=list[UsuarioOut])
def listar_usuarios(db: Session = Depends(get_db)):
    """Lista todos los usuarios registrados (solo ADMIN)."""
    rows = (
        db.execute(
            text(
                """
                SELECT id, nombre, email, rol, activo, creado_en
                FROM usuarios
                ORDER BY id ASC
                """
            )
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.post("", response_model=UsuarioOut, status_code=status.HTTP_201_CREATED)
def crear_usuario(payload: UsuarioCreate, db: Session = Depends(get_db)):
    """Crea un nuevo usuario con contraseña hasheada con bcrypt (solo ADMIN)."""
    password_hash = hash_password(payload.password)
    try:
        row = (
            db.execute(
                text(
                    """
                    INSERT INTO usuarios (nombre, email, password_hash, rol, activo)
                    VALUES (:nombre, :email, :password_hash, :rol, :activo)
                    RETURNING id, nombre, email, rol, activo, creado_en
                    """
                ),
                {
                    "nombre": payload.nombre.strip(),
                    "email": payload.email.lower(),
                    "password_hash": password_hash,
                    "rol": payload.rol,
                    "activo": payload.activo,
                },
            )
            .mappings()
            .first()
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese correo electrónico",
        ) from exc

    return dict(row)


@router.put("/{usuario_id}", response_model=UsuarioOut)
def actualizar_usuario(
    usuario_id: int,
    payload: UsuarioUpdate,
    db: Session = Depends(get_db),
):
    """Actualiza datos, rol o contraseña de un usuario existente (solo ADMIN)."""
    existing = (
        db.execute(
            text(
                """
                SELECT id, nombre, email, password_hash, rol, activo, creado_en
                FROM usuarios
                WHERE id = :id
                """
            ),
            {"id": usuario_id},
        )
        .mappings()
        .first()
    )
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )

    params: dict[str, Any] = {
        "id": usuario_id,
        "nombre": payload.nombre.strip() if payload.nombre is not None else existing["nombre"],
        "email": payload.email.lower() if payload.email is not None else existing["email"],
        "password_hash": (
            hash_password(payload.password)
            if payload.password is not None
            else existing["password_hash"]
        ),
        "rol": payload.rol if payload.rol is not None else existing["rol"],
        "activo": payload.activo if payload.activo is not None else existing["activo"],
    }

    try:
        updated = (
            db.execute(
                text(
                    """
                    UPDATE usuarios
                    SET nombre = :nombre,
                        email = :email,
                        password_hash = :password_hash,
                        rol = :rol,
                        activo = :activo
                    WHERE id = :id
                    RETURNING id, nombre, email, rol, activo, creado_en
                    """
                ),
                params,
            )
            .mappings()
            .first()
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo electrónico ya está en uso por otro usuario",
        ) from exc

    return dict(updated)


@router.patch("/{usuario_id}/estado", response_model=UsuarioOut)
def cambiar_estado_usuario(
    usuario_id: int,
    payload: UsuarioEstadoUpdate,
    db: Session = Depends(get_db),
):
    """Activa o desactiva una cuenta de usuario (solo ADMIN)."""
    updated = (
        db.execute(
            text(
                """
                UPDATE usuarios
                SET activo = :activo
                WHERE id = :id
                RETURNING id, nombre, email, rol, activo, creado_en
                """
            ),
            {"id": usuario_id, "activo": payload.activo},
        )
        .mappings()
        .first()
    )
    if not updated:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )
    db.commit()
    return dict(updated)
