"""datos/cargar_cned.py — Carga los clasificadores de educación como tablas de catálogo.

  cned95  -> censo1996.duckdb   (CNED-95; personas_1996.carrerc y personas_1996.tecnsc)
  cned08  -> censo.duckdb       (CNED_08; personas.CODIGO_CARRERA, Censo 2011)
  cned08  -> censo2023.duckdb   (CNED_08; personas_2023.CODIGO_CARRERA)

Fuentes: datos/cned95.csv y datos/cned08.csv (un código por fila) y sus listas de
cursos (datos/cned95_cursos.csv, datos/cned08_cursos.csv), que se guardan en la
columna `incluye`. Los microdatos NO se tocan: solo se agrega la tabla de catálogo.

Es idempotente (CREATE OR REPLACE). Hay que volver a correrlo si una base se
reconstruye desde las fuentes. Escribe además datos/cned_presentes.json con los
códigos que cada variable usa de verdad, que es lo que lee el diccionario público.

Uso:  venv/bin/python datos/cargar_cned.py [--dir DIRECTORIO_DE_BASES]
"""
import argparse
import json
import os

import duckdb

AQUI = os.path.dirname(os.path.abspath(__file__))

DESTINOS = [
    # (base, tabla de catálogo, csv, [(tabla de hechos, columna)], censo)
    ("censo1996.duckdb", "cned95", "cned95", [("personas_1996", "carrerc"),
                                              ("personas_1996", "tecnsc")], "1996"),
    ("censo.duckdb", "cned08", "cned08", [("personas", "CODIGO_CARRERA")], "2011"),
    ("censo2023.duckdb", "cned08", "cned08", [("personas_2023", "CODIGO_CARRERA")], "2023"),
]


def cargar(con, tabla, csv_base):
    codigos = os.path.join(AQUI, csv_base + ".csv")
    cursos = os.path.join(AQUI, csv_base + "_cursos.csv")
    con.execute(
        "CREATE OR REPLACE TABLE %s AS "
        "SELECT c.*, k.incluye FROM read_csv(?, header=true, all_varchar=true) c "
        "LEFT JOIN (SELECT codigo, string_agg(curso, '; ' ORDER BY orden) AS incluye "
        "           FROM (SELECT codigo, curso, row_number() OVER () AS orden "
        "                 FROM read_csv(?, header=true, all_varchar=true)) GROUP BY codigo) k "
        "USING (codigo) ORDER BY c.codigo" % tabla, [codigos, cursos])
    n, d = con.execute("SELECT COUNT(*), COUNT(DISTINCT codigo) FROM %s" % tabla).fetchone()
    if n != d:
        raise SystemExit("%s: hay códigos repetidos (%d filas, %d códigos)" % (tabla, n, d))
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=AQUI, help="carpeta donde están las bases .duckdb")
    a = ap.parse_args()
    presentes = {}
    for base, tabla, csv_base, usos, censo in DESTINOS:
        ruta = os.path.join(a.dir, base)
        con = duckdb.connect(ruta)
        n = cargar(con, tabla, csv_base)
        print("%s: tabla %s con %d códigos" % (base, tabla, n))
        for hechos, col in usos:
            filas = con.execute(
                "SELECT p.%s AS c, COUNT(*) AS n, MAX(k.codigo) IS NOT NULL AS ok "
                "FROM %s p LEFT JOIN %s k ON p.%s = k.codigo "
                "WHERE p.%s IS NOT NULL GROUP BY 1 ORDER BY 1" % (col, hechos, tabla, col, col)
            ).fetchall()
            sin = [(c, k) for c, k, ok in filas if not ok]
            print("   %s.%s: %d códigos, %d personas; sin fila en el catálogo: %s"
                  % (hechos, col, len(filas), sum(k for _, k, _ in filas), sin or "ninguno"))
            presentes.setdefault(censo, {})[col] = [c for c, _, _ in filas]
        con.execute("CHECKPOINT")
        con.close()
    with open(os.path.join(AQUI, "cned_presentes.json"), "w", encoding="utf-8") as fh:
        json.dump(presentes, fh, ensure_ascii=False, indent=0)
    print("datos/cned_presentes.json escrito")


if __name__ == "__main__":
    main()
