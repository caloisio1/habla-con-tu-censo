"""datos/cargar_ocupaciones.py — Carga el clasificador de ocupaciones del Censo 1996.

  cnuo96 -> censo1996.duckdb   (CNUO-95, adaptación uruguaya de la CIUO-88;
                                personas_1996.ciuo88, 5 dígitos)

Fuente: datos/cnuo95.csv (un código por fila, con su jerarquía: gran grupo, subgrupo
principal, subgrupo y grupo primario). Reemplaza la tabla cnuo96 que venía del CNUO.DBF,
con las denominaciones cortadas a 40 caracteres y el código 31199 repetido (al unir,
duplicaba a sus 725 personas). Los microdatos NO se tocan.

Los otros censos no llevan tabla de ocupaciones:
  · 2004 (Fase 1) y 2011 no tienen variable de ocupación;
  · 2023 la tiene a UN dígito (PERAL06 e I_PERAL06 = gran grupo de la CIUO-08), y sus
    diez etiquetas van en el diccionario, no en una tabla.

Es idempotente (CREATE OR REPLACE). Hay que volver a correrlo si la base se reconstruye
desde las fuentes. Escribe datos/ocup_presentes.json con los códigos que la variable usa
de verdad, que es lo que lee el diccionario público.

Uso:  venv/bin/python datos/cargar_ocupaciones.py [--dir DIRECTORIO_DE_BASES]
"""
import argparse
import json
import os

import duckdb

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE, TABLA, HECHOS, COL, CENSO = "censo1996.duckdb", "cnuo96", "personas_1996", "ciuo88", "1996"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=AQUI, help="carpeta donde está censo1996.duckdb")
    a = ap.parse_args()
    con = duckdb.connect(os.path.join(a.dir, BASE))
    antes = con.execute("SELECT COUNT(*) FROM %s WHERE %s IS NOT NULL" % (HECHOS, COL)).fetchone()[0]
    con.execute("CREATE OR REPLACE TABLE %s AS SELECT * FROM "
                "read_csv(?, header=true, all_varchar=true) ORDER BY codigo" % TABLA,
                [os.path.join(AQUI, "cnuo95.csv")])
    n, d = con.execute("SELECT COUNT(*), COUNT(DISTINCT codigo) FROM %s" % TABLA).fetchone()
    if n != d:
        raise SystemExit("%s: hay códigos repetidos (%d filas, %d códigos)" % (TABLA, n, d))
    print("%s: tabla %s con %d códigos" % (BASE, TABLA, n))
    filas = con.execute(
        "SELECT p.%s, COUNT(*), MAX(k.codigo) IS NOT NULL FROM %s p LEFT JOIN %s k "
        "ON p.%s = k.codigo WHERE p.%s IS NOT NULL GROUP BY 1 ORDER BY 1"
        % (COL, HECHOS, TABLA, COL, COL)).fetchall()
    sin = [(c, k) for c, k, ok in filas if not ok]
    unidas = con.execute("SELECT COUNT(*) FROM %s p JOIN %s k ON p.%s = k.codigo"
                         % (HECHOS, TABLA, COL)).fetchone()[0]
    print("   %s.%s: %d códigos, %d personas; sin fila en el catálogo: %s; "
          "personas al unir: %d" % (HECHOS, COL, len(filas), antes, sin or "ninguno", unidas))
    if sin or unidas != antes:
        raise SystemExit("el catálogo no cubre la variable una a una")
    con.execute("CHECKPOINT")
    con.close()
    with open(os.path.join(AQUI, "ocup_presentes.json"), "w", encoding="utf-8") as fh:
        json.dump({CENSO: {COL: [c for c, _, _ in filas]}}, fh, ensure_ascii=False, indent=0)
    print("datos/ocup_presentes.json escrito")


if __name__ == "__main__":
    main()
