"""Pruebas de memoria conversacional en SQLite temporal, sin Ollama."""

import tempfile
from pathlib import Path
from contextlib import closing

from backend.app import db
from backend.app.conversacion import (
    inicializar_memoria,
    guardar_pendiente,
    obtener_pendiente,
    consumir_pendiente,
    eliminar_pendiente,
    accion_luz_sin_ubicacion,
    ubicacion_luz,
    es_cancelacion,
)


def probar():
    ruta_original = db.RUTA_BD
    try:
        with tempfile.TemporaryDirectory() as carpeta:
            db.RUTA_BD = Path(carpeta) / "nido_prueba.sqlite3"
            db.inicializar_bd()
            a1 = db.crear_apartamento_demo()
            with closing(db.conectar()) as conexion:
                with conexion:
                    a2 = conexion.execute(
                        "INSERT INTO apartamentos (codigo, nombre) VALUES (?, ?)",
                        ("TEST2", "Apartamento de prueba 2"),
                    ).lastrowid
            inicializar_memoria()

            assert accion_luz_sin_ubicacion("Enciende la luz") == "encender"
            assert accion_luz_sin_ubicacion("Apaga las luces") == "apagar"
            assert accion_luz_sin_ubicacion("No enciendas la luz") is None
            assert ubicacion_luz("la de la sala") == "luz_sala"
            assert ubicacion_luz("habitación") == "luz_habitacion"
            assert ubicacion_luz("sala y habitación") is None
            assert ubicacion_luz("cocina") is None
            assert es_cancelacion("Olvídalo")
            print("OK: reconocimiento de órdenes y aclaraciones")

            sesion = "sesion_de_prueba_12345678"
            guardar_pendiente(a1, sesion, "encender", "Enciende la luz")
            guardar_pendiente(a2, sesion, "apagar", "Apaga la luz")
            assert obtener_pendiente(a1, sesion)["accion"] == "encender"
            assert obtener_pendiente(a2, sesion)["accion"] == "apagar"
            print("OK: memoria aislada por apartamento")

            assert consumir_pendiente(a1, sesion)["accion"] == "encender"
            assert consumir_pendiente(a1, sesion) is None
            assert obtener_pendiente(a2, sesion)["accion"] == "apagar"
            eliminar_pendiente(a2, sesion)
            assert obtener_pendiente(a2, sesion) is None
            print("OK: consumo único y cancelación")

            guardar_pendiente(a1, sesion, "encender", "Enciende la luz")
            with closing(db.conectar()) as conexion:
                with conexion:
                    conexion.execute(
                        "UPDATE solicitudes_pendientes SET creado_en = 0 "
                        "WHERE id_apartamento = ? AND sesion_id = ?",
                        (a1, sesion),
                    )
            assert obtener_pendiente(a1, sesion) is None
            print("OK: caducidad de solicitudes pendientes")

            with closing(db.conectar()) as conexion:
                assert conexion.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                assert not conexion.execute("PRAGMA foreign_key_check").fetchall()
            print("OK: integridad SQLite")
            print("Todas las pruebas pasaron. La base de datos real no cambió.")
    finally:
        db.RUTA_BD = ruta_original


if __name__ == "__main__":
    probar()
