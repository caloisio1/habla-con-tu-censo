#!/usr/bin/env python3
"""aplicar_diccionario_2023.py — lleva al esquema del modelo los códigos del libro de 2023.

Fuente: datos/fuentes/Censo_2023_diccionario.json (libro «Diccionario de variables del Censo
2023 - Viviendas y Personas», 17-dic-2026), cotejado al 100 % contra los CSV del INE
(informes/diccionario_2023_20261217).

Toca SOLO las variables donde lo que lee el modelo era incompleto o distinto de la base:

    PERED02      el 1 es «misma localidad» y faltaba el 2 «otra localidad del mismo
                 departamento» (58.751 personas); decía 1 = «En este departamento»
    MATERIALIDAD la base guarda el TEXTO completo, no un número del 1 al 10
    PERMI05_1    0 = menos de un año; 30 = treinta años o más (tope)
    LOCALIDAD    900 = área rural y localidades agrupadas; 999 es un código válido
    AGREGADO_A_HOGAR_CENSADO, I_VIVDV05, I_HOGTE02, I_HOGSH03   no traían sus códigos
    PERMI07_4    0 y 895 = residía en el exterior, país no identificable
    PERED01      redacción del 5

Y las DESCRIPCIONES: las 178 variables pasan a llevar la descripción del libro en vez de la
denominación del INE (que se conserva en datos/fuentes/Censo_2023_denominaciones_INE.json y
se muestra debajo en el desplegable). Dos cosas de la denominación vieja no se pierden,
porque el modelo las usa: la condición de las variables derivadas («(PERMI01=3)») y el
aviso de PERAL09_4.

Escribe los dos artefactos que tienen que decir lo mismo: diccionario_llm_2023.json
(value_labels) y esquema_llm_2023.txt (la línea de la variable). Los perdidos de cada
línea no se tocan. Idempotente. Después: datos/generar_diccionarios.py.

Uso: venv/bin/python datos/aplicar_diccionario_2023.py [--escribir]
"""
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
FUENTE = os.path.join(AQUI, "fuentes", "Censo_2023_diccionario.json")
DICC = os.path.join(RAIZ, "diccionario_llm_2023.json")
ESQ = os.path.join(RAIZ, "esquema_llm_2023.txt")

# variable -> códigos del libro que pasan al esquema (None = todos los enteros no perdidos)
VARIABLES = {
    "PERED02": None, "PERED01": None, "AGREGADO_A_HOGAR_CENSADO": None,
    "I_VIVDV05": None, "I_HOGTE02": None, "I_HOGSH03": None,
    "PERMI05_1": ("0", "30"), "LOCALIDAD": ("900", "999"), "PERMI07_4": ("0", "895"),
}
PERDIDO = {"Ignorado", "No relevado", "No corresponde", "Sin dato", "No recuerda", "Cantidad sin precisar"}
GENERICOS = {"7777", "8888", "9898", "9999"}
# Lo que se conserva del esquema actual delante de los códigos nuevos.
CONSERVA = {"PERMI05_1": {"Nº": "Cantidad de años que hace que reside aquí"}}
# PERED02 = 5 es «No corresponde» en el libro, pero es un valor de la base (599 personas
# que estudian a distancia): tiene que seguir visible para el modelo.
INCLUIR = {("PERED02", "5")}


def etiquetas(libro):
    esp = {(e["Variable"], e["Código"]): e["Categoría"] for e in libro["valores_especiales"]
           if e["Base"] == "Personas"}
    out = {}
    for v in libro["personas"]:
        n = v["variable"]
        if n == "MATERIALIDAD":
            textos = [c["etiqueta"] for c in v["codigos"] if (c["codigo"] or "").startswith("Texto")]
            out[n] = {t: t for t in textos}
            continue
        if n not in VARIABLES:
            continue
        vl = dict(CONSERVA.get(n, {}))
        for c in v["codigos"]:
            k = c["codigo"]
            if not k or not re.fullmatch(r"\d+", k) or k in GENERICOS:
                continue
            if VARIABLES[n] is not None and k not in VARIABLES[n]:
                continue
            if esp.get((n, k)) in PERDIDO and (n, k) not in INCLUIR:
                continue
            vl[k] = c["etiqueta"]
        out[n] = vl
    return out


INE = os.path.join(AQUI, "fuentes", "Censo_2023_denominaciones_INE.json")
_RX_CONDICION = re.compile(r"\(([A-Z0-9_]+\s*=\s*\d+)\)")
AVISO = {"PERAL09_4": "atención: en la base esta columna repite los códigos de PERAL09 y no trae "
                      "códigos de país; para quienes trabajan en otro país usar PERAL09=5"}


def descripciones(libro):
    """{tabla: {variable: descripción del libro (+ condición o aviso de la denominación vieja)}}."""
    ine = json.load(open(INE, encoding="utf-8"))
    out = {}
    for hoja, tabla in (("personas", "personas_2023"), ("viviendas", "viviendas_2023")):
        out[tabla] = {}
        for v in libro[hoja]:
            d = v["descripcion"].strip()
            m = _RX_CONDICION.search(ine[tabla].get(v["variable"], ""))
            if m:
                d += " (%s)" % m.group(1).replace(" ", "")
            if tabla == "personas_2023" and v["variable"] in AVISO:
                d += " (%s)" % AVISO[v["variable"]]
            assert "|" not in d, d          # el esquema separa los campos con |
            out[tabla][v["variable"]] = d
    return out


def aplicar_descripciones(libro, dicc, esq):
    """Reemplaza la descripción en el diccionario y en la línea del esquema. Devuelve cuántas."""
    nuevas, cambios, tabla = descripciones(libro), 0, None
    lineas = {}
    for i, ln in enumerate(esq):
        if ln.startswith("TABLA"):
            tabla = "personas_2023" if "personas_2023" in ln else "viviendas_2023" if "viviendas_2023" in ln else None
        if tabla and ln.startswith("- "):
            lineas[(tabla, ln[2:].split("|")[0].strip())] = i
    for tabla, variables in nuevas.items():
        for v in dicc["tablas"][tabla]["variables"]:
            d = variables.get(v["nombre"])
            if d is None:
                continue
            i = lineas[(tabla, v["nombre"])]
            partes = esq[i][2:].split("|")
            linea = "- %s | %s |%s" % (partes[0].strip(), d, "|".join(partes[2:]))
            if v["descripcion"] != d or esq[i] != linea:
                cambios += 1
                v["descripcion"] = d
                esq[i] = linea
    return cambios


def main():
    escribir = "--escribir" in sys.argv
    libro_completo = json.load(open(FUENTE, encoding="utf-8"))
    nuevas = etiquetas(libro_completo)
    crudo = open(DICC, encoding="utf-8").read()
    dicc = json.loads(crudo)
    esq = open(ESQ, encoding="utf-8").read().split("\n")
    cambios = 0
    en_personas = False
    idx = {}
    for i, ln in enumerate(esq):
        if ln.startswith("TABLA"):
            en_personas = "personas_2023" in ln
        if en_personas and ln.startswith("- "):
            idx[ln[2:].split("|")[0].strip()] = i
    for v in dicc["tablas"]["personas_2023"]["variables"]:
        n = v["nombre"]
        if n not in nuevas:
            continue
        vl = nuevas[n]
        partes = [p.strip() for p in esq[idx[n]][2:].split("|")]
        perdidos = [x.strip() for x in "|".join(partes[2:]).split(";") if re.match(r"^\s*\d+:", x)]
        if n == "MATERIALIDAD":
            cods = ["TEXTO: la columna guarda la descripción completa, no un número; filtrar por igualdad "
                    "con uno de estos textos"] + ["'%s'" % t for t in vl]
        else:
            cods = ["%s=%s" % (k, e) for k, e in vl.items()]
        linea = "- %s | %s | %s" % (partes[0], partes[1], "; ".join(cods + perdidos))
        if v["value_labels"] != vl or esq[idx[n]] != linea:
            cambios += 1
            print("%s\n   antes: %s\n   ahora: %s" % (n, esq[idx[n]][:210], linea[:210]))
            v["value_labels"] = vl
            esq[idx[n]] = linea
    n_desc = aplicar_descripciones(libro_completo, dicc, esq)
    if n_desc:
        print("descripciones del libro por aplicar: %d" % n_desc)
    cambios += n_desc
    if not cambios:
        print("Nada que cambiar: el esquema ya coincide con el libro."); return 0
    if not escribir:
        print("\n%d variables por actualizar (usar --escribir)." % cambios); return 0
    with open(DICC, "w", encoding="utf-8") as fh:
        json.dump(dicc, fh, ensure_ascii=False, indent=1)
    open(ESQ, "w", encoding="utf-8").write("\n".join(esq))
    print("\nEscritos diccionario_llm_2023.json y esquema_llm_2023.txt (%d variables)." % cambios)
    return 0


if __name__ == "__main__":
    sys.exit(main())
