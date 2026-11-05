"""Pruebas del intérprete sin iniciar Ollama ni modificar SQLite."""
from unittest.mock import patch

from backend.app.ia import interpretar_mensaje

ESTADOS = {
    "luz_sala": {"encendido": False},
    "luz_habitacion": {"encendido": False},
    "aire_acondicionado": {"encendido": True, "temperatura": 26},
    "ventilador": {"encendido": False, "velocidad": 0},
    "puerta_principal": {"abierta": False},
}


def probar():
    casos = [
        ("Suba la temperatura a 28", "establecer", 28),
        ("Baja la temperatura a 20", "establecer", 20),
        ("Pon el aire acondicionado en 22", "establecer", 22),
        ("Aumenta la temperatura 2 grados", "aumentar", 2),
        ("Disminuye la temperatura en 3 grados", "disminuir", 3),
    ]
    with patch("backend.app.ia.consultar_ollama") as modelo:
        for mensaje, accion, valor in casos:
            decision = interpretar_mensaje(mensaje, ESTADOS)
            assert decision.dispositivo == "aire_acondicionado", mensaje
            assert decision.accion == accion and decision.valor == valor, mensaje
        modelo.assert_not_called()

    assert interpretar_mensaje("Enciende la luz", ESTADOS).dispositivo is None

    # Simular un JSON de Ollama sin necesitar el servicio instalado.
    respuesta = {
        "intencion": "Encender iluminación",
        "dispositivo": "luz_sala",
        "accion": "encender",
        "valor": None,
    }
    with patch("backend.app.ia.consultar_ollama", return_value=respuesta):
        d = interpretar_mensaje("Enciende la luz de la sala", ESTADOS)
        assert d.dispositivo == "luz_sala" and d.accion == "encender"

    inventada = {
        "intencion": "Aumentar temperatura",
        "dispositivo": "aire_acondicionado",
        "accion": "aumentar",
        "valor": 25,
    }
    with patch("backend.app.ia.consultar_ollama", return_value=inventada):
        assert interpretar_mensaje("Sube la temperatura", ESTADOS).accion is None

    print("OK: temperaturas de destino y diferencias")
    print("OK: luz ambigua requiere aclaración")
    print("OK: JSON válido de Ollama simulado")
    print("OK: números inventados por Ollama bloqueados")
    print("Todas las pruebas del intérprete pasaron.")


if __name__ == "__main__":
    probar()
