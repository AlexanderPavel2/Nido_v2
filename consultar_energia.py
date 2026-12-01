
from contextlib import closing

from backend.app.db import conectar


with closing(conectar()) as conexion:

    print("=" * 75)
    print("POTENCIA ACTUAL DE LOS DISPOSITIVOS")
    print("=" * 75)

    filas = conexion.execute("""
        SELECT
            id_apartamento,
            clave,
            potencia_w

        FROM energia_potencia_actual

        ORDER BY id_apartamento, clave
    """).fetchall()

    for apartamento, clave, potencia in filas:

        print(
            f"Apartamento: {apartamento} | "
            f"{clave:22} | "
            f"{potencia:8.2f} W"
        )

    print("\n" + "=" * 75)
    print("ÚLTIMOS REGISTROS ENERGÉTICOS")
    print("=" * 75)

    registros = conexion.execute("""
        SELECT
            d.id_apartamento,
            d.clave,

            strftime(
                '%Y-%m-%d %H:%M:%f',
                r.inicio_ms / 1000.0,
                'unixepoch',
                '-5 hours'
            ),

            CASE
                WHEN r.fin_ms IS NULL
                    THEN 'ACTIVO'

                ELSE strftime(
                    '%Y-%m-%d %H:%M:%f',
                    r.fin_ms / 1000.0,
                    'unixepoch',
                    '-5 hours'
                )
            END,

            r.potencia_w,
            r.tipo

        FROM registro_energetico AS r

        JOIN dispositivos AS d
          ON d.id_dispositivo = r.id_dispositivo

        ORDER BY r.id_registro DESC

        LIMIT 30
    """).fetchall()

    for fila in registros:

        apartamento, clave, inicio, fin, potencia, tipo = fila

        print(f"\nApartamento: {apartamento}")
        print(f"Dispositivo: {clave}")
        print(f"Inicio:      {inicio}")
        print(f"Fin:         {fin}")
        print(f"Potencia:    {potencia} W")
        print(f"Tipo:        {tipo}")
        print("-" * 55)

    print("\n" + "=" * 75)
    print("RESUMEN DE REGISTROS")
    print("=" * 75)

    resumen = conexion.execute("""
        SELECT
            COUNT(*),

            COALESCE(SUM(
                CASE
                    WHEN fin_ms IS NULL THEN 1
                    ELSE 0
                END
            ), 0),

            COALESCE(SUM(
                CASE
                    WHEN fin_ms IS NOT NULL THEN 1
                    ELSE 0
                END
            ), 0)

        FROM registro_energetico
    """).fetchone()

    print(f"Total de intervalos: {resumen[0]}")
    print(f"Intervalos abiertos: {resumen[1]}")
    print(f"Intervalos con fin registrado: {resumen[2]}")
