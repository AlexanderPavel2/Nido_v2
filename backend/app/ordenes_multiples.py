
"""
Nido 2.0: órdenes múltiples.

Interpreta varias instrucciones y las ejecuta
en una sola transacción SQLite.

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
    objetivo_temperatura,
    cambio_temperatura,
    cantidades_mencionadas,
)


VERBOS = (
    r"enciende|encender|prende|prender|activa|activar|"
    r"apaga|apagar|desactiva|desactivar|abre|abrir|"
    r"cierra|cerrar|pon|ponlo|ponla|ponga|"
    r"establece|ajusta|ajustalo|dejalo|"
    r"configura|sube|suba|aumenta|aumente|"
    r"baja|baje|disminuye|reduce"
)

INICIO_ORDEN = rf"(?:{VERBOS})\b"


def obtener_numero(texto):
    encontrado = re.search(
        r"(?<!\w)\d+(?:[.,]\d+)?(?!\w)",
        texto
    )

    if not encontrado:
        return None

    numero = float(
        encontrado.group().replace(",", ".")
    )

    return (
        int(numero)
        if numero.is_integer()
        else numero
    )


def obtener_accion(texto):
    encontrado = re.search(
        rf"\b({VERBOS})\b",
        texto
    )

    if not encontrado:
        return None

    palabra = encontrado.group(1)

    if palabra in {
        "enciende", "encender",
        "prende", "prender",
        "activa", "activar"
    }:
        return "encender"

    if palabra in {
        "apaga", "apagar",
        "desactiva", "desactivar"
    }:
        return "apagar"

    if palabra in {"abre", "abrir"}:
        return "abrir"

    if palabra in {"cierra", "cerrar"}:
        return "cerrar"

    if palabra in {
        "sube", "suba",
        "aumenta", "aumente"
    }:
        return "aumentar"

    if palabra in {
        "baja", "baje",
        "disminuye", "reduce"
    }:
        return "disminuir"

    return "establecer"


# ==========================================
# CONTROL DE AMBAS LUCES
# ==========================================

def luces_colectivas(texto):

    if re.search(
        r"\b(?:no|nunca|excepto|salvo)\b",
        texto
    ):
        raise ValueError(
            "La orden colectiva contiene una negación "
            "o excepción que necesita aclaración."
        )

    tiene_ambas_claves = (
        "luz_sala" in texto
        and "luz_habitacion" in texto
    )

    tiene_ambas_habitaciones = bool(
        re.search(r"\b(?:luz|luces)\b", texto)
        and re.search(r"\bsala\b", texto)
        and re.search(
            r"\b(?:habitacion|dormitorio|cuarto)\b",
            texto
        )
        and " y " in texto
        and not re.search(
            r"\b(?:aire|ventilador|puerta)\b",
            texto
        )
    )

    tiene_grupo = bool(re.search(
        r"\b(?:(?:todas|ambas)\s+las\s+luces|"
        r"las\s+luces\s+(?:de\s+)?"
        r"(?:la\s+)?(?:casa|apartamento|hogar))\b",
        texto
    ))

    if not (
        tiene_ambas_claves
        or tiene_ambas_habitaciones
        or tiene_grupo
    ):
        return None

    accion = obtener_accion(texto)

    if accion not in {"encender", "apagar"}:
        raise ValueError(
            "Indica si deseas encender o apagar ambas luces."
        )

    # Ignorar nombres entre paréntesis al contar verbos.
    texto_principal = re.sub(
        r"\([^)]*\)", "", texto
    )

    verbos_encontrados = re.findall(
        rf"\b(?:{VERBOS})\b",
        texto_principal
    )

    if len(verbos_encontrados) != 1:
        raise ValueError(
            "Separa claramente las acciones que "
            "quieres ejecutar."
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
# SEPARAR INSTRUCCIONES
# ==========================================

def separar_instrucciones(texto):

    # Conservar juntos los nombres entre paréntesis.
    protegido = re.sub(
        r"\([^)]*\)",
        lambda m: m.group().replace(
            " y ", " __y__ "
        ),
        texto
    )

    patron = (
        rf"(?:\s+y\s+|\s+luego\s+|"
        rf"\s+despues\s+|[,;]\s*)"
        rf"(?={INICIO_ORDEN})"
    )

    partes = re.split(
        patron,
        protegido
    )

    return [
        parte.replace(
            " __y__ ", " y "
        ).strip(" .!? ")
        for parte in partes
        if parte.strip(" .!? ")
    ]


# ==========================================
# INTERPRETAR UNA PARTE
# ==========================================

def interpretar_parte(parte, estados, anterior):

    texto = normalizar(parte).strip(" .!?")

    if re.search(
        r"\b(?:no|nunca|excepto|salvo)\b",
        texto
    ):
        raise ValueError(
            "No ejecutaré instrucciones con "
            "negaciones o excepciones ambiguas."
        )

    grupo = luces_colectivas(texto)

    if grupo is not None:
        return grupo, "luces"

    # Ejemplo:
    # "Enciende el aire acondicionado
    #  y ponlo a 28 grados"
    referencia = re.fullmatch(
        r"(?:ponlo|dejalo|ajustalo|configuralo|ponla)"
        r"\s+(?:a|en)\s+"
        r"(\d+(?:[.,]\d+)?)"
        r"\s*(?:grados?|°c|°)?",
        texto
    )

    if referencia:

        if anterior != "aire_acondicionado":
            raise ValueError(
                "No está claro a qué dispositivo "
                "se refiere 'ponlo'."
            )

        return [{
            "clave": anterior,
            "accion": "establecer",
            "valor": obtener_numero(
                referencia.group(1)
            )
        }], anterior

    # Reutilizar las reglas de temperatura existentes.
    temperatura = (
        objetivo_temperatura(texto)
        or cambio_temperatura(texto)
    )

    if temperatura is not None:

        return [{
            "clave": temperatura.dispositivo,
            "accion": temperatura.accion,
            "valor": temperatura.valor
        }], temperatura.dispositivo

    if re.search(r"\by\b", texto):
        raise ValueError(
            "No pude separar todas las instrucciones. "
            "Indica claramente cada acción."
        )

    # Identificar dispositivos explícitos.
    dispositivos = []

    menciona_luz = bool(
        re.search(r"\b(?:luz|luces)\b", texto)
    )

    if (
        "luz_sala" in texto
        or (
            menciona_luz
            and re.search(r"\bsala\b", texto)
        )
    ):
        dispositivos.append("luz_sala")

    if (
        "luz_habitacion" in texto
        or (
            menciona_luz
            and re.search(
                r"\b(?:habitacion|dormitorio|cuarto)\b",
                texto
            )
        )
    ):
        dispositivos.append("luz_habitacion")

    if re.search(
        r"\b(?:aire\s+(?:a?condicionado)|"
        r"climatizador)\b",
        texto
    ):
        dispositivos.append(
            "aire_acondicionado"
        )

    if re.search(r"\bventilador\b", texto):
        dispositivos.append("ventilador")

    if re.search(r"\bpuerta\b", texto):
        dispositivos.append("puerta_principal")

    accion = obtener_accion(texto)

    # Órdenes explícitas sin Ollama.
    if len(dispositivos) == 1 and accion:

        clave = dispositivos[0]

        if (
            clave.startswith("luz_")
            and accion in {"encender", "apagar"}
        ):
            return [{
                "clave": clave,
                "accion": accion,
                "valor": None
            }], clave

        if (
            clave == "puerta_principal"
            and accion in {"abrir", "cerrar"}
        ):
            return [{
                "clave": clave,
                "accion": accion,
                "valor": None
            }], clave

        if clave in {
            "aire_acondicionado",
            "ventilador"
        }:

            if (
                accion in {"encender", "apagar"}
                and obtener_numero(texto) is None
            ):
                return [{
                    "clave": clave,
                    "accion": accion,
                    "valor": None
                }], clave

            if accion in {"aumentar", "disminuir"}:
                return [{
                    "clave": clave,
                    "accion": accion,
                    "valor": obtener_numero(texto)
                }], clave

    # Frases que necesitan interpretación con Ollama.
    decision = interpretar_mensaje(
        parte,
        estados
    )

    if (
        decision.dispositivo is None
        or decision.accion is None
    ):
        raise ValueError(
            "No pude identificar esta instrucción: "
            + parte
        )

    if (
        decision.valor is not None
        and float(decision.valor)
        not in cantidades_mencionadas(parte)
    ):
        raise ValueError(
            "La IA propuso un número no indicado "
            "en tu instrucción."
        )

    return [{
        "clave": decision.dispositivo,
        "accion": decision.accion,
        "valor": decision.valor
    }], decision.dispositivo


# ==========================================
# INTERPRETAR LISTA COMPLETA
# ==========================================

def interpretar_lote(mensaje, estados):

    texto = normalizar(mensaje)

    partes = separar_instrucciones(texto)

    # Una orden normal utiliza el flujo antiguo.
    if (
        len(partes) == 1
        and luces_colectivas(partes[0]) is None
        and not re.search(r"\by\b", texto)
    ):
        return None

    if (
        len(partes) == 1
        and luces_colectivas(partes[0]) is None
    ):
        raise ValueError(
            "Hay varias instrucciones que "
            "no pude separar con seguridad."
        )

    ordenes = []
    anterior = None

    for parte in partes:

        nuevas, anterior = interpretar_parte(
            parte,
            estados,
            anterior
        )

        ordenes.extend(nuevas)

    if not 2 <= len(ordenes) <= 8:
        raise ValueError(
            "Se permiten entre 2 y 8 acciones "
            "por mensaje."
        )

    for orden in ordenes:

        if orden["clave"] not in estados:
            raise ValueError(
                "Dispositivo no disponible: "
                + orden["clave"]
            )

    return ordenes


# ==========================================
# EJECUCIÓN ATÓMICA EN SQLITE
# ==========================================

def ejecutar_lote(id_apartamento, ordenes):

    if (
        type(id_apartamento) is not int
        or id_apartamento < 1
    ):
        raise ValueError(
            "Apartamento no válido."
        )

    if (
        not isinstance(ordenes, list)
        or not 2 <= len(ordenes) <= 8
    ):
        raise ValueError(
            "Lote de acciones inválido."
        )

    resultados = []

    with closing(conectar()) as conexion:

        with conexion:

            # Todas las acciones comparten la transacción.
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

                fila = conexion.execute("""
                    SELECT tipo, estado_json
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
                        "no disponible en este apartamento."
                    )

                estado_anterior = json.loads(
                    fila["estado_json"]
                )

                try:
                    estado_nuevo = calcular_nuevo_estado(
                        fila["tipo"],
                        accion,
                        valor,
                        estado_anterior
                    )

                except (
                    ValueError,
                    TypeError,
                    KeyError
                ) as error:

                    raise ValueError(
                        f"Acción {numero} ({clave}): {error}"
                    ) from error

                resultado = (
                    "sin_cambios"
                    if estado_anterior == estado_nuevo
                    else "ejecutado"
                )

                conexion.execute("""
                    UPDATE dispositivos
                    SET estado_json = ?
                    WHERE id_apartamento = ?
                      AND clave = ?
                """, (
                    json.dumps(
                        estado_nuevo,
                        ensure_ascii=False
                    ),
                    id_apartamento,
                    clave
                ))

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
                        estado_anterior,
                        ensure_ascii=False
                    ),
                    json.dumps(
                        estado_nuevo,
                        ensure_ascii=False
                    ),
                    resultado
                ))

                resultados.append({
                    "dispositivo": clave,
                    "accion": accion,
                    "valor": valor,
                    "resultado": resultado,
                    "estado_nuevo": estado_nuevo
                })

    # Esta línea se alcanza tras confirmar el commit.
    return resultados
