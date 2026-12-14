"""datos/cargar_paises_2011.py — Carga el nomenclátor de países en la base del Censo 2011.

El motor de 2011 une personas.PERMI01_4 / PERMI06_4 / PERMI07_4 con paises.codigo
para responder por país de nacimiento o de residencia anterior. La tabla sale de
datos/paises.csv, el mismo nomenclátor que usa la base 2023. Los microdatos no se
tocan. Es idempotente; hay que volver a correrlo si la base se reconstruye.

Uso:  venv/bin/python datos/cargar_paises_2011.py [--dir DIRECTORIO_DE_LA_BASE]
"""
import argparse
import os

import duckdb

AQUI = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=AQUI)
    a = ap.parse_args()
    con = duckdb.connect(os.path.join(a.dir, "censo.duckdb"))
    con.execute(
        "CREATE OR REPLACE TABLE paises AS SELECT CAST(codigo AS INTEGER) AS codigo, "
        "nombre, nombre_oficial, alfa3 FROM read_csv(?, header=true, all_varchar=true) "
        "ORDER BY 1", [os.path.join(AQUI, "paises.csv")])
    n, d = con.execute("SELECT COUNT(*), COUNT(DISTINCT codigo) FROM paises").fetchone()
    if n != d:
        raise SystemExit("paises: códigos repetidos (%d filas, %d códigos)" % (n, d))
    print("paises: %d países" % n)
    for col in ("PERMI01", "PERMI06", "PERMI07"):
        cond = "%s = %d" % (col, 3 if col == "PERMI06" else 4)
        tot, con_pais = con.execute(
            "SELECT COUNT(*), COUNT(q.codigo) FROM personas p LEFT JOIN paises q "
            "ON p.%s_4 = q.codigo WHERE p.%s" % (col, cond)).fetchone()
        print("   %s (%s): %d personas, %d con país en el nomenclátor" % (col, cond, tot, con_pais))
    con.execute("CHECKPOINT")
    con.close()


if __name__ == "__main__":
    main()
