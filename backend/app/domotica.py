
"""
Motor domótico de Nido 2.0.

- No depende de Ollama.
- No depende de la interfaz web.
- Cada dispositivo pertenece a un apartamento.
- SQLite almacena los estados reales.
"""

import json
import math

from copy import deepcopy
from contextlib import closing

from backend.app.db import (
    conectar,
    obtener_dispositivos
)


# ==========================================
# ACCIONES PERMITIDAS POR TIPO
# ==========================================

ACCIONES_POR_TIPO = {
    "luz": {
        "encender",
        "apagar"
    },

    "aire_acondicionado": {
        "encender",
        "apagar",
        "establecer",
        "aumentar",
        "disminuir"
    },

    "ventilador": {
        "encender",
        "apagar",
        "aumentar",
        "disminuir"
    },

    "puerta": {
        "abrir",
        "cerrar"
    }
}


# ==========================================
# CALCULAR EL NUEVO ESTADO
# ==========================================

def calcular_nuevo_estado(
    tipo: str,
    accion: str,
    valor: float | None,
    estado_anterior: dict
) -> dict:

    # 1. Validar tipo y acción
    if tipo not in ACCIONES_POR_TIPO:
        raise ValueError(
            "Tipo de dispositivo no reconocido."
        )

    if accion not in ACCIONES_POR_TIPO[tipo]:
        raise ValueError(
            "Acción incompatible con el dispositivo."
        )

    if not isinstance(estado_anterior, dict):
        raise ValueError(
            "Estado guardado inválido."
        )

    # 2. Validar números
    if valor is not None:

        if (
            type(valor) not in (int, float)
            or not math.isfinite(valor)
        ):
            raise ValueError(
                "El valor debe ser un número finito."
            )

    # 3. Las acciones simples no admiten números
    if accion in {
        "encender",
        "apagar",
        "abrir",
        "cerrar"
    } and valor is not None:

        raise ValueError(
            "Esta acción no admite valor numérico."
        )

    # 4. Validar valores para ajustes
    if accion in {
        "establecer",
        "aumentar",
        "disminuir"
    }:

        if accion == "establecer" and valor is None:
            raise ValueError(
                "Debes indicar la temperatura de destino."
            )

        if valor is not None and valor <= 0:
            raise ValueError(
                "El valor debe ser positivo."
            )

    # Copiar el estado para no modificar el original
    nuevo = deepcopy(estado_anterior)

    # ======================================
    # LUCES
    # ======================================

    if tipo == "luz":

        nuevo["encendido"] = (
            accion == "encender"
        )

    # ======================================
    # PUERTA VIRTUAL
    # ======================================

    elif tipo == "puerta":

        nuevo["abierta"] = (
            accion == "abrir"
        )

    # ======================================
    # AIRE ACONDICIONADO
    # ======================================

    elif tipo == "aire_acondicionado":

        if accion in {"encender", "apagar"}:

            nuevo["encendido"] = (
                accion == "encender"
            )

        else:

            if not nuevo["encendido"]:
                raise ValueError(
                    "Enciende primero el aire acondicionado."
                )

            # Establecer una temperatura exacta
            if accion == "establecer":

                temperatura = valor

            # Aumentar o disminuir una cantidad
            else:

                diferencia = (
                    1 if valor is None else valor
                )

                if accion == "aumentar":

                    temperatura = (
                        nuevo["temperatura"]
                        + diferencia
                    )

                else:

                    temperatura = (
                        nuevo["temperatura"]
                        - diferencia
                    )

            # Límites permitidos
            if not 16 <= temperatura <= 30:
                raise ValueError(
                    "La temperatura debe estar entre 16 y 30 °C."
                )

            # Evitar mostrar 28.0 cuando es 28
            nuevo["temperatura"] = (
                int(temperatura)
                if float(temperatura).is_integer()
                else temperatura
            )

    # ======================================
    # VENTILADOR
    # ======================================

    elif tipo == "ventilador":

        if accion == "encender":

            nuevo["encendido"] = True

            nuevo["velocidad"] = max(
                1,
                nuevo["velocidad"]
            )

        elif accion == "apagar":

            nuevo["encendido"] = False
            nuevo["velocidad"] = 0

        else:

            if not nuevo["encendido"]:
                raise ValueError(
                    "Enciende primero el ventilador."
                )

            cantidad = (
                1 if valor is None else valor
            )

            if not float(cantidad).is_integer():
                raise ValueError(
                    "La velocidad debe cambiar "
                    "en números enteros."
                )

            diferencia = int(cantidad)

            if accion == "aumentar":

                velocidad = (
                    nuevo["velocidad"]
                    + diferencia
                )

            else:

                velocidad = (
                    nuevo["velocidad"]
                    - diferencia
                )

            if not 0 <= velocidad <= 3:
                raise ValueError(
                    "La velocidad debe estar entre 0 y 3."
                )

            nuevo["velocidad"] = velocidad

            nuevo["encendido"] = (
                velocidad > 0
            )

    return nuevo


# ==========================================
# EJECUTAR ACCIÓN EN SQLITE
# ==========================================

def ejecutar_accion(
    id_apartamento: int,
    clave: str,
    accion: str,
    valor: float | None = None,
    *,
    estado_esperado: dict | None = None
) -> dict:

    # 1. Validar identificadores
    if (
        type(id_apartamento) is not int
        or id_apartamento < 1
    ):
        raise ValueError(
            "Apartamento no válido."
        )

    if not isinstance(clave, str) or not clave:
        raise ValueError(
            "Dispositivo no válido."
        )

    # 2. Abrir conexión
    with closing(conectar()) as conexion:

        with conexion:

            # Bloquear escrituras concurrentes
            conexion.execute(
                "BEGIN IMMEDIATE"
            )

            # 3. Consultar dispositivo del apartamento
            fila = conexion.execute("""
                SELECT
                    tipo,
                    estado_json
                FROM dispositivos
                WHERE id_apartamento = ?
                  AND clave = ?
            """, (
                id_apartamento,
                clave
            )).fetchone()

            if fila is None:
                raise ValueError(
                    "El dispositivo no pertenece "
                    "a este apartamento."
                )

            # 4. Recuperar estado actual
            anterior = json.loads(
                fila["estado_json"]
            )

            # Revalidar recomendaciones dentro de la misma transacción.
            if estado_esperado is not None and anterior != estado_esperado:
                raise ValueError("El dispositivo cambió. Solicita una recomendación nueva.")

            # 5. Calcular el estado nuevo
            nuevo = calcular_nuevo_estado(
                fila["tipo"],
                accion,
                valor,
                anterior
            )

            resultado = (
                "sin_cambios"
                if anterior == nuevo
                else "ejecutado"
            )

            # 6. Actualizar dispositivo
            cursor = conexion.execute("""
                UPDATE dispositivos
                SET estado_json = ?
                WHERE id_apartamento = ?
                  AND clave = ?
            """, (
                json.dumps(
                    nuevo,
                    ensure_ascii=False
                ),
                id_apartamento,
                clave
            ))

            if cursor.rowcount != 1:
                raise RuntimeError(
                    "No se pudo guardar el estado "
                    "del dispositivo."
                )

            # 7. Registrar historial
            cursor = conexion.execute("""
                INSERT INTO historial_acciones (
                    id_apartamento,
                    clave,
                    accion,
                    valor,
                    estado_anterior_json,
                    estado_nuevo_json,
                    resultado
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                id_apartamento,
                clave,
                accion,
                valor,
                json.dumps(
                    anterior,
                    ensure_ascii=False
                ),
                json.dumps(
                    nuevo,
                    ensure_ascii=False
                ),
                resultado
            ))

            id_historial = cursor.lastrowid

    # Se devuelve únicamente después del commit.
    return {
        "id_apartamento": id_apartamento,
        "id_historial": id_historial,
        "dispositivo": clave,
        "accion": accion,
        "valor": valor,
        "resultado": resultado,
        "estado_anterior": anterior,
        "estado_nuevo": nuevo
    }


# ==========================================
# CONSULTAR DISPOSITIVOS DEL APARTAMENTO
# ==========================================

def consultar_estados(
    id_apartamento: int
) -> list[dict]:

    if (
        type(id_apartamento) is not int
        or id_apartamento < 1
    ):
        raise ValueError(
            "Apartamento no válido."
        )

    return obtener_dispositivos(
        id_apartamento
    )


# ==========================================
# CONSULTAR HISTORIAL DEL APARTAMENTO
# ==========================================

def consultar_historial(
    id_apartamento: int,
    limite: int = 20
) -> list[dict]:

    if (
        type(id_apartamento) is not int
        or id_apartamento < 1
    ):
        raise ValueError(
            "Apartamento no válido."
        )

    if (
        type(limite) is not int
        or not 1 <= limite <= 100
    ):
        raise ValueError(
            "El límite debe estar entre 1 y 100."
        )

    with closing(conectar()) as conexion:

        filas = conexion.execute("""
            SELECT
                id_historial,
                clave,
                accion,
                valor,
                resultado,
                estado_anterior_json,
                estado_nuevo_json,
                fecha_hora

            FROM historial_acciones

            WHERE id_apartamento = ?

            ORDER BY id_historial DESC

            LIMIT ?
        """, (
            id_apartamento,
            limite
        )).fetchall()

    return [
        {
            "id_historial": fila["id_historial"],
            "dispositivo": fila["clave"],
            "accion": fila["accion"],
            "valor": fila["valor"],
            "resultado": fila["resultado"],
            "estado_anterior": json.loads(
                fila["estado_anterior_json"]
            ),
            "estado_nuevo": json.loads(
                fila["estado_nuevo_json"]
            ),
            "fecha_hora": fila["fecha_hora"]
        }
        for fila in filas
    ]
