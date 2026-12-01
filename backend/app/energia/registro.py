
import json
import sqlite3

from backend.app.energia.perfiles import (
    PERFILES_ENERGETICOS,
    obtener_potencia_w
)


# =====================================================
# TIEMPO ACTUAL EN MILISEGUNDOS (UTC)
# =====================================================

AHORA_MS = """
(
    CAST(strftime('%s', 'now') AS INTEGER) * 1000
    + CAST(substr(strftime('%f', 'now'), 4, 3) AS INTEGER)
)
"""


# =====================================================
# CREAR VISTA DE POTENCIA ACTUAL
# =====================================================

def crear_vista_potencia(
    conexion: sqlite3.Connection
) -> None:

    luz_h = PERFILES_ENERGETICOS["luz_habitacion"]
    luz_s = PERFILES_ENERGETICOS["luz_sala"]
    ventilador = PERFILES_ENERGETICOS["ventilador"]
    velocidades = ventilador["velocidades"]
    aire = PERFILES_ENERGETICOS["aire_acondicionado"]
    puerta = PERFILES_ENERGETICOS["puerta_principal"]

    conexion.execute("""
        DROP VIEW IF EXISTS energia_potencia_actual
    """)

    conexion.execute(f"""
        CREATE VIEW energia_potencia_actual AS

        SELECT
            id_dispositivo,
            id_apartamento,
            id_habitacion,
            clave,

            CASE clave

                WHEN 'luz_habitacion' THEN
                    CASE json_type(estado_json, '$.encendido')
                        WHEN 'true' THEN {luz_h["encendido"]}
                        WHEN 'false' THEN {luz_h["apagado"]}
                    END

                WHEN 'luz_sala' THEN
                    CASE json_type(estado_json, '$.encendido')
                        WHEN 'true' THEN {luz_s["encendido"]}
                        WHEN 'false' THEN {luz_s["apagado"]}
                    END

                WHEN 'ventilador' THEN
                    CASE
                        WHEN json_type(
                            estado_json, '$.encendido'
                        ) = 'false'
                            THEN {ventilador["apagado"]}

                        WHEN json_type(
                            estado_json, '$.encendido'
                        ) = 'true'
                        AND json_type(
                            estado_json, '$.velocidad'
                        ) = 'integer'
                        THEN
                            CASE json_extract(
                                estado_json, '$.velocidad'
                            )
                                WHEN 1 THEN {velocidades[1]}
                                WHEN 2 THEN {velocidades[2]}
                                WHEN 3 THEN {velocidades[3]}
                            END
                    END

                WHEN 'aire_acondicionado' THEN
                    CASE
                        WHEN json_type(
                            estado_json, '$.encendido'
                        ) = 'false'
                            THEN {aire["apagado"]}

                        WHEN json_type(
                            estado_json, '$.encendido'
                        ) = 'true'
                        AND json_type(
                            estado_json, '$.temperatura'
                        ) IN ('integer', 'real')
                        AND json_extract(
                            estado_json, '$.temperatura'
                        ) BETWEEN 16 AND 30

                        THEN
                            CASE
                                WHEN json_extract(
                                    estado_json,
                                    '$.temperatura'
                                ) >= 26
                                    THEN {aire["potencia_baja"]}

                                WHEN json_extract(
                                    estado_json,
                                    '$.temperatura'
                                ) >= 22
                                    THEN {aire["potencia_media"]}

                                ELSE {aire["potencia_alta"]}
                            END
                    END

                WHEN 'puerta_principal' THEN
                    CASE
                        WHEN json_type(
                            estado_json, '$.abierta'
                        ) IN ('true', 'false')
                            THEN {puerta["reposo"]}
                    END

            END AS potencia_w

        FROM dispositivos

        WHERE clave IN (
            'luz_habitacion',
            'luz_sala',
            'ventilador',
            'aire_acondicionado',
            'puerta_principal'
        )
    """)


# =====================================================
# VALIDAR COINCIDENCIA CON LOS PERFILES DE PYTHON
# =====================================================

def validar_potencias(
    conexion: sqlite3.Connection
) -> int:

    filas = conexion.execute("""
        SELECT
            d.clave,
            d.estado_json,
            e.potencia_w

        FROM dispositivos AS d

        JOIN energia_potencia_actual AS e
          ON e.id_dispositivo = d.id_dispositivo
    """).fetchall()

    for clave, estado_json, potencia_sql in filas:

        estado = json.loads(estado_json)

        potencia_python = obtener_potencia_w(
            clave,
            estado
        )

        if potencia_sql != potencia_python:
            raise RuntimeError(
                f"Potencia incompatible en {clave}."
            )

    return len(filas)


# =====================================================
# INICIALIZAR INTERVALOS DE DISPOSITIVOS EXISTENTES
# =====================================================

def inicializar_intervalos(
    conexion: sqlite3.Connection
) -> int:

    resultado = conexion.execute(f"""
        INSERT INTO registro_energetico (
            id_dispositivo,
            inicio_ms,
            fin_ms,
            potencia_w,
            tipo
        )

        SELECT
            e.id_dispositivo,
            {AHORA_MS},
            NULL,
            e.potencia_w,
            'base'

        FROM energia_potencia_actual AS e

        WHERE NOT EXISTS (
            SELECT 1

            FROM registro_energetico AS r

            WHERE r.id_dispositivo = e.id_dispositivo
              AND r.fin_ms IS NULL
              AND r.tipo = 'base'
        )
    """)

    return resultado.rowcount


# =====================================================
# CREAR TRIGGERS ENERGÉTICOS
# =====================================================

def crear_triggers_energia(
    conexion: sqlite3.Connection
) -> None:

    puerta = PERFILES_ENERGETICOS["puerta_principal"]

    potencia_adicional = (
        puerta["movimiento"] - puerta["reposo"]
    )

    duracion_ms = int(
        puerta["duracion_movimiento_segundos"] * 1000
    )

    conexion.execute("""
        DROP TRIGGER IF EXISTS trg_energia_nuevo_dispositivo
    """)

    conexion.execute("""
        DROP TRIGGER IF EXISTS trg_energia_cambio_estado
    """)

    # -------------------------------------------------
    # TRIGGER 1: NUEVO DISPOSITIVO
    # -------------------------------------------------

    conexion.execute(f"""
        CREATE TRIGGER trg_energia_nuevo_dispositivo

        AFTER INSERT ON dispositivos

        BEGIN

            INSERT INTO registro_energetico (
                id_dispositivo,
                inicio_ms,
                fin_ms,
                potencia_w,
                tipo
            )

            SELECT
                NEW.id_dispositivo,
                {AHORA_MS},
                NULL,
                potencia_w,
                'base'

            FROM energia_potencia_actual

            WHERE id_dispositivo = NEW.id_dispositivo;

        END
    """)

    # -------------------------------------------------
    # TRIGGER 2: CAMBIO DE ESTADO
    # -------------------------------------------------

    conexion.execute(f"""
        CREATE TRIGGER trg_energia_cambio_estado

        AFTER UPDATE OF estado_json ON dispositivos

        WHEN NEW.estado_json IS NOT OLD.estado_json

        BEGIN

            -- Cerrar intervalo si cambia la potencia.

            UPDATE registro_energetico

            SET fin_ms = {AHORA_MS}

            WHERE id_dispositivo = NEW.id_dispositivo
              AND tipo = 'base'
              AND fin_ms IS NULL

              AND potencia_w IS NOT (
                  SELECT potencia_w

                  FROM energia_potencia_actual

                  WHERE id_dispositivo =
                      NEW.id_dispositivo
              );


            -- Abrir un intervalo si no existe uno activo.

            INSERT INTO registro_energetico (
                id_dispositivo,
                inicio_ms,
                fin_ms,
                potencia_w,
                tipo
            )

            SELECT
                NEW.id_dispositivo,
                {AHORA_MS},
                NULL,
                e.potencia_w,
                'base'

            FROM energia_potencia_actual AS e

            WHERE e.id_dispositivo = NEW.id_dispositivo

              AND NOT EXISTS (
                  SELECT 1

                  FROM registro_energetico AS r

                  WHERE r.id_dispositivo =
                      NEW.id_dispositivo
                    AND r.tipo = 'base'
                    AND r.fin_ms IS NULL
              );


            -- Si la puerta cambia de dirección antes
            -- de terminar, finalizar el movimiento previo.

            UPDATE registro_energetico

            SET fin_ms = {AHORA_MS}

            WHERE id_dispositivo = NEW.id_dispositivo
              AND tipo = 'movimiento'
              AND fin_ms > {AHORA_MS}
              AND NEW.clave = 'puerta_principal'

              AND json_extract(
                  OLD.estado_json, '$.abierta'
              ) IS NOT json_extract(
                  NEW.estado_json, '$.abierta'
              );


            -- Registrar apertura o cierre de la puerta.

            INSERT INTO registro_energetico (
                id_dispositivo,
                inicio_ms,
                fin_ms,
                potencia_w,
                tipo
            )

            SELECT
                NEW.id_dispositivo,
                {AHORA_MS},
                {AHORA_MS} + {duracion_ms},
                {potencia_adicional},
                'movimiento'

            WHERE NEW.clave = 'puerta_principal'

              AND json_extract(
                  OLD.estado_json, '$.abierta'
              ) IS NOT json_extract(
                  NEW.estado_json, '$.abierta'
              );

        END
    """)
