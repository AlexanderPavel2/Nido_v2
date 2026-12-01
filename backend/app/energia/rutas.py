
from contextlib import contextmanager, closing
from datetime import datetime, timedelta
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response
)

from pydantic import BaseModel, Field

from backend.app.db import conectar

from backend.app.energia.calculos import (
    ZONA_PERU,
    obtener_ahora_ms,
    obtener_limites_periodo
)

from backend.app.energia.servicios import (
    obtener_resumen_periodo,
    obtener_resumen_rango
)

from backend.app.energia.configuracion import (
    obtener_tarifa,
    guardar_tarifa,
    obtener_presupuesto,
    guardar_presupuesto,
    obtener_inicio_registro
)


Periodo = Literal["hoy", "semana", "mes"]

DIA_MS = 86_400_000
HORA_MS = 3_600_000


# =====================================================
# MODELOS DE DATOS
# =====================================================

class ConfiguracionTarifa(BaseModel):

    precio_kwh: float = Field(
        gt=0,
        le=100,
        allow_inf_nan=False
    )

    aplicar_desde_inicio: bool = False


class ConfiguracionPresupuesto(BaseModel):

    limite_soles: float = Field(
        gt=0,
        le=1000000,
        allow_inf_nan=False
    )


# =====================================================
# CONEXIONES Y TRANSACCIONES
# =====================================================

@contextmanager
def conexion_energia(escritura=False):

    with closing(conectar()) as conexion:

        conexion.execute("PRAGMA foreign_keys = ON")

        if not escritura:
            conexion.execute("PRAGMA query_only = ON")

        try:

            if escritura:
                conexion.execute("BEGIN IMMEDIATE")
            else:
                conexion.execute("BEGIN")

            yield conexion

            if escritura:
                conexion.commit()
            else:
                conexion.rollback()

        except ValueError as error:

            conexion.rollback()

            raise HTTPException(
                status_code=400,
                detail=str(error)
            ) from error

        except Exception:

            conexion.rollback()
            raise


def evitar_cache(response: Response):

    response.headers["Cache-Control"] = "no-store"


# =====================================================
# CREAR ROUTER ENERGÉTICO
# =====================================================

def crear_router_energia(
    requerir_cuenta,
    verificar_peticion_de_control
):

    router = APIRouter(
        prefix="/energia",
        tags=["Gestión energética"],
        dependencies=[Depends(evitar_cache)]
    )

    # =================================================
    # 1. RESUMEN GENERAL
    # =================================================

    @router.get("/resumen")
    def resumen(
        periodo: Periodo = "mes",
        cuenta: dict = Depends(requerir_cuenta)
    ):

        id_apartamento = cuenta["id_apartamento"]

        with conexion_energia() as conexion:

            resultado = obtener_resumen_periodo(
                conexion,
                id_apartamento,
                periodo
            )

            resultado["inicio_registro_ms"] = (
                obtener_inicio_registro(
                    conexion,
                    id_apartamento
                )
            )

        return resultado

    # =================================================
    # 2. CONSUMO POR DISPOSITIVO
    # =================================================

    @router.get("/dispositivos")
    def dispositivos(
        periodo: Periodo = "mes",
        cuenta: dict = Depends(requerir_cuenta)
    ):

        with conexion_energia() as conexion:

            datos = obtener_resumen_periodo(
                conexion,
                cuenta["id_apartamento"],
                periodo
            )

        return {
            "id_apartamento": datos["id_apartamento"],
            "periodo": periodo,
            "consumo_total_kwh": datos["consumo_kwh"],
            "dispositivos": datos["por_dispositivo"]
        }

    # =================================================
    # 3. CONSUMO POR AMBIENTE
    # =================================================

    @router.get("/ambientes")
    def ambientes(
        periodo: Periodo = "mes",
        cuenta: dict = Depends(requerir_cuenta)
    ):

        with conexion_energia() as conexion:

            datos = obtener_resumen_periodo(
                conexion,
                cuenta["id_apartamento"],
                periodo
            )

        return {
            "id_apartamento": datos["id_apartamento"],
            "periodo": periodo,
            "consumo_total_kwh": datos["consumo_kwh"],
            "ambientes": datos["por_habitacion"]
        }

    # =================================================
    # 4. HISTORIAL ENERGÉTICO
    # =================================================

    @router.get("/historial")
    def historial(
        periodo: Periodo = "semana",
        cuenta: dict = Depends(requerir_cuenta)
    ):

        ahora_ms = obtener_ahora_ms()

        inicio, fin = obtener_limites_periodo(
            periodo,
            ahora_ms
        )

        paso = HORA_MS if periodo == "hoy" else DIA_MS

        registros = []

        id_apartamento = cuenta["id_apartamento"]

        with conexion_energia() as conexion:

            cursor = inicio

            while cursor < min(fin, ahora_ms):

                siguiente = min(
                    cursor + paso,
                    fin
                )

                datos = obtener_resumen_rango(
                    conexion,
                    id_apartamento,
                    cursor,
                    siguiente,
                    ahora_ms
                )

                fecha = datetime.fromtimestamp(
                    cursor / 1000,
                    ZONA_PERU
                )

                registros.append({

                    "fecha": fecha.isoformat(),

                    "etiqueta": fecha.strftime(
                        "%H:%M"
                        if periodo == "hoy"
                        else "%d/%m"
                    ),

                    "consumo_kwh":
                        datos["consumo_kwh"]
                        if datos["datos_disponibles"]
                        else None,

                    "costo_soles":
                        datos["costo_soles"],

                    "datos_disponibles":
                        datos["datos_disponibles"]

                })

                cursor = siguiente

        return {
            "id_apartamento": id_apartamento,
            "periodo": periodo,
            "agrupacion":
                "hora" if periodo == "hoy" else "dia",
            "historial": registros
        }

    # =================================================
    # 5. COMPARACIÓN ENTRE PERIODOS
    # =================================================

    @router.get("/comparacion")
    def comparacion(
        periodo: Periodo = "mes",
        cuenta: dict = Depends(requerir_cuenta)
    ):

        ahora_ms = obtener_ahora_ms()

        inicio, fin = obtener_limites_periodo(
            periodo,
            ahora_ms
        )

        # Un milisegundo antes del periodo actual
        # pertenece al periodo anterior.

        inicio_anterior, fin_anterior = (
            obtener_limites_periodo(
                periodo,
                inicio - 1
            )
        )

        duracion = min(
            ahora_ms - inicio,
            fin_anterior - inicio_anterior
        )

        id_apartamento = cuenta["id_apartamento"]

        if duracion <= 0:

            return {
                "periodo": periodo,
                "comparacion_disponible": False,
                "variacion_pct": None
            }

        with conexion_energia() as conexion:

            actual = obtener_resumen_rango(
                conexion,
                id_apartamento,
                inicio,
                inicio + duracion,
                ahora_ms
            )

            anterior = obtener_resumen_rango(
                conexion,
                id_apartamento,
                inicio_anterior,
                inicio_anterior + duracion,
                ahora_ms
            )

            inicio_registro = obtener_inicio_registro(
                conexion,
                id_apartamento
            )

        disponible = (
            inicio_registro is not None
            and inicio_registro <= inicio_anterior
            and actual["datos_disponibles"]
            and anterior["datos_disponibles"]
        )

        consumo_actual = actual["consumo_kwh"]
        consumo_anterior = anterior["consumo_kwh"]

        variacion = None

        if disponible and consumo_anterior > 0:

            variacion = (
                (consumo_actual - consumo_anterior)
                / consumo_anterior
            ) * 100

        return {

            "id_apartamento": id_apartamento,

            "periodo": periodo,

            "comparacion_disponible": disponible,

            "duracion_comparada_ms": duracion,

            "consumo_actual_kwh":
                consumo_actual
                if actual["datos_disponibles"]
                else None,

            "consumo_anterior_kwh":
                consumo_anterior
                if anterior["datos_disponibles"]
                else None,

            "variacion_pct": variacion
        }

    # =================================================
    # 6. PROYECCIÓN MENSUAL
    # =================================================

    @router.get("/proyeccion")
    def proyeccion(
        cuenta: dict = Depends(requerir_cuenta)
    ):

        ahora_ms = obtener_ahora_ms()

        inicio_mes, fin_mes = obtener_limites_periodo(
            "mes",
            ahora_ms
        )

        id_apartamento = cuenta["id_apartamento"]

        with conexion_energia() as conexion:

            datos = obtener_resumen_periodo(
                conexion,
                id_apartamento,
                "mes",
                ahora_ms
            )

            inicio_registro = obtener_inicio_registro(
                conexion,
                id_apartamento
            )

            tarifa = obtener_tarifa(
                conexion,
                id_apartamento,
                ahora_ms
            )

        resultado = {

            "id_apartamento": id_apartamento,

            "consumo_acumulado_kwh":
                datos["consumo_kwh"],

            "proyeccion_disponible": False,

            "consumo_proyectado_kwh": None,

            "costo_proyectado_soles": None,

            "horas_observadas": 0
        }

        if inicio_registro is None:
            return resultado

        inicio_observado = max(
            inicio_mes,
            inicio_registro
        )

        duracion = ahora_ms - inicio_observado

        resultado["horas_observadas"] = (
            max(0, duracion) / HORA_MS
        )

        # Exigir al menos 24 horas de observación.

        if (
            duracion < DIA_MS
            or not datos["datos_disponibles"]
        ):
            return resultado

        promedio_por_ms = (
            datos["consumo_kwh"] / duracion
        )

        tiempo_restante = max(
            0,
            fin_mes - ahora_ms
        )

        consumo_futuro = (
            promedio_por_ms * tiempo_restante
        )

        resultado["proyeccion_disponible"] = True

        resultado["consumo_proyectado_kwh"] = (
            datos["consumo_kwh"] + consumo_futuro
        )

        if (
            tarifa["configurada"]
            and datos["costo_soles"] is not None
        ):

            resultado["costo_proyectado_soles"] = (
                datos["costo_soles"]
                + consumo_futuro * tarifa["precio_kwh"]
            )

        resultado["metodo"] = (
            "Promedio observado más consumo "
            "estimado para el resto del mes"
        )

        return resultado

    # =================================================
    # 7. CONSULTAR TARIFA
    # =================================================

    @router.get("/tarifa")
    def consultar_tarifa(
        cuenta: dict = Depends(requerir_cuenta)
    ):

        with conexion_energia() as conexion:

            return obtener_tarifa(
                conexion,
                cuenta["id_apartamento"]
            )

    # =================================================
    # 8. CONFIGURAR TARIFA
    # =================================================

    @router.put("/tarifa")
    def actualizar_tarifa(
        datos: ConfiguracionTarifa,
        request: Request,
        cuenta: dict = Depends(requerir_cuenta)
    ):

        verificar_peticion_de_control(request)

        with conexion_energia(
            escritura=True
        ) as conexion:

            resultado = guardar_tarifa(
                conexion,
                cuenta["id_apartamento"],
                datos.precio_kwh,
                datos.aplicar_desde_inicio
            )

        return {
            "estado": "tarifa_configurada",
            "tarifa": resultado
        }

    # =================================================
    # 9. CONSULTAR PRESUPUESTO
    # =================================================

    @router.get("/presupuesto")
    def consultar_presupuesto(
        cuenta: dict = Depends(requerir_cuenta)
    ):

        id_apartamento = cuenta["id_apartamento"]

        ahora_ms = obtener_ahora_ms()

        periodo = datetime.fromtimestamp(
            ahora_ms / 1000,
            ZONA_PERU
        ).strftime("%Y-%m")

        with conexion_energia() as conexion:

            presupuesto = obtener_presupuesto(
                conexion,
                id_apartamento,
                periodo
            )

            datos = obtener_resumen_periodo(
                conexion,
                id_apartamento,
                "mes",
                ahora_ms
            )

        gasto = datos["costo_soles"]

        limite = presupuesto["limite_soles"]

        porcentaje = None
        restante = None
        estado = "sin_configurar"

        if limite is not None:

            estado = "sin_datos"

            if gasto is not None:

                porcentaje = (gasto / limite) * 100

                restante = limite - gasto

                if porcentaje >= 100:
                    estado = "limite_alcanzado"

                elif porcentaje >= 80:
                    estado = "advertencia"

                else:
                    estado = "normal"

        return {

            **presupuesto,

            "gasto_soles": gasto,

            "restante_soles": restante,

            "porcentaje_utilizado": porcentaje,

            "estado": estado
        }

    # =================================================
    # 10. CONFIGURAR PRESUPUESTO
    # =================================================

    @router.put("/presupuesto")
    def actualizar_presupuesto(
        datos: ConfiguracionPresupuesto,
        request: Request,
        cuenta: dict = Depends(requerir_cuenta)
    ):

        verificar_peticion_de_control(request)

        with conexion_energia(
            escritura=True
        ) as conexion:

            resultado = guardar_presupuesto(
                conexion,
                cuenta["id_apartamento"],
                datos.limite_soles
            )

        return {
            "estado": "presupuesto_configurado",
            "presupuesto": resultado
        }

    return router
