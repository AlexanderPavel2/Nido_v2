"""Edición del perfil de la cuenta doméstica (fase 4)."""
from contextlib import closing
from typing import Literal
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError
from argon2.exceptions import VerificationError, InvalidHashError
from starlette.concurrency import run_in_threadpool
from backend.app.auth import HASHER

from backend.app.db import conectar


class EditarPerfilUsuario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre_cliente: str | None = Field(default=None, max_length=100)
    nombre_apartamento: str = Field(max_length=100)


def validar_nombre(valor: str, campo: str) -> str:
    valor = valor.strip()
    if not 2 <= len(valor) <= 100 or any(ord(c) < 32 or ord(c) == 127 for c in valor):
        raise HTTPException(422, f"{campo}: escribe entre 2 y 100 caracteres válidos.")
    return valor


def actualizar_perfil(cuenta: dict, datos: EditarPerfilUsuario) -> dict:
    hogar = validar_nombre(datos.nombre_apartamento, "Nombre del hogar")
    nombre = (validar_nombre(datos.nombre_cliente, "Nombre del cliente")
              if datos.nombre_cliente is not None else None)

    try:
        with closing(conectar()) as conexion, conexion:
            conexion.execute("BEGIN IMMEDIATE")
            fila = conexion.execute("""
                SELECT c.id_cuenta, c.id_apartamento, c.usuario,
                       a.codigo AS codigo_apartamento, a.nombre AS apartamento,
                       cl.id_cliente, cl.nombre AS nombre_cliente,
                       (SELECT COUNT(*) FROM clientes_apartamentos AS vinculos
                        WHERE vinculos.id_cliente = cl.id_cliente) AS vinculaciones
                FROM cuentas AS c
                JOIN apartamentos AS a ON a.id_apartamento = c.id_apartamento
                LEFT JOIN clientes_apartamentos AS ca ON ca.id_apartamento = a.id_apartamento
                LEFT JOIN clientes AS cl ON cl.id_cliente = ca.id_cliente
                WHERE c.id_cuenta = ? AND c.id_apartamento = ? AND c.activa = 1
            """, (cuenta["id_cuenta"], cuenta["id_apartamento"])).fetchone()

            if fila is None:
                raise HTTPException(401, "La cuenta ya no está activa.")

            if nombre is not None and nombre != fila["nombre_cliente"]:
                if fila["id_cliente"] is None:
                    raise HTTPException(409, "Solicita al administrador vincular un cliente a tu hogar.")
                if fila["vinculaciones"] != 1:
                    raise HTTPException(409, "El cliente está vinculado a varios hogares. Solicita al administrador cambiar su nombre.")
                conexion.execute("UPDATE clientes SET nombre = ? WHERE id_cliente = ?",
                                 (nombre, fila["id_cliente"]))

            conexion.execute("UPDATE apartamentos SET nombre = ? WHERE id_apartamento = ?",
                             (hogar, fila["id_apartamento"]))
            nombre_cliente = nombre if nombre is not None else fila["nombre_cliente"]
            visible = (nombre_cliente or fila["usuario"]).strip()
            return {
                "autenticado": True, "metodo": "local",
                "id_cuenta": fila["id_cuenta"], "id_apartamento": fila["id_apartamento"],
                "usuario": fila["usuario"], "nombre_cliente": nombre_cliente,
                "nombre_visible": visible, "inicial": visible[:1].upper() or "?",
                "apartamento": hogar, "codigo_apartamento": fila["codigo_apartamento"]
            }
    except sqlite3.Error as error:
        raise HTTPException(503, "No se pudo guardar el perfil. Inténtalo nuevamente.") from error


class CambiarContrasenaUsuario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actual: SecretStr
    nueva: SecretStr
    confirmacion: SecretStr


def cambiar_contrasena(cuenta: dict, datos: CambiarContrasenaUsuario) -> None:
    actual = datos.actual.get_secret_value()
    nueva = datos.nueva.get_secret_value()
    confirmacion = datos.confirmacion.get_secret_value()
    if not 1 <= len(actual) <= 128 or not 12 <= len(nueva) <= 128:
        raise HTTPException(422, "La nueva contraseña debe tener entre 12 y 128 caracteres.")
    if nueva != confirmacion:
        raise HTTPException(422, "Las nuevas contraseñas no coinciden.")
    if nueva == actual:
        raise HTTPException(422, "La nueva contraseña debe ser diferente de la actual.")
    ids = (cuenta["id_cuenta"], cuenta["id_apartamento"])
    try:
        with closing(conectar()) as conexion:
            fila = conexion.execute("""
                SELECT contrasena_hash FROM cuentas
                WHERE id_cuenta = ? AND id_apartamento = ? AND activa = 1
            """, ids).fetchone()
        if fila is None:
            raise HTTPException(401, "La cuenta ya no está activa.")
        hash_anterior = fila["contrasena_hash"]
        try:
            coincide = HASHER.verify(hash_anterior, actual)
        except (VerificationError, InvalidHashError):
            coincide = False
        if not coincide:
            raise HTTPException(403, "La contraseña actual no es correcta.")
        hash_nuevo = HASHER.hash(nueva)
        # No mantener un bloqueo de escritura durante Argon2.
        # Comprobar que la cuenta y el hash no cambiaron entretanto.
        with closing(conectar()) as conexion, conexion:
            cursor = conexion.execute("""
                UPDATE cuentas SET contrasena_hash = ?
                WHERE id_cuenta = ? AND id_apartamento = ? AND activa = 1
                  AND contrasena_hash = ?
            """, (hash_nuevo, *ids, hash_anterior))
            if cursor.rowcount != 1:
                raise HTTPException(409, "La cuenta cambió durante la operación. Vuelve a iniciar sesión.")
    except sqlite3.Error as error:
        raise HTTPException(503, "No se pudo actualizar la contraseña. Inténtalo nuevamente.") from error


# Fase 6: apariencia persistente por cuenta.
TemaNido = Literal["original", "salvia", "arena", "azul", "nocturno"]

class EditarApariencia(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tema: TemaNido


def apariencia_cuenta(cuenta: dict, tema: TemaNido | None = None) -> dict:
    try:
        with closing(conectar()) as conexion, conexion:
            conexion.execute("BEGIN IMMEDIATE" if tema is not None else "BEGIN")
            activa = conexion.execute("""
                SELECT 1 FROM cuentas
                WHERE id_cuenta = ? AND id_apartamento = ? AND activa = 1
            """, (cuenta["id_cuenta"], cuenta["id_apartamento"])).fetchone()
            if activa is None:
                raise HTTPException(401, "La cuenta ya no está activa.")
            if tema is not None:
                conexion.execute("""
                    CREATE TABLE IF NOT EXISTS preferencias_apariencia (
                        id_cuenta INTEGER PRIMARY KEY REFERENCES cuentas(id_cuenta) ON DELETE CASCADE,
                        tema TEXT NOT NULL DEFAULT 'original'
                            CHECK (tema IN ('original','salvia','arena','azul','nocturno'))
                    )
                """)
                conexion.execute("""
                    INSERT INTO preferencias_apariencia(id_cuenta, tema) VALUES (?, ?)
                    ON CONFLICT(id_cuenta) DO UPDATE SET tema = excluded.tema
                """, (cuenta["id_cuenta"], tema))
                return {"tema": tema}
            existe = conexion.execute("""
                SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'preferencias_apariencia'
            """).fetchone()
            fila = conexion.execute("SELECT tema FROM preferencias_apariencia WHERE id_cuenta = ?",
                                    (cuenta["id_cuenta"],)).fetchone() if existe else None
            return {"tema": fila["tema"] if fila else "original"}
    except sqlite3.Error as error:
        raise HTTPException(503, "No se pudo acceder a la apariencia. Inténtalo nuevamente.") from error


def crear_router_configuracion_usuario(requerir_cuenta, verificar_peticion_de_control):
    router = APIRouter(prefix="/configuracion", tags=["Configuración del usuario"])

    @router.put("/perfil")
    def guardar_perfil(datos: EditarPerfilUsuario, request: Request, response: Response,
                       cuenta: dict = Depends(requerir_cuenta)):
        verificar_peticion_de_control(request)
        response.headers["Cache-Control"] = "no-store"
        return actualizar_perfil(cuenta, datos)

    @router.put("/contrasena")
    async def guardar_contrasena(request: Request, response: Response,
                                 cuenta: dict = Depends(requerir_cuenta)):
        verificar_peticion_de_control(request)
        response.headers["Cache-Control"] = "no-store"
        # Validación manual para no devolver contraseñas en errores de validación.
        try:
            datos = CambiarContrasenaUsuario.model_validate(await request.json())
        except (ValueError, ValidationError):
            raise HTTPException(422, "Datos de contraseña inválidos.") from None
        await run_in_threadpool(cambiar_contrasena, cuenta, datos)
        request.session.clear()
        return {"mensaje": "Contraseña actualizada. Inicia sesión nuevamente."}

    @router.get("/apariencia")
    def leer_apariencia(response: Response, cuenta: dict = Depends(requerir_cuenta)):
        response.headers["Cache-Control"] = "no-store"
        return apariencia_cuenta(cuenta)

    @router.put("/apariencia")
    def guardar_apariencia(datos: EditarApariencia, request: Request, response: Response,
                           cuenta: dict = Depends(requerir_cuenta)):
        verificar_peticion_de_control(request)
        response.headers["Cache-Control"] = "no-store"
        return apariencia_cuenta(cuenta, datos.tema)

    return router
