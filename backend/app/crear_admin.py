
"""
Crear el primer administrador de Nido.

Ejecutar desde la raíz del proyecto:
python -m backend.app.crear_admin
"""

from getpass import getpass

from backend.app.db import inicializar_bd

from backend.app.admin_db import (
    inicializar_bd_administracion
)

from backend.app.admin_auth import (
    crear_admin_inicial
)


def main():

    inicializar_bd()

    inicializar_bd_administracion()

    print("\n=== ADMINISTRADOR DE NIDO ===")

    usuario = input(
        "Usuario administrador: "
    ).strip()

    contrasena = getpass(
        "Contraseña (mínimo 12 caracteres): "
    )

    confirmacion = getpass(
        "Confirmar contraseña: "
    )

    if contrasena != confirmacion:

        print(
            "Las contraseñas no coinciden."
        )

        return

    try:

        id_admin = crear_admin_inicial(
            usuario,
            contrasena
        )

    except ValueError as error:

        print(
            "No se pudo crear el administrador:",
            error
        )

        return

    print(
        f"Administrador creado correctamente. "
        f"ID: {id_admin}"
    )


if __name__ == "__main__":
    main()
