
"""
Nido 2.0 - Memoria conversacional.

Conserva el contexto por apartamento
y por sesión de conversación.
"""

import json
import re
import time

from contextlib import closing

from backend.app.db import conectar

from backend.app.ia import (
    normalizar,
    cantidades_mencionadas
)


DURACION_SEGUNDOS = 24 * 60 * 60

MAX_INTERACCIONES = 8


# ==========================================
# CREAR TABLA DE MEMORIA
# ==========================================

def inicializar_memoria_contextual():

    with closing(conectar()) as conexion:

        with conexion:

            conexion.execute("""
                CREATE TABLE IF NOT EXISTS
                memoria_contextual (
                    id_apartamento INTEGER NOT NULL,
                    sesion_id TEXT NOT NULL,
                    ultimo_dispositivo TEXT,
                    historial_json TEXT NOT NULL
                        DEFAULT '[]',
                    actualizado_epoch INTEGER NOT NULL,

                    PRIMARY KEY (
                        id_apartamento,
                        sesion_id
                    ),

                    FOREIGN KEY (id_apartamento)
                        REFERENCES apartamentos(
                            id_apartamento
                        )
                        ON DELETE CASCADE
                )
            """)

            # Depurar sesiones caducadas.
            conexion.execute("""
                DELETE FROM memoria_contextual
                WHERE actualizado_epoch < ?
            """, (
                int(time.time()) - DURACION_SEGUNDOS,
            ))


# ==========================================
# LEER UNA SESIÓN
# ==========================================

def _leer_fila(
    conexion,
    id_apartamento,
    sesion_id
):

    fila = conexion.execute("""
        SELECT
            ultimo_dispositivo,
            historial_json,
            actualizado_epoch
        FROM memoria_contextual
        WHERE id_apartamento = ?
          AND sesion_id = ?
    """, (
        id_apartamento,
        sesion_id
    )).fetchone()

    if (
        fila
        and int(time.time())
        - fila["actualizado_epoch"]
        > DURACION_SEGUNDOS
    ):

        conexion.execute("""
            DELETE FROM memoria_contextual
            WHERE id_apartamento = ?
              AND sesion_id = ?
        """, (
            id_apartamento,
            sesion_id
        ))

        return None

    return fila


# ==========================================
# CONSULTAR MEMORIA
# ==========================================

def consultar_memoria_contextual(
    id_apartamento: int,
    sesion_id: str
) -> dict:

    with closing(conectar()) as conexion:

        with conexion:

            fila = _leer_fila(
                conexion,
                id_apartamento,
                sesion_id
            )

    if fila is None:

        return {
            "ultimo_dispositivo": None,
            "historial": []
        }

    try:

        historial = json.loads(
            fila["historial_json"]
        )

    except (ValueError, TypeError):

        historial = []

    return {
        "ultimo_dispositivo": fila[
            "ultimo_dispositivo"
        ],

        "historial": (
            historial
            if isinstance(historial, list)
            else []
        )
    }


# ==========================================
# GUARDAR INTERACCIÓN
# ==========================================

def registrar_interaccion(
    id_apartamento: int,
    sesion_id: str,
    mensaje: str,
    resultado: dict
) -> None:

    with closing(conectar()) as conexion:

        with conexion:

            fila = _leer_fila(
                conexion,
                id_apartamento,
                sesion_id
            )

            anterior = (
                json.loads(fila["historial_json"])
                if fila
                else []
            )

            if not isinstance(anterior, list):
                anterior = []

            ultimo = (
                fila["ultimo_dispositivo"]
                if fila
                else None
            )

            estado = resultado.get(
                "estado",
                ""
            )

            acciones = []

            # Solo las acciones confirmadas
            # actualizan el último dispositivo.
            if estado in {
                "ejecutado",
                "sin_cambios"
            }:

                if isinstance(
                    resultado.get("ejecucion"),
                    dict
                ):

                    acciones = [
                        resultado["ejecucion"]
                    ]

                elif isinstance(
                    resultado.get("ejecuciones"),
                    list
                ):

                    acciones = resultado[
                        "ejecuciones"
                    ]

            if acciones:

                dispositivos = {

                    accion.get("dispositivo")

                    for accion in acciones

                    if accion.get("dispositivo")
                }

                # Evitar referencias ambiguas
                # después de controlar varios
                # dispositivos diferentes.
                ultimo = (
                    next(iter(dispositivos))
                    if len(dispositivos) == 1
                    else None
                )

            if (
                estado == "consulta_estado"
                and resultado.get("dispositivo")
            ):

                ultimo = resultado[
                    "dispositivo"
                ]

            tipo = (
                "energia" if estado == "consulta_energia"
                else "conversacion" if estado == "conversacion"
                else "domotica"
            )
            if tipo == "energia":
                # No asociar una consulta energética con una orden anterior.
                ultimo = None

            anterior.append({
                "tipo": tipo,
                "usuario": mensaje[:500],
                "respuesta": str(
                    resultado.get(
                        "respuesta",
                        ""
                    )
                )[:1000]
            })

            if tipo == "energia" and isinstance(resultado.get("recomendacion_energia"), dict):
                anterior[-1]["recomendacion_energia"] = resultado["recomendacion_energia"]

            historial = anterior[
                -MAX_INTERACCIONES:
            ]

            conexion.execute("""
                INSERT INTO memoria_contextual (
                    id_apartamento,
                    sesion_id,
                    ultimo_dispositivo,
                    historial_json,
                    actualizado_epoch
                )
                VALUES (?, ?, ?, ?, ?)

                ON CONFLICT(
                    id_apartamento,
                    sesion_id
                )
                DO UPDATE SET
                    ultimo_dispositivo =
                        excluded.ultimo_dispositivo,
                    historial_json =
                        excluded.historial_json,
                    actualizado_epoch =
                        excluded.actualizado_epoch
            """, (
                id_apartamento,
                sesion_id,
                ultimo,

                json.dumps(
                    historial,
                    ensure_ascii=False
                ),

                int(time.time())
            ))


# ==========================================
# DETECTAR PREGUNTAS SOBRE EL ESTADO
# ==========================================

_PREGUNTA_ESTADO = re.compile(
    r"^(?:(?:y|ahora)\s+)*(?:"
    r"a\s+cuanto\s+(?:quedo|esta)|"
    r"cuanto\s+(?:quedo|esta|marca)|"
    r"como\s+quedo|"
    r"que\s+temperatura\s+"
    r"(?:tiene|quedo|esta)|"
    r"en\s+que\s+(?:nivel|velocidad)"
    r"\s+(?:quedo|esta)|"
    r"(?:esta|sigue)\s+"
    r"(?:encendido|encendida|"
    r"apagado|apagada|abierta|cerrada)"
    r")\b"
)


# ==========================================
# DETECTAR ÓRDENES DE SEGUIMIENTO
# ==========================================

_VERBO_SEGUIMIENTO = re.compile(
    r"^(?:(?:y|ahora|entonces|"
    r"por\s+favor)\s+)*"

    r"(?P<verbo>"
    r"bajalo|bajala|subelo|subela|"
    r"aumentalo|aumentala|"
    r"disminuyelo|disminuyela|"
    r"apagalo|apagala|"
    r"enciendelo|enciendela|"
    r"abrela|abrelo|"
    r"cierrala|cierralo|"
    r"baja|sube|aumenta|"
    r"disminuye|reduce|"
    r"apaga|enciende|abre|cierra"
    r")\b"

    r"(?P<resto>.*)$"
)


# ==========================================
# INTERPRETAR SEGUIMIENTO
# ==========================================

def interpretar_seguimiento(
    mensaje: str,
    ultimo_dispositivo: str | None
) -> dict | None:

    texto = normalizar(
        mensaje
    ).strip(" .!?¿¡")

    if not texto:
        return None

    # "¿Y a cuánto quedó?"
    if _PREGUNTA_ESTADO.search(texto):

        if not ultimo_dispositivo:

            return {
                "tipo": "aclaracion",
                "respuesta": (
                    "¿De qué dispositivo deseas "
                    "consultar el estado?"
                )
            }

        return {
            "tipo": "consulta",
            "clave": ultimo_dispositivo
        }

    coincidencia = _VERBO_SEGUIMIENTO.fullmatch(
        texto
    )

    if not coincidencia:
        return None

    verbo = coincidencia.group(
        "verbo"
    )

    resto = coincidencia.group(
        "resto"
    ).strip()

    usa_pronombre = verbo.endswith(
        ("lo", "la")
    )

    # Si menciona otro dispositivo,
    # utilizar las reglas normales de Nido.
    if re.search(
        r"\b(?:luz|luces|sala|habitacion|"
        r"dormitorio|ventilador|aire|"
        r"temperatura|puerta)\b",
        resto
    ):

        return None

    # Solo admitir expresiones cortas
    # de seguimiento.
    if resto and not (

        re.fullmatch(
            r"(?:en|por|a|hasta)?\s*"
            r"\d+(?:[.,]\d+)?"
            r"\s*(?:grados?|°c|niveles?)?",
            resto
        )

        or re.fullmatch(
            r"(?:en|por|a|hasta)?\s*"
            r"[a-z]+"
            r"\s*(?:grados?|niveles?)?",
            resto
        )

    ):

        return None

    if (
        not usa_pronombre
        and not re.search(
            r"\b(?:grado|grados|"
            r"nivel|niveles)\b",
            resto
        )
    ):

        return None

    if not ultimo_dispositivo:

        if usa_pronombre:

            return {
                "tipo": "aclaracion",
                "respuesta": (
                    "¿A qué dispositivo te refieres?"
                )
            }

        return None

    if re.search(
        r"\b(?:no|nunca|excepto|salvo)\b",
        texto
    ):

        return {
            "tipo": "aclaracion",
            "respuesta": (
                "No ejecutaré esa instrucción "
                "negativa. Indica la acción "
                "que deseas."
            )
        }

    # Identificar la acción.
    if verbo.startswith(
        ("baj", "disminu", "reduc")
    ):

        accion = "disminuir"

    elif verbo.startswith(
        ("sub", "aument")
    ):

        accion = "aumentar"

    elif verbo.startswith("apag"):

        accion = "apagar"

    elif verbo.startswith("encien"):

        accion = "encender"

    elif verbo.startswith("abr"):

        accion = "abrir"

    elif verbo.startswith("cierr"):

        accion = "cerrar"

    else:

        return None

    valor = None

    if accion in {
        "aumentar",
        "disminuir"
    }:

        cantidades = cantidades_mencionadas(
            resto
        )

        if len(cantidades) != 1:

            unidad = (
                "grados"
                if ultimo_dispositivo
                == "aire_acondicionado"
                else "niveles"
            )

            return {
                "tipo": "aclaracion",
                "respuesta": (
                    f"¿Cuántos {unidad} "
                    "deseas cambiar?"
                )
            }

        valor = next(
            iter(cantidades)
        )

        # "Súbelo a 28" significa
        # establecer 28, no sumar 28.
        if (
            ultimo_dispositivo
            == "aire_acondicionado"
            and re.search(
                r"\b(?:a|hasta)\b",
                resto
            )
        ):

            accion = "establecer"

    elif resto:

        return None

    return {
        "tipo": "orden",
        "clave": ultimo_dispositivo,
        "accion": accion,
        "valor": valor
    }


# ==========================================
# DESCRIBIR EL ESTADO REAL
# ==========================================

def respuesta_estado_actual(
    clave: str,
    estado: dict
) -> str:

    if clave == "aire_acondicionado":

        encendido = (
            "encendido"
            if estado["encendido"]
            else "apagado"
        )

        return (
            f"El aire acondicionado está {encendido} "
            f"y su temperatura configurada "
            f"es {estado['temperatura']} °C."
        )

    if clave == "ventilador":

        encendido = (
            "encendido"
            if estado["encendido"]
            else "apagado"
        )

        return (
            f"El ventilador está {encendido}, "
            f"con velocidad {estado['velocidad']}."
        )

    if clave == "puerta_principal":

        return (
            "La puerta principal está abierta."
            if estado["abierta"]
            else "La puerta principal está cerrada."
        )

    nombres = {
        "luz_sala": "La luz de la sala",
        "luz_habitacion": (
            "La luz de la habitación"
        )
    }

    if clave in nombres:

        estado_luz = (
            "encendida"
            if estado["encendido"]
            else "apagada"
        )

        return (
            f"{nombres[clave]} está {estado_luz}."
        )

    raise ValueError(
        "No tengo información sobre ese dispositivo."
    )
