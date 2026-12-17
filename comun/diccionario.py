"""comun/diccionario.py — Cuando la pregunta es sobre el diccionario, no sobre una cifra.

"¿Qué categorías tiene la ocupación?", "¿qué significa PERAL06?", "¿qué variables de
educación hay?" no piden contar nada: piden saber QUÉ se puede preguntar. Hasta ahora
terminaban mal de dos maneras: el modelo armaba un SELECT de texto fijo que el guard
rechazaba ("Métrica inválida"), o devolvía NO_RESPONDIBLE, que es falso (el dato está,
lo que no hay es una cifra que calcular).

El caso que lo mostró: el 12-dic-2026 un visitante hizo ocho preguntas seguidas sobre
ocupaciones a cuatro dígitos en el Censo 2023 sin enterarse de que PERAL06 tiene UN
dígito. El diccionario se lo decía en la primera.

Dos piezas, el mismo patrón que comun/no_respondible.py:

  1. El generador de SQL devuelve `DICCIONARIO: <columnas>` en vez de un SQL.
  2. La respuesta se arma ACÁ, desde app/static/dicc/dicc_{censo}.json —el mismo
     archivo que muestra el botón «Diccionario de variables»—, sin SQL y sin
     redactor. No hay cifra que narrar, así que no hay nada que el modelo pueda
     errar: lo que se muestra es el diccionario tal cual.
"""
import json
import os
import re

TOKEN = "DICCIONARIO"
VEREDICTO = "DICCIONARIO"

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DIR = os.path.join(_RAIZ, "app", "static", "dicc")

# Cuántas variables se detallan y cuántos códigos se listan de cada una. El
# clasificador de ocupaciones de 1996 tiene 1.631 códigos: volcarlo entero en una
# respuesta no informa, y el desplegable ya tiene buscador.
MAX_VARIABLES = 8
MAX_CODIGOS = 40
MUESTRA_LARGA = 12

BOTON = "«Diccionario de variables»"

_RX = re.compile(r"^\s*%s(?![\w])\s*[:\-–—]?\s*(.*)$" % TOKEN, re.IGNORECASE | re.DOTALL)

# Instrucción para el prompt de los cuatro motores: una sola redacción.
INSTRUCCION_PROMPT = (
    "- Si la pregunta NO pide ninguna cifra sino saber QUÉ hay en el censo —qué\n"
    "  variables existen sobre un tema, qué categorías o códigos tiene una variable,\n"
    "  qué significa una variable o un código, con cuánto detalle está un dato— NO\n"
    "  generes SQL. Devolvé exactamente:\n"
    "  %s: <nombres de columna del esquema, separados por coma>\n"
    "  con las columnas de las que trata la pregunta (hasta %d), escritas tal como\n"
    "  figuran en el esquema. Ej.: «¿qué categorías tiene el estado conyugal?»,\n"
    "  «¿qué variables hay sobre educación?», «¿a cuántos dígitos está la ocupación?».\n"
    "  Si la pregunta pide una CIFRA («¿cuántas personas hay en cada categoría de…?»,\n"
    "  «distribución por…»), eso es una consulta normal: generá el SQL."
    % (TOKEN, MAX_VARIABLES))


def es(salida):
    """¿El generador dijo que la pregunta es sobre el diccionario?"""
    return bool(salida) and _RX.match(salida.strip()) is not None


def columnas_pedidas(salida):
    """Los nombres que dio el modelo, en orden y sin repetir."""
    m = _RX.match((salida or "").strip())
    if not m or not m.group(1).strip():
        return []
    linea = m.group(1).strip().splitlines()[0]
    vistos, out = set(), []
    for trozo in re.split(r"[,;]", linea):
        nombre = trozo.strip(" .\"'`«»()[]")
        # "personas_2023.PERAL06" -> PERAL06
        nombre = nombre.rsplit(".", 1)[-1].strip()
        if nombre and nombre.lower() not in vistos:
            vistos.add(nombre.lower())
            out.append(nombre)
    return out


_cache = {}


def _cargar(censo):
    """El diccionario público del censo. Se relee si el archivo cambió."""
    ruta = os.path.join(_DIR, "dicc_%s.json" % censo)
    mtime = os.path.getmtime(ruta)
    if _cache.get(censo, (None,))[0] != mtime:
        with open(ruta, encoding="utf-8") as fh:
            _cache[censo] = (mtime, json.load(fh))
    return _cache[censo][1]


def _indice(censo):
    """nombre en minúsculas -> (variable, título de la tabla). La primera gana."""
    ind = {}
    for tabla in _cargar(censo).get("tablas", []):
        for v in tabla.get("variables", []):
            ind.setdefault(v["nombre"].lower(), (v, tabla.get("titulo") or tabla.get("tabla")))
    return ind


def _celda(texto):
    return str(texto).replace("|", "/").replace("\n", " ").strip()


def _bloque(v, titulo_tabla):
    lineas = ["**%s** — %s _(%s)_" % (v["nombre"], v.get("etiqueta") or "sin etiqueta",
                                       titulo_tabla)]
    if v.get("descripcion"):
        lineas.append(v["descripcion"].rstrip(".") + ".")
    codigos = v.get("codigos") or []
    validos = [c for c in codigos if not c.get("perdido")]
    perdidos = [c for c in codigos if c.get("perdido")]
    if not codigos:
        lineas.append("No tiene categorías listadas en el diccionario: es un valor "
                      "numérico, un identificador o se resuelve con un catálogo aparte.")
        return "\n\n".join(lineas)
    largos = sorted({len(c["codigo"]) for c in validos}) if validos else []
    if largos:
        digitos = ("%d" % largos[0] if len(largos) == 1
                   else "%d a %d" % (largos[0], largos[-1]))
        numericos = all(c["codigo"].isdigit() for c in validos)
        unidad = (("dígito" if numericos else "carácter") if largos == [1]
                  else ("dígitos" if numericos else "caracteres"))
        lineas.append("Tiene %s categorías, con códigos de %s %s."
                      % (_miles(len(validos)), digitos, unidad))
    # Una lista que no entra se recorta a una MUESTRA corta: cuarenta grados
    # militares no le dicen a nadie cómo es el clasificador de ocupaciones.
    muestra = validos if len(validos) <= MAX_CODIGOS else validos[:MUESTRA_LARGA]
    if muestra:
        tabla = ["| Código | Categoría |", "|---|---|"]
        tabla += ["| %s | %s |" % (_celda(c["codigo"]), _celda(c["etiqueta"])) for c in muestra]
        lineas.append("\n".join(tabla))
    if len(validos) > len(muestra):
        lineas.append("Se muestran las primeras %d de %s. La lista completa, con buscador, "
                      "está en el botón %s." % (len(muestra), _miles(len(validos)), BOTON))
    if perdidos:
        lineas.append("Códigos que no son una respuesta válida: "
                      + "; ".join("%s = %s" % (_celda(c["codigo"]), _celda(c["etiqueta"]))
                                  for c in perdidos[:12])
                      + (" (y %d más)" % (len(perdidos) - 12) if len(perdidos) > 12 else "")
                      + ".")
    return "\n\n".join(lineas)


def _miles(n):
    return ("%d" % n) if n < 1000 else ("{:,}".format(n).replace(",", "."))


def responder(salida, censo):
    """La respuesta completa (mismo formato que devuelven los motores)."""
    ind = _indice(censo)
    pedidas = columnas_pedidas(salida)
    halladas, vistas = [], set()
    for nombre in pedidas:
        par = ind.get(nombre.lower())
        if par and par[0]["nombre"] not in vistas:
            vistas.add(par[0]["nombre"])
            halladas.append(par)
    pie = ("El diccionario completo del Censo %s, con todas las variables y sus "
           "categorías, está en el botón %s, junto a la pregunta." % (censo, BOTON))
    if not halladas:
        texto = ("Esa pregunta es sobre qué variables y categorías tiene el Censo %s, no "
                 "sobre una cifra. %s" % (censo, pie))
    else:
        partes = ["Esto es lo que dice el diccionario del Censo %s:" % censo]
        partes += [_bloque(v, t) for v, t in halladas[:MAX_VARIABLES]]
        if len(halladas) > MAX_VARIABLES:
            partes.append("Hay %d variables más relacionadas: %s."
                          % (len(halladas) - MAX_VARIABLES,
                             ", ".join(v["nombre"] for v, _ in halladas[MAX_VARIABLES:])))
        partes.append(pie)
        texto = "\n\n".join(partes)
    return {"ok": True, "sql": None, "datos": [], "respuesta": texto,
            "veredicto": VEREDICTO,
            "variables": [v["nombre"] for v, _ in halladas[:MAX_VARIABLES]]}
