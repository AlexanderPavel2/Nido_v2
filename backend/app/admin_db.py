
"""
Nido 2.0
Fase 5.7.1 - Base de datos administrativa.

Este módulo crea las tablas necesarias
para gestionar administradores, clientes
y apartamentos del negocio.

No modifica las cuentas domésticas existentes.
"""

from contextlib import closing

from backend.app.db import conectar


# ==========================================
# INICIALIZAR BASE ADMINISTRATIVA
# ==========================================

def inicializar_bd_administracion():

    with closing(conectar()) as conexion:

        # Habilitar las claves foráneas.
        conexion.execute(
            "PRAGMA foreign_keys = ON"
        )

        with conexion:

            # ==================================
            # ADMINISTRADORES DEL NEGOCIO
            # ==================================

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS
                administradores_negocio (

                    id_admin INTEGER PRIMARY KEY
                        AUTOINCREMENT,

                    usuario TEXT NOT NULL UNIQUE,

                    contrasena_hash TEXT NOT NULL,

                    activo INTEGER NOT NULL
                        DEFAULT 1
                        CHECK (activo IN (0, 1)),

                    creado_en TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ==================================
            # CLIENTES
            # ==================================

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS
                clientes (

                    id_cliente INTEGER PRIMARY KEY
                        AUTOINCREMENT,

                    nombre TEXT NOT NULL
                        CHECK (
                            length(trim(nombre)) >= 2
                        ),

                    correo TEXT,

                    telefono TEXT,

                    activo INTEGER NOT NULL
                        DEFAULT 1
                        CHECK (activo IN (0, 1)),

                    creado_en TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ==================================
            # RELACIÓN CLIENTE - APARTAMENTO
            # ==================================

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS
                clientes_apartamentos (

                    id_cliente INTEGER NOT NULL,

                    id_apartamento INTEGER NOT NULL
                        UNIQUE,

                    asignado_en TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    PRIMARY KEY (
                        id_cliente,
                        id_apartamento
                    ),

                    FOREIGN KEY (id_cliente)
                        REFERENCES clientes(
                            id_cliente
                        )
                        ON DELETE RESTRICT,

                    FOREIGN KEY (id_apartamento)
                        REFERENCES apartamentos(
                            id_apartamento
                        )
                        ON DELETE RESTRICT
                )
            """)

            # ==================================
            # AUDITORÍA ADMINISTRATIVA
            # ==================================

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS
                auditoria_administrativa (

                    id_evento INTEGER PRIMARY KEY
                        AUTOINCREMENT,

                    id_admin INTEGER NOT NULL,

                    accion TEXT NOT NULL,

                    entidad TEXT NOT NULL,

                    referencia_id INTEGER,

                    detalle TEXT,

                    creado_en TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (id_admin)
                        REFERENCES administradores_negocio(
                            id_admin
                        )
                        ON DELETE RESTRICT
                )
            """)

            # ==================================
            # ÍNDICES
            # ==================================

            conexion.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_clientes_nombre
                ON clientes(nombre)
            """)

            conexion.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_clientes_activo
                ON clientes(activo)
            """)

            conexion.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_clientes_apartamentos_cliente
                ON clientes_apartamentos(id_cliente)
            """)

            conexion.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_auditoria_admin_fecha
                ON auditoria_administrativa(
                    id_admin,
                    creado_en
                )
            """)
