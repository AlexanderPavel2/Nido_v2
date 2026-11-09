
"""
Nido 2.0 - Autenticación administrativa.

Las cuentas de administradores son diferentes
de las cuentas domésticas.
"""

from contextlib import closing

from argon2 import PasswordHasher

from argon2.exceptions import (
    VerificationError,
    InvalidHashError
)

from backend.app.db import conectar


hasher = PasswordHasher()


# ==========================================
# CREAR EL PRIMER ADMINISTRADOR
# ==========================================

def crear_admin_inicial(
    usuario: str,
    contrasena: str
) -> int:

    usuario = usuario.strip().lower()

    if not (
        3 <= len(usuario) <= 30
        and usuario.replace("_", "").isalnum()
    ):
        raise ValueError(
            "Utiliza entre 3 y 30 caracteres: "
            "letras, números o guion bajo."
        )

    if not 12 <= len(contrasena) <= 128:
        raise ValueError(
            "La contraseña debe tener "
            "entre 12 y 128 caracteres."
        )

    hash_contrasena = hasher.hash(
        contrasena
    )

    with closing(conectar()) as conexion:

        with conexion:

            conexion.execute(
                "BEGIN IMMEDIATE"
            )

            existente = conexion.execute("""
                SELECT COUNT(*) AS total
                FROM administradores_negocio
            """).fetchone()

            if existente["total"] > 0:

                raise ValueError(
                    "Ya existe un administrador. "
                    "No se permite crear otro "
                    "mediante la inicialización."
                )

            cursor = conexion.execute("""
                INSERT INTO administradores_negocio (
                    usuario,
                    contrasena_hash,
                    activo
                )
                VALUES (?, ?, 1)
            """, (
                usuario,
                hash_contrasena
            ))

            return cursor.lastrowid


# ==========================================
# AUTENTICAR ADMINISTRADOR
# ==========================================

def autenticar_admin(
    usuario: str,
    contrasena: str
) -> dict | None:

    usuario = usuario.strip().lower()

    with closing(conectar()) as conexion:

        fila = conexion.execute("""
            SELECT
                id_admin,
                usuario,
                contrasena_hash
            FROM administradores_negocio
            WHERE usuario = ?
              AND activo = 1
        """, (
            usuario,
        )).fetchone()

    if fila is None:
        return None

    try:

        correcto = hasher.verify(
            fila["contrasena_hash"],
            contrasena
        )

    except (
        VerificationError,
        InvalidHashError
    ):
        return None

    if not correcto:
        return None

    return {
        "id_admin": fila["id_admin"],
        "usuario": fila["usuario"]
    }


# ==========================================
# VERIFICAR ADMINISTRADOR ACTIVO
# ==========================================

def obtener_admin_activo(
    id_admin
) -> dict | None:

    if (
        type(id_admin) is not int
        or id_admin < 1
    ):
        return None

    with closing(conectar()) as conexion:

        fila = conexion.execute("""
            SELECT
                id_admin,
                usuario
            FROM administradores_negocio
            WHERE id_admin = ?
              AND activo = 1
        """, (
            id_admin,
        )).fetchone()

    if fila is None:
        return None

    return {
        "id_admin": fila["id_admin"],
        "usuario": fila["usuario"]
    }
