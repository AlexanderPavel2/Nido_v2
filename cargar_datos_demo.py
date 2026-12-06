"""Nido v2: 20 hogares FICTICIOS para una presentación local.
Ejecutar desde la raíz del proyecto. Sin --aplicar solo comprueba.
No usar en producción. Detener FastAPI antes de ejecutar.
"""
import argparse
import json
import random
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from argon2 import PasswordHasher
from backend.app.db import conectar
from backend.app.admin_provision import DISPOSITIVOS_INICIALES
from backend.app.energia.perfiles import obtener_potencia_w, PERFILES_ENERGETICOS
from backend.app.energia.servicios import obtener_resumen_periodo

PERU = timezone(timedelta(hours=-5))
HORA = 3_600_000
NOMBRES = [
    'Lucía Salazar', 'Mateo Rojas', 'Valeria Torres', 'Diego Campos',
    'Camila Mendoza', 'Andrés Vega', 'Sofía Paredes', 'Gabriel Castro',
    'Elena Ramos', 'Nicolás Flores', 'Mariana León', 'Joaquín Ruiz',
    'Isabel Navarro', 'Daniel Soto', 'Paula Herrera', 'Sebastián Luna',
    'Claudia Medina', 'Adrián Vargas', 'Renata Silva', 'Martín Córdova',
]


def codigo(i): return f'DEMO-NIDO-{i:02d}'
def usuario(i): return f'demo.nido{i:02d}'
def clave_demo(i): return f'NidoDemo-{i:02d}!2026'
def ms(fecha): return int(fecha.timestamp() * 1000)


def estado_hora(clave, i, fecha):
    # Variaciones reproducibles por hogar, día y hora.
    r = random.Random(i * 100000 + fecha.toordinal() * 31 + fecha.hour + sum((j+1)*ord(ch) for j,ch in enumerate(clave))*1009)
    h = fecha.hour
    if clave == 'aire_acondicionado':
        prob = 0.18 + (i % 5) * 0.13
        on = (12 <= h < 23 and r.random() < prob) or (h < 7 and r.random() < prob / 4)
        return {'encendido': on, 'temperatura': r.choice([22, 24, 26, 28])}
    if clave == 'ventilador':
        on = (11 <= h < 24 and r.random() < 0.25 + (i % 4) * 0.13)
        return {'encendido': on, 'velocidad': r.randint(1, 3) if on else 0}
    if clave.startswith('luz_'):
        on = (6 <= h < 8 or 18 <= h < 24) and r.random() < (0.48 + (i % 4) * 0.12)
        return {'encendido': on}
    if clave == 'puerta_principal':
        return {'abierta': False}
    raise ValueError(f'Perfil inesperado: {clave}')


def historial(clave, i, inicio, ahora):
    # Intervalos consecutivos. El último queda abierto.
    filas = []
    cursor = inicio
    anterior = None
    desde = ms(inicio)
    while cursor <= ahora:
        potencia = obtener_potencia_w(clave, estado_hora(clave, i, cursor))
        if anterior is not None and potencia != anterior:
            filas.append((desde, ms(cursor), anterior, 'base'))
            desde = ms(cursor)
        anterior = potencia
        cursor += timedelta(hours=1)
    filas.append((desde, None, anterior, 'base'))
    if clave == 'puerta_principal':
        p = PERFILES_ENERGETICOS[clave]
        extra = p['movimiento'] - p['reposo']
        duracion = int(p['duracion_movimiento_segundos'] * 1000)
        dia = inicio.replace(hour=0, minute=0, second=0, microsecond=0)
        while dia <= ahora:
            for hora in (7, 18):
                abrir = ms(dia + timedelta(hours=hora, minutes=i % 12))
                cerrar = abrir + 60_000
                # Solo operaciones completas anteriores a ahora.
                if abrir >= ms(inicio) and cerrar + duracion <= ms(ahora):
                    filas.extend([(abrir, abrir + duracion, extra, 'movimiento'),
                                  (cerrar, cerrar + duracion, extra, 'movimiento')])
            dia += timedelta(days=1)
    return filas


def comprobar(c):
    requeridas = {'apartamentos','clientes','clientes_apartamentos','habitaciones',
                  'dispositivos','cuentas','auditoria_administrativa','administradores_negocio',
                  'registro_energetico','tarifa_electrica','presupuesto_energia'}
    tablas = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not requeridas <= tablas:
        raise RuntimeError(f'Faltan tablas: {requeridas - tablas}')
    triggers = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
    if not {'trg_energia_nuevo_dispositivo','trg_energia_cambio_estado'} <= triggers:
        raise RuntimeError('Primero activa el registro energético (fase 4).')
    admins = c.execute('SELECT id_admin FROM administradores_negocio WHERE activo=1').fetchall()
    if len(admins) != 1:
        raise RuntimeError('Se requiere exactamente un administrador activo.')
    return admins[0][0]


def verificar_colisiones(c):
    encontrados = 0
    for i in range(1, 21):
        a = c.execute('SELECT id_apartamento FROM apartamentos WHERE codigo=?', (codigo(i),)).fetchone()
        u = c.execute('SELECT id_apartamento FROM cuentas WHERE usuario=?', (usuario(i),)).fetchone()
        if a or u:
            if not a or not u or a[0] != u[0]:
                raise RuntimeError(f'Colisión de código/usuario demo {i}; no se modificará nada.')
            encontrados += 1
    if encontrados not in (0, 20):
        raise RuntimeError('Carga demo parcial detectada. No se modificará nada.')
    return encontrados


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--aplicar', action='store_true', help='Crear 20 hogares ficticios')
    args = parser.parse_args()
    with closing(conectar()) as c:
        admin = comprobar(c)
        ruta = Path(next(r[2] for r in c.execute('PRAGMA database_list') if r[1]=='main'))
        existentes = verificar_colisiones(c)
        print(f'Base de datos: {ruta}')
        if existentes:
            print('Los 20 hogares demo ya existen. No se realizarán cambios.')
            return
        print('Carga prevista: 20 clientes, 20 cuentas, 60 habitaciones, 100 dispositivos, 30 días de consumo simulado.')
        if not args.aplicar:
            print('Solo comprobación. Para crear los datos, usa --aplicar con FastAPI detenido.')
            return
        ahora = datetime.now(PERU)
        inicio = (ahora - timedelta(days=30)).replace(minute=0,second=0,microsecond=0)
        periodo = ahora.strftime('%Y-%m')
        respaldo = ruta.parent / 'backups' / f'nido_antes_demo_{ahora.strftime("%Y%m%d_%H%M%S_%f")}.sqlite3'
        respaldo.parent.mkdir(exist_ok=True)
        with closing(sqlite3.connect(respaldo)) as b:
            c.backup(b)
        print(f'Respaldo: {respaldo}')
        hasher = PasswordHasher()
        hashes = {i: hasher.hash(clave_demo(i)) for i in range(1,21)}
        resultados = []
        with c:
            c.execute('BEGIN IMMEDIATE')
            comprobar(c)
            if verificar_colisiones(c):
                raise RuntimeError('Los hogares ya existen.')
            for i,nombre in enumerate(NOMBRES,1):
                cliente = c.execute('INSERT INTO clientes(nombre,correo,telefono,activo) VALUES (?,?,NULL,1)',
                                    (f'{nombre} (Demo)',f'{usuario(i)}@example.invalid')).lastrowid
                apto = c.execute('INSERT INTO apartamentos(codigo,nombre) VALUES (?,?)',
                                 (codigo(i),f'Hogar demostración {i:02d}')).lastrowid
                c.execute('INSERT INTO clientes_apartamentos(id_cliente,id_apartamento) VALUES (?,?)',(cliente,apto))
                habitaciones = {n:c.execute('INSERT INTO habitaciones(id_apartamento,nombre) VALUES (?,?)',(apto,n)).lastrowid
                                 for n in ('Sala','Habitación','Entrada')}
                activa = i not in (6,13,19)
                cuenta = c.execute('INSERT INTO cuentas(id_apartamento,usuario,contrasena_hash,activa) VALUES (?,?,?,?)',
                                  (apto,usuario(i),hashes[i],int(activa))).lastrowid
                for clave,tipo,habitacion,_ in DISPOSITIVOS_INICIALES:
                    estado = estado_hora(clave,i,ahora.replace(minute=0,second=0,microsecond=0))
                    disp = c.execute('INSERT INTO dispositivos(id_apartamento,id_habitacion,clave,tipo,estado_json) VALUES (?,?,?,?,?)',
                                    (apto,habitaciones[habitacion],clave,tipo,json.dumps(estado))).lastrowid
                    # Sustituir únicamente el intervalo automático del dispositivo recién creado.
                    c.execute('DELETE FROM registro_energetico WHERE id_dispositivo=?',(disp,))
                    c.executemany('INSERT INTO registro_energetico(id_dispositivo,inicio_ms,fin_ms,potencia_w,tipo) VALUES (?,?,?,?,?)',
                                  [(disp,*r) for r in historial(clave,i,inicio,ahora)])
                tarifa = round(0.72 + (i % 6)*0.04,2)
                c.execute('INSERT INTO tarifa_electrica(id_apartamento,precio_kwh,vigente_desde_ms) VALUES (?,?,?)',(apto,tarifa,ms(inicio)))
                c.execute('INSERT INTO auditoria_administrativa(id_admin,accion,entidad,referencia_id,detalle) VALUES (?,?,?,?,?)',
                          (admin,'crear_cliente_apartamento','clientes',cliente,json.dumps({'demo':True,'id_apartamento':apto,'id_cuenta':cuenta,'usuario':usuario(i),'historial':'simulado'})))
                resumen = obtener_resumen_periodo(c,apto,'mes',ms(ahora))
                if not resumen['datos_disponibles'] or resumen['costo_soles'] is None:
                    raise RuntimeError(f'No hay consumo valorizado para {codigo(i)}. Intenta después del inicio del mes.')
                # Presupuestos variados para mostrar estados normal, advertencia y límite alcanzado.
                gasto = resumen['costo_soles']
                factor = [3.5, 2.0, 1.13, 0.85, 4.0][(i-1)%5]
                presupuesto = max(0.01, round(gasto * factor, 2))
                c.execute('INSERT INTO presupuesto_energia(id_apartamento,periodo,limite_soles) VALUES (?,?,?)',(apto,periodo,presupuesto))
                activos = c.execute('SELECT COUNT(*) FROM registro_energetico r JOIN dispositivos d USING(id_dispositivo) WHERE d.id_apartamento=? AND r.tipo=\'base\' AND r.fin_ms IS NULL',(apto,)).fetchone()[0]
                if activos != 5:
                    raise RuntimeError(f'Intervalos abiertos inválidos en {codigo(i)}')
                resultados.append((i,activa,tarifa,presupuesto,resumen['consumo_kwh'],resumen['costo_soles']))
            if c.execute('PRAGMA foreign_key_check').fetchall():
                raise RuntimeError('Error de integridad; se revierte toda la carga.')
        print('\nUSUARIO | CONTRASEÑA DEMO | ESTADO | TARIFA | PRESUPUESTO | kWh MES | COSTO MES')
        for i,activa,t,p,e,g in resultados:
            print(f'{usuario(i)} | {clave_demo(i)} | {"Activa" if activa else "Inactiva"} | S/ {t:.2f} | S/ {p:.2f} | {e:.2f} | S/ {g:.2f}')
        print('\n[OK] 20 hogares ficticios creados; 100 intervalos base abiertos. Datos anteriores conservados.')


if __name__ == '__main__':
    main()
