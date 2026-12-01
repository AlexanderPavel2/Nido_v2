
import math

from datetime import (
    datetime,
    timedelta,
    timezone
)


# =====================================================
# CONFIGURACIÓN ENERGÉTICA
# =====================================================

ZONA_PERU = timezone(timedelta(hours=-5))

MS_POR_HORA = 3_600_000

FACTOR_KWH = 3_600_000_000


# =====================================================
# OBTENER TIEMPO ACTUAL EN MILISEGUNDOS
# =====================================================

def obtener_ahora_ms() -> int:

    return int(
        datetime.now(timezone.utc).timestamp() * 1000
    )


# =====================================================
# CALCULAR CONSUMO ELÉCTRICO
# =====================================================

def calcular_consumo_kwh(
    potencia_w: float,
    duracion_ms: int
) -> float:

    if (
        not math.isfinite(potencia_w)
        or potencia_w < 0
    ):
        raise ValueError("Potencia inválida.")

    if duracion_ms < 0:
        raise ValueError("La duración no puede ser negativa.")

    return (
        potencia_w * duracion_ms
    ) / FACTOR_KWH


# =====================================================
# CALCULAR COSTO ELÉCTRICO
# =====================================================

def calcular_costo(
    consumo_kwh: float,
    precio_kwh: float
) -> float:

    if (
        not math.isfinite(consumo_kwh)
        or consumo_kwh < 0
    ):
        raise ValueError("Consumo inválido.")

    if (
        not math.isfinite(precio_kwh)
        or precio_kwh <= 0
    ):
        raise ValueError("Tarifa eléctrica inválida.")

    return consumo_kwh * precio_kwh


# =====================================================
# CALCULAR PARTICIPACIÓN PORCENTUAL
# =====================================================

def calcular_porcentaje(
    consumo: float,
    total: float
) -> float:

    if total <= 0:
        return 0.0

    return (consumo / total) * 100


# =====================================================
# OBTENER LÍMITES DE UN PERIODO
# Horario local de Perú
# =====================================================

def obtener_limites_periodo(
    periodo: str,
    ahora_ms: int | None = None
) -> tuple[int, int]:

    if ahora_ms is None:
        ahora_ms = obtener_ahora_ms()

    ahora = datetime.fromtimestamp(
        ahora_ms / 1000,
        tz=ZONA_PERU
    )

    hoy = ahora.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    # -------------------------------------------------
    # CONSUMO DE HOY
    # -------------------------------------------------

    if periodo == "hoy":

        inicio = hoy
        fin = inicio + timedelta(days=1)

    # -------------------------------------------------
    # SEMANA ACTUAL: LUNES A DOMINGO
    # -------------------------------------------------

    elif periodo == "semana":

        inicio = hoy - timedelta(
            days=hoy.weekday()
        )

        fin = inicio + timedelta(days=7)

    # -------------------------------------------------
    # MES ACTUAL
    # -------------------------------------------------

    elif periodo == "mes":

        inicio = hoy.replace(day=1)

        if inicio.month == 12:

            fin = inicio.replace(
                year=inicio.year + 1,
                month=1
            )

        else:

            fin = inicio.replace(
                month=inicio.month + 1
            )

    else:

        raise ValueError(
            "Periodo inválido. Usa hoy, semana o mes."
        )

    return (
        int(inicio.timestamp() * 1000),
        int(fin.timestamp() * 1000)
    )


# =====================================================
# CALCULAR CONSUMO CON TARIFAS HISTÓRICAS
# =====================================================

def calcular_intervalo(
    potencia_w: float,
    inicio_ms: int,
    fin_ms: int,
    tarifas: list[tuple[int, float]]
) -> tuple[float, float, float]:

    if fin_ms < inicio_ms:
        raise ValueError("Intervalo inválido.")

    consumo_total = calcular_consumo_kwh(
        potencia_w,
        fin_ms - inicio_ms
    )

    costo_total = 0.0

    consumo_sin_tarifa = 0.0

    cursor = inicio_ms

    precio_actual = None

    # Las tarifas deben ordenarse por fecha de vigencia.

    def acumular(desde, hasta, precio):

        nonlocal costo_total
        nonlocal consumo_sin_tarifa

        energia = calcular_consumo_kwh(
            potencia_w,
            hasta - desde
        )

        if precio is None:

            consumo_sin_tarifa += energia

        else:

            costo_total += calcular_costo(
                energia,
                precio
            )

    for vigencia_ms, precio in tarifas:

        # Tarifa vigente al iniciar el intervalo.

        if vigencia_ms <= inicio_ms:

            precio_actual = precio
            continue

        # No utilizar tarifas posteriores al intervalo.

        if vigencia_ms >= fin_ms:
            break

        # Calcular tramo con la tarifa anterior.

        acumular(
            cursor,
            vigencia_ms,
            precio_actual
        )

        cursor = vigencia_ms
        precio_actual = precio

    # Calcular el último tramo.

    acumular(
        cursor,
        fin_ms,
        precio_actual
    )

    return (
        consumo_total,
        costo_total,
        consumo_sin_tarifa
    )
