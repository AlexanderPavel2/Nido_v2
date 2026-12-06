
"""
Autenticación local de Nido 2.0.

- Una cuenta por apartamento.
- Contraseñas protegidas con Argon2id.
- Sin registro público.
"""

import re
import sqlite3

from contextlib import closing
from getpass import getpass

from argon2 import PasswordHasher
from argon2.exceptions import (
    VerificationError,
    InvalidHashError
)

from backend.app.db import (
    conectar,
    inicializar_bd,
    crear_apartamento_demo
)


# ==========================================
# CONFIGURACIÓN DE CONTRASEÑAS
# ==========================================

HASHER = PasswordHasher()

# Evita diferencias grandes de tiempo
# al consultar usuarios inexistentes.
HASH_SIMULADO = HASHER.hash(
    "contrasena-simulada-sin-usuario"
)


# ==========================================
# CREAR UNA CUENTA DE APARTAMENTO
# ==========================================

def crear_cuenta(
    id_apartamento: int,
    usuario: str,
    contrasena: str
) -> str:

    if (
        type(id_apartamento) is not int
        or id_apartamento < 1
    ):
        raise ValueError(
            "Identificador de apartamento incorrecto."
        )

    usuario = usuario.strip().lower()

    if not re.fullmatch(
        r"[a-z0-9_]{3,30}",
        usuario
    ):
        raise ValueError(
            "El usuario debe tener entre 3 y 30 "
            "caracteres: letras, números o guion bajo."
        )

    if not 12 <= len(contrasena) <= 128:
        raise ValueError(
            "La contraseña debe tener entre "
            "12 y 128 caracteres."
        )

    # La contraseña original no se guarda.
    contrasena_hash = HASHER.hash(contrasena)

    with closing(conectar()) as conexion:

        with conexion:

            conexion.execute("""
                INSERT INTO cuentas (
                    id_apartamento,
                    usuario,
                    contrasena_hash
                )
                VALUES (?, ?, ?)
            """, (
                id_apartamento,
                usuario,
                contrasena_hash
            ))

    return usuario


# ==========================================
# AUTENTICAR CON USUARIO Y CONTRASEÑA
# ==========================================

def autenticar_cuenta(
    usuario: str,
    contrasena: str
) -> dict | None:

    usuario = usuario.strip().lower()

    with closing(conectar()) as conexion:

        fila = conexion.execute("""
            SELECT
                id_cuenta,
                id_apartamento,
                usuario,
                contrasena_hash

            FROM cuentas

            WHERE usuario = ?
              AND activa = 1
        """, (usuario,)).fetchone()

    hash_esperado = (
        fila["contrasena_hash"]
        if fila is not None
        else HASH_SIMULADO
    )

    try:
        coincide = HASHER.verify(
            hash_esperado,
            contrasena
        )

    except (
        VerificationError,
        InvalidHashError
    ):
        coincide = False

    if fila is None or not coincide:
        return None

    return {
        "id_cuenta": fila["id_cuenta"],
        "id_apartamento": fila["id_apartamento"],
        "usuario": fila["usuario"]
    }


# ==========================================
# COMPROBAR QUE LA CUENTA SIGUE ACTIVA
# ==========================================


def obtener_cuenta_activa(
    id_cuenta: int,
    id_apartamento: int
) -> dict | None:

    if (
        type(id_cuenta) is not int
        or type(id_apartamento) is not int
    ):
        return None

    with closing(conectar()) as conexion:

        fila = conexion.execute("""
            SELECT
                c.id_cuenta,
                c.id_apartamento,
                c.usuario,
                a.nombre AS apartamento,
                a.codigo AS codigo_apartamento,
                cl.nombre AS nombre_cliente

            FROM cuentas AS c

            JOIN apartamentos AS a
                ON a.id_apartamento = c.id_apartamento

            LEFT JOIN clientes_apartamentos AS ca
                ON ca.id_apartamento = a.id_apartamento

            LEFT JOIN clientes AS cl
                ON cl.id_cliente = ca.id_cliente

            WHERE c.id_cuenta = ?
              AND c.id_apartamento = ?
              AND c.activa = 1

        """, (
            id_cuenta,
            id_apartamento
        )).fetchone()

    if fila is None:
        return None

    cuenta = dict(fila)

    nombre = (
        cuenta["nombre_cliente"]
        or cuenta["usuario"]
    ).strip()

    cuenta["nombre_visible"] = nombre

    cuenta["inicial"] = (
        nombre[0].upper()
        if nombre
        else "?"
    )

    return cuenta



# ==========================================
# CREACIÓN INICIAL DESDE TERMINAL
# ==========================================

if __name__ == "__main__":

    inicializar_bd()

    id_apartamento = crear_apartamento_demo()

    print()
    print("NIDO - CREAR CUENTA LOCAL")
    print("Apartamento:", id_apartamento)
    print()

    usuario = input(
        "Usuario del apartamento: "
    ).strip()

    contrasena = getpass(
        "Contraseña (mínimo 12 caracteres): "
    )

    confirmacion = getpass(
        "Repite la contraseña: "
    )

    if contrasena != confirmacion:
        raise SystemExit(
            "Las contraseñas no coinciden."
        )

    try:
        usuario_creado = crear_cuenta(
            id_apartamento,
            usuario,
            contrasena
        )

    except sqlite3.IntegrityError:
        raise SystemExit(
            "Ya existe una cuenta para ese apartamento "
            "o el usuario está ocupado."
        )

    except ValueError as error:
        raise SystemExit(str(error))

    print()
    print("Cuenta creada correctamente.")
    print("Usuario:", usuario_creado)
    print("Apartamento:", id_apartamento)
