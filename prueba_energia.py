
from backend.app.energia.perfiles import (
    obtener_potencia_w,
    obtener_potencia_total_w
)


# =====================================================
# CASOS DE PRUEBA
# =====================================================

pruebas = [

    ("Luz habitación apagada",
     "luz_habitacion",
     {"encendido": False}, 0),

    ("Luz habitación encendida",
     "luz_habitacion",
     {"encendido": True}, 10),

    ("Luz sala encendida",
     "luz_sala",
     {"encendido": True}, 10),

    ("Ventilador apagado",
     "ventilador",
     {"encendido": False, "velocidad": 0}, 0),

    ("Ventilador velocidad 1",
     "ventilador",
     {"encendido": True, "velocidad": 1}, 25),

    ("Ventilador velocidad 2",
     "ventilador",
     {"encendido": True, "velocidad": 2}, 40),

    ("Ventilador velocidad 3",
     "ventilador",
     {"encendido": True, "velocidad": 3}, 60),

    ("Aire acondicionado apagado",
     "aire_acondicionado",
     {"encendido": False, "temperatura": 26}, 2),

    ("Aire acondicionado a 28 C",
     "aire_acondicionado",
     {"encendido": True, "temperatura": 28}, 700),

    ("Aire acondicionado a 24 C",
     "aire_acondicionado",
     {"encendido": True, "temperatura": 24}, 1000),

    ("Aire acondicionado a 18 C",
     "aire_acondicionado",
     {"encendido": True, "temperatura": 18}, 1300),

    ("Puerta cerrada",
     "puerta_principal",
     {"abierta": False}, 2),

    ("Puerta abierta",
     "puerta_principal",
     {"abierta": True}, 2)

]


# =====================================================
# EJECUTAR PRUEBAS INDIVIDUALES
# =====================================================

correctas = 0

print("=" * 60)
print("PRUEBAS DE PERFILES ENERGÉTICOS - NIDO")
print("=" * 60)

for nombre, dispositivo, estado, esperado in pruebas:

    resultado = obtener_potencia_w(dispositivo, estado)

    correcto = resultado == esperado

    if correcto:
        correctas += 1

    print(f"\nPrueba: {nombre}")
    print(f"Esperado: {esperado} W")
    print(f"Obtenido: {resultado} W")
    print("Resultado:", "OK" if correcto else "ERROR")


# =====================================================
# PRUEBA DE POTENCIA TOTAL
# =====================================================

dispositivos = {

    "luz_habitacion": {"encendido": True},

    "luz_sala": {"encendido": False},

    "ventilador": {
        "encendido": True,
        "velocidad": 2
    },

    "aire_acondicionado": {
        "encendido": True,
        "temperatura": 24
    },

    "puerta_principal": {"abierta": False}

}

potencia_total = obtener_potencia_total_w(dispositivos)

print("\n" + "=" * 60)
print("PRUEBA DE POTENCIA TOTAL")
print("=" * 60)

print(f"Potencia esperada: 1052 W")
print(f"Potencia obtenida: {potencia_total} W")

if potencia_total == 1052:
    correctas += 1
    print("Resultado: OK")
else:
    print("Resultado: ERROR")


# =====================================================
# PRUEBAS DE VALIDACIÓN
# =====================================================

pruebas_invalidas = [

    ("Dispositivo desconocido",
     "televisor", {}),

    ("Velocidad incorrecta",
     "ventilador",
     {"encendido": True, "velocidad": 5}),

    ("Temperatura incorrecta",
     "aire_acondicionado",
     {"encendido": True, "temperatura": 35}),

    ("Estado incorrecto",
     "luz_habitacion",
     {"encendido": "True"})

]

for nombre, dispositivo, estado in pruebas_invalidas:

    print(f"\nPrueba: {nombre}")

    try:
        obtener_potencia_w(dispositivo, estado)
        print("Resultado: ERROR")

    except ValueError as error:
        correctas += 1
        print(f"Error controlado: {error}")
        print("Resultado: OK")


# =====================================================
# RESUMEN FINAL
# =====================================================

total = len(pruebas) + len(pruebas_invalidas) + 1

print("\n" + "=" * 60)
print(f"PRUEBAS SUPERADAS: {correctas}/{total}")
print("=" * 60)

if correctas != total:
    raise SystemExit(1)
