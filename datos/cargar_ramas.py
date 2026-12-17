"""datos/cargar_ramas.py — Carga el clasificador de ramas de actividad del Censo 1996.

  ciiu3 -> censo1996.duckdb   (CIIU Revisión 3 adaptada a Uruguay; personas_1996.ciur3)

Fuente: datos/ciiu3.csv, que arma datos/construir_ciiu3.py desde el manual del INE. Una
fila por código de 4 caracteres tal como lo usa la base: la clase, el grupo seguido de 0
y la división seguida de 00, cada una con su división y su sección. Los microdatos NO se
tocan. datos/equivalencia_ciiu4.py le agrega a cada código la sección de la CIIU Rev. 4.

  ciiu2 -> censo1996.duckdb   (CIIU Revisión 2; personas_1996.ciur2)

ciur2 es la misma rama en el clasificador anterior. El censo usó la ADAPTACIÓN URUGUAYA de
la Rev. 2 y el INE no tiene disponible ese documento: la única fuente es la CIIU Rev. 2 de
Naciones Unidas (datos/ciiu2_nnuu.csv, transcrita de la "Lista de grandes divisiones,
divisiones y agrupaciones"). Por decisión de Carlos Aloisio (17-dic-2026) se cargan SOLO los
dos niveles donde el censo calza con ese documento: gran división (1 dígito, 100 % de las
personas) y división (2 dígitos, 93,9 %). Una fila por código que la base usa; cuando la
división no existe en el documento, division_nombre lo dice en vez de inventar un nombre.

Los otros censos no llevan tabla de ramas: 2004 (Fase 1), 2011 y 2023 no tienen variable
de rama de actividad.

Es idempotente (CREATE OR REPLACE). Hay que volver a correrlo si la base se reconstruye.
Escribe datos/rama_presentes.json con los códigos que la variable usa de verdad.

Uso:  venv/bin/python datos/cargar_ramas.py [--dir DIRECTORIO_DE_BASES]
"""
import argparse
import json
import os

import duckdb

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE, TABLA, HECHOS, COL, CENSO = "censo1996.duckdb", "ciiu3", "personas_1996", "ciur3", "1996"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=AQUI, help="carpeta donde está censo1996.duckdb")
    a = ap.parse_args()
    con = duckdb.connect(os.path.join(a.dir, BASE))
    antes = con.execute("SELECT COUNT(*) FROM %s WHERE %s IS NOT NULL" % (HECHOS, COL)).fetchone()[0]
    con.execute("CREATE OR REPLACE TABLE %s AS SELECT * FROM "
                "read_csv(?, header=true, all_varchar=true) ORDER BY codigo" % TABLA,
                [os.path.join(AQUI, "ciiu3.csv")])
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
    cargar_ciiu2(con)
    con.execute("CHECKPOINT")
    con.close()
    with open(os.path.join(AQUI, "rama_presentes.json"), "w", encoding="utf-8") as fh:
        json.dump({CENSO: {COL: [c for c, _, _ in filas]}}, fh, ensure_ascii=False, indent=0)
    print("datos/rama_presentes.json escrito")


SIN_DIVISION = "División de la adaptación uruguaya (sin denominación en la CIIU Rev. 2 de Naciones Unidas)"


def cargar_ciiu2(con):
    con.execute(
        "CREATE OR REPLACE TABLE ciiu2 AS "
        "WITH n AS (SELECT * FROM read_csv(?, header=true, all_varchar=true)), "
        "     c AS (SELECT DISTINCT ciur2 AS codigo FROM personas_1996 WHERE ciur2 IS NOT NULL) "
        "SELECT c.codigo, substr(c.codigo, 1, 1) AS gran_division, g.titulo AS gran_division_nombre, "
        "       substr(c.codigo, 1, 2) AS division, COALESCE(d.titulo, ?) AS division_nombre, "
        "       d.titulo IS NOT NULL AS division_en_documento "
        "FROM c LEFT JOIN n g ON g.nivel = 'gran_division' AND g.codigo = substr(c.codigo, 1, 1) "
        "       LEFT JOIN n d ON d.nivel = 'division' AND d.codigo = substr(c.codigo, 1, 2) "
        "ORDER BY c.codigo", [os.path.join(AQUI, "ciiu2_nnuu.csv"), SIN_DIVISION])
    n, d, sin_gd = con.execute("SELECT COUNT(*), COUNT(DISTINCT codigo), "
                               "COUNT(*) FILTER (WHERE gran_division_nombre IS NULL) FROM ciiu2").fetchone()
    antes = con.execute("SELECT COUNT(*) FROM personas_1996 WHERE ciur2 IS NOT NULL").fetchone()[0]
    unidas, con_div = con.execute(
        "SELECT COUNT(*), COUNT(*) FILTER (WHERE k.division_en_documento) "
        "FROM personas_1996 p JOIN ciiu2 k ON p.ciur2 = k.codigo").fetchone()
    print("%s: tabla ciiu2 con %d códigos; personas al unir: %d; con división del documento: %d (%.1f %%)"
          % (BASE, n, unidas, con_div, 100.0 * con_div / unidas))
    if n != d or sin_gd or unidas != antes:
        raise SystemExit("ciiu2 no cubre ciur2 una a una")


if __name__ == "__main__":
    main()
