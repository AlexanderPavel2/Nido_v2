"""Memoria temporal de aclaraciones por apartamento y sesión para Nido 2.0.

No guarda estados de dispositivos ni ejecuta órdenes. Las solicitudes pendientes
caducan a los cinco minutos y se aíslan mediante (id_apartamento, sesion_id).
"""

import re
import time
from contextlib import closing

from backend.app.db import conectar
from backend.app.ia import normalizar

CADUCIDAD_SEGUNDOS = 300


def inicializar_memoria() -> None:
    with closing(conectar()) as conexion:
        with conexion:
            conexion.execute("""
                CREATE TABLE IF NOT EXISTS solicitudes_pendientes (
                    id_apartamento INTEGER NOT NULL,
                    sesion_id TEXT NOT NULL,
                    accion TEXT NOT NULL CHECK (accion IN ('encender', 'apagar')),
                    mensaje_original TEXT NOT NULL,
                    creado_en INTEGER NOT NULL,
                    PRIMARY KEY (id_apartamento, sesion_id),
                    FOREIGN KEY (id_apartamento)
                        REFERENCES apartamentos(id_apartamento) ON DELETE CASCADE
                )
            """)


def guardar_pendiente(
    id_apartamento: int, sesion_id: str, accion: str, mensaje: str
) -> None:
    if accion not in {"encender", "apagar"}:
        raise ValueError("Acción pendiente inválida.")
    with closing(conectar()) as conexion:
        with conexion:
            conexion.execute("""
                INSERT INTO solicitudes_pendientes
                    (id_apartamento, sesion_id, accion, mensaje_original, creado_en)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id_apartamento, sesion_id) DO UPDATE SET
                    accion = excluded.accion,
                    mensaje_original = excluded.mensaje_original,
                    creado_en = excluded.creado_en
            """, (id_apartamento, sesion_id, accion, mensaje, int(time.time())))


def obtener_pendiente(id_apartamento: int, sesion_id: str) -> dict | None:
    with closing(conectar()) as conexion:
        with conexion:
            fila = conexion.execute("""
                SELECT accion, mensaje_original, creado_en
                FROM solicitudes_pendientes
                WHERE id_apartamento = ? AND sesion_id = ?
            """, (id_apartamento, sesion_id)).fetchone()
            if fila is None:
                return None
            if int(time.time()) - fila["creado_en"] > CADUCIDAD_SEGUNDOS:
                conexion.execute("""
                    DELETE FROM solicitudes_pendientes
                    WHERE id_apartamento = ? AND sesion_id = ?
                """, (id_apartamento, sesion_id))
                return None
            return {"accion": fila["accion"], "mensaje_original": fila["mensaje_original"]}


def consumir_pendiente(id_apartamento: int, sesion_id: str) -> dict | None:
    """Extrae una petición una sola vez, incluso ante peticiones simultáneas."""
    with closing(conectar()) as conexion:
        with conexion:
            conexion.execute("BEGIN IMMEDIATE")
            fila = conexion.execute("""
                SELECT accion, mensaje_original, creado_en
                FROM solicitudes_pendientes
                WHERE id_apartamento = ? AND sesion_id = ?
            """, (id_apartamento, sesion_id)).fetchone()
            if fila is None:
                return None
            conexion.execute("""
                DELETE FROM solicitudes_pendientes
                WHERE id_apartamento = ? AND sesion_id = ?
            """, (id_apartamento, sesion_id))
            if int(time.time()) - fila["creado_en"] > CADUCIDAD_SEGUNDOS:
                return None
            return {"accion": fila["accion"], "mensaje_original": fila["mensaje_original"]}


def eliminar_pendiente(id_apartamento: int, sesion_id: str) -> None:
    with closing(conectar()) as conexion:
        with conexion:
            conexion.execute("""
                DELETE FROM solicitudes_pendientes
                WHERE id_apartamento = ? AND sesion_id = ?
            """, (id_apartamento, sesion_id))


def accion_luz_sin_ubicacion(mensaje: str) -> str | None:
    """Solo acepta una solicitud de luz breve y sin lugar identificado."""
    texto = normalizar(mensaje).rstrip(".?! ").strip()
    patron = (
        r"^(?:por favor\s+)?(?:puedes\s+|podrias\s+)?"
        r"(enciende|prende|activa|apaga|desactiva)\s+"
        r"(?:la\s+|las\s+)?(?:luz|luces)(?:\s+por favor)?$"
    )
    coincidencia = re.fullmatch(patron, texto)
    if coincidencia is None:
        return None
    return "apagar" if coincidencia.group(1) in {"apaga", "desactiva"} else "encender"


def ubicacion_luz(mensaje: str) -> str | None:
    """Reconoce solo respuestas que identifican una de las dos luces."""
    texto = normalizar(mensaje).strip(" .!?,")
    texto = re.sub(r",?\s*por favor$", "", texto).strip()
    patron = (
        r"^(?:la\s+)?(?:(?:de|en)\s+)?(?:la\s+)?"
        r"(?:luz\s+(?:de\s+la\s+)?)?"
        r"(sala|habitacion|dormitorio|cuarto)$"
    )
    coincidencia = re.fullmatch(patron, texto)
    if coincidencia is None:
        return None
    return "luz_sala" if coincidencia.group(1) == "sala" else "luz_habitacion"


def es_cancelacion(mensaje: str) -> bool:
    return normalizar(mensaje).strip(" .!?") in {
        "cancela", "cancelar", "olvidalo", "anula", "dejalo", "no", "ya no"
    }


def parece_nueva_orden(mensaje: str) -> bool:
    return bool(re.search(
        r"\b(?:enciende|prende|activa|apaga|desactiva|abre|cierra|"
        r"sube|suba|aumenta|baja|baje|disminuye|reduce|pon|"
        r"establece|ajusta|configura)\b", normalizar(mensaje)
    ))
