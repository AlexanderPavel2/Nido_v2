
import argparse

from contextlib import closing
from datetime import datetime

from backend.app.db import conectar

from backend.app.energia.calculos import (
    ZONA_PERU
)

from backend.app.energia.servicios import (
    obtener_resumen_periodo
)


def formatear_costo(costo):

    if costo is None:
        return "No disponible"

    return f"S/ {costo:.4f}"


def formatear_fecha(fecha_ms):

    return datetime.fromtimestamp(

        fecha_ms / 1000,

        tz=ZONA_PERU

    ).strftime("%Y-%m-%d %H:%M:%S")


# =====================================================
# PARÁMETROS DE CONSULTA
# =====================================================

parser = argparse.ArgumentParser(
    description="Resumen energético de Nido"
)

parser.add_argument(
    "--apartamento",
    type=int,
    default=1
)

parser.add_argument(
    "--periodo",
    choices=["hoy", "semana", "mes"],
    default="hoy"
)

args = parser.parse_args()


# =====================================================
# CONSULTAR INFORMACIÓN ENERGÉTICA
# =====================================================

with closing(conectar()) as conexion:

    # Esta herramienta solamente debe consultar datos.

    conexion.execute("PRAGMA query_only = ON")

    conexion.execute("BEGIN")

    resultado = obtener_resumen_periodo(

        conexion,

        args.apartamento,

        args.periodo

    )

    conexion.rollback()


# =====================================================
# MOSTRAR RESUMEN GENERAL
# =====================================================

print("=" * 70)
print("RESUMEN ENERGÉTICO - NIDO 2.0")
print("=" * 70)

print(f"Apartamento: {resultado['id_apartamento']}")

print(f"Periodo:     {resultado['periodo']}")

print(
    "Desde:       "
    + formatear_fecha(resultado["inicio_ms"])
)

print(
    "Hasta:       "
    + formatear_fecha(resultado["fin_ms"])
)

print("-" * 70)

print(
    f"Potencia actual: "
    f"{resultado['potencia_actual_w']:.2f} W"
)

print(
    f"Consumo acumulado: "
    f"{resultado['consumo_kwh']:.6f} kWh"
)

print(
    "Costo estimado: "
    + formatear_costo(resultado["costo_soles"])
)

print(
    f"Consumo sin tarifa: "
    f"{resultado['kwh_sin_tarifa']:.6f} kWh"
)

print(
    f"Intervalos considerados: "
    f"{resultado['intervalos']}"
)

if not resultado["datos_disponibles"]:

    print("\n[AVISO] No existen registros en este periodo.")

if not resultado["tarifa_registrada"]:

    print("\n[AVISO] No existe tarifa eléctrica configurada.")

elif resultado["kwh_sin_tarifa"] > 0:

    print("\n[AVISO] Hay consumo sin cobertura de tarifa.")


# =====================================================
# CONSUMO POR DISPOSITIVO
# =====================================================

print("\n" + "=" * 70)
print("CONSUMO POR DISPOSITIVO")
print("=" * 70)

for d in resultado["por_dispositivo"]:

    print(f"\nDispositivo: {d['dispositivo']}")

    print(
        f"Consumo: "
        f"{d['consumo_kwh']:.6f} kWh"
    )

    print(
        "Costo: "
        + formatear_costo(d["costo_soles"])
    )

    print(
        f"Participación: "
        f"{d['participacion_pct']:.2f}%"
    )

    print("-" * 45)


# =====================================================
# CONSUMO POR HABITACIÓN
# =====================================================

print("\n" + "=" * 70)
print("CONSUMO POR HABITACIÓN")
print("=" * 70)

for h in resultado["por_habitacion"]:

    print(f"\nHabitación: {h['id_habitacion']}")

    print(
        f"Consumo: "
        f"{h['consumo_kwh']:.6f} kWh"
    )

    print(
        "Costo: "
        + formatear_costo(h["costo_soles"])
    )

    print(
        f"Participación: "
        f"{h['participacion_pct']:.2f}%"
    )

    print("-" * 45)


print("\n" + "=" * 70)
print("CONSULTA ENERGÉTICA FINALIZADA")
print("=" * 70)
