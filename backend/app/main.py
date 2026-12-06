
"""Nido 2.0: backend principal."""

import os

from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Request,
    Response
)

from fastapi.responses import (
    FileResponse,
    RedirectResponse,
    HTMLResponse
)

from fastapi.staticfiles import StaticFiles

from pydantic import (
    BaseModel,
    Field,
    SecretStr
)

from starlette.middleware.sessions import (
    SessionMiddleware
)

from backend.app.auth import (
    autenticar_cuenta,
    obtener_cuenta_activa
)

from backend.app.db import (
    inicializar_bd,
    obtener_dispositivos,
    conectar
)

from backend.app.energia.rutas import (
    crear_router_energia
)

from backend.app.configuracion_usuario import (
    crear_router_configuracion_usuario,
    apariencia_cuenta
)

from backend.app.admin_db import (
    inicializar_bd_administracion
)

from backend.app.admin_auth import (
    autenticar_admin,
    obtener_admin_activo
)

from backend.app.admin_provision import (
    crear_cliente_apartamento
)

from backend.app.admin_clientes import (
    CuentaNoEncontrada,
    listar_clientes_admin,
    cambiar_estado_cuenta_admin,
    restablecer_contrasena_cuenta_admin
)

from backend.app.admin_panel import (
    ClienteNoEncontrado,
    obtener_resumen_negocio,
    actualizar_cliente_apartamento
)

from backend.app.domotica import ejecutar_accion
from backend.app.energia.asistente import resolver_energia

from backend.app.ia import (
    interpretar_mensaje,
    es_mensaje_general,
    responder_general
)

from backend.app.ordenes_multiples import (
    interpretar_lote,
    ejecutar_lote
)

from backend.app.conversacion import (
    inicializar_memoria,
    guardar_pendiente,
    obtener_pendiente,
    consumir_pendiente,
    eliminar_pendiente,
    accion_luz_sin_ubicacion,
    ubicacion_luz,
    es_cancelacion,
    parece_nueva_orden
)

from backend.app.memoria_contextual import (
    inicializar_memoria_contextual,
    consultar_memoria_contextual,
    registrar_interaccion,
    interpretar_seguimiento,
    respuesta_estado_actual
)


# ==========================================
# CONFIGURACIÓN
# ==========================================

RAIZ = Path(__file__).resolve().parents[2]

RUTA_FRONTEND = RAIZ / "frontend"

load_dotenv(
    RAIZ / ".env"
)

CLAVE_SESION = os.getenv(
    "NIDO_SESSION_SECRET",
    ""
).strip()

if len(CLAVE_SESION) < 32:

    raise RuntimeError(
        "Configura NIDO_SESSION_SECRET "
        "(32 caracteres o más) en .env."
    )


# ==========================================
# INICIALIZAR SQLITE
# ==========================================


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Tablas principales del hogar.
    inicializar_bd()

    # Tablas de administración del negocio.
    inicializar_bd_administracion()

    # Aclaraciones temporales del asistente.
    inicializar_memoria()

    # Memoria de conversaciones.
    inicializar_memoria_contextual()

    yield



# ==========================================
# CREAR FASTAPI
# ==========================================

app = FastAPI(
    title="Nido - Domótica Inteligente",
    version="0.5.4",
    lifespan=lifespan
)


# ==========================================
# SESIONES
# ==========================================

app.add_middleware(
    SessionMiddleware,

    secret_key=CLAVE_SESION,

    session_cookie="nido_session",

    max_age=3600,

    same_site="strict",

    # Solo desarrollo local sin HTTPS.
    https_only=False
)


# ==========================================
# ARCHIVOS ESTÁTICOS
# ==========================================

app.mount(
    "/static",
    StaticFiles(
        directory=str(RUTA_FRONTEND)
    ),
    name="static"
)


# ==========================================
# MODELOS DE DATOS
# ==========================================

class Credenciales(BaseModel):

    usuario: str = Field(
        min_length=3,
        max_length=30
    )

    contrasena: str = Field(
        min_length=1,
        max_length=128
    )


class MensajeUsuario(BaseModel):

    mensaje: str = Field(
        min_length=1,
        max_length=500
    )


class MensajeConversacion(MensajeUsuario):

    sesion_id: str = Field(
        min_length=8,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$"
    )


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


# ==========================================
# MODELOS DE ADMINISTRACIÓN
# ==========================================

class CredencialesAdmin(BaseModel):

    usuario: str = Field(
        min_length=3,
        max_length=30
    )

    contrasena: SecretStr


class RegistroClienteAdmin(BaseModel):

    nombre_cliente: str = Field(
        min_length=2,
        max_length=100
    )

    correo: str | None = Field(
        default=None,
        max_length=120
    )

    telefono: str | None = Field(
        default=None,
        max_length=30
    )

    codigo_apartamento: str = Field(
        min_length=3,
        max_length=24,
        pattern=r"^[A-Za-z0-9-]+$"
    )

    nombre_apartamento: str = Field(
        min_length=2,
        max_length=100
    )

    usuario: str = Field(
        min_length=3,
        max_length=30,
        pattern=r"^[A-Za-z0-9_.-]+$"
    )

    contrasena_inicial: SecretStr = Field(
        min_length=12,
        max_length=128
    )


# ==========================================
# ESTADO DE CUENTA DOMÉSTICA
# ==========================================

class CambioEstadoCuentaAdmin(BaseModel):

    activa: bool


# ==========================================
# NUEVA CONTRASEÑA DOMÉSTICA
# ==========================================

class NuevaContrasenaCuentaAdmin(BaseModel):

    nueva_contrasena: SecretStr = Field(
        min_length=12,
        max_length=128
    )


# ==========================================
# EDICIÓN DE CLIENTE Y APARTAMENTO
# ==========================================

class EditarClienteAdmin(BaseModel):

    nombre_cliente: str = Field(
        min_length=2,
        max_length=100
    )

    nombre_apartamento: str = Field(
        min_length=2,
        max_length=100
    )

    correo: str | None = Field(
        default=None,
        max_length=120
    )

    telefono: str | None = Field(
        default=None,
        max_length=30
    )

# ==========================================
# SEGURIDAD DE PETICIONES
# ==========================================

def verificar_origen(request: Request):

    origen = request.headers.get(
        "origin"
    )

    esperado = str(
        request.base_url
    ).rstrip("/")

    if origen and origen != esperado:

        raise HTTPException(
            status_code=403,
            detail="Origen no autorizado."
        )


def verificar_peticion_de_control(
    request: Request
):

    verificar_origen(request)

    if request.headers.get(
        "X-Nido-Request"
    ) != "frontend":

        raise HTTPException(
            status_code=403,
            detail="Solicitud de control no autorizada."
        )


# ==========================================
# VERIFICAR CUENTA
# ==========================================

def requerir_cuenta(
    request: Request
) -> dict:

    cuenta = obtener_cuenta_activa(
        request.session.get("id_cuenta"),
        request.session.get("id_apartamento")
    )

    if cuenta is None:

        request.session.clear()

        raise HTTPException(
            status_code=401,
            detail="Debes iniciar sesión."
        )

    return cuenta

# ==========================================
# REGISTRAR API ENERGÉTICA
# ==========================================

app.include_router(
    crear_router_energia(
        requerir_cuenta,
        verificar_peticion_de_control
    )
)

# ==========================================
# REGISTRAR API DE CONFIGURACIÓN DEL USUARIO
# ==========================================

app.include_router(
    crear_router_configuracion_usuario(
        requerir_cuenta,
        verificar_peticion_de_control
    )
)

# ==========================================
# VERIFICAR ADMINISTRADOR
# ==========================================

def requerir_admin(
    request: Request
) -> dict:

    administrador = obtener_admin_activo(
        request.session.get("id_admin_negocio")
    )

    if administrador is None:

        raise HTTPException(
            status_code=401,
            detail="Acceso administrativo requerido."
        )

    return administrador

# ==========================================
# PÁGINAS PRIVADAS
# ==========================================


def pagina_privada(
    request: Request,
    nombre: str
):

    cuenta = obtener_cuenta_activa(
        request.session.get("id_cuenta"),
        request.session.get("id_apartamento")
    )

    if cuenta is None:

        return RedirectResponse(
            "/login",
            status_code=303
        )

    # Páginas que utilizan temas personalizados.
    paginas_personalizadas = {
        "panel.html",
        "ambiente.html",
        "energia.html",
        "configuracion.html"
    }

    if nombre not in paginas_personalizadas:

        return FileResponse(
            str(RUTA_FRONTEND / nombre),
            headers={
                "Cache-Control": "no-store"
            }
        )

    # Recuperar el tema antes de enviar el HTML.
    try:

        apariencia = apariencia_cuenta(cuenta)

        tema = apariencia.get(
            "tema",
            "original"
        )

    except HTTPException as error:

        if error.status_code == 401:

            return RedirectResponse(
                "/login",
                status_code=303
            )

        if error.status_code != 503:
            raise

        tema = None

    # Validar las tonalidades permitidas.
    temas_permitidos = {
        "original",
        "salvia",
        "arena",
        "azul",
        "nocturno"
    }

    # Leer la página solicitada.
    contenido = (
        RUTA_FRONTEND / nombre
    ).read_text(encoding="utf-8")

    # Incorporar la apariencia directamente al HTML.
    if tema in temas_permitidos:

        contenido = contenido.replace(
            '<html lang="es">',
            f'<html lang="es" data-nido-tema="{tema}">',
            1
        )

    return HTMLResponse(
        content=contenido,
        headers={
            "Cache-Control": "no-store"
        }
    )



# ==========================================
# ESTADOS DEL APARTAMENTO
# ==========================================

def estados_por_clave(
    id_apartamento: int
) -> dict:

    return {
        dispositivo["clave"]: dispositivo["estado"]

        for dispositivo in obtener_dispositivos(
            id_apartamento
        )
    }


# ==========================================
# GUARDAR RESPUESTA EN LA MEMORIA
# ==========================================

def devolver_y_recordar(
    id_apartamento: int,
    sesion_id: str,
    mensaje: str,
    resultado: dict
) -> dict:

    registrar_interaccion(
        id_apartamento,
        sesion_id,
        mensaje,
        resultado
    )

    return resultado


# ==========================================
# RESPUESTA DE UNA ACCIÓN
# ==========================================

def respuesta_ejecucion(
    ejecucion: dict
) -> str:

    clave = ejecucion["dispositivo"]

    accion = ejecucion["accion"]

    nuevo = ejecucion["estado_nuevo"]

    if (
        clave == "aire_acondicionado"
        and accion in {
            "establecer",
            "aumentar",
            "disminuir"
        }
    ):

        return (
            "Aire acondicionado: "
            f"{nuevo['temperatura']} °C."
        )

    if (
        clave == "ventilador"
        and accion in {
            "aumentar",
            "disminuir"
        }
    ):

        return (
            "Ventilador: "
            f"velocidad {nuevo['velocidad']}."
        )

    nombres = {
        "luz_sala": "Luz de la sala",
        "luz_habitacion": "Luz de la habitación",
        "aire_acondicionado": "Aire acondicionado",
        "ventilador": "Ventilador",
        "puerta_principal": "Puerta principal"
    }

    if accion in {
        "encender",
        "apagar"
    }:

        if clave.startswith("luz_"):

            estado = (
                "encendida"
                if nuevo["encendido"]
                else "apagada"
            )

        else:

            estado = (
                "encendido"
                if nuevo["encendido"]
                else "apagado"
            )

    elif accion in {
        "abrir",
        "cerrar"
    }:

        estado = (
            "abierta"
            if nuevo["abierta"]
            else "cerrada"
        )

    else:

        estado = accion

    return (
        f"{nombres.get(clave, clave)}: "
        f"{estado}."
    )


# ==========================================
# INICIO Y SALUD DEL SERVIDOR
# ==========================================

@app.get("/")
def inicio():

    return RedirectResponse(
        "/panel",
        status_code=303
    )


@app.get("/health")
def health():

    return {
        "estado": "ok",
        "servicio": "backend"
    }


# ==========================================
# PÁGINAS WEB
# ==========================================

@app.get("/login", include_in_schema=False)
def login_web(request: Request):

    cuenta = obtener_cuenta_activa(
        request.session.get("id_cuenta"),
        request.session.get("id_apartamento")
    )

    if cuenta:

        return RedirectResponse(
            "/panel",
            status_code=303
        )

    return FileResponse(
        str(RUTA_FRONTEND / "login.html"),
        headers={
            "Cache-Control": "no-store"
        }
    )


@app.get("/panel", include_in_schema=False)
def panel_web(request: Request):

    return pagina_privada(
        request,
        "panel.html"
    )


@app.get("/ambiente", include_in_schema=False)
def ambiente_web(request: Request):

    return pagina_privada(
        request,
        "ambiente.html"
    )

# ==========================================
# DASHBOARD ENERGÉTICO
# ==========================================

@app.get("/energia", include_in_schema=False)
def energia_web(request: Request):

    return pagina_privada(
        request,
        "energia.html"
    )


# ==========================================
# CONFIGURACIÓN DEL USUARIO
# ==========================================

@app.get("/configuracion", include_in_schema=False)
def configuracion_web(request: Request):

    return pagina_privada(
        request,
        "configuracion.html"
    )


# ==========================================
# PÁGINA DE LOGIN ADMINISTRATIVO
# ==========================================

@app.get(
    "/admin/login",
    include_in_schema=False
)
def admin_login_web(request: Request):

    administrador = obtener_admin_activo(
        request.session.get("id_admin_negocio")
    )

    if administrador is not None:

        return RedirectResponse(
            "/admin",
            status_code=303
        )

    return FileResponse(
        str(RUTA_FRONTEND / "admin_login.html"),
        headers={
            "Cache-Control": "no-store"
        }
    )


# ==========================================
# PANEL PRIVADO DEL ADMINISTRADOR
# ==========================================

@app.get(
    "/admin",
    include_in_schema=False
)
def admin_web(request: Request):

    administrador = obtener_admin_activo(
        request.session.get("id_admin_negocio")
    )

    if administrador is None:

        return RedirectResponse(
            "/admin/login",
            status_code=303
        )

    return FileResponse(
        str(RUTA_FRONTEND / "admin.html"),
        headers={
            "Cache-Control": "no-store"
        }
    )


# ==========================================
# INICIAR SESIÓN ADMINISTRATIVA
# ==========================================

@app.post("/admin/auth/login")
def iniciar_sesion_admin(
    datos: CredencialesAdmin,
    request: Request
):

    verificar_peticion_de_control(request)

    administrador = autenticar_admin(
        datos.usuario,
        datos.contrasena.get_secret_value()
    )

    if administrador is None:

        raise HTTPException(
            status_code=401,
            detail=(
                "Usuario o contraseña "
                "administrativa incorrectos."
            )
        )

    # Una sesión no puede ser simultáneamente
    # doméstica y administrativa.
    request.session.clear()

    request.session["id_admin_negocio"] = (
        administrador["id_admin"]
    )

    return {
        "estado": "autenticado",
        "usuario": administrador["usuario"]
    }


# ==========================================
# ESTADO DE SESIÓN ADMINISTRATIVA
# ==========================================

@app.get("/admin/estado")
def estado_admin(
    administrador: dict = Depends(requerir_admin)
):

    return {
        "autenticado": True,
        "usuario": administrador["usuario"],
        "id_admin": administrador["id_admin"]
    }


# ==========================================
# CERRAR SESIÓN ADMINISTRATIVA
# ==========================================

@app.post("/admin/auth/salir")
def salir_admin(
    request: Request,
    administrador: dict = Depends(requerir_admin)
):

    verificar_peticion_de_control(request)

    request.session.clear()

    return {
        "estado": "sesion_cerrada"
    }


# ==========================================
# REGISTRAR CLIENTE Y APARTAMENTO
# ==========================================

@app.post(
    "/admin/clientes/registrar",
    status_code=201
)
def registrar_cliente_admin(
    datos: RegistroClienteAdmin,
    request: Request,
    administrador: dict = Depends(requerir_admin)
):

    verificar_peticion_de_control(request)

    try:

        cliente = crear_cliente_apartamento(
            id_admin=administrador["id_admin"],
            nombre_cliente=datos.nombre_cliente,
            codigo_apartamento=datos.codigo_apartamento,
            nombre_apartamento=datos.nombre_apartamento,
            usuario=datos.usuario,
            contrasena_inicial=(
                datos.contrasena_inicial.get_secret_value()
            ),
            correo=datos.correo,
            telefono=datos.telefono
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    return {
        "estado": "cliente_registrado",
        "cliente": cliente
    }


@app.get("/admin/clientes")
def consultar_clientes_admin(

    buscar: str = "",

    estado: Literal[
        "todos",
        "activos",
        "inactivos"
    ] = "todos",

    limite: int = 100,

    pagina: int = 1,

    administrador: dict = Depends(
        requerir_admin
    )

):

    try:

        resultado = listar_clientes_admin(

            buscar=buscar,

            estado=estado,

            limite=limite,

            pagina=pagina

        )

    except ValueError as error:

        raise HTTPException(

            status_code=400,

            detail=str(error)

        ) from error

    return resultado


# ==========================================
# ACTIVAR O DESACTIVAR CUENTA
# ==========================================

@app.patch("/admin/cuentas/{id_cuenta}/estado")
def modificar_estado_cuenta_admin(
    id_cuenta: int,
    datos: CambioEstadoCuentaAdmin,
    request: Request,
    administrador: dict = Depends(requerir_admin)
):

    verificar_peticion_de_control(request)

    try:

        resultado = cambiar_estado_cuenta_admin(
            id_admin=administrador["id_admin"],
            id_cuenta=id_cuenta,
            activa=datos.activa
        )

    except CuentaNoEncontrada as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except PermissionError as error:

        raise HTTPException(
            status_code=403,
            detail=str(error)
        ) from error

    return {
        "estado": "actualizado",
        "cuenta": resultado
    }


# ==========================================
# RESTABLECER CONTRASEÑA
# ==========================================

@app.post(
    "/admin/cuentas/{id_cuenta}/restablecer-clave"
)
def cambiar_clave_cuenta_admin(
    id_cuenta: int,
    datos: NuevaContrasenaCuentaAdmin,
    request: Request,
    administrador: dict = Depends(requerir_admin)
):

    verificar_peticion_de_control(request)

    try:

        resultado = (
            restablecer_contrasena_cuenta_admin(
                id_admin=administrador["id_admin"],
                id_cuenta=id_cuenta,
                nueva_contrasena=(
                    datos.nueva_contrasena
                    .get_secret_value()
                )
            )
        )

    except CuentaNoEncontrada as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except PermissionError as error:

        raise HTTPException(
            status_code=403,
            detail=str(error)
        ) from error

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    return {
        "estado": "contrasena_actualizada",
        "cuenta": resultado
    }


# ==========================================
# RESUMEN ADMINISTRATIVO
# ==========================================

@app.get("/admin/resumen")
def resumen_admin(
    administrador: dict = Depends(requerir_admin)
):

    return obtener_resumen_negocio()


# ==========================================
# SUPERVISIÓN ENERGÉTICA ADMINISTRATIVA
# ==========================================

@app.get("/admin/energia")
def energia_admin(

    response: Response,

    periodo: Literal[
        "hoy",
        "semana",
        "mes"
    ] = "mes",

    administrador: dict = Depends(
        requerir_admin
    )

):

    from backend.app.energia.admin_energia import (
        obtener_supervision_energia
    )

    response.headers["Cache-Control"] = "no-store"

    return obtener_supervision_energia(periodo)


# ==========================================
# EDITAR CLIENTE Y APARTAMENTO
# ==========================================

@app.patch(
    "/admin/clientes/{id_cliente}"
    "/apartamentos/{id_apartamento}"
)
def editar_cliente_admin(
    id_cliente: int,
    id_apartamento: int,
    datos: EditarClienteAdmin,
    request: Request,
    administrador: dict = Depends(requerir_admin)
):

    verificar_peticion_de_control(request)

    try:

        resultado = actualizar_cliente_apartamento(
            id_admin=administrador["id_admin"],
            id_cliente=id_cliente,
            id_apartamento=id_apartamento,
            nombre_cliente=datos.nombre_cliente,
            nombre_apartamento=datos.nombre_apartamento,
            correo=datos.correo,
            telefono=datos.telefono
        )

    except ClienteNoEncontrado as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except PermissionError as error:

        raise HTTPException(
            status_code=403,
            detail=str(error)
        ) from error

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    return {
        "estado": "cliente_actualizado",
        "cliente": resultado
    }

# ==========================================
# INICIAR SESIÓN
# ==========================================

@app.post("/auth/local")
def login_local(
    datos: Credenciales,
    request: Request
):

    verificar_origen(request)

    cuenta = autenticar_cuenta(
        datos.usuario,
        datos.contrasena
    )

    if not cuenta:

        raise HTTPException(
            status_code=401,
            detail="Usuario o contraseña incorrectos."
        )

    request.session.clear()

    request.session["id_cuenta"] = (
        cuenta["id_cuenta"]
    )

    request.session["id_apartamento"] = (
        cuenta["id_apartamento"]
    )

    return {
        "estado": "autenticado",
        "metodo": "local",
        "usuario": cuenta["usuario"],
        "id_apartamento": cuenta["id_apartamento"]
    }


# ==========================================
# ESTADO DE SESIÓN
# ==========================================


@app.get("/auth/estado")
def auth_estado(
    cuenta: dict = Depends(requerir_cuenta)
):

    return {
        "autenticado": True,
        "metodo": "local",
        "id_cuenta": cuenta["id_cuenta"],
        "usuario": cuenta["usuario"],
        "id_apartamento": cuenta["id_apartamento"],

        "nombre_cliente": cuenta["nombre_cliente"],
        "nombre_visible": cuenta["nombre_visible"],
        "inicial": cuenta["inicial"],
        "apartamento": cuenta["apartamento"],
        "codigo_apartamento": cuenta["codigo_apartamento"]
    }


# ==========================================
# CERRAR SESIÓN
# ==========================================

@app.post("/auth/salir")
def salir(request: Request):

    verificar_origen(request)

    request.session.clear()

    return {
        "estado": "sesion_cerrada"
    }


# ==========================================
# CONSULTAR DISPOSITIVOS
# ==========================================

@app.get("/dispositivos")
def dispositivos(
    cuenta: dict = Depends(requerir_cuenta)
):

    return {
        "id_apartamento": cuenta["id_apartamento"],
        "dispositivos": obtener_dispositivos(
            cuenta["id_apartamento"]
        )
    }


# ==========================================
# CONSULTAR HISTORIAL DE ACCIONES
# ==========================================

@app.get("/historial")
def obtener_historial(
    limite: int = 20,
    cuenta: dict = Depends(requerir_cuenta)
):

    # Máximo 50 registros por consulta.
    limite = max(1, min(limite, 50))

    # El apartamento se obtiene de la sesión.
    id_apartamento = cuenta["id_apartamento"]

    with closing(conectar()) as conexion:

        # Comprobar si existe una columna de fecha.
        columnas = {
            fila["name"]
            for fila in conexion.execute(
                "PRAGMA table_info(historial_acciones)"
            ).fetchall()
        }

        if not columnas:

            raise HTTPException(
                status_code=500,
                detail=(
                    "La tabla historial_acciones "
                    "no existe en SQLite."
                )
            )

        # Compatibilidad con posibles nombres
        # de fecha utilizados en el proyecto.
        fecha = next(
            (
                columna
                for columna in (
                    "creado_en",
                    "fecha_hora",
                    "fecha",
                    "registrado_en"
                )
                if columna in columnas
            ),
            None
        )

        # Los nombres se eligen únicamente de
        # la lista fija definida arriba.
        expresion_fecha = (
            f'"{fecha}"'
            if fecha
            else "NULL"
        )

        filas = conexion.execute(
            f"""
            SELECT
                rowid AS id,
                clave,
                accion,
                valor,
                resultado,
                {expresion_fecha} AS fecha
            FROM historial_acciones
            WHERE id_apartamento = ?
            ORDER BY rowid DESC
            LIMIT ?
            """,
            (
                id_apartamento,
                limite
            )
        ).fetchall()

    historial = []

    for fila in filas:

        historial.append({
            "id": fila["id"],
            "clave": fila["clave"],
            "accion": fila["accion"],
            "valor": fila["valor"],
            "resultado": fila["resultado"],
            "fecha": fila["fecha"]
        })

    return {
        "id_apartamento": id_apartamento,
        "total_mostrado": len(historial),
        "historial": historial
    }

# ==========================================
# CONTROL MANUAL
# ==========================================

@app.post("/control/manual")
def control_manual(
    datos: OrdenManual,
    request: Request,
    cuenta: dict = Depends(requerir_cuenta)
):

    verificar_peticion_de_control(request)

    try:

        resultado = ejecutar_accion(
            cuenta["id_apartamento"],
            datos.clave,
            datos.accion,
            datos.valor
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    return {
        "estado": resultado["resultado"],
        "respuesta": respuesta_ejecucion(
            resultado
        ),
        "ejecucion": resultado
    }

# ==========================================
# INTERPRETAR SIN EJECUTAR
# ==========================================

@app.post("/asistente/interpretar")
def interpretar(
    datos: MensajeUsuario,
    cuenta: dict = Depends(requerir_cuenta)
):

    estados = estados_por_clave(
        cuenta["id_apartamento"]
    )

    try:

        lote = interpretar_lote(
            datos.mensaje,
            estados
        )

        if lote is not None:

            return {
                "interpretacion": lote,
                "ejecutado": False,
                "tipo": "multiple"
            }

        decision = interpretar_mensaje(
            datos.mensaje,
            estados
        )

    except ValueError as error:

        return {
            "interpretacion": None,
            "ejecutado": False,
            "detalle": str(error)
        }

    except RuntimeError as error:

        raise HTTPException(
            status_code=503,
            detail=str(error)
        ) from error

    return {
        "interpretacion": decision.model_dump(),
        "ejecutado": False,
        "tipo": "individual"
    }


# ==========================================
# INTERPRETAR Y EJECUTAR
# ==========================================

@app.post("/asistente/orden")
def ejecutar_orden(
    datos: MensajeUsuario,
    request: Request,
    cuenta: dict = Depends(requerir_cuenta)
):

    verificar_peticion_de_control(request)

    id_apartamento = (
        cuenta["id_apartamento"]
    )

    estados = estados_por_clave(
        id_apartamento
    )

    
    # ======================================
    # MODO CONVERSACIONAL
    # ======================================

    if es_mensaje_general(datos.mensaje):

        try:

            respuesta = responder_general(
                datos.mensaje
            )

        except RuntimeError as error:

            raise HTTPException(
                status_code=503,
                detail=str(error)
            ) from error

        return {
            "estado": "conversacion",
            "respuesta": respuesta
        }

    try:

        # 1. Intentar interpretar varias acciones.
        lote = interpretar_lote(
            datos.mensaje,
            estados
        )

        if lote is not None:

            ejecuciones = ejecutar_lote(
                id_apartamento,
                lote
            )

            hubo_cambios = any(
                ejecucion["resultado"] == "ejecutado"

                for ejecucion in ejecuciones
            )

            detalles = "; ".join(
                respuesta_ejecucion(
                    ejecucion
                ).rstrip(".")

                for ejecucion in ejecuciones
            )

            return {
                "estado": (
                    "ejecutado"
                    if hubo_cambios
                    else "sin_cambios"
                ),

                "respuesta": (
                    f"Procesé {len(ejecuciones)} "
                    f"acciones: {detalles}."
                ),

                "ejecuciones": ejecuciones
            }

        # 2. Instrucción individual.
        decision = interpretar_mensaje(
            datos.mensaje,
            estados
        )

        if (
            not decision.dispositivo
            or not decision.accion
        ):

            es_luz = (
                "luz"
                in decision.intencion.lower()
            )

            return {
                "estado": "requiere_aclaracion",

                "respuesta": (
                    "¿Quieres controlar la luz "
                    "de la sala o la de la habitación?"
                    if es_luz
                    else
                    "Indica qué dispositivo y qué "
                    "acción deseas realizar."
                ),

                "interpretacion": decision.model_dump()
            }

        ejecucion = ejecutar_accion(
            id_apartamento,
            decision.dispositivo,
            decision.accion,
            decision.valor
        )

        return {
            "estado": ejecucion["resultado"],

            "respuesta": respuesta_ejecucion(
                ejecucion
            ),

            "interpretacion": decision.model_dump(),

            "ejecucion": ejecucion
        }

    except ValueError as error:

        return {
            "estado": "no_ejecutado",

            "respuesta": (
                f"{error} "
                "No se realizó ningún cambio "
                "de esta instrucción."
            )
        }

    except RuntimeError as error:

        raise HTTPException(
            status_code=503,
            detail=str(error)
        ) from error


# ==========================================
# CONVERSACIÓN CON MEMORIA TEMPORAL
# ==========================================

@app.post("/asistente/conversar")
def conversar(
    datos: MensajeConversacion,
    request: Request,
    cuenta: dict = Depends(requerir_cuenta)
):

    verificar_peticion_de_control(request)

    apartamento = (
        cuenta["id_apartamento"]
    )

    sesion_id = datos.sesion_id

    mensaje = datos.mensaje.strip()

    # Recuperar el contexto de esta conversación.
    memoria = consultar_memoria_contextual(
        apartamento,
        sesion_id
    )

    pendiente = obtener_pendiente(
        apartamento,
        sesion_id
    )

    # Consultas energéticas antes del intérprete domótico.
    # Si existe una orden pendiente, no reutilizar una recomendación antigua.
    contexto_energia = memoria if not pendiente else {**memoria, "historial": []}
    resultado_energia = resolver_energia(mensaje, apartamento, contexto_energia)
    if resultado_energia is not None:
        if pendiente:
            eliminar_pendiente(apartamento, sesion_id)
        return devolver_y_recordar(apartamento, sesion_id, mensaje, resultado_energia)

    # --------------------------------------
    # CANCELACIÓN
    # --------------------------------------

    if es_cancelacion(mensaje):

        # ======================================
        # CONVERSACIÓN GENERAL
        # ======================================

        # Las aclaraciones como "la de la sala"
        # deben seguir siendo procesadas
        # como respuestas a una orden pendiente.


        if (
            es_mensaje_general(mensaje)
            and not ubicacion_luz(mensaje)
        ):

            try:

                texto_respuesta = responder_general(
                    mensaje,
                    memoria["historial"]
                )

            except RuntimeError as error:

                raise HTTPException(
                    status_code=503,
                    detail=str(error)
                ) from error

            return devolver_y_recordar(
                apartamento,
                sesion_id,
                mensaje,
                {
                    "estado": "conversacion",
                    "respuesta": texto_respuesta
                }
            )


        if pendiente:

            eliminar_pendiente(
                apartamento,
                sesion_id
            )

        return {
            "estado": (
                "cancelado"
                if pendiente
                else "sin_pendiente"
            ),

            "respuesta": (
                "Solicitud cancelada."
                if pendiente
                else "No hay ninguna solicitud pendiente."
            )
        }

    # --------------------------------------
    # RESPUESTA A UNA ACLARACIÓN
    # --------------------------------------

    if pendiente:

        luz = ubicacion_luz(mensaje)

        if luz:

            solicitud = consumir_pendiente(
                apartamento,
                sesion_id
            )

            if not solicitud:

                return {
                    "estado": "sin_pendiente",
                    "respuesta": "La solicitud caducó."
                }

            try:

                resultado = ejecutar_accion(
                    apartamento,
                    luz,
                    solicitud["accion"]
                )

            except ValueError as error:

                return {
                    "estado": "no_ejecutado",
                    "respuesta": str(error)
                }

            return devolver_y_recordar(
                apartamento,
                sesion_id,
                mensaje,
                {
                    "estado": resultado["resultado"],
                    "respuesta": respuesta_ejecucion(
                        resultado
                    ),
                    "ejecucion": resultado
                }
            )

        # Si no es una orden nueva,
        # continuamos pidiendo aclaración.
        if not parece_nueva_orden(mensaje):

            return {
                "estado": "requiere_aclaracion",

                "respuesta": (
                    "Indica si deseas controlar "
                    "la luz de la sala o de la habitación."
                )
            }

        # Sustituir la solicitud anterior.
        eliminar_pendiente(
            apartamento,
            sesion_id
        )


    # ======================================
    # MEMORIA: SEGUIMIENTO DE INSTRUCCIONES
    # ======================================

    seguimiento = interpretar_seguimiento(
        mensaje,
        memoria["ultimo_dispositivo"]
    )

    if seguimiento is not None:

        tipo = seguimiento["tipo"]

        # ----------------------------------
        # CONTEXTO AMBIGUO
        # ----------------------------------

        if tipo == "aclaracion":

            return {
                "estado": "requiere_aclaracion",
                "respuesta": seguimiento["respuesta"]
            }

        # ----------------------------------
        # PREGUNTA SOBRE EL ÚLTIMO DISPOSITIVO
        # ----------------------------------

        if tipo == "consulta":

            clave = seguimiento["clave"]

            estados = estados_por_clave(
                apartamento
            )

            if clave not in estados:

                return {
                    "estado": "no_ejecutado",
                    "respuesta": (
                        "Ese dispositivo ya no está "
                        "disponible en tu apartamento."
                    )
                }

            respuesta = respuesta_estado_actual(
                clave,
                estados[clave]
            )

            return devolver_y_recordar(
                apartamento,
                sesion_id,
                mensaje,
                {
                    "estado": "consulta_estado",
                    "dispositivo": clave,
                    "respuesta": respuesta
                }
            )

        # ----------------------------------
        # NUEVA ORDEN CON CONTEXTO
        # ----------------------------------

        if tipo == "orden":

            try:

                ejecucion = ejecutar_accion(
                    apartamento,
                    seguimiento["clave"],
                    seguimiento["accion"],
                    seguimiento["valor"]
                )

            except ValueError as error:

                return {
                    "estado": "no_ejecutado",
                    "respuesta": (
                        f"{error} "
                        "No se modificó el dispositivo."
                    )
                }

            return devolver_y_recordar(
                apartamento,
                sesion_id,
                mensaje,
                {
                    "estado": ejecucion["resultado"],
                    "respuesta": respuesta_ejecucion(
                        ejecucion
                    ),
                    "ejecucion": ejecucion
                }
            )


    # --------------------------------------
    # DETECTAR LUZ SIN UBICACIÓN
    # --------------------------------------

    accion_pendiente = accion_luz_sin_ubicacion(
        mensaje
    )

    if accion_pendiente:

        guardar_pendiente(
            apartamento,
            sesion_id,
            accion_pendiente,
            mensaje
        )

        return {
            "estado": "requiere_aclaracion",

            "respuesta": (
                "¿Quieres controlar la luz "
                "de la sala o la de la habitación?"
            )
        }

    # --------------------------------------
    # UBICACIÓN SIN ORDEN PREVIA
    # --------------------------------------

    if ubicacion_luz(mensaje):

        return {
            "estado": "sin_pendiente",

            "respuesta": (
                "No hay una orden pendiente. "
                "Indica qué deseas hacer con esa luz."
            )
        }


    # --------------------------------------
    # CONVERSACIÓN U ORDEN COMPLETA
    # --------------------------------------

    if es_mensaje_general(mensaje):

        try:

            texto_respuesta = responder_general(
                mensaje,
                memoria["historial"]
            )

        except RuntimeError as error:

            raise HTTPException(
                status_code=503,
                detail=str(error)
            ) from error

        resultado = {
            "estado": "conversacion",
            "respuesta": texto_respuesta
        }

    else:

        # Mantener el motor domótico,
        # incluidas las órdenes múltiples.
        resultado = ejecutar_orden(
            MensajeUsuario(
                mensaje=mensaje
            ),
            request,
            cuenta
        )

    # Registrar el intercambio y actualizar
    # el último dispositivo cuando corresponda.
    return devolver_y_recordar(
        apartamento,
        sesion_id,
        mensaje,
        resultado
    )

