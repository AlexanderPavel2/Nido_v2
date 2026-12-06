"""Supervisión energética administrativa de solo lectura."""
from contextlib import closing
from datetime import datetime
from typing import Literal

from backend.app.db import conectar
from backend.app.energia.calculos import (
    ZONA_PERU, obtener_ahora_ms, obtener_limites_periodo,
    calcular_consumo_kwh,
)

PeriodoAdmin = Literal["hoy", "semana", "mes"]
GRUPOS = {"aire_acondicionado": "Climatización", "ventilador": "Ventilación",
          "luz": "Iluminación", "puerta": "Puertas"}


def calcular_supervision(conexion, periodo: PeriodoAdmin, ahora_ms: int) -> dict:
    """Consulta un snapshot. El llamador debe verificar autorización."""
    inicio, fin = obtener_limites_periodo(periodo, ahora_ms)
    fin = min(fin, ahora_ms)
    paso = 3_600_000 if periodo == "hoy" else 86_400_000
    mes = datetime.fromtimestamp(ahora_ms / 1000, ZONA_PERU).strftime("%Y-%m")
    hogares = {}
    for fila in conexion.execute("""
        SELECT ap.id_apartamento, ap.codigo,
               EXISTS (SELECT 1 FROM tarifa_electrica t
                       WHERE t.id_apartamento = ap.id_apartamento
                       AND t.vigente_desde_ms <= ?) AS tarifa,
               EXISTS (SELECT 1 FROM presupuesto_energia p
                       WHERE p.id_apartamento = ap.id_apartamento
                       AND p.periodo = ?) AS presupuesto
        FROM apartamentos ap
        JOIN clientes_apartamentos ca ON ca.id_apartamento = ap.id_apartamento
        ORDER BY ap.codigo
    """, (ahora_ms, mes)):
        id_ap, codigo, tarifa, presupuesto = fila
        hogares[id_ap] = {"codigo": codigo, "consumo_kwh": None,
                          "potencia_actual_w": None, "tarifa": bool(tarifa),
                          "presupuesto": bool(presupuesto)}

    # La potencia incluye movimientos de puerta aún vigentes.
    for id_ap, potencia in conexion.execute("""
        SELECT d.id_apartamento, SUM(r.potencia_w)
        FROM registro_energetico r JOIN dispositivos d USING (id_dispositivo)
        JOIN clientes_apartamentos ca ON ca.id_apartamento = d.id_apartamento
        WHERE r.inicio_ms <= ? AND (r.fin_ms IS NULL OR r.fin_ms > ?)
        GROUP BY d.id_apartamento
    """, (ahora_ms, ahora_ms)):
        hogares[id_ap]["potencia_actual_w"] = float(potencia)

    bins = [{"etiqueta": datetime.fromtimestamp(t/1000, ZONA_PERU).strftime(
        "%H:%M" if periodo == "hoy" else "%d/%m"), "consumo_kwh": None}
        for t in range(inicio, fin, paso)]
    grupos = {nombre: 0.0 for nombre in GRUPOS.values()}
    for id_ap, tipo, desde, hasta, potencia in conexion.execute("""
        SELECT d.id_apartamento, d.tipo, r.inicio_ms, r.fin_ms, r.potencia_w
        FROM registro_energetico r JOIN dispositivos d USING (id_dispositivo)
        JOIN clientes_apartamentos ca ON ca.id_apartamento = d.id_apartamento
        WHERE r.inicio_ms < ? AND (r.fin_ms IS NULL OR r.fin_ms > ?)
    """, (fin, inicio)):
        a = max(inicio, desde)
        b = min(fin, hasta if hasta is not None else fin)
        if b <= a:
            continue
        energia = calcular_consumo_kwh(potencia, b-a)
        h = hogares[id_ap]
        h["consumo_kwh"] = (h["consumo_kwh"] or 0.0) + energia
        grupo = GRUPOS.get(tipo, "Otros")
        grupos[grupo] = grupos.get(grupo, 0.0) + energia
        while a < b:
            indice = (a-inicio)//paso
            limite = min(b, inicio + (indice+1)*paso)
            tramo = bins[indice]
            tramo["consumo_kwh"] = (tramo["consumo_kwh"] or 0.0) + calcular_consumo_kwh(potencia, limite-a)
            a = limite

    valores = list(hogares.values())
    con_datos = [h["consumo_kwh"] for h in valores if h["consumo_kwh"] is not None]
    potencias = [h["potencia_actual_w"] for h in valores if h["potencia_actual_w"] is not None]
    total = sum(con_datos) if con_datos else None
    return {"periodo": periodo, "inicio_ms": inicio, "fin_ms": fin,
            "apartamentos_total": len(valores), "apartamentos_con_datos": len(con_datos),
            "apartamentos_con_potencia": len(potencias),
            "consumo_kwh": total, "potencia_actual_w": sum(potencias) if potencias else None,
            "consumo_medio_kwh": total/len(con_datos) if con_datos else None,
            "con_tarifa": sum(h["tarifa"] for h in valores),
            "con_presupuesto": sum(h["presupuesto"] for h in valores),
            "historial": bins,
            "distribucion": [{"grupo": k, "consumo_kwh": v if con_datos else None,
                              "participacion_pct": v/total*100 if total else 0.0} for k,v in grupos.items()],
            "apartamentos": sorted(valores, key=lambda h: (h["consumo_kwh"] is None, -(h["consumo_kwh"] or 0), h["codigo"]))}


def obtener_supervision_energia(periodo: PeriodoAdmin = "mes") -> dict:
    with closing(conectar()) as conexion:
        conexion.execute("PRAGMA query_only = ON")
        conexion.execute("BEGIN")
        return calcular_supervision(conexion, periodo, obtener_ahora_ms())
