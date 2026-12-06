"""Ejecutar desde la raíz de Nido, con FastAPI detenido. Conserva cambios locales."""
from pathlib import Path
import sys
import shutil
from datetime import datetime

ROOT = Path.cwd()

def reemplazar(texto, viejo, nuevo):
    if texto.count(viejo) != 1:
        raise ValueError("No se encontró exactamente un bloque esperado: " + viejo[:100])
    return texto.replace(viejo, nuevo, 1)

def principal(texto):
    texto = reemplazar(texto, 'from backend.app.domotica import ejecutar_accion', 'from backend.app.domotica import ejecutar_accion\nfrom backend.app.energia.asistente import resolver_energia')
    viejo = '''    pendiente = obtener_pendiente(
        apartamento,
        sesion_id
    )

    # --------------------------------------
    # CANCELACIÓN'''
    nuevo = '''    pendiente = obtener_pendiente(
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
    # CANCELACIÓN'''
    return reemplazar(texto, viejo, nuevo)

def memoria(texto):
    viejo = '''            tipo = (
                "conversacion"
                if estado == "conversacion"
                else "domotica"
            )'''
    nuevo = '''            tipo = (
                "energia" if estado == "consulta_energia"
                else "conversacion" if estado == "conversacion"
                else "domotica"
            )
            if tipo == "energia":
                # No asociar una consulta energética con una orden anterior.
                ultimo = None'''
    texto = reemplazar(texto, viejo, nuevo)
    viejo = '''            historial = anterior[
                -MAX_INTERACCIONES:
            ]'''
    nuevo = '''            if tipo == "energia" and isinstance(resultado.get("recomendacion_energia"), dict):
                anterior[-1]["recomendacion_energia"] = resultado["recomendacion_energia"]

            historial = anterior[
                -MAX_INTERACCIONES:
            ]'''
    return reemplazar(texto, viejo, nuevo)

def domotica(texto):
    viejo = '''def ejecutar_accion(
    id_apartamento: int,
    clave: str,
    accion: str,
    valor: float | None = None
) -> dict:'''
    nuevo = '''def ejecutar_accion(
    id_apartamento: int,
    clave: str,
    accion: str,
    valor: float | None = None,
    *,
    estado_esperado: dict | None = None
) -> dict:'''
    texto = reemplazar(texto, viejo, nuevo)
    viejo = '''            # 5. Calcular el estado nuevo
            nuevo = calcular_nuevo_estado('''
    nuevo = '''            # Revalidar recomendaciones dentro de la misma transacción.
            if estado_esperado is not None and anterior != estado_esperado:
                raise ValueError("El dispositivo cambió. Solicita una recomendación nueva.")

            # 5. Calcular el estado nuevo
            nuevo = calcular_nuevo_estado('''
    return reemplazar(texto, viejo, nuevo)

def main():
    cambios = {'backend/app/main.py':principal, 'backend/app/memoria_contextual.py':memoria, 'backend/app/domotica.py':domotica}
    if not (ROOT/'backend/app/energia/asistente.py').is_file():
        raise ValueError('Primero copia backend/app/energia/asistente.py del ZIP a la raíz del proyecto.')
    nuevos = {}
    for ruta, aplicar in cambios.items():
        archivo = ROOT/ruta
        original = archivo.read_text(encoding='utf-8-sig')
        nuevo = aplicar(original)
        compile(nuevo, ruta, 'exec')
        nuevos[archivo] = nuevo
    compile((ROOT/'backend/app/energia/asistente.py').read_text(encoding='utf-8'), 'asistente.py', 'exec')
    if '--verificar' in sys.argv:
        print('Compatibilidad de los 3 bloques comprobada. No se ha modificado ningún archivo.')
        return
    respaldo = ROOT/('respaldo_integracion_energia_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    for archivo in nuevos:
        destino = respaldo/archivo.relative_to(ROOT)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(archivo, destino)
    try:
        for archivo, nuevo in nuevos.items():
            archivo.write_text(nuevo, encoding='utf-8')
    except Exception:
        for archivo in nuevos:
            shutil.copy2(respaldo/archivo.relative_to(ROOT), archivo)
        raise
    print('Integración aplicada. Respaldo:', respaldo)
    for archivo in nuevos: print('Actualizado:', archivo.relative_to(ROOT))

if __name__=='__main__':
    try: main()
    except (ValueError, OSError, SyntaxError) as error:
        print('No se pudo integrar:', error, file=sys.stderr)
        sys.exit(1)
