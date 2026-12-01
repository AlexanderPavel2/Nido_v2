
import math


# =====================================================
# PERFILES ENERGÉTICOS DE LOS DISPOSITIVOS
# Todas las potencias están expresadas en vatios (W).
# =====================================================

PERFILES_ENERGETICOS = {

    "luz_habitacion": {
        "apagado": 0.0,
        "encendido": 10.0
    },

    "luz_sala": {
        "apagado": 0.0,
        "encendido": 10.0
    },

    "ventilador": {
        "apagado": 0.0,
        "velocidades": {
            1: 25.0,
            2: 40.0,
            3: 60.0
        }
    },

    "aire_acondicionado": {
        "apagado": 2.0,
        "potencia_baja": 700.0,
        "potencia_media": 1000.0,
        "potencia_alta": 1300.0
    },

    "puerta_principal": {
        "reposo": 2.0,
        "movimiento": 40.0,
        "duracion_movimiento_segundos": 5
    }

}


# =====================================================
# VALIDAR ESTADOS BOOLEANOS
# =====================================================

def validar_estado_booleano(estado: dict, atributo: str) -> bool:

    valor = estado.get(atributo)

    if not isinstance(valor, bool):
        raise ValueError(
            f"El atributo '{atributo}' debe ser booleano."
        )

    return valor


# =====================================================
# OBTENER POTENCIA ESTIMADA DE UN DISPOSITIVO
# =====================================================

def obtener_potencia_w(
    dispositivo: str,
    estado: dict
) -> float:

    if dispositivo not in PERFILES_ENERGETICOS:
        raise ValueError("Dispositivo no reconocido.")

    if not isinstance(estado, dict):
        raise ValueError("Estado del dispositivo inválido.")

    perfil = PERFILES_ENERGETICOS[dispositivo]

    # -------------------------------------------------
    # LUCES
    # -------------------------------------------------

    if dispositivo in {"luz_habitacion", "luz_sala"}:

        encendido = validar_estado_booleano(
            estado, "encendido"
        )

        if encendido:
            return perfil["encendido"]

        return perfil["apagado"]

    # -------------------------------------------------
    # VENTILADOR
    # -------------------------------------------------

    elif dispositivo == "ventilador":

        encendido = validar_estado_booleano(
            estado, "encendido"
        )

        if not encendido:
            return perfil["apagado"]

        velocidad = estado.get("velocidad")

        if type(velocidad) is not int or velocidad not in (1, 2, 3):
            raise ValueError(
                "La velocidad debe estar entre 1 y 3."
            )

        return perfil["velocidades"][velocidad]

    # -------------------------------------------------
    # AIRE ACONDICIONADO
    # -------------------------------------------------

    elif dispositivo == "aire_acondicionado":

        encendido = validar_estado_booleano(
            estado, "encendido"
        )

        if not encendido:
            return perfil["apagado"]

        temperatura = estado.get("temperatura")

        if (
            isinstance(temperatura, bool)
            or not isinstance(temperatura, (int, float))
            or not math.isfinite(temperatura)
        ):
            raise ValueError("Temperatura inválida.")

        if not 16 <= temperatura <= 30:
            raise ValueError(
                "La temperatura debe estar entre 16 y 30 °C."
            )

        if temperatura >= 26:
            return perfil["potencia_baja"]

        elif temperatura >= 22:
            return perfil["potencia_media"]

        return perfil["potencia_alta"]

    # -------------------------------------------------
    # PUERTA PRINCIPAL
    # -------------------------------------------------

    elif dispositivo == "puerta_principal":

        validar_estado_booleano(estado, "abierta")

        # Tanto abierta como cerrada consume
        # únicamente la potencia de reposo.
        # El movimiento se registrará posteriormente.

        return perfil["reposo"]

    raise ValueError("No se pudo determinar la potencia.")


# =====================================================
# OBTENER POTENCIA TOTAL DE UN APARTAMENTO
# =====================================================

def obtener_potencia_total_w(dispositivos: dict) -> float:

    potencia_total = 0.0

    for dispositivo, estado in dispositivos.items():

        potencia_total += obtener_potencia_w(
            dispositivo,
            estado
        )

    return potencia_total
