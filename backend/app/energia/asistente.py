"""Consultas energéticas de Nido; cálculos del simulador, no del LLM."""
import json
import re
import time
from datetime import datetime

from backend.app.ia import normalizar
from backend.app.domotica import ejecutar_accion
from backend.app.energia.rutas import conexion_energia
from backend.app.energia.calculos import ZONA_PERU, obtener_ahora_ms, obtener_limites_periodo
from backend.app.energia.configuracion import obtener_tarifa, obtener_presupuesto, obtener_inicio_registro
from backend.app.energia.servicios import obtener_resumen_periodo, obtener_resumen_rango
from backend.app.energia.perfiles import obtener_potencia_w

NOMBRES = {"luz_sala": "luz de la sala", "luz_habitacion": "luz de la habitación", "ventilador": "ventilador", "aire_acondicionado": "aire acondicionado", "puerta_principal": "puerta principal"}
PERIODOS = {"hoy": "hoy", "semana": "esta semana", "mes": "este mes", "ayer": "ayer"}
NOTA = " Valores estimados del simulador; no incluyen cargos fijos ni impuestos."
CLAVES = r"\b(?:consum\w*|electricidad|electric\w*|energia|energetic\w*|kwh|vatios?|watts?|potencia|tarifa|presupuesto|ahorr\w*|recibo|factura|gasto|gast[aeo]\w*|pagare|pagar|pago|cost[oa]\w*)\b"
ACCION = r"^(?:por favor\s+)?(?:enciende|prende|apaga|activa|desactiva|abre|cierra|sube|baja|aumenta|disminuye|ajusta|establece|pon|configura)\b"
CONFIRMACIONES = {"aplica la recomendacion", "realiza ese cambio", "haz ese cambio", "aplica ese cambio"}


def _resultado(texto, **extras):
    return {"estado": "consulta_energia", "respuesta": texto, **extras}


def _dinero(v):
    return "sin costo disponible" if v is None else f"S/ {v:.2f}"


def _nombre(clave):
    return NOMBRES.get(clave, clave.replace("_", " "))


def _dispositivos(t):
    claves = []
    if re.search(r"\b(?:aire(?: acondicionado)?|ac)\b", t): claves.append("aire_acondicionado")
    if re.search(r"\bventilador(?:es)?\b", t): claves.append("ventilador")
    if re.search(r"\bpuerta(?:s)?\b", t): claves.append("puerta_principal")
    if re.search(r"\b(?:luz|luces|iluminacion|focos?)\b", t):
        if "sala" in t: claves.append("luz_sala")
        elif re.search(r"\b(?:habitacion|dormitorio|cuarto)\b", t): claves.append("luz_habitacion")
        else: claves.extend(["luz_sala", "luz_habitacion"])
    return claves


def _periodo(t):
    if re.search(r"\bayer\b", t): return "ayer"
    if re.search(r"\b(?:hoy|dia de hoy|este dia)\b", t): return "hoy"
    if re.search(r"\bsemana\b", t): return "semana"
    return "mes"


def _horas(t):
    m = re.search(r"\b(\d+(?:[.,]\d+)?|una?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|media)\s*(horas?|minutos?)\b", t)
    if not m: return None
    palabras = dict(zip("un una dos tres cuatro cinco seis siete ocho nueve diez media".split(), [1,1,2,3,4,5,6,7,8,9,10,.5]))
    valor = palabras.get(m[1])
    if valor is None: valor = float(m[1].replace(",", "."))
    return valor / 60 if m[2].startswith("minuto") else valor


def _resumen(c, a, p, ahora):
    if p != "ayer": return obtener_resumen_periodo(c, a, p, ahora)
    inicio, _ = obtener_limites_periodo("hoy", ahora)
    return obtener_resumen_rango(c, a, inicio-86400000, inicio, ahora)


def _estado(c, a, clave):
    fila = c.execute("SELECT estado_json FROM dispositivos WHERE id_apartamento=? AND clave=?", (a, clave)).fetchone()
    return json.loads(fila[0]) if fila else None


def _proyeccion(c, a, ahora):
    d = _resumen(c, a, "mes", ahora)
    ini, fin = obtener_limites_periodo("mes", ahora)
    registro = obtener_inicio_registro(c, a)
    duracion = ahora - max(ini, registro) if registro is not None else 0
    if duracion < 86400000 or not d["datos_disponibles"]:
        return "Aún no puedo proyectar el mes: necesito al menos 24 horas de registro energético."
    futuro = d["consumo_kwh"] / duracion * max(0, fin-ahora)
    t = obtener_tarifa(c, a, ahora)["precio_kwh"]
    costo = None if t is None or d["costo_soles"] is None else d["costo_soles"] + futuro*t
    return f"Si mantienes el ritmo observado, terminarías el mes con {d['consumo_kwh']+futuro:.3f} kWh. Costo proyectado: {_dinero(costo)}." + NOTA


def _recomendacion(c, a, ahora):
    estado = _estado(c, a, "aire_acondicionado")
    if estado and estado.get("encendido") and estado["temperatura"] < 26:
        nuevo = {**estado, "temperatura": 26}
        diferencia = obtener_potencia_w("aire_acondicionado", estado) - obtener_potencia_w("aire_acondicionado", nuevo)
        if diferencia > 0:
            return _resultado(f"Tu aire acondicionado está a {estado['temperatura']} °C. Si te resulta cómodo, ajustarlo a 26 °C reduciría su potencia estimada en {diferencia:.0f} W ({diferencia/1000:.3f} kWh por hora de uso). Es una estimación del simulador. Si deseas hacerlo, escribe «aplica la recomendación». No he cambiado ningún dispositivo.", recomendacion_energia={"clave":"aire_acondicionado", "accion":"establecer", "valor":26, "estado_previo":estado, "creada":int(time.time())})
    return _resultado("Apaga las luces y el ventilador cuando no los necesites. Si utilizas el aire acondicionado, evita temperaturas más bajas de lo necesario. Consulta Energía para identificar los dispositivos de mayor consumo. No he cambiado ningún dispositivo.")


def _confirmar(a, anterior):
    r = anterior.get("recomendacion_energia") if isinstance(anterior, dict) else None
    if not isinstance(r, dict) or r.get("clave") != "aire_acondicionado" or r.get("accion") != "establecer" or r.get("valor") != 26 or not isinstance(r.get("creada"), int) or not 0 <= time.time()-r["creada"] <= 300:
        return _resultado("No hay una recomendación vigente para aplicar. Solicita una nueva recomendación de ahorro o indica el dispositivo y el cambio exacto.")
    with conexion_energia() as c:
        actual = _estado(c, a, "aire_acondicionado")
    if actual != r.get("estado_previo"):
        return _resultado("El estado del aire acondicionado cambió. Solicita una nueva recomendación antes de aplicar el ajuste.")
    try:
        e = ejecutar_accion(a, "aire_acondicionado", "establecer", 26, estado_esperado=r["estado_previo"])
    except ValueError as error:
        return _resultado(str(error))
    return {"estado": e["resultado"], "respuesta": f"Aire acondicionado: {e['estado_nuevo']['temperatura']} °C. Ajuste aplicado.", "ejecucion": e}


def resolver_energia(mensaje, apartamento, memoria):
    """Devuelve None para continuar con el motor domótico original."""
    t = normalizar(mensaje).strip(" ¿?¡!.,")
    historial = memoria.get("historial", [])
    anterior = historial[-1] if historial and isinstance(historial[-1], dict) else {}
    if t in CONFIRMACIONES: return _confirmar(apartamento, anterior)
    if anterior.get("recomendacion_energia") and t in {"no", "cancela", "cancelar", "olvidalo", "ya no", "no gracias"}:
        return _resultado("Recomendación cancelada. No he cambiado ningún dispositivo.")
    if not re.search(CLAVES, t):
        # No aplicar una orden ambigua al último dispositivo tras una consulta energética.
        if anterior.get("tipo") == "energia" and re.fullmatch(r"(?:si|hazlo|realizalo|aplicalo|apagalo|apagala|enciendelo|enciendela|bajalo|subelo)(?: por favor)?", t):
            return _resultado("Indica el dispositivo y la acción exacta, o escribe «aplica la recomendación» si hay una recomendación vigente.")
        return None
    # Una orden domótica explícita con un propósito de ahorro sigue la ruta normal.
    # No pasar preguntas hipotéticas, negaciones ni solicitudes de edición energética al motor.
    if re.search(ACCION, t) and _dispositivos(t) and re.search(r"\bpara (?:ahorrar|reducir|disminuir)\b", t) and "?" not in mensaje and not re.search(r"\b(?:si|cuanto|no|sin|durante|por \d+|presupuesto|tarifa)\b", t):
        return None
    if re.search(r"\b(?:cambia|modifica|configura|establece|actualiza|ajusta|pon|guardar|guarda)\b", t) and re.search(r"\b(?:tarifa|presupuesto)\b", t):
        return _resultado("Para cambiar la tarifa o el presupuesto, ingresa a Configuración → Preferencias energéticas. No he modificado esos valores.")
    if re.search(r"\b(?:mes pasado|mes anterior|semana pasada|semana anterior|ano|anual|ultimos|ultimas|hace \d+)\b", t):
        return _resultado("Por ahora puedo consultar hoy, ayer, esta semana o este mes. Indica uno de esos periodos.")
    if re.search(r"\b(?:compar\w*|respecto|mas que ayer|menos que ayer)\b", t):
        return _resultado("Por ahora puedo consultar un periodo a la vez. Para comparar periodos utiliza el dashboard de Energía.")
    ahora = obtener_ahora_ms()
    p = _periodo(t)
    claves = _dispositivos(t)
    with conexion_energia() as c:
        if re.search(r"\b(?:ahorr\w*|reduc\w*)\b", t) and re.search(r"\bapag\w*\b", t) and (claves or _horas(t) is not None):
            h = _horas(t)
            if not claves or len(claves) != 1 or claves[0] == "puerta_principal" or h is None or not 0 < h <= 744:
                return _resultado("Indica un dispositivo (una luz, ventilador o aire acondicionado) y una duración positiva de hasta 744 horas; por ejemplo: ¿Cuánto ahorraría si apago el aire acondicionado durante dos horas?")
            clave = claves[0]; e = _estado(c, apartamento, clave)
            if e is None: return _resultado("Ese dispositivo no está disponible en tu hogar.")
            w = max(0, obtener_potencia_w(clave, e)-obtener_potencia_w(clave, {**e, "encendido":False}))
            kwh = w*h/1000
            tarifa = obtener_tarifa(c, apartamento, ahora)["precio_kwh"]
            return _resultado(f"Si apagas { _nombre(clave) } durante {h:g} horas, evitando que siga en su estado actual, ahorrarías aproximadamente {kwh:.3f} kWh ({_dinero(None if tarifa is None else kwh*tarifa)}). No se ha apagado ni programado ningún dispositivo."+NOTA)
        if re.search(r"\b(?:recomiend\w*|recomend\w*|consejos?|como|ayudame|quiero)\b", t) and re.search(r"\b(?:ahorr\w*|reduc\w*|disminu\w*|consum\w*|eficien\w*)\b", t):
            return _recomendacion(c, apartamento, ahora)
        if "presupuesto" in t:
            b = obtener_presupuesto(c, apartamento, datetime.fromtimestamp(ahora/1000,ZONA_PERU).strftime("%Y-%m"))
            limite = b["limite_soles"]
            if limite is None: return _resultado("Todavía no tienes un presupuesto mensual configurado. Puedes establecerlo en Configuración → Preferencias energéticas.")
            d = _resumen(c, apartamento, "mes", ahora); gasto = d["costo_soles"]
            if gasto is None: return _resultado(f"Tu presupuesto mensual es {_dinero(limite)}, pero aún no hay un costo acumulado calculable. Revisa tus tarifas y registros.")
            restante = limite-gasto
            return _resultado(f"Presupuesto mensual: {_dinero(limite)}. Gasto estimado: {_dinero(gasto)} ({gasto/limite*100:.1f} % utilizado). {'Disponible' if restante>=0 else 'Exceso'}: {_dinero(abs(restante))}."+NOTA)
        if "tarifa" in t or re.search(r"precio (?:del|por) kwh", t):
            tarifa = obtener_tarifa(c, apartamento, ahora)["precio_kwh"]
            return _resultado("No tienes una tarifa configurada." if tarifa is None else f"Tu tarifa eléctrica vigente es S/ {tarifa:.4f} por kWh.")
        if re.search(r"\b(?:proyeccion|proyect\w*|pagare|fin de mes|final(?:izar)? (?:el|del|de) mes|terminar\w* el mes|cuanto (?:voy a|tendre que) pagar|cuanto pagar[eia]?|costara|va a costar|a pagar|a gastar|gastare)\b", t):
            return _resultado(_proyeccion(c, apartamento, ahora))
        d = _resumen(c, apartamento, p, ahora)
        if re.search(r"\b(?:potencia|vatios?|watts?)\b", t):
            rows = [x for x in d["por_dispositivo"] if x["dispositivo"] in claves] if claves else d["por_dispositivo"]
            if not rows or any(x.get("potencia_actual_w") is None for x in rows): return _resultado("No tengo datos suficientes de potencia actual para esa consulta.")
            return _resultado(f"Potencia actual estimada {'de '+', '.join(_nombre(k) for k in claves) if claves else 'del hogar'}: {sum(x['potencia_actual_w'] for x in rows):.1f} W.")
        if not d["datos_disponibles"]: return _resultado(f"Todavía no tengo registros energéticos para {PERIODOS[p]}.")
        if re.search(r"\b(?:por|cada)\s+(?:dispositivo|aparato|equipo|ambiente|habitacion|estancia)s?\b", t):
            ambiente = bool(re.search(r"\b(?:ambiente|habitacion|estancia)s?\b", t))
            nombres = dict(c.execute("SELECT id_habitacion,nombre FROM habitaciones WHERE id_apartamento=?", (apartamento,)).fetchall()) if ambiente else {}
            rows = d["por_habitacion" if ambiente else "por_dispositivo"]
            partes = [f"{nombres.get(x['id_habitacion'], 'Ambiente') if ambiente else _nombre(x['dispositivo'])}: {x['consumo_kwh']:.3f} kWh" if x['intervalos'] else f"{nombres.get(x['id_habitacion'], 'Ambiente') if ambiente else _nombre(x['dispositivo'])}: sin registros" for x in sorted(rows, key=lambda x:x['consumo_kwh'], reverse=True)]
            return _resultado(f"Consumo {PERIODOS[p]} — " + "; ".join(partes) + "." + NOTA)
        if re.search(r"\b(?:mas|mayor|menos|menor|ranking)\b", t) and re.search(r"\b(?:dispositivo\w*|aparato\w*|equipo\w*|ambiente\w*|habitacion\w*|estancia\w*)\b", t):
            ambiente = bool(re.search(r"\b(?:ambiente\w*|habitacion\w*|estancia\w*)\b", t)) and not re.search(r"\b(?:dispositivo\w*|aparato\w*|equipo\w*)\b", t)
            rows = d["por_habitacion" if ambiente else "por_dispositivo"]
            rows = [x for x in rows if x["intervalos"]>0]
            if not rows or d["consumo_kwh"]<=0: return _resultado(f"No hay consumo positivo registrado {PERIODOS[p]} para comparar.")
            menor = bool(re.search(r"\b(?:menos|menor)\b", t))
            orden = sorted(rows, key=lambda x:x["consumo_kwh"], reverse=not menor)
            valor = orden[0]["consumo_kwh"]
            nombres = dict(c.execute("SELECT id_habitacion,nombre FROM habitaciones WHERE id_apartamento=?",(apartamento,)).fetchall()) if ambiente else {}
            nombre = lambda x: nombres.get(x["id_habitacion"],"Ambiente") if ambiente else _nombre(x["dispositivo"])
            empatados = [nombre(x) for x in orden if abs(x["consumo_kwh"]-valor)<1e-9]
            detalle = " cada uno" if len(empatados) > 1 else ""
            return _resultado(f"{'Menor' if menor else 'Mayor'} consumo {PERIODOS[p]}: {', '.join(empatados)}, con {valor:.3f} kWh{detalle} ({orden[0]['participacion_pct']:.1f} % del total{detalle})."+NOTA)
        # Consumo por un dispositivo, ambiente concreto o todo el hogar.
        rows = d["por_dispositivo"]
        etiqueta = "tu hogar"
        if claves:
            rows = [x for x in rows if x["dispositivo"] in claves]; etiqueta = ', '.join(_nombre(k) for k in claves)
        elif re.search(r"\b(?:sala|habitacion|dormitorio|cuarto|cocina)\b", t):
            objetivo = next((x for x in ["sala","habitacion","dormitorio","cuarto","cocina"] if re.search(r"\b"+x+r"\b",t)), "")
            if objetivo in {"dormitorio","cuarto"}: objetivo="habitacion"
            nombres = c.execute("SELECT id_habitacion,nombre FROM habitaciones WHERE id_apartamento=?",(apartamento,)).fetchall()
            ids = [x[0] for x in nombres if objetivo in normalizar(x[1])]
            rows = [x for x in rows if x["id_habitacion"] in ids]; etiqueta=objetivo
        if not rows or not any(x["intervalos"]>0 for x in rows): return _resultado(f"No tengo registros para {etiqueta} {PERIODOS[p]}.")
        consumo = sum(x["consumo_kwh"] for x in rows)
        costo = d["costo_soles"] if etiqueta=="tu hogar" else (sum(x["costo_soles"] for x in rows if x["intervalos"]>0) if all(x["costo_soles"] is not None for x in rows if x["intervalos"]>0) else None)
        return _resultado(f"Consumo de {etiqueta} {PERIODOS[p]}: {consumo:.3f} kWh. Costo estimado: {_dinero(costo)}."+NOTA)
