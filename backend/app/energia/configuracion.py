
import math
import sqlite3

from datetime import datetime

from backend.app.energia.calculos import (
    obtener_ahora_ms,
    ZONA_PERU
)

from backend.app.energia.servicios import (
    validar_apartamento
)


# =====================================================
# OBTENER MES ACTUAL
# =====================================================

def obtener_mes_actual() -> str:

    return datetime.now(
        ZONA_PERU
    ).strftime("%Y-%m")


# =====================================================
# OBTENER INICIO DEL REGISTRO ENERGÉTICO
# =====================================================

def obtener_inicio_registro(
    conexion: sqlite3.Connection,
    id_apartamento: int
) -> int | None:

    fila = conexion.execute("""
        SELECT MIN(r.inicio_ms)

        FROM registro_energetico AS r

        JOIN dispositivos AS d
          ON d.id_dispositivo = r.id_dispositivo

        WHERE d.id_apartamento = ?
          AND r.tipo = 'base'
    """, (id_apartamento,)).fetchone()

    return fila[0]


# =====================================================
# CONSULTAR TARIFA ELÉCTRICA VIGENTE
# =====================================================

def obtener_tarifa(
    conexion: sqlite3.Connection,
    id_apartamento: int,
    ahora_ms: int | None = None
) -> dict:

    validar_apartamento(conexion, id_apartamento)

    if ahora_ms is None:
        ahora_ms = obtener_ahora_ms()

    fila = conexion.execute("""
        SELECT
            id_tarifa,
            precio_kwh,
            vigente_desde_ms

        FROM tarifa_electrica

        WHERE id_apartamento = ?
          AND vigente_desde_ms <= ?

        ORDER BY vigente_desde_ms DESC

        LIMIT 1
    """, (
        id_apartamento,
        ahora_ms
    )).fetchone()

    if fila is None:

        return {
            "configurada": False,
            "precio_kwh": None,
            "moneda": "PEN",
            "vigente_desde_ms": None
        }

    return {
        "configurada": True,
        "id_tarifa": fila[0],
        "precio_kwh": fila[1],
        "moneda": "PEN",
        "vigente_desde_ms": fila[2]
    }


# =====================================================
# REGISTRAR NUEVA TARIFA
# =====================================================

def guardar_tarifa(
    conexion: sqlite3.Connection,
    id_apartamento: int,
    precio_kwh: float,
    aplicar_desde_inicio: bool = False
) -> dict:

    validar_apartamento(conexion, id_apartamento)

    if (
        not math.isfinite(precio_kwh)
        or precio_kwh <= 0
    ):
        raise ValueError("Tarifa eléctrica inválida.")

    ahora_ms = obtener_ahora_ms()

    anterior = obtener_tarifa(
        conexion,
        id_apartamento,
        ahora_ms
    )

    cantidad = conexion.execute("""
        SELECT COUNT(*)
        FROM tarifa_electrica
        WHERE id_apartamento = ?
    """, (id_apartamento,)).fetchone()[0]

    # Solo la primera tarifa puede aplicarse
    # al consumo registrado anteriormente.

    if aplicar_desde_inicio and cantidad > 0:

        raise ValueError(
            "Solo la primera tarifa puede aplicarse "
            "desde el inicio del registro."
        )

    if anterior["precio_kwh"] == precio_kwh:

        return anterior

    vigencia = ahora_ms

    if aplicar_desde_inicio:

        inicio = obtener_inicio_registro(
            conexion,
            id_apartamento
        )

        if inicio is not None:
            vigencia = inicio

    ultima = conexion.execute("""
        SELECT MAX(vigente_desde_ms)
        FROM tarifa_electrica
        WHERE id_apartamento = ?
    """, (id_apartamento,)).fetchone()[0]

    if ultima is not None and vigencia <= ultima:

        raise ValueError(
            "La nueva vigencia debe ser posterior "
            "a la última tarifa registrada."
        )

    conexion.execute("""
        INSERT INTO tarifa_electrica (
            id_apartamento,
            precio_kwh,
            vigente_desde_ms
        )

        VALUES (?, ?, ?)
    """, (
        id_apartamento,
        precio_kwh,
        vigencia
    ))

    return obtener_tarifa(
        conexion,
        id_apartamento,
        ahora_ms
    )


# =====================================================
# CONSULTAR PRESUPUESTO DEL MES
# =====================================================

def obtener_presupuesto(
    conexion: sqlite3.Connection,
    id_apartamento: int,
    periodo: str | None = None
) -> dict:

    validar_apartamento(conexion, id_apartamento)

    if periodo is None:
        periodo = obtener_mes_actual()

    fila = conexion.execute("""
        SELECT limite_soles

        FROM presupuesto_energia

        WHERE id_apartamento = ?
          AND periodo = ?
    """, (
        id_apartamento,
        periodo
    )).fetchone()

    return {
        "periodo": periodo,
        "configurado": fila is not None,
        "limite_soles": fila[0]
            if fila is not None
            else None
    }


# =====================================================
# GUARDAR PRESUPUESTO DEL MES ACTUAL
# =====================================================

def guardar_presupuesto(
    conexion: sqlite3.Connection,
    id_apartamento: int,
    limite_soles: float
) -> dict:

    validar_apartamento(conexion, id_apartamento)

    if (
        not math.isfinite(limite_soles)
        or limite_soles <= 0
    ):
        raise ValueError("Presupuesto inválido.")

    periodo = obtener_mes_actual()

    conexion.execute("""
        INSERT INTO presupuesto_energia (
            id_apartamento,
            periodo,
            limite_soles
        )

        VALUES (?, ?, ?)

        ON CONFLICT(id_apartamento, periodo)

        DO UPDATE SET
            limite_soles = excluded.limite_soles

    """, (
        id_apartamento,
        periodo,
        limite_soles
    ))

    return obtener_presupuesto(
        conexion,
        id_apartamento,
        periodo
    )
