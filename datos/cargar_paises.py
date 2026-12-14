"""datos/cargar_paises.py — Carga el nomenclátor de países en las bases 2011 y 2023.

Los dos censos codifican el país (PERMI01_4, PERMI06_4, PERMI07_4) con el
clasificador de países del INE adaptado al Uruguay (código numérico ONU / ISO
3166-1), que está en datos/paises.csv. El Censo 1996 usa OTRO clasificador: ver
datos/cargar_paises_1996.py.

Los microdatos no se tocan. Es idempotente; hay que volver a correrlo si una base
se reconstruye o si cambia datos/paises.csv.

Uso:  venv/bin/python datos/cargar_paises.py [--dir DIRECTORIO_DE_LAS_BASES]
"""
import argparse
import os

import duckdb

AQUI = os.path.dirname(os.path.abspath(__file__))

# (base, tabla de personas, [(columna de país, condición que la habilita)])
DESTINOS = [
    ("censo.duckdb", "personas",
     [("PERMI01_4", "PERMI01 = 4"), ("PERMI06_4", "PERMI06 = 3"), ("PERMI07_4", "PERMI07 = 4")]),
    ("censo2023.duckdb", "personas_2023",
     [("PERMI01_4", "PERMI01 = 4"), ("PERMI06_4", "PERMI06 = 3"), ("PERMI07_4", "PERMI07 = 4")]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=AQUI)
    a = ap.parse_args()
    for base, personas, usos in DESTINOS:
        con = duckdb.connect(os.path.join(a.dir, base))
        con.execute(
            "CREATE OR REPLACE TABLE paises AS SELECT CAST(codigo AS INTEGER) AS codigo, "
            "nombre, nombre_oficial, alfa3 FROM read_csv(?, header=true, all_varchar=true) "
            "ORDER BY 1", [os.path.join(AQUI, "paises.csv")])
        n, d = con.execute("SELECT COUNT(*), COUNT(DISTINCT codigo) FROM paises").fetchone()
        if n != d:
            raise SystemExit("paises: códigos repetidos (%d filas, %d códigos)" % (n, d))
        print("%s: paises con %d filas" % (base, n))
        for col, cond in usos:
            tot, ok = con.execute(
                "SELECT COUNT(*), COUNT(q.codigo) FROM %s p LEFT JOIN paises q "
                "ON TRY_CAST(p.%s AS INTEGER) = q.codigo WHERE p.%s" % (personas, col, cond)
            ).fetchone()
            print("   %s (%s): %d personas, %d con país en el nomenclátor" % (col, cond, tot, ok))
        con.execute("CHECKPOINT")
        con.close()


if __name__ == "__main__":
    main()
