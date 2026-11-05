
import sqlite3
import json

from pathlib import Path
from contextlib import closing


# ==========================================
# CONFIGURACIÓN DE SQLITE
# ==========================================

RUTA_BD = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "nido.sqlite3"
)


def conectar():
    """
    Abre una conexión SQLite con claves
    foráneas activadas.
    """

    RUTA_BD.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    conexion = sqlite3.connect(
        RUTA_BD,
        timeout=10
    )

    conexion.row_factory = sqlite3.Row

    conexion.execute(
        "PRAGMA foreign_keys = ON"
    )

    return conexion


# ==========================================
# CREACIÓN DE LAS TABLAS
# ==========================================

def inicializar_bd():

    with closing(conectar()) as conexion:

        with conexion:

            # ----------------------------------
            # TABLA 1: APARTAMENTOS
            # ----------------------------------

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS apartamentos (

                    id_apartamento
                        INTEGER PRIMARY KEY AUTOINCREMENT,

                    codigo
                        TEXT NOT NULL UNIQUE,

                    nombre
                        TEXT NOT NULL,

                    creado_en
                        TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ----------------------------------
            # TABLA 2: CUENTAS
            # ----------------------------------

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS cuentas (

                    id_cuenta
                        INTEGER PRIMARY KEY AUTOINCREMENT,

                    id_apartamento
                        INTEGER NOT NULL UNIQUE,

                    usuario
                        TEXT NOT NULL
                        COLLATE NOCASE UNIQUE,

                    contrasena_hash
                        TEXT NOT NULL,

                    activa
                        INTEGER NOT NULL
                        DEFAULT 1
                        CHECK (activa IN (0, 1)),

                    creado_en
                        TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (id_apartamento)
                        REFERENCES apartamentos(id_apartamento)
                        ON DELETE RESTRICT
                )
            """)

            # ----------------------------------
            # TABLA 3: HABITACIONES
            # ----------------------------------

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS habitaciones (

                    id_habitacion
                        INTEGER PRIMARY KEY AUTOINCREMENT,

                    id_apartamento
                        INTEGER NOT NULL,

                    nombre
                        TEXT NOT NULL,

                    UNIQUE (
                        id_apartamento,
                        nombre
                    ),

                    UNIQUE (
                        id_apartamento,
                        id_habitacion
                    ),

                    FOREIGN KEY (id_apartamento)
                        REFERENCES apartamentos(id_apartamento)
                        ON DELETE CASCADE
                )
            """)

            # ----------------------------------
            # TABLA 4: DISPOSITIVOS
            # ----------------------------------

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS dispositivos (

                    id_dispositivo
                        INTEGER PRIMARY KEY AUTOINCREMENT,

                    id_apartamento
                        INTEGER NOT NULL,

                    id_habitacion
                        INTEGER NOT NULL,

                    clave
                        TEXT NOT NULL,

                    tipo
                        TEXT NOT NULL
                        CHECK (
                            tipo IN (
                                'luz',
                                'aire_acondicionado',
                                'ventilador',
                                'puerta'
                            )
                        ),

                    estado_json
                        TEXT NOT NULL
                        CHECK (json_valid(estado_json)),

                    UNIQUE (
                        id_apartamento,
                        clave
                    ),

                    FOREIGN KEY (id_apartamento)
                        REFERENCES apartamentos(id_apartamento)
                        ON DELETE CASCADE,

                    FOREIGN KEY (
                        id_apartamento,
                        id_habitacion
                    )
                        REFERENCES habitaciones(
                            id_apartamento,
                            id_habitacion
                        )
                        ON DELETE CASCADE
                )
            """)

            
            # ----------------------------------
            # TABLA 5: HISTORIAL DE ACCIONES
            # ----------------------------------

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS historial_acciones (

                    id_historial
                        INTEGER PRIMARY KEY AUTOINCREMENT,

                    id_apartamento
                        INTEGER NOT NULL,

                    clave
                        TEXT NOT NULL,

                    accion
                        TEXT NOT NULL,

                    valor
                        REAL,

                    estado_anterior_json
                        TEXT NOT NULL
                        CHECK (json_valid(estado_anterior_json)),

                    estado_nuevo_json
                        TEXT NOT NULL
                        CHECK (json_valid(estado_nuevo_json)),

                    resultado
                        TEXT NOT NULL
                        CHECK (
                            resultado IN (
                                'ejecutado',
                                'sin_cambios'
                            )
                        ),

                    fecha_hora
                        TEXT NOT NULL DEFAULT (
                            strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                        ),

                    FOREIGN KEY (id_apartamento)
                        REFERENCES apartamentos(id_apartamento)
                        ON DELETE CASCADE
                )
            """)

            conexion.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_historial_apartamento_id
                ON historial_acciones (
                    id_apartamento,
                    id_historial DESC
                )
            """)


    print("Tablas creadas correctamente.")


# ==========================================
# DISPOSITIVOS INICIALES DE NIDO
# ==========================================

DISPOSITIVOS_INICIALES = [

    (
        "luz_sala",
        "Sala",
        "luz",
        {"encendido": False}
    ),

    (
        "luz_habitacion",
        "Dormitorio",
        "luz",
        {"encendido": False}
    ),

    (
        "aire_acondicionado",
        "Sala",
        "aire_acondicionado",
        {
            "encendido": True,
            "temperatura": 26
        }
    ),

    (
        "ventilador",
        "Dormitorio",
        "ventilador",
        {
            "encendido": False,
            "velocidad": 0
        }
    ),

    (
        "puerta_principal",
        "Entrada",
        "puerta",
        {"abierta": False}
    )
]


# ==========================================
# CREAR APARTAMENTO DEMOSTRATIVO
# ==========================================

def crear_apartamento_demo():

    with closing(conectar()) as conexion:

        with conexion:

            # 1. Registrar apartamento
            conexion.execute("""
                INSERT OR IGNORE INTO apartamentos (
                    codigo,
                    nombre
                )
                VALUES (?, ?)
            """, (
                "DEMO",
                "Apartamento de prueba"
            ))

            # Obtener su identificador
            apartamento = conexion.execute("""
                SELECT id_apartamento
                FROM apartamentos
                WHERE codigo = ?
            """, ("DEMO",)).fetchone()

            id_apartamento = apartamento["id_apartamento"]

            # 2. Registrar habitaciones
            habitaciones = [
                "Sala",
                "Dormitorio",
                "Entrada"
            ]

            for nombre in habitaciones:

                conexion.execute("""
                    INSERT OR IGNORE INTO habitaciones (
                        id_apartamento,
                        nombre
                    )
                    VALUES (?, ?)
                """, (
                    id_apartamento,
                    nombre
                ))

            # 3. Registrar dispositivos
            for (
                clave,
                habitacion,
                tipo,
                estado
            ) in DISPOSITIVOS_INICIALES:

                fila = conexion.execute("""
                    SELECT id_habitacion
                    FROM habitaciones
                    WHERE id_apartamento = ?
                      AND nombre = ?
                """, (
                    id_apartamento,
                    habitacion
                )).fetchone()

                id_habitacion = fila["id_habitacion"]

                conexion.execute("""
                    INSERT OR IGNORE INTO dispositivos (
                        id_apartamento,
                        id_habitacion,
                        clave,
                        tipo,
                        estado_json
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    id_apartamento,
                    id_habitacion,
                    clave,
                    tipo,
                    json.dumps(
                        estado,
                        ensure_ascii=False
                    )
                ))

    return id_apartamento


# ==========================================
# CONSULTAR DISPOSITIVOS DEL APARTAMENTO
# ==========================================

def obtener_dispositivos(id_apartamento: int):

    with closing(conectar()) as conexion:

        registros = conexion.execute("""
            SELECT
                d.clave,
                d.tipo,
                h.nombre AS habitacion,
                d.estado_json

            FROM dispositivos AS d

            JOIN habitaciones AS h
                ON h.id_habitacion = d.id_habitacion
               AND h.id_apartamento = d.id_apartamento

            WHERE d.id_apartamento = ?

            ORDER BY d.id_dispositivo
        """, (id_apartamento,)).fetchall()

    return [
        {
            "clave": fila["clave"],
            "tipo": fila["tipo"],
            "habitacion": fila["habitacion"],
            "estado": json.loads(
                fila["estado_json"]
            )
        }
        for fila in registros
    ]


# ==========================================
# PRUEBA INICIAL
# ==========================================

if __name__ == "__main__":

    inicializar_bd()

    id_apartamento = crear_apartamento_demo()

    dispositivos = obtener_dispositivos(
        id_apartamento
    )

    print()
    print("Apartamento:", id_apartamento)
    print("Dispositivos:", len(dispositivos))

    print()

    for dispositivo in dispositivos:

        print(
            dispositivo["clave"],
            "->",
            dispositivo["estado"]
        )

    with closing(conectar()) as conexion:

        integridad = conexion.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        claves_foraneas = conexion.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    print()
    print("Integridad SQLite:", integridad)
    print("Errores de relaciones:", len(claves_foraneas))
