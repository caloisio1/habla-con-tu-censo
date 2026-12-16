#!/usr/bin/env python3
"""cargar_codigos_2004.py — diccionario de variables del Censo 2004 (Fase 1).

Aplica a datos/censo2004.duckdb el diccionario de datos/fuentes/
Censo_2004_diccionario_Fase1.json (libro de Excel «Diccionario de variables del Censo
2004, Fase 1», entregado el 16-dic-2026, con sus dos hojas):

    descripción de cada variable   -> diccionario_variables.descripcion
    códigos, intervalos y blancos  -> diccionario_valores (etiqueta tal cual)
    hoja «Valores especiales»      -> diccionario_valores.es_perdido

Qué es cada fila de diccionario_valores (columna `tipo`):
    codigo  un valor de la variable con su etiqueta (1 = Casa; 0 = No corresponde ...)
    rango   un intervalo observado ('1 a 19'): es una nota de lectura, no un valor
    blanco  la variable viene vacía (NULL)
    nota    aclaración del libro sin código (nom_dpto: «Nombre asociado al código dpto»)

es_perdido = 1 cuando TODAS las filas de «Valores especiales» de ese código lo tratan como
«No corresponde», «Posible faltante» o «Sin definición»: no es una categoría y va fuera de
conteos y denominadores. Si el mismo código es además un valor «Válido» en otro universo
(nhogarp = 0 en una vivienda particular desocupada, edad = 0 en un menor de un año), no
se marca: lo decide el filtro de la unidad (per = 1, viv = 1), no el código.

No toca los datos: solo las dos tablas del diccionario. Es idempotente y no escribe si
(a) un valor presente en la base queda sin declarar o (b) algún recuento de «Valores
especiales» no coincide con la base.

Uso (venv del proyecto):
    venv/bin/python datos/cargar_codigos_2004.py            # coteja y muestra, no escribe
    venv/bin/python datos/cargar_codigos_2004.py --escribir

Después: generar_esquema_historicos.py y datos/generar_diccionarios.py.
"""
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(AQUI, "censo2004.duckdb")
FUENTE = os.path.join(AQUI, "fuentes", "Censo_2004_diccionario_Fase1.json")
TABLA = "censo2004"

NO_ES_CATEGORIA = {"No corresponde", "Posible faltante", "Sin definición"}
UNIDAD = {"Vivienda": "viv = 1", "Hogar": "hog = 1", "Persona": "per = 1"}
# Variables de texto libre (nombres): sus valores no se enumeran en el diccionario.
NOMBRES = {"nom_dpto", "nom_loc", "nom_barrio"}


def _rangos(codigo):
    """'01 a 25, 27 y 37' -> ([(1, 25)], {27, 37});  '1 a 1.279.741' -> ([(1, 1279741)], set())."""
    m = re.match(r"^([\d.]+) a ([\d.]+)(.*)$", codigo)
    sueltos = {int(x) for x in re.findall(r"\d+", m.group(3))}
    return [(int(m.group(1).replace(".", "")), int(m.group(2).replace(".", "")))], sueltos


def perdidos(fuente):
    """{(variable, código)} que la hoja «Valores especiales» no trata nunca como válido."""
    trato = {}
    for e in fuente["valores_especiales"]:
        trato.setdefault((e["variable"], e["codigo"]), set()).add(e["tratamiento"])
    return {k for k, t in trato.items() if t <= NO_ES_CATEGORIA}


def filas_del_diccionario(fuente):
    """(variable, codigo, etiqueta, orden, es_perdido, tipo) en el orden del libro."""
    perd = perdidos(fuente)
    out = []
    for v in fuente["variables"]:
        if v.get("nota"):
            out.append((v["variable"], "", v["nota"], 0, 0, "nota"))
        for i, x in enumerate(v["valores"], 1):
            out.append((v["variable"], x["codigo"], x["etiqueta"], i,
                        1 if (v["variable"], x["codigo"]) in perd else 0, x["tipo"]))
    return out


def cotejar(cx, fuente):
    """Lista de diferencias entre el diccionario y la base (vacía = todo coincide)."""
    fallas = []
    columnas = [r[0] for r in cx.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = ? "
        "ORDER BY ordinal_position", [TABLA]).fetchall()]
    declaradas = [v["variable"] for v in fuente["variables"]]
    for c in columnas:
        if c not in declaradas and c != "fuente":      # 'fuente' es control de carga
            fallas.append("columna de la base sin declarar: %s" % c)
    for v in declaradas:
        if v not in columnas:
            fallas.append("variable del diccionario que no está en la base: %s" % v)

    for v in fuente["variables"]:
        var = v["variable"]
        if var not in columnas or not v["valores"]:
            continue
        sueltos, intervalos, blanco, textos = set(), [], False, set()
        for x in v["valores"]:
            if x["tipo"] == "rango":
                r, s = _rangos(x["codigo"])
                intervalos += r
                sueltos |= s
            elif x["tipo"] == "blanco":
                blanco = True
            elif x["codigo"].isdigit():
                sueltos.add(int(x["codigo"]))
            else:
                textos.add(x["codigo"])
        presentes = cx.execute('SELECT DISTINCT "%s" FROM %s' % (var, TABLA)).fetchall()
        vistos = set()
        for (valor,) in presentes:
            if valor is None or str(valor).strip() == "":
                if not blanco:
                    fallas.append("%s: viene vacía en la base y el diccionario no lo declara" % var)
                continue
            s = str(valor).strip()
            if s in textos:
                vistos.add(s)
            elif s.isdigit() and (int(s) in sueltos or any(a <= int(s) <= b for a, b in intervalos)):
                vistos.add(int(s))
            elif var not in NOMBRES:
                fallas.append("%s: valor %r de la base sin declarar" % (var, s))
        for x in v["valores"]:                         # lo declarado tiene que existir
            if x["tipo"] == "codigo":
                clave = int(x["codigo"]) if x["codigo"].isdigit() else x["codigo"]
                if clave not in vistos:
                    fallas.append("%s: el código %s no tiene casos en la base" % (var, x["codigo"]))
            elif x["tipo"] == "rango":
                (a, b), = _rangos(x["codigo"])[0]
                dentro = [n for n in vistos if isinstance(n, int) and a <= n <= b]
                if not dentro or min(dentro) != a or max(dentro) != b:
                    fallas.append("%s: el intervalo %s no es el observado (%s a %s)" % (
                        var, x["codigo"], min(dentro) if dentro else "-", max(dentro) if dentro else "-"))

    for e in fuente["valores_especiales"]:
        var, cod = e["variable"], e["codigo"]
        cond = ('"%s" IS NULL' % var if cod == "En blanco"
                else "\"%s\" = '%s'" % (var, cod) if not cod.isdigit() or var in ("secc", "loc")
                else '"%s" = %s' % (var, cod))
        t = e["interpretacion"]
        if "per = 0" in t:
            cond += " AND per = 0"
        elif "per = 1" in t:
            cond += " AND per = 1"
        elif var != "desocupada" and (t.startswith("Vivienda colectiva") or "uso_viv = 2" in t):
            cond += " AND uso_viv = 2"
        elif var != "desocupada" and (t.startswith("Vivienda particular") or "uso_viv = 1" in t):
            cond += " AND uso_viv = 1"
        filas, casos = cx.execute(
            "SELECT COUNT(*), COALESCE(SUM(CASE WHEN %s THEN 1 ELSE 0 END), 0) FROM %s WHERE %s"
            % (UNIDAD[e["unidad"]], TABLA, cond)).fetchone()
        if (filas, casos) != (e["filas"], e["casos"]):
            fallas.append("valores especiales, %s = %s (%s): el libro dice %s filas / %s casos y la "
                          "base da %s / %s" % (var, cod, e["tratamiento"], e["filas"], e["casos"],
                                               filas, casos))
    return fallas


def escribir(cx, fuente):
    filas = filas_del_diccionario(fuente)
    cx.execute("BEGIN")
    cx.execute("DROP TABLE diccionario_valores")
    cx.execute("CREATE TABLE diccionario_valores (variable VARCHAR, codigo VARCHAR, "
               "etiqueta VARCHAR, orden INTEGER, es_perdido INTEGER, tipo VARCHAR)")
    cx.executemany("INSERT INTO diccionario_valores VALUES (?, ?, ?, ?, ?, ?)", filas)
    for v in fuente["variables"]:
        n = sum(1 for f in filas if f[0] == v["variable"] and f[5] == "codigo" and not f[4])
        cx.execute("UPDATE diccionario_variables SET descripcion = ?, n_valores = ? "
                   "WHERE variable = ?", [v["descripcion"], n, v["variable"]])
    cx.execute("COMMIT")
    cx.execute("CHECKPOINT")


def main():
    import duckdb
    fuente = json.load(open(FUENTE, encoding="utf-8"))
    escribe = "--escribir" in sys.argv
    cx = duckdb.connect(BASE, read_only=not escribe)
    fallas = cotejar(cx, fuente)
    filas = filas_del_diccionario(fuente)
    print("Diccionario 2004: %d variables, %d filas (%d códigos, %d intervalos, %d blancos, "
          "%d notas); "
          "%d códigos fuera de conteo; %d recuentos de valores especiales cotejados."
          % (len(fuente["variables"]), len(filas), sum(f[5] == "codigo" for f in filas),
             sum(f[5] == "rango" for f in filas), sum(f[5] == "blanco" for f in filas),
             sum(f[5] == "nota" for f in filas), sum(f[4] for f in filas), len(fuente["valores_especiales"])))
    for f in fallas:
        print("  DIFERENCIA:", f)
    if fallas:
        print("NO se escribió: el diccionario y la base no coinciden.")
        sys.exit(1)
    if not escribe:
        print("Todo coincide con la base. (No se escribió: falta --escribir.)")
        return
    escribir(cx, fuente)
    cx.close()
    print("Escrito en %s." % os.path.relpath(BASE, os.path.dirname(AQUI)))


if __name__ == "__main__":
    main()
