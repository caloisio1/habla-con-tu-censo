#!/usr/bin/env python3
"""cargar_codigos_1996.py — códigos del Censo 1996 que faltaban en el diccionario.

Once variables categóricas de personas_1996 llegaron sin etiquetas de valor: finalizo,
tipohogar, tipo85, tipoacti, los cinco indicadores NBI, totnbi y cant_nbi. La fuente
es datos/fuentes/Censo_1996_diccionario_INE.json (entregado el 16-dic-2026;
catálogo ANDA del INE, estudio URY-INE-CPV96-1996-v02, archivo POB_96):

    etiqueta_ine      -> diccionario_valores de datos/censo1996.duckdb (tal cual)
    etiqueta_app      -> datos/correcciones_presentacion.json (cómo se muestra)
    denominacion_app  -> título de la variable en el desplegable

Lo único que NO sale tal cual del catálogo, y por qué (medido el 16-dic-2026 contra la
base y contra el CSV que entregó el INE, /root/Censo 1996/pob_96.csv, que trae lo mismo):

  · agponbi y totnbi: ANDA documenta 2 = IGNORADO, pero el archivo trae 9 y ningún 2.
    Se carga el 9, que es el código que existe.
  · cant_nbi: ANDA documenta 0 a 5; el archivo trae además 9 (8.336 personas), que
    coincide sin excepción con los hogares cuyo jefe tiene totnbi = 9. Se carga 9 = IGNORADO.
  · hacinbi, evacnbi y enernbi: ANDA documenta 2 = IGNORADO y el archivo no trae ningún
    caso. Se carga como está documentado.

Es idempotente y no carga nada si un código presente en los datos queda sin declarar.

Uso (venv del proyecto):
    venv/bin/python datos/cargar_codigos_1996.py            # muestra, no escribe
    venv/bin/python datos/cargar_codigos_1996.py --escribir

Después: generar_esquema_historicos.py, datos/importar_correcciones.py <carpeta>,
datos/generar_presentacion.py y datos/generar_diccionarios.py.
"""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(AQUI, "censo1996.duckdb")
FUENTE = os.path.join(AQUI, "fuentes", "Censo_1996_diccionario_INE.json")
TABLA = "personas_1996"

# El código de ignorado que trae el archivo cuando no es el que documenta ANDA.
IGNORADO_EN_EL_ARCHIVO = {"agponbi": ("2", "9"), "totnbi": ("2", "9")}
# Códigos presentes en el archivo que ANDA no documenta: (código, etiqueta, cómo se muestra).
NO_DOCUMENTADOS = {"cant_nbi": [("9", "IGNORADO", "Ignorado")]}
# Etiquetas que son un PERDIDO (se excluyen de conteos y denominadores). En tipoacti el 8
# (INACTIVO S/DATO) no es perdido: la persona es inactiva; el 9 no tiene dato de actividad.
PERDIDOS = {"IGNORADO", "SIN DATO ACTIVI"}

# Variables numéricas en las que solo se declara el código de «ignorado». No están entre
# las once del catálogo: el valor se observó en el archivo y se verificó contra las otras
# variables (informes/codigos_faltantes_1996_20261216/actualizacion_migracion/).
#   llegada = 99 (97.335 personas): 18.546 nacidas en el exterior con año de llegada
#   ignorado y 78.789 con LUGAR DE NACIMIENTO ignorado (nacdepc = 99). Los años válidos
#   van de 00 a 96, así que 99 no puede ser un año.
SOLO_IGNORADO = {
    "llegada": ("99", "IGNORADO",
                "10G-Si reside en Uruguay y nació en el extranjero, ¿en qué año llegó al "
                "Uruguay para vivir en él? Dos últimos dígitos del año (precedido de 19 en el "
                "formulario). Solo tiene dato en residentes habituales en Uruguay. El 99 es "
                "año IGNORADO: aparece en nacidos en el exterior que no declararon el año y "
                "también cuando se desconoce el lugar de nacimiento.",
                "Migración", "Numérica"),
}

# Denominación que lee el generador de SQL: (texto, sección, tipo de dato).
_SIN_CASOS = (" El código 2 (ignorado) está documentado por el INE y no tiene casos en el "
              "archivo.")
_NUEVE = (" El ignorado viene con código 9 en el archivo del INE; su catálogo (ANDA) "
          "documenta el 2.")
_HOGAR = ("Variable DERIVADA del hogar particular; el valor se repite en todas las filas "
          "del hogar (las personas en hogares colectivos traen 0).")
VARIABLES = {
    "finalizo": ("13G-Con respecto a ese nivel, ¿actualmente Ud...? Universo: personas de "
                 "3 años o más.", "Educación", "Categórica"),
    "tipohogar": ("Tipo de hogar según el criterio de 1996. Variable DERIVADA del parentesco "
                  "de los miembros; el servicio doméstico no se considera para clasificar. "
                  "Informada solo en la fila del jefe o jefa. Universo: hogares particulares.",
                  "Hogar", "Categórica"),
    "tipo85": ("Tipo de hogar según el criterio de 1985. Variable DERIVADA. Informada solo en "
               "la fila del jefe o jefa. Universo: hogares particulares.", "Hogar", "Categórica"),
    "tipoacti": ("Condición de actividad. Variable DERIVADA de las preguntas de trabajo. "
                 "Universo: personas de 12 años o más. El código 5 está documentado por el INE "
                 "y no tiene casos en el archivo.", "Actividad", "Categórica"),
    "vivnbi": ("NBI por condiciones de la vivienda. " + _HOGAR, "NBI", "Categórica"),
    "hacinbi": ("NBI por hacinamiento. " + _HOGAR + _SIN_CASOS, "NBI", "Categórica"),
    "agponbi": ("NBI por agua potable. " + _HOGAR + _NUEVE, "NBI", "Categórica"),
    "evacnbi": ("NBI por sistema de evacuación. " + _HOGAR + _SIN_CASOS, "NBI", "Categórica"),
    "enernbi": ("NBI por energía eléctrica. " + _HOGAR + _SIN_CASOS, "NBI", "Categórica"),
    "totnbi": ("Indicador total de necesidades básicas insatisfechas del hogar. Variable "
               "DERIVADA. Válida solo en la fila del jefe o jefa (parentesco = 01); en las "
               "demás filas trae 0 y no significa nada. Universo: hogares particulares." + _NUEVE,
               "NBI", "Categórica"),
    "cant_nbi": ("Cantidad de necesidades básicas insatisfechas del hogar (0 a 5). " + _HOGAR
                 + " El 9 (ignorado) viene en el archivo del INE y no está en su catálogo "
                 "(ANDA), que documenta 0 a 5.",
                 "NBI", "Numérica"),
}


def _fuente():
    with open(FUENTE, encoding="utf-8") as fh:
        return json.load(fh)["variables"]


def _categorias(v):
    """[(código, etiqueta_ine, etiqueta_app)] con el código que trae el archivo."""
    viejo, nuevo = IGNORADO_EN_EL_ARCHIVO.get(v["variable"], (None, None))
    out = []
    for c in v["categorias"]:
        cod = str(c["codigo"])
        out.append((nuevo if cod == viejo else cod, c["etiqueta_ine"], c["etiqueta_app"]))
    return out + NO_DOCUMENTADOS.get(v["variable"], [])


def codigos():
    """{variable: [(código, etiqueta_ine, es_perdido)]}"""
    return {v["variable"]: [(c, e, int(e in PERDIDOS)) for c, e, _ in _categorias(v)]
            for v in _fuente()}


def etiquetas_app():
    """{variable: {código: cómo se muestra}} — para correcciones_presentacion.json."""
    return {v["variable"]: {c: a for c, _, a in _categorias(v)} for v in _fuente()}


# El generador de SQL a veces no copia la etiqueta abreviada del INE sino que la despliega
# con las palabras de la regla del prompt. Esas formas también llevan al nombre completo.
VARIANTES_DEL_GENERADOR = {
    "JUBILADO/PENSIONISTA": "Jubilado o pensionista",
    "ESTUDIANTE JUBILADO/PENSIONISTA": "Estudiante que también es jubilado o pensionista",
}


def etiquetas_por_texto():
    """{etiqueta_ine: cómo se muestra} — para los DATOS de la respuesta (tabla, gráfico,
    Excel), donde el generador de SQL escribe la etiqueta y ya no hay código por el que
    buscar. Se detiene si una misma etiqueta del INE tuviera dos formas de mostrarse."""
    out = {}
    for v in _fuente():
        for _, ine, app in _categorias(v):
            if out.setdefault(ine, app) != app:
                raise SystemExit("%r se muestra de dos maneras: %r y %r" % (ine, out[ine], app))
    for texto, app in VARIANTES_DEL_GENERADOR.items():
        out.setdefault(texto, app)
    return out


def denominaciones_app():
    """{variable: título de la variable en el desplegable}"""
    return {v["variable"]: v["denominacion_app"] for v in _fuente()}


def main():
    import duckdb
    escribir = "--escribir" in sys.argv
    cx = duckdb.connect(BASE, read_only=not escribir)
    tabla_codigos = codigos()
    faltan_desc = sorted(set(tabla_codigos) - set(VARIABLES))
    if faltan_desc:
        raise SystemExit("NO cargo nada: variables sin denominación declarada: %s" % faltan_desc)
    problemas = []
    for var, filas in tabla_codigos.items():
        declarados = {c for c, _, _ in filas}
        observados = {r[0]: r[1] for r in cx.execute(
            'SELECT CAST("%s" AS VARCHAR), COUNT(*) FROM %s WHERE "%s" IS NOT NULL GROUP BY 1'
            % (var, TABLA, var)).fetchall()}
        faltan = sorted(set(observados) - declarados)
        if faltan:
            problemas.append("%s: códigos en los datos sin declarar: %s" % (var, faltan))
        print(var)
        for c, e, p in filas:
            print("   %-3s %-18s %s %10d registros" % (c, e, "perdido" if p else "       ",
                                                      observados.get(c, 0)))
    for var, (c, e, _d, _s, _t) in SOLO_IGNORADO.items():
        n = cx.execute('SELECT COUNT(*) FROM %s WHERE "%s" = ?' % (TABLA, var), [c]).fetchone()[0]
        print(var)
        print("   %-3s %-18s perdido %10d registros" % (c, e, n))
        if not n:
            problemas.append("%s: el código %s no aparece en los datos" % (var, c))
    if problemas:
        raise SystemExit("NO cargo nada:\n  " + "\n  ".join(problemas))
    if not escribir:
        print("(sin --escribir: no se tocó la base)")
        return
    cx.execute("BEGIN")
    for var, filas in tabla_codigos.items():
        cx.execute("DELETE FROM diccionario_valores WHERE tabla = ? AND variable = ?", [TABLA, var])
        for orden, (c, e, p) in enumerate(filas, 1):
            cx.execute("INSERT INTO diccionario_valores VALUES (?, ?, ?, ?, ?, ?)",
                       [TABLA, var, c, e, orden, p])
        desc, seccion, tipo = VARIABLES[var]
        cx.execute("DELETE FROM diccionario_variables WHERE tabla = ? AND variable = ?", [TABLA, var])
        cx.execute("INSERT INTO diccionario_variables VALUES (?, ?, ?, ?, ?)",
                   [TABLA, var, desc, seccion, tipo])
    for var, (c, e, desc, seccion, tipo) in SOLO_IGNORADO.items():
        cx.execute("DELETE FROM diccionario_valores WHERE tabla = ? AND variable = ?", [TABLA, var])
        cx.execute("INSERT INTO diccionario_valores VALUES (?, ?, ?, ?, ?, ?)",
                   [TABLA, var, c, e, 1, 1])
        cx.execute("DELETE FROM diccionario_variables WHERE tabla = ? AND variable = ?", [TABLA, var])
        cx.execute("INSERT INTO diccionario_variables VALUES (?, ?, ?, ?, ?)",
                   [TABLA, var, desc, seccion, tipo])
    cx.execute("COMMIT")
    cx.close()
    print("cargado en", BASE)


if __name__ == "__main__":
    main()
