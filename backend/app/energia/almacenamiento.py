
import json
import sqlite3

from backend.app.energia.perfiles import (
    PERFILES_ENERGETICOS
)


# =====================================================
# CREAR TABLAS DEL MÓDULO ENERGÉTICO
# =====================================================

def crear_tablas_energia(
    conexion: sqlite3.Connection
) -> None:

    # -------------------------------------------------
    # 1. PERFILES ENERGÉTICOS
    # -------------------------------------------------

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS perfil_energetico (

            dispositivo TEXT PRIMARY KEY NOT NULL,

            perfil_json TEXT NOT NULL
        )
    """)

    # -------------------------------------------------
    # 2. REGISTRO ENERGÉTICO
    # -------------------------------------------------

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS registro_energetico (

            id_registro INTEGER PRIMARY KEY AUTOINCREMENT,

            id_dispositivo INTEGER NOT NULL,

            inicio_ms INTEGER NOT NULL
                CHECK (inicio_ms >= 0),

            fin_ms INTEGER,

            potencia_w REAL NOT NULL
                CHECK (potencia_w >= 0),

            tipo TEXT NOT NULL DEFAULT 'base'
                CHECK (tipo IN ('base', 'movimiento')),

            CHECK (
                fin_ms IS NULL
                OR fin_ms >= inicio_ms
            ),

            CHECK (
                tipo = 'base'
                OR fin_ms IS NOT NULL
            ),

            FOREIGN KEY (id_dispositivo)
                REFERENCES dispositivos(
                    id_dispositivo
                )
                ON DELETE RESTRICT
        )
    """)

    # -------------------------------------------------
    # 3. TARIFAS ELÉCTRICAS
    # -------------------------------------------------

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS tarifa_electrica (

            id_tarifa INTEGER PRIMARY KEY AUTOINCREMENT,

            id_apartamento INTEGER NOT NULL,

            precio_kwh REAL NOT NULL
                CHECK (precio_kwh > 0),

            vigente_desde_ms INTEGER NOT NULL
                CHECK (vigente_desde_ms >= 0),

            UNIQUE (
                id_apartamento,
                vigente_desde_ms
            ),

            FOREIGN KEY (id_apartamento)
                REFERENCES apartamentos(id_apartamento)
                ON DELETE RESTRICT
        )
    """)

    # -------------------------------------------------
    # 4. PRESUPUESTO ENERGÉTICO
    # -------------------------------------------------

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS presupuesto_energia (

            id_apartamento INTEGER NOT NULL,

            periodo TEXT NOT NULL
                CHECK (
                    periodo GLOB
                    '[0-9][0-9][0-9][0-9]-[0-9][0-9]'
                    AND substr(periodo, 6, 2)
                        BETWEEN '01' AND '12'
                ),

            limite_soles REAL NOT NULL
                CHECK (limite_soles > 0),

            PRIMARY KEY (
                id_apartamento,
                periodo
            ),

            FOREIGN KEY (id_apartamento)
                REFERENCES apartamentos(id_apartamento)
                ON DELETE RESTRICT
        )
    """)

    # -------------------------------------------------
    # 5. ÍNDICES PARA OPTIMIZAR CONSULTAS
    # -------------------------------------------------

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
            idx_energia_dispositivo_fecha

        ON registro_energetico (
            id_dispositivo,
            inicio_ms,
            fin_ms
        )
    """)

    # Impedir más de un intervalo base abierto
    # simultáneamente para el mismo dispositivo.

    conexion.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
            idx_energia_intervalo_abierto

        ON registro_energetico (
            id_dispositivo
        )

        WHERE fin_ms IS NULL
          AND tipo = 'base'
    """)

    # -------------------------------------------------
    # 6. REGISTRAR PERFILES ENERGÉTICOS INICIALES
    # -------------------------------------------------

    for dispositivo, perfil in PERFILES_ENERGETICOS.items():

        conexion.execute("""
            INSERT INTO perfil_energetico (
                dispositivo,
                perfil_json
            )
            VALUES (?, ?)

            ON CONFLICT(dispositivo) DO NOTHING
        """, (
            dispositivo,
            json.dumps(
                perfil,
                ensure_ascii=False
            )
        ))



# =====================================================
# VERIFICAR COMPATIBILIDAD DE LA BASE DE DATOS
# =====================================================

def verificar_esquema_energia(
    conexion: sqlite3.Connection
) -> None:

    columnas_requeridas = {

        "apartamentos": {
            "id_apartamento"
        },

        "habitaciones": {
            "id_habitacion",
            "id_apartamento"
        },

        "dispositivos": {
            "id_dispositivo",
            "id_apartamento",
            "id_habitacion",
            "clave",
            "tipo",
            "estado_json"
        }

    }

    for tabla, requeridas in columnas_requeridas.items():

        filas = conexion.execute(
            f"PRAGMA table_info({tabla})"
        ).fetchall()

        columnas = {fila[1] for fila in filas}

        faltantes = requeridas - columnas

        if faltantes:
            raise RuntimeError(
                f"Esquema incompatible en '{tabla}'. "
                f"Faltan columnas: {faltantes}"
            )

    # Confirmar las claves primarias.

    claves = {
        "apartamentos": "id_apartamento",
        "dispositivos": "id_dispositivo"
    }

    for tabla, clave in claves.items():

        filas = conexion.execute(
            f"PRAGMA table_info({tabla})"
        ).fetchall()

        primarias = [
            fila[1]
            for fila in filas
            if fila[5] > 0
        ]

        if primarias != [clave]:
            raise RuntimeError(
                f"Clave primaria incompatible en {tabla}."
            )
