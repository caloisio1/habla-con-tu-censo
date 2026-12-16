#!/usr/bin/env python3
"""importar_correcciones.py — pasa a datos/correcciones_presentacion.json las correcciones
hechas a mano en los cuatro Excel de revisión (Revisar_*_corregido.xlsx).

Las bases no se tocan y la tabla de presentación (app/static/presentacion.json) no se
edita a mano: las correcciones quedan DECLARADAS en un archivo propio y
datos/generar_presentacion.py las aplica encima de lo que arma por regla.

Uso (python del sistema, que es el que tiene openpyxl):
    python3 datos/importar_correcciones.py <carpeta con los Excel corregidos>

Formato de salida:
    nombres        {texto de la base: cómo se muestra}      nombres propios
    etiquetas      {texto de la base: cómo se muestra}      etiquetas, valgan donde valgan
    por_variable   {censo: {variable: {código: etiqueta}}}  etiquetas que dependen de la variable
    denominaciones {censo: {tabla: {variable: denominación}}}  nombre de la variable
"""
import glob
import json
import os
import sys

from openpyxl import load_workbook

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, "correcciones_presentacion.json")


# Ajustes pedidos después de entregar los Excel (16-dic-2026): se aplican sobre lo que
# se lee de ellos, para que volver a importar no los pierda.
AJUSTES = [("(excepto el personal de Enfermería y partería)",
            "(excepto el personal de enfermería y partería)")]


# Códigos de 1996 cargados DESPUÉS de los Excel de revisión: cómo se muestra cada uno
# sale de la misma fuente que los carga (datos/cargar_codigos_1996.py).
sys.path.insert(0, AQUI)
import cargar_codigos_1996  # noqa: E402

POR_VARIABLE_EXTRA = {"1996": cargar_codigos_1996.etiquetas_app()}
ETIQUETAS_EXTRA = cargar_codigos_1996.etiquetas_por_texto()


def _filas(carpeta, patron, hoja):
    rutas = sorted(glob.glob(os.path.join(carpeta, patron)))
    if len(rutas) != 1:
        raise SystemExit("Esperaba un archivo para %s y hay %d" % (patron, len(rutas)))
    ws = load_workbook(rutas[0])[hoja]
    cab = [c.value for c in ws[1]]
    for fila in ws.iter_rows(min_row=2):
        d = dict(zip(cab, [c.value for c in fila]))
        cor = d.get("Corrección")
        if cor is None or not str(cor).strip():
            continue
        d["Corrección"] = " ".join(str(cor).split())       # sin espacios dobles ni de borde
        for viejo, nuevo in AJUSTES:
            d["Corrección"] = d["Corrección"].replace(viejo, nuevo)
        yield d


def _poner(destino, clave, valor, problemas, donde):
    if clave in destino and destino[clave] != valor:
        problemas.append("%s: %r tiene dos correcciones: %r y %r" % (donde, clave, destino[clave], valor))
    destino[clave] = valor


def importar(carpeta):
    problemas = []
    nombres, etiquetas, por_variable, denominaciones = {}, {}, {}, {}
    for f in _filas(carpeta, "Revisar_1_*corregido*.xlsx", "Nombres propios"):
        _poner(nombres, f["Como viene en la base"], f["Corrección"], problemas, "tildes/nombres")
    for f in _filas(carpeta, "Revisar_1_*corregido*.xlsx", "Etiquetas"):
        _poner(etiquetas, f["Como viene en la base"], f["Corrección"], problemas, "tildes/etiquetas")
    for f in _filas(carpeta, "Revisar_3_*corregido*.xlsx", "Erratas"):
        destino = nombres if f["Clase"] == "nombre" else etiquetas
        _poner(destino, f["Como viene en la base"], f["Corrección"], problemas, "erratas")
    for f in _filas(carpeta, "Revisar_2_*corregido*.xlsx", "Etiquetas 1996"):
        var = por_variable.setdefault("1996", {}).setdefault(str(f["Variable"]), {})
        _poner(var, str(f["Código"]), f["Corrección"], problemas,
               "abreviaturas 1996 (%s, %s)" % (f["Tabla"], f["Variable"]))
    for f in _filas(carpeta, "Revisar_4_*corregido*.xlsx", "Denominaciones"):
        _poner(denominaciones.setdefault(str(f["Censo"]), {}).setdefault(str(f["Tabla"]), {}),
               str(f["Variable"]), f["Corrección"], problemas, "denominaciones")
    for crudo, prolijo in ETIQUETAS_EXTRA.items():
        # una etiqueta que ya corrigió Carlos en los Excel manda; si dice otra cosa, se avisa
        destino = nombres if crudo in nombres else etiquetas
        _poner(destino, crudo, prolijo, problemas, "códigos 1996 (etiqueta del INE)")
    for censo, variables in POR_VARIABLE_EXTRA.items():
        for variable, codigos in variables.items():
            var = por_variable.setdefault(censo, {}).setdefault(variable, {})
            for codigo, texto in codigos.items():
                _poner(var, codigo, texto, problemas, "extra %s (%s)" % (censo, variable))
    return {"nombres": nombres, "etiquetas": etiquetas, "por_variable": por_variable,
            "denominaciones": denominaciones}, problemas


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    datos, problemas = importar(sys.argv[1])
    for p in problemas:
        print("CONTRADICCIÓN:", p)
    if problemas:
        raise SystemExit("No escribo nada: hay %d contradicciones entre los Excel." % len(problemas))
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
    print("nombres: %d · etiquetas: %d · por variable: %d · denominaciones: %d"
          % (len(datos["nombres"]), len(datos["etiquetas"]),
             sum(len(c) for v in datos["por_variable"].values() for c in v.values()),
             sum(len(v) for t in datos["denominaciones"].values() for v in t.values())))
    print("escrito:", SALIDA)
