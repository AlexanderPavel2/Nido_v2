
"""
Pruebas del motor de Nido 2.0.
Utiliza una base de datos temporal.
"""

import json
import tempfile

from pathlib import Path
from contextlib import closing

from backend.app import db

from backend.app.domotica import (
    ejecutar_accion,
    consultar_estados,
    consultar_historial
)


def crear_segundo_apartamento():

    with closing(db.conectar()) as conexion:

        with conexion:

            cursor = conexion.execute("""
                INSERT INTO apartamentos (
                    codigo,
                    nombre
                )
                VALUES (?, ?)
            """, (
                "APTO_2_TEST",
                "Apartamento 2 de prueba"
            ))

            segundo = cursor.lastrowid

            for habitacion in (
                "Sala",
                "Dormitorio",
                "Entrada"
            ):

                conexion.execute("""
                    INSERT INTO habitaciones (
                        id_apartamento,
                        nombre
                    )
                    VALUES (?, ?)
                """, (
                    segundo,
                    habitacion
                ))

            for (
                clave,
                habitacion,
                tipo,
                estado
            ) in db.DISPOSITIVOS_INICIALES:

                fila = conexion.execute("""
                    SELECT id_habitacion
                    FROM habitaciones
                    WHERE id_apartamento = ?
                      AND nombre = ?
                """, (
                    segundo,
                    habitacion
                )).fetchone()

                conexion.execute("""
                    INSERT INTO dispositivos (
                        id_apartamento,
                        id_habitacion,
                        clave,
                        tipo,
                        estado_json
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    segundo,
                    fila["id_habitacion"],
                    clave,
                    tipo,
                    json.dumps(estado)
                ))

    return segundo


def main():

    ruta_real = db.RUTA_BD

    try:
        with tempfile.TemporaryDirectory() as carpeta:

            # Redirigir solamente esta prueba a una BD temporal
            db.RUTA_BD = (
                Path(carpeta) / "pruebas.sqlite3"
            )

            db.inicializar_bd()

            a1 = db.crear_apartamento_demo()
            a2 = crear_segundo_apartamento()

            # Ambos deben tener cinco dispositivos
            assert len(consultar_estados(a1)) == 5
            assert len(consultar_estados(a2)) == 5

            # Establecer temperatura exacta
            r = ejecutar_accion(
                a1,
                "aire_acondicionado",
                "establecer",
                28
            )

            assert r["estado_nuevo"]["temperatura"] == 28

            # Aumentar dos grados
            r = ejecutar_accion(
                a1,
                "aire_acondicionado",
                "aumentar",
                2
            )

            assert r["estado_nuevo"]["temperatura"] == 30

            # Rechazar temperatura fuera del límite
            historiales_antes = len(
                consultar_historial(a1)
            )

            try:
                ejecutar_accion(
                    a1,
                    "aire_acondicionado",
                    "aumentar",
                    1
                )

            except ValueError:
                pass

            else:
                raise AssertionError(
                    "No se rechazó una temperatura "
                    "fuera del rango."
                )

            assert len(
                consultar_historial(a1)
            ) == historiales_antes

            # Comprobar otros dispositivos
            ejecutar_accion(
                a1, "luz_sala", "encender"
            )

            ejecutar_accion(
                a1, "ventilador", "encender"
            )

            r = ejecutar_accion(
                a1, "ventilador", "aumentar", 2
            )

            assert r["estado_nuevo"]["velocidad"] == 3

            ejecutar_accion(
                a1, "puerta_principal", "abrir"
            )

            # El apartamento 2 debe seguir intacto
            estados_a2 = {
                item["clave"]: item["estado"]
                for item in consultar_estados(a2)
            }

            assert not estados_a2["luz_sala"]["encendido"]

            assert (
                estados_a2["aire_acondicionado"]["temperatura"]
                == 26
            )

            assert estados_a2["ventilador"]["velocidad"] == 0

            assert not estados_a2["puerta_principal"]["abierta"]

            # Acción independiente en el apartamento 2
            ejecutar_accion(
                a2, "luz_habitacion", "encender"
            )

            assert len(consultar_historial(a1)) == 6
            assert len(consultar_historial(a2)) == 1

            # Verificar integridad
            with closing(db.conectar()) as conexion:

                assert (
                    conexion.execute(
                        "PRAGMA integrity_check"
                    ).fetchone()[0] == "ok"
                )

                assert not conexion.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()

            print("OK: cinco dispositivos por apartamento")
            print("OK: temperatura exacta y aumentos")
            print("OK: validación de temperaturas")
            print("OK: luces, ventilador y puerta")
            print("OK: apartamentos independientes")
            print("OK: historial independiente")
            print("OK: integridad SQLite")
            print()
            print("Todas las pruebas pasaron.")
            print("La base de datos real no fue modificada.")

    finally:
        # Restaurar la ruta habitual incluso si falla
        db.RUTA_BD = ruta_real


if __name__ == "__main__":
    main()
