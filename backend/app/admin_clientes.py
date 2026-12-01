
"""
Nido 2.0 - Fase 5.7.3

Administración de cuentas domésticas:
- Listar y buscar clientes.
- Consultar apartamentos.
- Activar y desactivar cuentas.
- Restablecer contraseñas.
- Registrar auditoría administrativa.
"""

import json

from contextlib import closing

from argon2 import PasswordHasher

from backend.app.db import conectar


hasher = PasswordHasher()


# ==========================================
# EXCEPCIONES
# ==========================================

class CuentaNoEncontrada(Exception):
    pass


# ==========================================
# VERIFICAR ADMINISTRADOR
# ==========================================

def _verificar_admin(conexion, id_admin):

    fila = conexion.execute("""
        SELECT id_admin
        FROM administradores_negocio
        WHERE id_admin = ?
          AND activo = 1
    """, (id_admin,)).fetchone()

    if fila is None:
        raise PermissionError(
            "La cuenta administrativa no está activa."
        )


# ==========================================
# OBTENER CUENTA DE UN CLIENTE
# ==========================================

def _buscar_cuenta(conexion, id_cuenta):

    return conexion.execute("""
        SELECT
            cu.id_cuenta,
            cu.id_apartamento,
            cu.usuario,
            cu.activa,
            cl.id_cliente,
            cl.nombre AS nombre_cliente,
            ap.codigo AS codigo_apartamento
        FROM cuentas AS cu

        INNER JOIN clientes_apartamentos AS ca
            ON ca.id_apartamento = cu.id_apartamento

        INNER JOIN clientes AS cl
            ON cl.id_cliente = ca.id_cliente

        INNER JOIN apartamentos AS ap
            ON ap.id_apartamento = cu.id_apartamento

        WHERE cu.id_cuenta = ?
    """, (id_cuenta,)).fetchone()


# ==========================================
# GUARDAR AUDITORÍA
# ==========================================

def _registrar_auditoria(
    conexion,
    id_admin,
    accion,
    id_cuenta,
    detalle
):

    conexion.execute("""
        INSERT INTO auditoria_administrativa (
            id_admin,
            accion,
            entidad,
            referencia_id,
            detalle
        )
        VALUES (?, ?, 'cuentas', ?, ?)
    """, (
        id_admin,
        accion,
        id_cuenta,
        json.dumps(
            detalle,
            ensure_ascii=False
        )
    ))


# ==========================================
# LISTAR CLIENTES Y APARTAMENTOS
# FASE 5.8.6.3.1 - PAGINACIÓN
# ==========================================

def listar_clientes_admin(
    buscar="",
    estado="todos",
    limite=100,
    pagina=1
):

    # ======================================
    # VALIDAR FILTROS
    # ======================================

    if estado not in {
        "todos",
        "activos",
        "inactivos"
    }:

        raise ValueError(
            "Filtro de estado no válido."
        )

    buscar = buscar.strip()

    if len(buscar) > 100:

        raise ValueError(
            "La búsqueda no puede exceder "
            "los 100 caracteres."
        )


    # ======================================
    # VALIDAR PAGINACIÓN
    # ======================================

    limite = max(
        1,
        min(int(limite), 100)
    )

    pagina = max(
        1,
        int(pagina)
    )


    # ======================================
    # PREPARAR FILTROS
    # ======================================

    condiciones = ["1 = 1"]

    parametros = []

    if buscar:

        condiciones.append("""
            (
                cl.nombre LIKE ?
                OR ap.codigo LIKE ?
                OR ap.nombre LIKE ?
                OR cu.usuario LIKE ?
                OR cl.correo LIKE ?
            )
        """)

        patron = f"%{buscar}%"

        parametros.extend(
            [patron] * 5
        )

    if estado == "activos":

        condiciones.append(
            "cu.activa = 1"
        )

    elif estado == "inactivos":

        condiciones.append(
            "cu.activa = 0"
        )

    where_sql = " AND ".join(
        condiciones
    )


    # ======================================
    # ORIGEN DE LOS DATOS
    # ======================================

    origen_sql = f"""

        FROM clientes AS cl

        LEFT JOIN clientes_apartamentos AS ca
            ON ca.id_cliente = cl.id_cliente

        LEFT JOIN apartamentos AS ap
            ON ap.id_apartamento = ca.id_apartamento

        LEFT JOIN cuentas AS cu
            ON cu.id_apartamento = ap.id_apartamento

        WHERE {where_sql}

    """


    # ======================================
    # CONSULTA PAGINADA
    # ======================================

    consulta = f"""

        SELECT
            cl.id_cliente,
            cl.nombre AS nombre_cliente,
            cl.correo,
            cl.telefono,
            cl.activo AS cliente_activo,

            ap.id_apartamento,
            ap.codigo AS codigo_apartamento,
            ap.nombre AS nombre_apartamento,

            cu.id_cuenta,
            cu.usuario,
            cu.activa AS cuenta_activa

        {origen_sql}

        ORDER BY
            cl.id_cliente DESC,
            ap.id_apartamento DESC,
            cu.id_cuenta DESC

        LIMIT ? OFFSET ?

    """


    # ======================================
    # EJECUTAR CONSULTAS
    # ======================================

    with closing(conectar()) as conexion:

        with conexion:

            conexion.execute("BEGIN")

            # Contar todos los resultados
            # que coinciden con los filtros.

            total = conexion.execute(
                f"SELECT COUNT(*) {origen_sql}",
                parametros
            ).fetchone()[0]


            # Calcular cantidad de páginas.

            total_paginas = (
                total + limite - 1
            ) // limite


            # Evitar solicitar páginas inexistentes.

            pagina = min(
                pagina,
                max(1, total_paginas)
            )


            # Calcular registros que se omiten.

            desplazamiento = (
                pagina - 1
            ) * limite


            # Obtener únicamente la página solicitada.

            filas = conexion.execute(
                consulta,
                [
                    *parametros,
                    limite,
                    desplazamiento
                ]
            ).fetchall()


    # ======================================
    # PREPARAR RESULTADOS
    # ======================================

    clientes = []

    for fila in filas:

        clientes.append({

            "id_cliente": fila["id_cliente"],

            "nombre_cliente": fila["nombre_cliente"],

            "correo": fila["correo"],

            "telefono": fila["telefono"],

            "cliente_activo": bool(
                fila["cliente_activo"]
            ),

            "id_apartamento": fila["id_apartamento"],

            "codigo_apartamento": fila[
                "codigo_apartamento"
            ],

            "nombre_apartamento": fila[
                "nombre_apartamento"
            ],

            "id_cuenta": fila["id_cuenta"],

            "usuario": fila["usuario"],

            "cuenta_activa": (

                None

                if fila["cuenta_activa"] is None

                else bool(fila["cuenta_activa"])

            )

        })


    # ======================================
    # RESPUESTA CON PAGINACIÓN
    # ======================================

    return {

        "total_resultados": total,

        "total_mostrado": len(clientes),

        "pagina": pagina,

        "limite": limite,

        "total_paginas": total_paginas,

        "clientes": clientes

    }

# ==========================================
# ACTIVAR O DESACTIVAR UNA CUENTA
# ==========================================

def cambiar_estado_cuenta_admin(
    id_admin,
    id_cuenta,
    activa
):

    if type(activa) is not bool:
        raise ValueError(
            "El nuevo estado debe ser verdadero "
            "o falso."
        )

    with closing(conectar()) as conexion:

        with conexion:

            conexion.execute(
                "BEGIN IMMEDIATE"
            )

            _verificar_admin(
                conexion,
                id_admin
            )

            cuenta = _buscar_cuenta(
                conexion,
                id_cuenta
            )

            if cuenta is None:

                raise CuentaNoEncontrada(
                    "No existe una cuenta doméstica "
                    "asociada a un cliente registrado "
                    "con ese identificador."
                )

            estado_anterior = bool(
                cuenta["activa"]
            )

            hubo_cambio = (
                estado_anterior != activa
            )

            if hubo_cambio:

                conexion.execute("""
                    UPDATE cuentas
                    SET activa = ?
                    WHERE id_cuenta = ?
                """, (
                    int(activa),
                    id_cuenta
                ))

                _registrar_auditoria(
                    conexion,
                    id_admin,
                    "cambiar_estado_cuenta",
                    id_cuenta,
                    {
                        "id_apartamento": cuenta[
                            "id_apartamento"
                        ],
                        "usuario": cuenta["usuario"],
                        "activa_anterior": estado_anterior,
                        "activa_nueva": activa
                    }
                )

    return {
        "id_cuenta": id_cuenta,
        "usuario": cuenta["usuario"],
        "activa": activa,
        "hubo_cambio": hubo_cambio
    }


# ==========================================
# RESTABLECER CONTRASEÑA DOMÉSTICA
# ==========================================

def restablecer_contrasena_cuenta_admin(
    id_admin,
    id_cuenta,
    nueva_contrasena
):

    if (
        not isinstance(nueva_contrasena, str)
        or not 12 <= len(nueva_contrasena) <= 128
        or not nueva_contrasena.strip()
    ):

        raise ValueError(
            "La contraseña debe contener entre "
            "12 y 128 caracteres."
        )

    # El hash se calcula antes de bloquear SQLite.
    nuevo_hash = hasher.hash(
        nueva_contrasena
    )

    with closing(conectar()) as conexion:

        with conexion:

            conexion.execute(
                "BEGIN IMMEDIATE"
            )

            _verificar_admin(
                conexion,
                id_admin
            )

            cuenta = _buscar_cuenta(
                conexion,
                id_cuenta
            )

            if cuenta is None:

                raise CuentaNoEncontrada(
                    "La cuenta doméstica no existe "
                    "o no pertenece a un cliente "
                    "registrado."
                )

            conexion.execute("""
                UPDATE cuentas
                SET contrasena_hash = ?
                WHERE id_cuenta = ?
            """, (
                nuevo_hash,
                id_cuenta
            ))

            # Nunca guardar la contraseña
            # ni el hash en la auditoría.
            _registrar_auditoria(
                conexion,
                id_admin,
                "restablecer_contrasena",
                id_cuenta,
                {
                    "id_apartamento": cuenta[
                        "id_apartamento"
                    ],
                    "usuario": cuenta["usuario"],
                    "resultado": "actualizada"
                }
            )

    return {
        "id_cuenta": id_cuenta,
        "usuario": cuenta["usuario"],
        "estado": "contrasena_actualizada"
    }
