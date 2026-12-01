
import sqlite3

from pathlib import Path
from datetime import datetime
from contextlib import closing

from backend.app.db import conectar

from backend.app.energia.almacenamiento import (
    crear_tablas_energia,
    verificar_esquema_energia
)

from backend.app.energia.perfiles import (
    PERFILES_ENERGETICOS
)


TABLAS_ENERGIA = {
    "perfil_energetico",
    "registro_energetico",
    "tarifa_electrica",
    "presupuesto_energia"
}


# =====================================================
# PREPARAR BASE DE DATOS ENERGÉTICA
# =====================================================

def preparar_base_datos():

    with closing(conectar()) as conexion:

        conexion.execute("PRAGMA foreign_keys = ON")

        verificar_esquema_energia(conexion)

        # ---------------------------------------------
        # IDENTIFICAR BASE DE DATOS EXISTENTE
        # ---------------------------------------------

        bases = conexion.execute(
            "PRAGMA database_list"
        ).fetchall()

        ruta_bd = next(
            Path(fila[2])
            for fila in bases
            if fila[1] == "main" and fila[2]
        )

        if not ruta_bd.is_file():
            raise RuntimeError(
                "No se encontró la base de datos."
            )

        print(f"Base de datos: {ruta_bd}")

        # ---------------------------------------------
        # CREAR COPIA DE SEGURIDAD
        # ---------------------------------------------

        carpeta_backup = ruta_bd.parent / "backups"

        carpeta_backup.mkdir(
            parents=True,
            exist_ok=True
        )

        fecha = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        ruta_backup = carpeta_backup / (
            f"domotica_antes_energia_{fecha}.sqlite3"
        )

        with closing(
            sqlite3.connect(ruta_backup)
        ) as respaldo:

            conexion.backup(respaldo)

        print(f"Copia de seguridad: {ruta_backup}")

        # ---------------------------------------------
        # REGISTRAR TABLAS EXISTENTES
        # ---------------------------------------------

        tablas_antes = {
            fila[0]
            for fila in conexion.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
            """).fetchall()
        }

        # ---------------------------------------------
        # CREAR Y VALIDAR TABLAS ENERGÉTICAS
        # ---------------------------------------------

        with conexion:

            conexion.execute("BEGIN IMMEDIATE")

            crear_tablas_energia(conexion)

            tablas_despues = {
                fila[0]
                for fila in conexion.execute("""
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                """).fetchall()
            }

            if not TABLAS_ENERGIA.issubset(
                tablas_despues
            ):
                raise RuntimeError(
                    "Faltan tablas energéticas."
                )

            if not tablas_antes.issubset(
                tablas_despues
            ):
                raise RuntimeError(
                    "Se detectaron tablas faltantes."
                )

            perfiles = {
                fila[0]
                for fila in conexion.execute("""
                    SELECT dispositivo
                    FROM perfil_energetico
                """).fetchall()
            }

            if not set(PERFILES_ENERGETICOS).issubset(
                perfiles
            ):
                raise RuntimeError(
                    "Faltan perfiles energéticos."
                )

            # Verificar claves foráneas nuevas.

            for tabla in TABLAS_ENERGIA:

                errores = conexion.execute(
                    f"PRAGMA foreign_key_check({tabla})"
                ).fetchall()

                if errores:
                    raise RuntimeError(
                        f"Error de integridad en {tabla}."
                    )

        # ---------------------------------------------
        # MOSTRAR RESULTADOS
        # ---------------------------------------------

        print("\nTABLAS ENERGÉTICAS:")

        for tabla in sorted(TABLAS_ENERGIA):

            cantidad = conexion.execute(
                f"SELECT COUNT(*) FROM {tabla}"
            ).fetchone()[0]

            print(f"[OK] {tabla}: {cantidad} registros")

        print("\n[OK] Tablas anteriores conservadas")
        print("[OK] Perfiles energéticos registrados")
        print("[OK] Integridad referencial verificada")

        print("\n" + "=" * 55)
        print("MÓDULO ENERGÉTICO PREPARADO CORRECTAMENTE")
        print("=" * 55)


if __name__ == "__main__":
    preparar_base_datos()
