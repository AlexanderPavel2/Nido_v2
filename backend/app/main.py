"""API principal de Nido 2.0 — autenticación y órdenes domóticas."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from backend.app.auth import autenticar_cuenta, obtener_cuenta_activa
from backend.app.db import inicializar_bd, obtener_dispositivos
from backend.app.domotica import ejecutar_accion
from backend.app.ia import interpretar_mensaje
from backend.app.conversacion import (
    inicializar_memoria,
    guardar_pendiente,
    obtener_pendiente,
    consumir_pendiente,
    eliminar_pendiente,
    accion_luz_sin_ubicacion,
    ubicacion_luz,
    es_cancelacion,
    parece_nueva_orden,
)

from backend.app.ordenes_multiples import (
    interpretar_lote,
    ejecutar_lote
)

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse

from typing import Literal


RAIZ = Path(__file__).resolve().parents[2]
load_dotenv(RAIZ / ".env")
CLAVE_SESION = os.getenv("NIDO_SESSION_SECRET", "").strip()
if len(CLAVE_SESION) < 32:
    raise RuntimeError("Configura NIDO_SESSION_SECRET (mínimo 32 caracteres) en .env.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    inicializar_bd()
    inicializar_memoria()
    yield


app = FastAPI(
    title="Nido - Agente Inteligente de Domótica",
    description="API de apartamentos inteligentes.",
    version="0.3.0",
    lifespan=lifespan,
)

# ==========================================
# ARCHIVOS DEL FRONTEND
# ==========================================

RUTA_FRONTEND = RAIZ / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=str(RUTA_FRONTEND)),
    name="static"
)

app.add_middleware(
    SessionMiddleware,
    secret_key=CLAVE_SESION,
    session_cookie="nido_session",
    max_age=3600,
    same_site="strict",
    https_only=False,  # SOLO desarrollo local sin HTTPS
)


class Credenciales(BaseModel):
    usuario: str = Field(min_length=3, max_length=30)
    contrasena: str = Field(min_length=1, max_length=128)


class MensajeUsuario(BaseModel):
    mensaje: str = Field(min_length=1, max_length=500)


class MensajeConversacion(BaseModel):
    sesion_id: str = Field(min_length=8, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    mensaje: str = Field(min_length=1, max_length=500)


# ==========================================
# MODELO PARA CONTROL MANUAL
# ==========================================

class OrdenManual(BaseModel):

    clave: Literal[
        "luz_sala",
        "luz_habitacion",
        "aire_acondicionado",
        "ventilador",
        "puerta_principal"
    ]

    accion: Literal[
        "encender",
        "apagar",
        "establecer",
        "aumentar",
        "disminuir",
        "abrir",
        "cerrar"
    ]

    valor: float | None = None


def verificar_origen(request: Request) -> None:
    origen = request.headers.get("origin")
    if origen and origen != str(request.base_url).rstrip("/"):
        raise HTTPException(status_code=403, detail="Origen no autorizado.")


def verificar_peticion_de_control(request: Request) -> None:
    verificar_origen(request)
    if request.headers.get("X-Nido-Request") != "frontend":
        raise HTTPException(status_code=403, detail="Solicitud de control no autorizada.")


def requerir_cuenta(request: Request) -> dict:
    cuenta = obtener_cuenta_activa(
        request.session.get("id_cuenta"),
        request.session.get("id_apartamento"),
    )
    if cuenta is None:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Debes iniciar sesión.")
    return cuenta


@app.get("/")
def inicio():
    return {"aplicacion": "Nido", "version": "0.3.0", "mensaje": "Bienvenido a Nido"}


@app.get("/health")
def verificar_servidor():
    return {"estado": "ok", "servicio": "backend", "mensaje": "FastAPI funciona correctamente"}


@app.post("/auth/local")
def iniciar_sesion(datos: Credenciales, request: Request):
    verificar_origen(request)
    cuenta = autenticar_cuenta(datos.usuario, datos.contrasena)
    if cuenta is None:
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos.")
    request.session.clear()
    request.session["id_cuenta"] = cuenta["id_cuenta"]
    request.session["id_apartamento"] = cuenta["id_apartamento"]
    return {
        "estado": "autenticado",
        "metodo": "local",
        "id_apartamento": cuenta["id_apartamento"],
        "usuario": cuenta["usuario"],
    }


@app.get("/auth/estado")
def estado_sesion(cuenta: dict = Depends(requerir_cuenta)):
    return {
        "autenticado": True,
        "metodo": "local",
        "id_apartamento": cuenta["id_apartamento"],
        "usuario": cuenta["usuario"],
    }


@app.post("/auth/salir")
def cerrar_sesion(request: Request):
    verificar_origen(request)
    request.session.clear()
    return {"estado": "sesion_cerrada"}


@app.get("/dispositivos")
def listar_dispositivos(cuenta: dict = Depends(requerir_cuenta)):
    return {
        "id_apartamento": cuenta["id_apartamento"],
        "dispositivos": obtener_dispositivos(cuenta["id_apartamento"]),
    }


def estados_por_clave(id_apartamento: int) -> dict:
    return {
        d["clave"]: d["estado"]
        for d in obtener_dispositivos(id_apartamento)
    }


@app.post("/asistente/interpretar")
def interpretar_orden(datos: MensajeUsuario, cuenta: dict = Depends(requerir_cuenta)):
    """Solo interpreta: no modifica el estado ni registra acciones."""
    try:
        decision = interpretar_mensaje(
            datos.mensaje, estados_por_clave(cuenta["id_apartamento"])
        )
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"interpretacion": decision.model_dump(), "ejecutado": False}


@app.post("/asistente/orden")
def ejecutar_orden(
    datos: MensajeUsuario,
    request: Request,
    cuenta: dict = Depends(requerir_cuenta),
):
    """Interpreta, valida y ejecuta dentro del apartamento autenticado."""
    verificar_peticion_de_control(request)
    id_apartamento = cuenta["id_apartamento"]

    
    # ======================================
    # DETECTAR VARIAS INSTRUCCIONES
    # ======================================

    try:

        lote = interpretar_lote(
            datos.mensaje,
            estados_por_clave(id_apartamento)
        )

        if lote is not None:

            ejecuciones = ejecutar_lote(
                id_apartamento,
                lote
            )

            detalles = []

            for item in ejecuciones:

                dispositivo = item["dispositivo"]
                accion = item["accion"]
                estado = item["estado_nuevo"]

                if (
                    dispositivo == "aire_acondicionado"
                    and accion in {
                        "establecer",
                        "aumentar",
                        "disminuir"
                    }
                ):
                    detalle = (
                        f"{dispositivo}: "
                        f"{estado['temperatura']} °C"
                    )

                elif (
                    dispositivo == "ventilador"
                    and accion in {
                        "aumentar",
                        "disminuir"
                    }
                ):
                    detalle = (
                        f"{dispositivo}: "
                        f"velocidad {estado['velocidad']}"
                    )

                else:
                    detalle = (
                        f"{dispositivo}: {accion}"
                    )

                detalles.append(detalle)

            hubo_cambios = any(
                item["resultado"] == "ejecutado"
                for item in ejecuciones
            )

            return {
                "estado": (
                    "ejecutado"
                    if hubo_cambios
                    else "sin_cambios"
                ),
                "respuesta": (
                    f"Procesé {len(ejecuciones)} acciones: "
                    + "; ".join(detalles) + "."
                ),
                "ejecuciones": ejecuciones
            }

    except ValueError as error:

        return {
            "estado": "no_ejecutado",
            "respuesta": (
                str(error)
                + " No se aplicó ninguna acción "
                "del conjunto."
            )
        }

    except RuntimeError as error:

        raise HTTPException(
            status_code=503,
            detail=str(error)
        ) from error


    try:
        decision = interpretar_mensaje(
            datos.mensaje, estados_por_clave(id_apartamento)
        )
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    if decision.dispositivo is None or decision.accion is None:
        es_luz = "luz" in decision.intencion.lower()
        return {
            "estado": "requiere_aclaracion",
            "respuesta": (
                "¿Quieres controlar la luz de la sala o la de la habitación?"
                if es_luz else
                "Necesito que indiques el dispositivo y la acción con más claridad."
            ),
            "interpretacion": decision.model_dump(),
        }

    try:
        ejecucion = ejecutar_accion(
            id_apartamento,
            decision.dispositivo,
            decision.accion,
            decision.valor,
        )
    except ValueError as error:
        return {
            "estado": "no_ejecutado",
            "respuesta": str(error),
            "interpretacion": decision.model_dump(),
        }

    nuevo = ejecucion["estado_nuevo"]
    if decision.dispositivo == "aire_acondicionado" and decision.accion in {
        "establecer", "aumentar", "disminuir"
    }:
        respuesta = f"Temperatura ajustada a {nuevo['temperatura']} °C."
    else:
        respuesta = "Acción aplicada correctamente al dispositivo virtual."

    return {
        "estado": ejecucion["resultado"],
        "respuesta": respuesta,
        "interpretacion": decision.model_dump(),
        "ejecucion": ejecucion,
    }


@app.post("/asistente/conversar")
def conversar(
    datos: MensajeConversacion,
    request: Request,
    cuenta: dict = Depends(requerir_cuenta),
):
    """Recuerda una petición de luz incompleta por apartamento y sesion_id.

    No almacena el historial completo del chat. Solo una aclaración pendiente
    que caduca en 5 minutos. El apartamento siempre se toma de la sesión.
    """
    verificar_peticion_de_control(request)
    id_apartamento = cuenta["id_apartamento"]
    sesion_id = datos.sesion_id
    mensaje = datos.mensaje.strip()

    if not mensaje:
        raise HTTPException(status_code=422, detail="El mensaje está vacío.")

    pendiente = obtener_pendiente(id_apartamento, sesion_id)

    if es_cancelacion(mensaje):
        if pendiente is not None:
            eliminar_pendiente(id_apartamento, sesion_id)
        return {
            "estado": "cancelado" if pendiente else "sin_pendiente",
            "respuesta": "Solicitud cancelada." if pendiente else "No hay ninguna solicitud pendiente.",
        }

    if pendiente is not None:
        luz = ubicacion_luz(mensaje)
        if luz is not None:
            # Consumir de forma atómica para evitar ejecutar dos veces
            # la misma petición ante solicitudes simultáneas.
            solicitud = consumir_pendiente(id_apartamento, sesion_id)
            if solicitud is None:
                return {
                    "estado": "sin_pendiente",
                    "respuesta": "La solicitud caducó. Indica de nuevo la orden completa.",
                }

            try:
                ejecucion = ejecutar_accion(
                    id_apartamento, luz, solicitud["accion"]
                )
            except ValueError as error:
                return {
                    "estado": "no_ejecutado",
                    "respuesta": str(error),
                }

            nombre_luz = "sala" if luz == "luz_sala" else "habitación"
            verbo = "encendida" if solicitud["accion"] == "encender" else "apagada"
            return {
                "estado": ejecucion["resultado"],
                "respuesta": f"Luz de la {nombre_luz} {verbo}.",
                "interpretacion": {
                    "intencion": "Orden de luz completada con aclaración",
                    "dispositivo": luz,
                    "accion": solicitud["accion"],
                    "valor": None,
                },
                "ejecucion": ejecucion,
            }

        # El usuario puede cambiar de orden sin ejecutar la anterior.
        if not parece_nueva_orden(mensaje):
            return {
                "estado": "requiere_aclaracion",
                "respuesta": "Necesito que elijas una luz: sala o habitación.",
            }

        eliminar_pendiente(id_apartamento, sesion_id)

    accion = accion_luz_sin_ubicacion(mensaje)
    if accion is not None:
        guardar_pendiente(id_apartamento, sesion_id, accion, mensaje)
        return {
            "estado": "requiere_aclaracion",
            "respuesta": "¿Quieres controlar la luz de la sala o la de la habitación?",
            "interpretacion": {
                "intencion": "Falta indicar la ubicación de la luz",
                "dispositivo": None,
                "accion": None,
                "valor": None,
            },
        }

    # Una respuesta aislada de ubicación no es una orden por sí sola.
    if ubicacion_luz(mensaje) is not None:
        return {
            "estado": "sin_pendiente",
            "respuesta": "No hay una orden pendiente. Indica qué deseas hacer con esa luz.",
        }

    # Reutilizar la ruta existente: una orden clara se interpreta y ejecuta
    # sin duplicar Ollama ni la lógica del motor domótico.
    return ejecutar_orden(MensajeUsuario(mensaje=mensaje), request, cuenta)


# ==========================================
# INICIO DE SESIÓN WEB
# ==========================================

@app.get("/login", include_in_schema=False)
def mostrar_login(request: Request):

    cuenta = obtener_cuenta_activa(
        request.session.get("id_cuenta"),
        request.session.get("id_apartamento")
    )

    if cuenta is not None:
        return RedirectResponse(
            url="/panel",
            status_code=303
        )

    return FileResponse(
        str(RUTA_FRONTEND / "login.html")
    )


# ==========================================
# PANEL PRIVADO DE NIDO
# ==========================================

@app.get("/panel", include_in_schema=False)
def mostrar_panel(request: Request):

    cuenta = obtener_cuenta_activa(
        request.session.get("id_cuenta"),
        request.session.get("id_apartamento")
    )

    if cuenta is None:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    return FileResponse(
        str(RUTA_FRONTEND / "panel.html")
    )


# ==========================================
# CONTROL MANUAL DE DISPOSITIVOS
# ==========================================

@app.post("/control/manual")
def controlar_dispositivo_manual(
    datos: OrdenManual,
    request: Request,
    cuenta: dict = Depends(requerir_cuenta)
):

    # Comprobar que la solicitud sea autorizada.
    verificar_peticion_de_control(request)

    # Nunca aceptar el apartamento desde el navegador.
    id_apartamento = cuenta["id_apartamento"]

    try:

        # Utilizar el motor domótico existente.
        ejecucion = ejecutar_accion(
            id_apartamento,
            datos.clave,
            datos.accion,
            datos.valor
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    resultado = ejecucion["resultado"]

    return {
        "estado": resultado,
        "respuesta": (
            "Acción ejecutada correctamente."
            if resultado == "ejecutado"
            else "El dispositivo ya tenía ese estado."
        ),
        "ejecucion": ejecucion
    }

# ==========================================
# PÁGINA PRIVADA: MI AMBIENTE
# ==========================================

@app.get("/ambiente", include_in_schema=False)
def mostrar_ambiente(request: Request):

    cuenta = obtener_cuenta_activa(
        request.session.get("id_cuenta"),
        request.session.get("id_apartamento")
    )

    if cuenta is None:

        return RedirectResponse(
            url="/login",
            status_code=303
        )

    return FileResponse(
        str(RUTA_FRONTEND / "ambiente.html")
    )
