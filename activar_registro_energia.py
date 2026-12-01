
import sqlite3

from pathlib import Path
from datetime import datetime
from contextlib import closing

from backend.app.db import conectar

from backend.app.energia.almacenamiento import (
    verificar_esquema_energia
)

from backend.app.energia.registro import (
    crear_vista_potencia,
    validar_potencias,
    inicializar_intervalos,
    crear_triggers_energia
)


def activar_registro():

    with closing(conectar()) as conexion:

        conexion.execute("PRAGMA foreign_keys = ON")

        verificar_esquema_energia(conexion)

        # =============================================
        # COPIA DE SEGURIDAD
        # =============================================

        bases = conexion.execute(
            "PRAGMA database_list"
        ).fetchall()

        ruta_bd = next(
            Path(fila[2])
            for fila in bases
            if fila[1] == "main" and fila[2]
        )

        carpeta = ruta_bd.parent / "backups"

        carpeta.mkdir(
            parents=True,
            exist_ok=True
        )

        fecha = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        ruta_backup = carpeta / (
            f"nido_antes_registro_energia_{fecha}.sqlite3"
        )

        with closing(
            sqlite3.connect(ruta_backup)
        ) as respaldo:

            conexion.backup(respaldo)

        print(f"Copia de seguridad: {ruta_backup}")

        # =============================================
        # ACTIVAR REGISTRO ENERGÉTICO
        # =============================================

        with conexion:

            conexion.execute("BEGIN IMMEDIATE")

            crear_vista_potencia(conexion)

            cantidad = validar_potencias(conexion)

            nuevos = inicializar_intervalos(conexion)

            crear_triggers_energia(conexion)

            activos = conexion.execute("""
                SELECT COUNT(*)
                FROM registro_energetico
                WHERE tipo = 'base'
                  AND fin_ms IS NULL
            """).fetchone()[0]

            inconsistencias = conexion.execute("""
                SELECT e.id_dispositivo

                FROM energia_potencia_actual AS e

                LEFT JOIN registro_energetico AS r
                  ON r.id_dispositivo = e.id_dispositivo
                 AND r.tipo = 'base'
                 AND r.fin_ms IS NULL

                WHERE r.id_registro IS NULL
                   OR r.potencia_w IS NOT e.potencia_w
            """).fetchall()

            if inconsistencias or activos != cantidad:
                raise RuntimeError(
                    "Se detectaron intervalos inconsistentes."
                )

            errores = conexion.execute("""
                PRAGMA foreign_key_check(registro_energetico)
            """).fetchall()

            if errores:
                raise RuntimeError(
                    "Error de integridad energética."
                )

        print("\n[OK] Vista energética creada")
        print(f"[OK] Dispositivos validados: {cantidad}")
        print(f"[OK] Nuevos intervalos: {nuevos}")
        print(f"[OK] Intervalos activos: {activos}")
        print("[OK] Trigger de nuevos dispositivos")
        print("[OK] Trigger de cambios de estado")
        print("[OK] Integridad referencial")

        print("\n" + "=" * 55)
        print("REGISTRO ENERGÉTICO ACTIVADO CORRECTAMENTE")
        print("=" * 55)


if __name__ == "__main__":
    activar_registro()
