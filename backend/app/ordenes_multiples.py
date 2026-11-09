
"""Órdenes múltiples de Nido 2.0.

Interpreta varias acciones y las ejecuta
en una única transacción SQLite.

Conserva ia.py y domotica.py.
"""

import json
import re

from contextlib import closing

from backend.app.db import conectar
from backend.app.domotica import calcular_nuevo_estado
from backend.app.ia import (
    interpretar_mensaje,
    normalizar,
    cantidades_mencionadas,
)


VERBOS = (
    r"enciende|encender|prende|prender|activa|activar|"
    r"apaga|apagar|desactiva|desactivar|"
    r"abre|abrir|cierra|cerrar|"
    r"ponlo|ponla|pon|poner|ponga|"
    r"ajustalo|ajustala|ajusta|ajustar|"
    r"configuralo|configura|configurar|"
    r"dejalo|dejala|deja|"
    r"establece|establecer|fija|"
    r"sube|suba|aumenta|aumentar|"
    r"baja|baje|disminuye|disminuir|reduce"
)

SEPARADOR = re.compile(
    rf"\s*(?:\s+y\s+|\s+luego\s+|"
    rf"\s+despues\s+|[,;]\s*)"
    rf"(?=(?:por favor\s+)?(?:{VERBOS})\b)"
)

NEGACIONES = re.compile(
    r"\b(?:no|nunca|excepto|salvo|sin)\b"
)


# ==========================================
# OBTENER NÚMERO
# ==========================================

def _numero(texto: str):

    encontrado = re.search(
        r"(?<!\w)\d+(?:[.,]\d+)?(?!\w)",
        texto
    )

    if not encontrado:
        return None

    valor = float(
        encontrado.group().replace(",", ".")
    )

    return (
        int(valor)
        if valor.is_integer()
        else valor
    )


# ==========================================
# OBTENER VERBO
# ==========================================

def _verbo(texto: str):

    encontrado = re.search(
        rf"\b(?:{VERBOS})\b",
        texto
    )

    return (
        encontrado.group()
        if encontrado
        else None
    )


# ==========================================
# CLASIFICAR ACCIÓN
# ==========================================

def _accion(verbo: str | None):

    if verbo in {
        "enciende", "encender",
        "prende", "prender",
        "activa", "activar"
    }:
        return "encender"

    if verbo in {
        "apaga", "apagar",
        "desactiva", "desactivar"
    }:
        return "apagar"

    if verbo in {"abre", "abrir"}:
        return "abrir"

    if verbo in {"cierra", "cerrar"}:
        return "cerrar"

    if verbo in {
        "sube", "suba",
        "aumenta", "aumentar"
    }:
        return "aumentar"

    if verbo in {
        "baja", "baje",
        "disminuye", "disminuir",
        "reduce"
    }:
        return "disminuir"

    if verbo:
        return "establecer"

    return None


# ==========================================
# IDENTIFICAR DISPOSITIVOS
# ==========================================

def _dispositivos_explicitos(texto: str):

    hallados = []

    # Luz de sala
    if (
        "luz_sala" in texto
        or (
            re.search(
                r"\b(?:luz|luces)\b",
                texto
            )
            and re.search(
                r"\bsala|salon\b",
                texto
            )
        )
    ):
        hallados.append("luz_sala")

    # Luz de habitación
    if (
        "luz_habitacion" in texto
        or (
            re.search(
                r"\b(?:luz|luces)\b",
                texto
            )
            and re.search(
                r"\b(?:habitacion|dormitorio|cuarto)\b",
                texto
            )
        )
    ):
        hallados.append("luz_habitacion")

    # Aire acondicionado
    if re.search(
        r"\b(?:aire(?:\s+(?:acondicionado|condicionado))?"
        r"|climatizador)\b",
        texto
    ):
        hallados.append(
            "aire_acondicionado"
        )

    # Ventilador
    if re.search(
        r"\bventilador\b",
        texto
    ):
        hallados.append("ventilador")

    # Puerta
    if re.search(
        r"\bpuerta\b",
        texto
    ):
        hallados.append("puerta_principal")

    return list(
        dict.fromkeys(hallados)
    )


# ==========================================
# RECONOCER TODAS LAS LUCES
# ==========================================

def _luces_juntas(texto: str):

    # Ignorar el contenido entre paréntesis
    # para identificar la acción principal.
    principal = re.sub(
        r"\([^)]*\)",
        "",
        texto
    ).strip()

    grupo = bool(
        re.search(
            r"\b(?:(?:todas|ambas)\s+las\s+luces|"
            r"las\s+luces\s+(?:de\s+)?"
            r"(?:la\s+)?(?:casa|hogar|apartamento))\b",
            principal
        )
    )

    dos_lugares = (
        (
            "luz_sala" in texto
            and "luz_habitacion" in texto
        )
        or (
            re.search(
                r"\b(?:luz|luces)\b",
                principal
            ) is not None
            and re.search(
                r"\b(?:sala|salon)\b",
                principal
            ) is not None
            and re.search(
                r"\b(?:habitacion|dormitorio|cuarto)\b",
                principal
            ) is not None
            and " y " in principal
        )
    )

    if not (grupo or dos_lugares):
        return None

    if re.search(
        r"\b(?:aire|ventilador|puerta)\b",
        principal
    ):
        return None

    verbos = re.findall(
        rf"\b(?:{VERBOS})\b",
        principal
    )

    if (
        len(verbos) != 1
        or _accion(verbos[0])
        not in {"encender", "apagar"}
    ):
        raise ValueError(
            "Indica una única acción: "
            "encender o apagar ambas luces."
        )

    accion = _accion(
        verbos[0]
    )

    return [
        {
            "clave": "luz_sala",
            "accion": accion,
            "valor": None
        },
        {
            "clave": "luz_habitacion",
            "accion": accion,
            "valor": None
        }
    ]


# ==========================================
# INTERPRETAR UNA INSTRUCCIÓN
# ==========================================

def _interpretar_parte(
    parte: str,
    estados: dict,
    anterior: str | None
):

    texto = normalizar(
        parte
    ).strip(" .!?¡¿")

    if NEGACIONES.search(texto):

        raise ValueError(
            "La orden incluye una negación "
            "o excepción ambigua."
        )

    # Todas las luces
    luces = _luces_juntas(texto)

    if luces is not None:
        return luces, "luces"

    # Ejemplo:
    # "Enciende el aire acondicionado
    #  y ponlo a 28 grados".
    pronombre = re.fullmatch(
        r"(?:ponlo|ponla|dejalo|dejala|"
        r"ajustalo|ajustala|configuralo)"
        r"\s+(?:a|en)\s+"
        r"(\d+(?:[.,]\d+)?)"
        r"\s*(?:grados?|°c|°)?",
        texto
    )

    if pronombre:

        if anterior != "aire_acondicionado":

            raise ValueError(
                "No está claro a qué dispositivo "
                "se refiere 'ponlo'."
            )

        return [{
            "clave": anterior,
            "accion": "establecer",
            "valor": _numero(
                pronombre.group(1)
            )
        }], anterior

    # Identificar dispositivo y verbo
    encontrados = _dispositivos_explicitos(
        texto
    )

    verbo = _verbo(texto)

    accion = _accion(verbo)

    if (
        len(encontrados) == 1
        and accion
    ):

        clave = encontrados[0]

        cantidad = _numero(texto)

        # Luces
        if (
            clave.startswith("luz_")
            and accion in {
                "encender", "apagar"
            }
            and cantidad is None
        ):

            return [{
                "clave": clave,
                "accion": accion,
                "valor": None
            }], clave

        # Puerta
        if (
            clave == "puerta_principal"
            and accion in {
                "abrir", "cerrar"
            }
            and cantidad is None
        ):

            return [{
                "clave": clave,
                "accion": accion,
                "valor": None
            }], clave

        # Aire acondicionado y ventilador
        if clave in {
            "aire_acondicionado",
            "ventilador"
        }:

            if (
                accion in {
                    "encender", "apagar"
                }
                and cantidad is None
            ):

                return [{
                    "clave": clave,
                    "accion": accion,
                    "valor": None
                }], clave

            if accion in {
                "aumentar", "disminuir"
            }:

                # "Sube a 28" significa
                # establecer una temperatura final.
                if (
                    clave == "aire_acondicionado"
                    and re.search(
                        r"\b(?:a|hasta)\s+\d",
                        texto
                    )
                ):
                    accion = "establecer"

                return [{
                    "clave": clave,
                    "accion": accion,
                    "valor": cantidad
                }], clave

            if (
                clave == "aire_acondicionado"
                and accion == "establecer"
                and cantidad is not None
            ):

                return [{
                    "clave": clave,
                    "accion": "establecer",
                    "valor": cantidad
                }], clave

    # Evitar instrucciones no separadas.
    if " y " in texto:

        raise ValueError(
            "Separa las instrucciones indicando "
            "una acción para cada dispositivo."
        )

    # Para frases más flexibles usamos
    # el intérprete de Ollama existente.
    decision = interpretar_mensaje(
        parte,
        estados
    )

    if (
        not decision.dispositivo
        or not decision.accion
    ):

        raise ValueError(
            "No pude interpretar esta instrucción: "
            + parte
        )

    # Rechazar números inventados por la IA.
    if (
        decision.valor is not None
        and float(decision.valor)
        not in cantidades_mencionadas(parte)
    ):

        raise ValueError(
            "El modelo devolvió un número "
            "que no se mencionó."
        )

    return [{
        "clave": decision.dispositivo,
        "accion": decision.accion,
        "valor": decision.valor
    }], decision.dispositivo


# ==========================================
# INTERPRETAR EL MENSAJE COMPLETO
# ==========================================

def interpretar_lote(
    mensaje: str,
    estados: dict
) -> list[dict] | None:

    texto = normalizar(
        mensaje
    ).strip(" .!?¡¿")

    if not texto:
        raise ValueError("Mensaje vacío.")

    # Proteger las conjunciones dentro
    # de los paréntesis.
    protegido = re.sub(
        r"\([^)]*\)",
        lambda m: m.group().replace(
            " y ",
            " __CONJ__ "
        ),
        texto
    )

    partes = [
        parte.replace(
            " __CONJ__ ",
            " y "
        ).strip(" .!?¡¿")

        for parte in SEPARADOR.split(
            protegido
        )

        if parte.strip(" .!?¡¿")
    ]

    colectiva = (
        _luces_juntas(texto)
        if len(partes) == 1
        else None
    )

    # Si es una orden individual normal,
    # la procesará ia.py.
    if (
        len(partes) == 1
        and colectiva is None
    ):

        if (
            " y " in texto
            or re.search(
                r"\b(?:luego|despues)\b",
                texto
            )
        ):

            raise ValueError(
                "Hay varias instrucciones ambiguas. "
                "Sepáralas con 'y' y un verbo."
            )

        return None

    # Evitar acciones con excepciones.
    if NEGACIONES.search(texto):

        raise ValueError(
            "La orden incluye una negación "
            "o excepción ambigua."
        )

    ordenes = []

    anterior = None

    if colectiva is not None:

        ordenes = colectiva

    else:

        for parte in partes:

            nuevas, anterior = _interpretar_parte(
                parte,
                estados,
                anterior
            )

            ordenes.extend(nuevas)

    if not 2 <= len(ordenes) <= 8:

        raise ValueError(
            "Se admiten entre 2 y 8 "
            "acciones por mensaje."
        )

    # Todos deben existir en el apartamento.
    for orden in ordenes:

        if orden["clave"] not in estados:

            raise ValueError(
                "Dispositivo no disponible: "
                + orden["clave"]
            )

    return ordenes


# ==========================================
# EJECUTAR TODAS LAS ACCIONES EN SQLITE
# ==========================================

def ejecutar_lote(
    id_apartamento: int,
    ordenes: list[dict]
) -> list[dict]:

    if (
        type(id_apartamento) is not int
        or id_apartamento < 1
    ):

        raise ValueError(
            "Apartamento inválido."
        )

    if (
        not isinstance(ordenes, list)
        or not 2 <= len(ordenes) <= 8
    ):

        raise ValueError(
            "Lote inválido."
        )

    resultados = []

    with closing(conectar()) as conexion:

        with conexion:

            # Todas las acciones forman
            # una sola transacción.
            conexion.execute(
                "BEGIN IMMEDIATE"
            )

            for numero, orden in enumerate(
                ordenes,
                start=1
            ):

                clave = orden["clave"]

                accion = orden["accion"]

                valor = orden.get("valor")

                # Obtener el estado REAL desde SQLite.
                fila = conexion.execute("""
                    SELECT
                        tipo,
                        estado_json
                    FROM dispositivos
                    WHERE id_apartamento = ?
                      AND clave = ?
                """, (
                    id_apartamento,
                    clave
                )).fetchone()

                if fila is None:

                    raise ValueError(
                        f"Acción {numero}: dispositivo "
                        f"ajeno o inexistente: {clave}."
                    )

                anterior = json.loads(
                    fila["estado_json"]
                )

                # Calcular usando el motor domótico.
                try:

                    nuevo = calcular_nuevo_estado(
                        fila["tipo"],
                        accion,
                        valor,
                        anterior
                    )

                except (
                    ValueError,
                    TypeError,
                    KeyError
                ) as error:

                    raise ValueError(
                        f"Acción {numero} "
                        f"({clave}): {error}"
                    ) from error

                resultado = (
                    "sin_cambios"
                    if nuevo == anterior
                    else "ejecutado"
                )

                # Guardar el nuevo estado.
                conexion.execute("""
                    UPDATE dispositivos
                    SET estado_json = ?
                    WHERE id_apartamento = ?
                      AND clave = ?
                """, (
                    json.dumps(
                        nuevo,
                        ensure_ascii=False
                    ),
                    id_apartamento,
                    clave
                ))

                # Registrar también el historial.
                conexion.execute("""
                    INSERT INTO historial_acciones (
                        id_apartamento,
                        clave,
                        accion,
                        valor,
                        estado_anterior_json,
                        estado_nuevo_json,
                        resultado
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    id_apartamento,
                    clave,
                    accion,
                    valor,
                    json.dumps(
                        anterior,
                        ensure_ascii=False
                    ),
                    json.dumps(
                        nuevo,
                        ensure_ascii=False
                    ),
                    resultado
                ))

                resultados.append({
                    "dispositivo": clave,
                    "accion": accion,
                    "valor": valor,
                    "resultado": resultado,
                    "estado_nuevo": nuevo
                })

    # Si alguna acción falla, SQLite
    # revierte todo y no llega aquí.
    return resultados
