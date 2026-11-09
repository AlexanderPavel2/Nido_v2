
"""
Nido 2.0 - Registro administrativo.

Crea cliente, apartamento, habitaciones,
dispositivos y cuenta doméstica de forma atómica.
"""

import json
import re
import sqlite3

from contextlib import closing

from argon2 import PasswordHasher

from backend.app.db import conectar


hasher = PasswordHasher()


# ==========================================
# DISPOSITIVOS INICIALES DE CADA APARTAMENTO
# ==========================================

DISPOSITIVOS_INICIALES = [
    (
        "luz_sala",
        "luz",
        "Sala",
        {"encendido": False}
    ),
    (
        "luz_habitacion",
        "luz",
        "Habitación",
        {"encendido": False}
    ),
    (
        "aire_acondicionado",
        "aire_acondicionado",
        "Sala",
        {
            "encendido": True,
            "temperatura": 26
        }
    ),
    (
        "ventilador",
        "ventilador",
        "Habitación",
        {
            "encendido": False,
            "velocidad": 0
        }
    ),
    (
        "puerta_principal",
        "puerta",
        "Entrada",
        {"abierta": False}
    )
]


# ==========================================
# REGISTRAR UN CLIENTE
# ==========================================

def crear_cliente_apartamento(
    id_admin: int,
    nombre_cliente: str,
    codigo_apartamento: str,
    nombre_apartamento: str,
    usuario: str,
    contrasena_inicial: str,
    correo: str | None = None,
    telefono: str | None = None
) -> dict:

    nombre_cliente = nombre_cliente.strip()

    codigo_apartamento = (
        codigo_apartamento.strip().upper()
    )

    nombre_apartamento = (
        nombre_apartamento.strip()
    )

    usuario = usuario.strip().lower()

    correo = (
        correo.strip().lower() or None
        if correo
        else None
    )

    telefono = (
        telefono.strip() or None
        if telefono
        else None
    )

    # Validaciones independientes del navegador.
    if len(nombre_cliente) < 2:
        raise ValueError(
            "El nombre del cliente es demasiado corto."
        )

    if len(nombre_apartamento) < 2:
        raise ValueError(
            "Indica un nombre para el apartamento."
        )

    if not re.fullmatch(
        r"[A-Z0-9-]{3,24}",
        codigo_apartamento
    ):
        raise ValueError(
            "Código de apartamento inválido."
        )

    if not re.fullmatch(
        r"[a-z0-9_.-]{3,30}",
        usuario
    ):
        raise ValueError(
            "Usuario doméstico inválido."
        )

    if not 12 <= len(contrasena_inicial) <= 128:
        raise ValueError(
            "La contraseña inicial debe tener "
            "entre 12 y 128 caracteres."
        )

    # Generar el hash antes de bloquear SQLite.
    contrasena_hash = hasher.hash(
        contrasena_inicial
    )

    try:

        with closing(conectar()) as conexion:

            conexion.execute(
                "PRAGMA foreign_keys = ON"
            )

            with conexion:

                conexion.execute(
                    "BEGIN IMMEDIATE"
                )

                # Verificar que el administrador
                # siga estando activo.
                administrador = conexion.execute("""
                    SELECT id_admin
                    FROM administradores_negocio
                    WHERE id_admin = ?
                      AND activo = 1
                """, (
                    id_admin,
                )).fetchone()

                if administrador is None:

                    raise ValueError(
                        "Administrador no autorizado."
                    )

                # ------------------------------
                # 1. CREAR CLIENTE
                # ------------------------------

                cursor = conexion.execute("""
                    INSERT INTO clientes (
                        nombre,
                        correo,
                        telefono,
                        activo
                    )
                    VALUES (?, ?, ?, 1)
                """, (
                    nombre_cliente,
                    correo,
                    telefono
                ))

                id_cliente = cursor.lastrowid

                # ------------------------------
                # 2. CREAR APARTAMENTO
                # ------------------------------

                cursor = conexion.execute("""
                    INSERT INTO apartamentos (
                        codigo,
                        nombre
                    )
                    VALUES (?, ?)
                """, (
                    codigo_apartamento,
                    nombre_apartamento
                ))

                id_apartamento = cursor.lastrowid

                # ------------------------------
                # 3. ASIGNAR APARTAMENTO
                # ------------------------------

                conexion.execute("""
                    INSERT INTO clientes_apartamentos (
                        id_cliente,
                        id_apartamento
                    )
                    VALUES (?, ?)
                """, (
                    id_cliente,
                    id_apartamento
                ))

                # ------------------------------
                # 4. CREAR HABITACIONES
                # ------------------------------

                habitaciones = {}

                for nombre in (
                    "Sala",
                    "Habitación",
                    "Entrada"
                ):

                    cursor = conexion.execute("""
                        INSERT INTO habitaciones (
                            id_apartamento,
                            nombre
                        )
                        VALUES (?, ?)
                    """, (
                        id_apartamento,
                        nombre
                    ))

                    habitaciones[nombre] = (
                        cursor.lastrowid
                    )

                # ------------------------------
                # 5. CREAR DISPOSITIVOS
                # ------------------------------

                for (
                    clave,
                    tipo,
                    habitacion,
                    estado
                ) in DISPOSITIVOS_INICIALES:

                    conexion.execute("""
                        INSERT INTO dispositivos (
                            id_apartamento,
                            id_habitacion,
                            clave,
                            tipo,
                            estado_json
                        )
                        VALUES (?, ?, ?, ?, ?)
                    """, (
                        id_apartamento,
                        habitaciones[habitacion],
                        clave,
                        tipo,
                        json.dumps(
                            estado,
                            ensure_ascii=False
                        )
                    ))

                # ------------------------------
                # 6. CREAR CUENTA DOMÉSTICA
                # ------------------------------

                cursor = conexion.execute("""
                    INSERT INTO cuentas (
                        id_apartamento,
                        usuario,
                        contrasena_hash,
                        activa
                    )
                    VALUES (?, ?, ?, 1)
                """, (
                    id_apartamento,
                    usuario,
                    contrasena_hash
                ))

                id_cuenta = cursor.lastrowid

                # ------------------------------
                # 7. AUDITORÍA
                # ------------------------------

                detalle = json.dumps({
                    "id_cliente": id_cliente,
                    "id_apartamento": id_apartamento,
                    "codigo": codigo_apartamento,
                    "usuario": usuario
                }, ensure_ascii=False)

                conexion.execute("""
                    INSERT INTO auditoria_administrativa (
                        id_admin,
                        accion,
                        entidad,
                        referencia_id,
                        detalle
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    id_admin,
                    "crear_cliente_apartamento",
                    "clientes",
                    id_cliente,
                    detalle
                ))

    except sqlite3.IntegrityError as error:

        # SQLite revierte toda la transacción.
        raise ValueError(
            "No se pudo completar el registro. "
            "Comprueba que el código del apartamento "
            "y el usuario no estén registrados."
        ) from error

    return {
        "id_cliente": id_cliente,
        "nombre_cliente": nombre_cliente,
        "id_apartamento": id_apartamento,
        "codigo_apartamento": codigo_apartamento,
        "nombre_apartamento": nombre_apartamento,
        "id_cuenta": id_cuenta,
        "usuario": usuario,
        "dispositivos_creados": len(
            DISPOSITIVOS_INICIALES
        )
    }
