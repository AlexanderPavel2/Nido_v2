
import sqlite3

from backend.app.energia.calculos import (
    obtener_ahora_ms,
    obtener_limites_periodo,
    calcular_intervalo,
    calcular_porcentaje
)


# =====================================================
# CREAR ACUMULADOR DE CONSUMO
# =====================================================

def nuevo_acumulador() -> dict:

    return {
        "consumo_kwh": 0.0,
        "costo_calculado": 0.0,
        "kwh_sin_tarifa": 0.0,
        "intervalos": 0
    }


# =====================================================
# ACUMULAR RESULTADOS
# =====================================================

def acumular_resultado(
    destino: dict,
    consumo: float,
    costo: float,
    sin_tarifa: float
) -> None:

    destino["consumo_kwh"] += consumo

    destino["costo_calculado"] += costo

    destino["kwh_sin_tarifa"] += sin_tarifa

    destino["intervalos"] += 1


# =====================================================
# PREPARAR RESULTADO FINAL
# =====================================================

def preparar_resultado(
    datos: dict,
    hay_tarifa: bool
) -> dict:

    costo_disponible = (
        hay_tarifa
        and datos["intervalos"] > 0
        and datos["kwh_sin_tarifa"] == 0
    )

    return {

        "consumo_kwh":
            datos["consumo_kwh"],

        "costo_soles":
            datos["costo_calculado"]
            if costo_disponible
            else None,

        "kwh_sin_tarifa":
            datos["kwh_sin_tarifa"],

        "intervalos":
            datos["intervalos"]

    }


# =====================================================
# VALIDAR APARTAMENTO
# =====================================================

def validar_apartamento(
    conexion: sqlite3.Connection,
    id_apartamento: int
) -> None:

    if type(id_apartamento) is not int or id_apartamento < 1:
        raise ValueError("Apartamento inválido.")

    fila = conexion.execute("""
        SELECT id_apartamento

        FROM apartamentos

        WHERE id_apartamento = ?
    """, (id_apartamento,)).fetchone()

    if fila is None:
        raise ValueError("El apartamento no existe.")


# =====================================================
# OBTENER POTENCIA INSTANTÁNEA
# =====================================================

def obtener_potencia_actual(
    conexion: sqlite3.Connection,
    id_apartamento: int,
    ahora_ms: int | None = None
) -> float:

    validar_apartamento(
        conexion,
        id_apartamento
    )

    if ahora_ms is None:
        ahora_ms = obtener_ahora_ms()

    fila = conexion.execute("""
        SELECT COALESCE(SUM(r.potencia_w), 0)

        FROM registro_energetico AS r

        JOIN dispositivos AS d
          ON d.id_dispositivo = r.id_dispositivo

        WHERE d.id_apartamento = ?

          AND r.inicio_ms <= ?

          AND (
              r.fin_ms IS NULL
              OR r.fin_ms > ?
          )
    """, (
        id_apartamento,
        ahora_ms,
        ahora_ms
    )).fetchone()

    return float(fila[0])


# =====================================================
# OBTENER RESUMEN ENERGÉTICO POR RANGO
# =====================================================

def obtener_resumen_rango(
    conexion: sqlite3.Connection,
    id_apartamento: int,
    inicio_ms: int,
    fin_ms: int,
    ahora_ms: int | None = None
) -> dict:

    validar_apartamento(
        conexion,
        id_apartamento
    )

    if fin_ms <= inicio_ms:
        raise ValueError("Rango de fechas inválido.")

    if ahora_ms is None:
        ahora_ms = obtener_ahora_ms()

    # Evitar calcular consumos correspondientes al futuro.

    fin_real = max(
        inicio_ms,
        min(fin_ms, ahora_ms)
    )

    # -------------------------------------------------
    # CONSULTAR TARIFAS DEL APARTAMENTO
    # -------------------------------------------------

    tarifas = [

        (int(fila[0]), float(fila[1]))

        for fila in conexion.execute("""
            SELECT
                vigente_desde_ms,
                precio_kwh

            FROM tarifa_electrica

            WHERE id_apartamento = ?
              AND vigente_desde_ms < ?

            ORDER BY vigente_desde_ms
        """, (
            id_apartamento,
            fin_real
        )).fetchall()

    ]

    hay_tarifa = bool(tarifas)

    # -------------------------------------------------
    # CONSULTAR DISPOSITIVOS DEL APARTAMENTO
    # -------------------------------------------------

    dispositivos = {}

    habitaciones = {}

    filas = conexion.execute("""
        SELECT
            id_dispositivo,
            id_habitacion,
            clave

        FROM dispositivos

        WHERE id_apartamento = ?

        ORDER BY id_dispositivo
    """, (id_apartamento,)).fetchall()

    for id_dispositivo, id_habitacion, clave in filas:

        dispositivos[id_dispositivo] = {

            "id_dispositivo": id_dispositivo,

            "id_habitacion": id_habitacion,

            "dispositivo": clave,

            **nuevo_acumulador()
        }

        if id_habitacion not in habitaciones:

            habitaciones[id_habitacion] = {
                "id_habitacion": id_habitacion,
                **nuevo_acumulador()
            }

    total = nuevo_acumulador()

    # -------------------------------------------------
    # CONSULTAR INTERVALOS QUE COINCIDEN CON EL PERIODO
    # -------------------------------------------------

    registros = conexion.execute("""
        SELECT
            r.id_dispositivo,
            r.inicio_ms,
            r.fin_ms,
            r.potencia_w

        FROM registro_energetico AS r

        JOIN dispositivos AS d
          ON d.id_dispositivo = r.id_dispositivo

        WHERE d.id_apartamento = ?

          AND r.inicio_ms < ?

          AND (
              r.fin_ms IS NULL
              OR r.fin_ms > ?
          )

        ORDER BY r.inicio_ms
    """, (
        id_apartamento,
        fin_real,
        inicio_ms
    )).fetchall()

    # -------------------------------------------------
    # CALCULAR CONSUMO DE CADA INTERVALO
    # -------------------------------------------------

    for id_dispositivo, inicio, fin, potencia in registros:

        inicio_intervalo = max(
            inicio,
            inicio_ms
        )

        fin_intervalo = min(
            fin if fin is not None else fin_real,
            fin_real
        )

        if fin_intervalo <= inicio_intervalo:
            continue

        consumo, costo, sin_tarifa = calcular_intervalo(

            potencia,

            inicio_intervalo,

            fin_intervalo,

            tarifas

        )

        dispositivo = dispositivos[id_dispositivo]

        id_habitacion = dispositivo["id_habitacion"]

        acumular_resultado(
            dispositivo,
            consumo,
            costo,
            sin_tarifa
        )

        acumular_resultado(
            habitaciones[id_habitacion],
            consumo,
            costo,
            sin_tarifa
        )

        acumular_resultado(
            total,
            consumo,
            costo,
            sin_tarifa
        )

    # -------------------------------------------------
    # PREPARAR CONSUMO POR DISPOSITIVO
    # -------------------------------------------------

    # Potencia instantánea por dispositivo: incluye los movimientos
    # transitorios, sin duplicar perfiles ni fórmulas en el frontend.
    potencias_actuales = dict(conexion.execute("""
        SELECT r.id_dispositivo, SUM(r.potencia_w)
        FROM registro_energetico AS r
        JOIN dispositivos AS d
          ON d.id_dispositivo = r.id_dispositivo
        WHERE d.id_apartamento = ?
          AND r.inicio_ms <= ?
          AND (r.fin_ms IS NULL OR r.fin_ms > ?)
        GROUP BY r.id_dispositivo
    """, (id_apartamento, ahora_ms, ahora_ms)).fetchall())

    resultado_dispositivos = []

    for datos in dispositivos.values():

        resultado = {

            "id_dispositivo":
                datos["id_dispositivo"],

            "id_habitacion":
                datos["id_habitacion"],

            "dispositivo":
                datos["dispositivo"],

            "potencia_actual_w":
                potencias_actuales.get(datos["id_dispositivo"]),

            **preparar_resultado(
                datos,
                hay_tarifa
            ),

            "participacion_pct":
                calcular_porcentaje(
                    datos["consumo_kwh"],
                    total["consumo_kwh"]
                )

        }

        resultado_dispositivos.append(resultado)

    resultado_dispositivos.sort(

        key=lambda d: d["consumo_kwh"],

        reverse=True

    )

    # -------------------------------------------------
    # PREPARAR CONSUMO POR HABITACIÓN
    # -------------------------------------------------

    resultado_habitaciones = []

    for datos in habitaciones.values():

        resultado_habitaciones.append({

            "id_habitacion":
                datos["id_habitacion"],

            **preparar_resultado(
                datos,
                hay_tarifa
            ),

            "participacion_pct":
                calcular_porcentaje(
                    datos["consumo_kwh"],
                    total["consumo_kwh"]
                )

        })

    # -------------------------------------------------
    # RESULTADO GENERAL
    # -------------------------------------------------

    return {

        "id_apartamento": id_apartamento,

        "inicio_ms": inicio_ms,

        "fin_ms": fin_real,

        "datos_disponibles":
            total["intervalos"] > 0,

        "tarifa_registrada": hay_tarifa,

        "potencia_actual_w":
            obtener_potencia_actual(
                conexion,
                id_apartamento,
                ahora_ms
            ),

        **preparar_resultado(
            total,
            hay_tarifa
        ),

        "por_dispositivo":
            resultado_dispositivos,

        "por_habitacion":
            resultado_habitaciones

    }


# =====================================================
# CONSULTAR POR PERIODO PREDEFINIDO
# =====================================================

def obtener_resumen_periodo(
    conexion: sqlite3.Connection,
    id_apartamento: int,
    periodo: str = "hoy",
    ahora_ms: int | None = None
) -> dict:

    if ahora_ms is None:
        ahora_ms = obtener_ahora_ms()

    inicio_ms, fin_ms = obtener_limites_periodo(
        periodo,
        ahora_ms
    )

    resultado = obtener_resumen_rango(
        conexion,
        id_apartamento,
        inicio_ms,
        fin_ms,
        ahora_ms
    )

    resultado["periodo"] = periodo

    return resultado
