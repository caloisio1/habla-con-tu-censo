#!/usr/bin/env python3
"""aplicar_perdidos_2023.py — perdidos del Censo 2023 que la carga no reconoce.

La carga de la base (build_db.py) deja en blanco (NULL) los perdidos genéricos del INE
de cuatro dígitos: 7777 No corresponde, 8888 No relevado, 9898 Ignorado, 9999 No recuerda.
El libro «Diccionario de variables del Censo 2023 - Viviendas y Personas» (17-dic-2026,
datos/fuentes/Censo_2023_diccionario.json, hoja «Valores especiales» y «Guía de uso»)
identifica los MISMOS perdidos escritos con dos dígitos en nueve variables, que la carga
dejó como si fueran valores:

    99 «No recuerda»            PERMI05_1, PERFM01, PERFM02   (el cuestionario lo especifica)
    99 «Cantidad sin precisar»  HOGCE13, HOGMA01_1_1, HOGMA01_2_1  (criterio genérico del INE)
    77 / 88 / 98                DEPTO_RES_2018  (No corresponde / No relevado / Ignorado)

Efecto medido de dejarlos: el promedio de hijos nacidos vivos da 2,22 en vez de 1,68 y el de
años de residencia 18,4 en vez de 15,5 (el 99 entra en la suma como si fueran 99 hijos o años).

Este script los pasa a NULL, igual que los genéricos. No escribe si algún recuento no
coincide con el del libro. Es idempotente. PERNA01 = 99 (edad), SECCION = 99 y PERID = 99
son valores válidos y no se tocan.

Uso (venv del proyecto):
    venv/bin/python datos/aplicar_perdidos_2023.py              # coteja y muestra
    venv/bin/python datos/aplicar_perdidos_2023.py --escribir
"""
import json
import os
import sys

import duckdb

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("CENSO2023_DUCKDB", os.path.join(AQUI, "censo2023.duckdb"))
FUENTE = os.path.join(AQUI, "fuentes", "Censo_2023_diccionario.json")
TABLA = "personas_2023"
# variable -> códigos que son perdidos escritos con dos dígitos
PERDIDOS = {
    "PERMI05_1": ("99",), "PERFM01": ("99",), "PERFM02": ("99",),
    "HOGCE13": ("99",), "HOGMA01_1_1": ("99",), "HOGMA01_2_1": ("99",),
    "DEPTO_RES_2018": ("77", "88", "98"),
}
NO_ES_RESPUESTA = {"No recuerda", "Cantidad sin precisar", "No corresponde", "No relevado", "Ignorado"}


def main():
    escribir = "--escribir" in sys.argv
    libro = {(e["Variable"], e["Código"]): e for e in
             json.load(open(FUENTE, encoding="utf-8"))["valores_especiales"] if e["Base"] == "Personas"}
    cx = duckdb.connect(BASE, read_only=not escribir)
    pendientes, mal = [], []
    for var, codigos in PERDIDOS.items():
        for cod in codigos:
            e = libro.get((var, cod))
            if not e or e["Categoría"] not in NO_ES_RESPUESTA:
                mal.append("%s = %s: el libro no lo trata como perdido" % (var, cod)); continue
            n = cx.execute('SELECT COUNT(*) FROM %s WHERE CAST("%s" AS VARCHAR) = ?' % (TABLA, var), [cod]).fetchone()[0]
            esperado = int(e["Filas"])
            estado = "ya aplicado" if n == 0 else ("coincide" if n == esperado else "NO COINCIDE")
            print("%-15s %-3s %-22s libro %7d · base %7d · %s" % (var, cod, e["Categoría"], esperado, n, estado))
            if estado == "NO COINCIDE":
                mal.append("%s = %s: libro %d, base %d" % (var, cod, esperado, n))
            elif n:
                pendientes.append((var, cod, n))
    if mal:
        print("\nNo se escribe nada:\n  " + "\n  ".join(mal)); return 1
    if not escribir:
        print("\nCotejo sin diferencias. %d códigos por pasar a NULL (usar --escribir)." % len(pendientes)); return 0
    for var, cod, n in pendientes:
        antes = cx.execute('SELECT COUNT(*) FROM %s WHERE "%s" IS NULL' % (TABLA, var)).fetchone()[0]
        cx.execute('UPDATE %s SET "%s" = NULL WHERE CAST("%s" AS VARCHAR) = ?' % (TABLA, var, var), [cod])
        despues = cx.execute('SELECT COUNT(*) FROM %s WHERE "%s" IS NULL' % (TABLA, var)).fetchone()[0]
        assert despues - antes == n, (var, cod, antes, despues, n)      # conservación exacta
        print("  %s = %s -> NULL (%d filas)" % (var, cod, n))
    cx.execute("CHECKPOINT"); cx.close()
    print("Hecho.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
