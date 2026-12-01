
import math
import sqlite3

from datetime import datetime, timezone

from backend.app.energia.calculos import (
    calcular_consumo_kwh,
    calcular_costo,
    calcular_porcentaje,
    calcular_intervalo,
    obtener_limites_periodo
)

from backend.app.energia.servicios import (
    obtener_resumen_rango,
    obtener_potencia_actual
)


HORA = 3_600_000

correctas = 0
total = 0


def comprobar(nombre, obtenido, esperado):

    global correctas, total

    total += 1

    if isinstance(esperado, float):

        correcto = (
            obtenido is not None
            and math.isclose(
                obtenido,
                esperado,
                rel_tol=1e-9,
                abs_tol=1e-10
            )
        )

    else:

        correcto = obtenido == esperado

    if correcto:
        correctas += 1

    print(f"\nPrueba: {nombre}")
    print(f"Esperado: {esperado}")
    print(f"Obtenido: {obtenido}")
    print("Resultado:", "OK" if correcto else "ERROR")


print("=" * 60)
print("PRUEBAS DEL MOTOR ENERGÉTICO - NIDO")
print("=" * 60)


# =====================================================
# PRUEBAS MATEMÁTICAS
# =====================================================

comprobar(
    "Consumo de aire acondicionado",
    calcular_consumo_kwh(1000, 5 * HORA),
    5.0
)

comprobar(
    "Consumo de luz LED",
    calcular_consumo_kwh(10, 5 * HORA),
    0.05
)

comprobar(
    "Consumo de ventilador",
    calcular_consumo_kwh(40, 6 * HORA),
    0.24
)

comprobar(
    "Costo eléctrico",
    calcular_costo(5, 0.80),
    4.0
)

comprobar(
    "Participación porcentual",
    calcular_porcentaje(8, 10),
    80.0
)

comprobar(
    "Participación sin consumo",
    calcular_porcentaje(0, 0),
    0.0
)

comprobar(
    "Movimiento de puerta durante 5 segundos",
    calcular_consumo_kwh(38, 5000),
    38 * 5000 / 3_600_000_000
)


# =====================================================
# PRUEBA DE CAMBIO DE TARIFA
# =====================================================

energia, costo, sin_tarifa = calcular_intervalo(

    1000,

    0,

    2 * HORA,

    [
        (0, 0.80),
        (HORA, 1.00)
    ]

)

comprobar(
    "Consumo con cambio de tarifa",
    energia,
    2.0
)

comprobar(
    "Costo con cambio de tarifa",
    costo,
    1.80
)


# =====================================================
# PRUEBA SIN TARIFA COMPLETA
# =====================================================

energia, costo, sin_tarifa = calcular_intervalo(

    1000,

    0,

    2 * HORA,

    [
        (HORA, 0.80)
    ]

)

comprobar(
    "Consumo sin tarifa asignada",
    sin_tarifa,
    1.0
)


# =====================================================
# BASE DE DATOS TEMPORAL
# NO MODIFICA NIDO.SQLITE3
# =====================================================

conexion = sqlite3.connect(":memory:")

conexion.executescript("""

    CREATE TABLE apartamentos (
        id_apartamento INTEGER PRIMARY KEY
    );

    CREATE TABLE dispositivos (
        id_dispositivo INTEGER PRIMARY KEY,
        id_apartamento INTEGER,
        id_habitacion INTEGER,
        clave TEXT
    );

    CREATE TABLE registro_energetico (
        id_registro INTEGER PRIMARY KEY,
        id_dispositivo INTEGER,
        inicio_ms INTEGER,
        fin_ms INTEGER,
        potencia_w REAL,
        tipo TEXT
    );

    CREATE TABLE tarifa_electrica (
        id_apartamento INTEGER,
        vigente_desde_ms INTEGER,
        precio_kwh REAL
    );

    INSERT INTO apartamentos VALUES (1), (2);

    INSERT INTO dispositivos VALUES
        (1, 1, 1, 'aire_acondicionado'),
        (2, 1, 1, 'luz_habitacion'),
        (3, 2, 2, 'ventilador');

    INSERT INTO registro_energetico VALUES
        (1, 1, 0, NULL, 1000, 'base'),
        (2, 2, 3600000, NULL, 10, 'base'),
        (3, 3, 0, NULL, 40, 'base');

    INSERT INTO tarifa_electrica VALUES
        (1, 0, 0.80);

""")


# =====================================================
# PRUEBAS DE SERVICIOS ENERGÉTICOS
# =====================================================

resumen = obtener_resumen_rango(

    conexion,

    id_apartamento=1,

    inicio_ms=0,

    fin_ms=2 * HORA,

    ahora_ms=2 * HORA

)

comprobar(
    "Consumo total apartamento 1",
    resumen["consumo_kwh"],
    2.01
)

comprobar(
    "Costo total apartamento 1",
    resumen["costo_soles"],
    1.608
)

comprobar(
    "Consumo agrupado por habitación",
    resumen["por_habitacion"][0]["consumo_kwh"],
    2.01
)

comprobar(
    "Potencia actual apartamento 1",
    obtener_potencia_actual(
        conexion, 1, 2 * HORA
    ),
    1010.0
)


# =====================================================
# COMPROBAR AISLAMIENTO ENTRE APARTAMENTOS
# =====================================================

resumen_2 = obtener_resumen_rango(

    conexion,

    id_apartamento=2,

    inicio_ms=0,

    fin_ms=2 * HORA,

    ahora_ms=2 * HORA

)

comprobar(
    "Consumo independiente apartamento 2",
    resumen_2["consumo_kwh"],
    0.08
)

comprobar(
    "Costo sin tarifa configurada",
    resumen_2["costo_soles"],
    None
)


# =====================================================
# COMPROBAR RECORTE DE INTERVALOS
# =====================================================

resumen_recortado = obtener_resumen_rango(

    conexion,

    id_apartamento=1,

    inicio_ms=HORA,

    fin_ms=3 * HORA,

    ahora_ms=2 * HORA

)

comprobar(
    "Excluir consumo futuro",
    resumen_recortado["consumo_kwh"],
    1.01
)


# =====================================================
# COMPROBAR HORARIO DE PERÚ
# =====================================================

fecha = datetime(
    2026, 12, 1, 3, 0,
    tzinfo=timezone.utc
)

inicio, fin = obtener_limites_periodo(
    "hoy",
    int(fecha.timestamp() * 1000)
)

inicio_esperado = datetime(
    2026, 11, 30, 5, 0,
    tzinfo=timezone.utc
)

comprobar(
    "Inicio del día según hora de Perú",
    inicio,
    int(inicio_esperado.timestamp() * 1000)
)


conexion.close()


# =====================================================
# RESUMEN FINAL
# =====================================================

print("\n" + "=" * 60)
print(f"PRUEBAS SUPERADAS: {correctas}/{total}")
print("=" * 60)

if correctas != total:
    raise SystemExit(1)
