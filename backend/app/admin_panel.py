
"""
Nido 2.0 - Fase 5.7.4.1
Estadísticas y edición administrativa.
"""

import json
import re

from contextlib import closing

from backend.app.db import conectar


class ClienteNoEncontrado(Exception):
    pass


# ==========================================
# ESTADÍSTICAS DEL NEGOCIO
# ==========================================

def obtener_resumen_negocio():

    with closing(conectar()) as conexion:

        total_clientes = conexion.execute("""
            SELECT COUNT(*) AS total
            FROM clientes
        """).fetchone()["total"]

        total_apartamentos = conexion.execute("""
            SELECT COUNT(*) AS total
            FROM clientes_apartamentos
        """).fetchone()["total"]

        cuentas = conexion.execute("""
            SELECT
                COUNT(*) AS total,

                COALESCE(
                    SUM(
                        CASE
                            WHEN cu.activa = 1 THEN 1
                            ELSE 0
                        END
                    ),
                    0
                ) AS activas

            FROM cuentas AS cu

            INNER JOIN clientes_apartamentos AS ca
                ON ca.id_apartamento = cu.id_apartamento
        """).fetchone()

        total_dispositivos = conexion.execute("""
            SELECT COUNT(*) AS total

            FROM dispositivos AS d

            INNER JOIN clientes_apartamentos AS ca
                ON ca.id_apartamento = d.id_apartamento
        """).fetchone()["total"]

    return {
        "total_clientes": total_clientes,
        "total_apartamentos": total_apartamentos,
        "cuentas_activas": cuentas["activas"],
        "cuentas_inactivas": (
            cuentas["total"] - cuentas["activas"]
        ),
        "total_dispositivos": total_dispositivos
    }


# ==========================================
# EDITAR CLIENTE Y APARTAMENTO
# ==========================================

def actualizar_cliente_apartamento(
    *,
    id_admin: int,
    id_cliente: int,
    id_apartamento: int,
    nombre_cliente: str,
    nombre_apartamento: str,
    correo: str | None,
    telefono: str | None
):

    nombre_cliente = nombre_cliente.strip()
    nombre_apartamento = nombre_apartamento.strip()

    correo = (
        correo.strip().lower()
        if correo
        else None
    ) or None

    telefono = (
        telefono.strip()
        if telefono
        else None
    ) or None

    # Validar los datos en el servidor.
    if not 2 <= len(nombre_cliente) <= 100:
        raise ValueError(
            "El nombre del cliente debe tener "
            "entre 2 y 100 caracteres."
        )

    if not 2 <= len(nombre_apartamento) <= 100:
        raise ValueError(
            "El nombre del apartamento debe tener "
            "entre 2 y 100 caracteres."
        )

    if correo:

        if (
            len(correo) > 120
            or not re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                correo
            )
        ):
            raise ValueError(
                "El correo electrónico no es válido."
            )

    if telefono and len(telefono) > 30:
        raise ValueError(
            "El teléfono es demasiado largo."
        )

    with closing(conectar()) as conexion:

        with conexion:

            conexion.execute(
                "BEGIN IMMEDIATE"
            )

            administrador = conexion.execute("""
                SELECT id_admin
                FROM administradores_negocio
                WHERE id_admin = ?
                  AND activo = 1
            """, (id_admin,)).fetchone()

            if administrador is None:
                raise PermissionError(
                    "Administrador no autorizado."
                )

            # Comprobar que el apartamento
            # pertenece al cliente indicado.
            actual = conexion.execute("""
                SELECT
                    cl.nombre AS nombre_cliente,
                    cl.correo,
                    cl.telefono,
                    ap.nombre AS nombre_apartamento

                FROM clientes AS cl

                INNER JOIN clientes_apartamentos AS ca
                    ON ca.id_cliente = cl.id_cliente

                INNER JOIN apartamentos AS ap
                    ON ap.id_apartamento = ca.id_apartamento

                WHERE cl.id_cliente = ?
                  AND ap.id_apartamento = ?
            """, (
                id_cliente,
                id_apartamento
            )).fetchone()

            if actual is None:
                raise ClienteNoEncontrado(
                    "No existe esa relación entre "
                    "cliente y apartamento."
                )

            cambios = []

            nuevos_valores = {
                "nombre_cliente": nombre_cliente,
                "correo": correo,
                "telefono": telefono,
                "nombre_apartamento": nombre_apartamento
            }

            for campo, nuevo in nuevos_valores.items():
                if actual[campo] != nuevo:
                    cambios.append(campo)

            if cambios:

                conexion.execute("""
                    UPDATE clientes
                    SET nombre = ?,
                        correo = ?,
                        telefono = ?
                    WHERE id_cliente = ?
                """, (
                    nombre_cliente,
                    correo,
                    telefono,
                    id_cliente
                ))

                conexion.execute("""
                    UPDATE apartamentos
                    SET nombre = ?
                    WHERE id_apartamento = ?
                """, (
                    nombre_apartamento,
                    id_apartamento
                ))

                # Registrar qué campos cambiaron,
                # sin duplicar datos personales.
                detalle = json.dumps({
                    "id_cliente": id_cliente,
                    "id_apartamento": id_apartamento,
                    "campos_modificados": cambios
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
                    "editar_cliente_apartamento",
                    "clientes",
                    id_cliente,
                    detalle
                ))

    return {
        "id_cliente": id_cliente,
        "id_apartamento": id_apartamento,
        "nombre_cliente": nombre_cliente,
        "nombre_apartamento": nombre_apartamento,
        "correo": correo,
        "telefono": telefono,
        "campos_modificados": cambios,
        "hubo_cambios": bool(cambios)
    }
