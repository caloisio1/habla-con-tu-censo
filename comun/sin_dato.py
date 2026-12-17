"""comun/sin_dato.py — Unidades que una distribución deja afuera por no tener el dato.

Una distribución excluye, como corresponde, lo que no es una categoría: los códigos
«Ignorado» de 1996, el código 9 sin etiqueta de 2004, los vacíos de 2011 y de 2023 (donde
el INE entrega en blanco tanto lo que no corresponde como lo no relevado). Entonces la
suma de las categorías mostradas NO es el total del universo consultado: en 2004 los
cuatro tipos de vivienda particular suman 1.273.571 y las particulares son 1.274.052.

Presentar esa suma como «en total» afirma una cifra menor que la real. Acá se mide,
sobre el MISMO universo de la consulta, cuántas unidades quedaron fuera, para que la
respuesta diga «suma de las categorías mostradas» y avise cuántas faltan y por qué.

Tres casos no se avisan:
  - lo que el diccionario rotula «No corresponde» (una vivienda colectiva no tiene tipo
    de vivienda particular): está fuera del universo, no le falta el dato;
  - el recorte que pidió la pregunta («solo casas y apartamentos», «de 15 a 64 años»):
    quedan afuera categorías válidas y nadie lee esa suma como el total;
  - cualquier forma de consulta que no sea un SELECT agrupado sin subconsultas.
"""
import re

import sqlglot
from sqlglot import exp

from comun import ejecutor

UMBRAL = 5      # el mismo de la supresión: un conteo de 1 a 4 no se publica
_RX_FUERA = re.compile(r"^\s*(no corresponde|no aplica|nc\b)", re.I)
_RX_SIN_DATO = re.compile(
    r"ignorad|no relevad|sin dato|no recuerda|secreto estad|no especific|sin especific|dato perdido|"
    r"sin identificar|no sabe|no contesta|no declar|^\s*(nr|ig|nrec)\s*$", re.I)
_RX_NO_SUMABLE = re.compile(r"pct|porc|proporcion|promedio|medio|media|tasa|razon|indice",
                            re.I)
_RX_SEPARADOR = re.compile(r"[;,](?=\s*\w+\s*=)")
_RX_PAR = re.compile(r"^\s*(\w+)\s*=\s*(.+?)\s*$")


def mapas_desde_lineas(lineas):
    """(etiquetas, perdidos, denominaciones) desde las líneas del esquema generado:
    "- NOMBRE | denominación | 1=Uno; 2=Dos; PERDIDOS: 9=Ignorado"."""
    etiquetas, perdidos, denominaciones = {}, {}, {}
    for linea in lineas or ():
        partes = linea.lstrip("- ").split("|")
        if len(partes) < 3:
            continue
        nombre = partes[0].strip().lower()
        denominaciones[nombre] = re.sub(      # sin el número de pregunta de la boleta
            r"^\d+[A-Z]-\s*", "", re.split(r"\.\s|\s+\(|\s+Universo:", partes[1].strip())[0]).strip().rstrip(".")
        validos, _, malos = "|".join(partes[2:]).partition("PERDIDOS:")
        for trozo, destino in ((validos, None), (malos, perdidos.setdefault(nombre, set()))):
            for par in _RX_SEPARADOR.split(trozo):
                m = _RX_PAR.match(par)
                if m:
                    etiquetas.setdefault(nombre, {})[m.group(1)] = m.group(2)
                    if destino is not None:
                        destino.add(_clave(m.group(1)))
    return etiquetas, perdidos, denominaciones


def _clave(valor):
    """'01', 1 y 1.0 son el mismo código."""
    texto = str(valor).strip()
    try:
        return str(int(float(texto)))
    except ValueError:
        return texto


def _clase(variable, valor, etiquetas, perdidos):
    """'sin_valor' | 'sin_dato' | 'fuera' | 'valida' para un valor que quedó excluido."""
    if valor is None or str(valor).strip() == "":
        return "sin_valor", None
    de_variable = {_clave(k): v for k, v in (etiquetas.get(variable) or {}).items()}
    if not de_variable:
        return "valida", None           # variable continua o sin diccionario
    etiqueta = de_variable.get(_clave(valor))
    if etiqueta is None:
        return "sin_dato", None         # código que el diccionario no nombra
    if variable in perdidos and perdidos[variable]:
        es_perdido = _clave(valor) in perdidos[variable]
    else:
        es_perdido = bool(_RX_FUERA.search(etiqueta) or _RX_SIN_DATO.search(etiqueta))
    if not es_perdido:
        return "valida", etiqueta
    return ("fuera" if _RX_FUERA.search(etiqueta) else "sin_dato"), etiqueta


def _conjuntos(condicion):
    if isinstance(condicion, exp.And):
        return _conjuntos(condicion.this) + _conjuntos(condicion.expression)
    if isinstance(condicion, exp.Paren):
        return _conjuntos(condicion.this)
    return [condicion]


def _solo_sobre(condicion, variable):
    columnas = list(condicion.find_all(exp.Column))
    return bool(columnas) and all(c.name.lower() == variable for c in columnas)


def _metrica(arbol):
    """La proyección que cuenta unidades (no un porcentaje ni un promedio)."""
    candidatas = [p for p in arbol.expressions
                  if p.find(exp.AggFunc) and not _RX_NO_SUMABLE.search(p.alias_or_name or "")
                  and not p.find(exp.Div)]
    if not candidatas:
        return None
    publicadas = [p for p in candidatas if (p.alias_or_name or "").lower() != "n_crudo"]
    return (publicadas or candidatas)[0].unalias()


def _distribucion(arbol, columna, metrica, condiciones, base):
    """{valor: (unidades, registros)} de la variable bajo esas condiciones."""
    consulta = arbol.copy()
    consulta.set("expressions", [columna.copy(), metrica.copy(), exp.Count(this=exp.Star())])
    for clave in ("order", "limit", "having", "distinct", "offset"):
        consulta.set(clave, None)
    consulta.set("where", None)
    for c in condiciones:
        consulta = consulta.where(c.copy())
    consulta.set("group", exp.Group(expressions=[columna.copy()]))
    return {fila[0]: (fila[1] or 0, fila[2] or 0)
            for fila in ejecutor.tuplas(base, consulta.sql(dialect="sqlite"))}


def fuera_de_la_suma(sql, base, etiquetas=None, perdidos=None, denominaciones=None):
    """Lo que la distribución no muestra, por variable agrupada:
    [{variable, denominacion, sin_dato: [(código, etiqueta, unidades)], sin_valor, chicas}].

    `chicas` avisa que hay un conteo de 1 a 4 registros, que no se publica como cifra.
    Devuelve [] ante cualquier duda: ahí no se afirma nada.
    """
    etiquetas, perdidos = etiquetas or {}, perdidos or {}
    if not sql:
        return []
    try:
        arbol = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return []
    if (not isinstance(arbol, exp.Select) or arbol.args.get("with_") or arbol.args.get("with")
            or arbol.args.get("having") or not arbol.args.get("group")
            or not arbol.args.get("from_") or arbol.find(exp.Subquery)
            or arbol.find(exp.Union)):
        return []
    metrica = _metrica(arbol)
    donde = arbol.args.get("where")
    if metrica is None or donde is None:
        return []
    conjuntos = _conjuntos(donde.this)
    # Variables agrupadas: las del GROUP BY y las de la proyección que no es un
    # agregado, que suele ser la variable envuelta en un CASE que nombra cada código.
    agrupadas = {}
    for origen in list(arbol.args["group"].expressions) + [
            p for p in arbol.expressions if not p.find(exp.AggFunc)]:
        for c in origen.find_all(exp.Column):
            agrupadas.setdefault(c.name.lower(), c)
    salida = []
    for variable, columna in agrupadas.items():
        propias = [c for c in conjuntos if _solo_sobre(c, variable)]
        if not propias:
            continue                    # nada excluye valores de esta variable
        universo = [c for c in conjuntos if not _solo_sobre(c, variable)]
        try:
            todo = _distribucion(arbol, columna, metrica, universo, base)
            mostrado = _distribucion(arbol, columna, metrica, conjuntos, base)
        except Exception:
            continue
        sin_dato, sin_valor, chicas, recorte = [], 0, False, False
        for valor, (unidades, registros) in todo.items():
            resto = unidades - mostrado.get(valor, (0, 0))[0]
            crudos = registros - mostrado.get(valor, (0, 0))[1]
            if crudos <= 0:
                continue
            clase, etiqueta = _clase(variable, valor, etiquetas, perdidos)
            if clase == "valida":
                recorte = True
                break
            if clase == "fuera":
                continue
            if crudos < UMBRAL:
                chicas = True
                continue
            if clase == "sin_valor":
                sin_valor += resto
            else:
                sin_dato.append((_clave(valor), etiqueta, int(round(resto))))
        if recorte or not (sin_dato or sin_valor or chicas):
            continue
        salida.append({"variable": variable,
                       "denominacion": (denominaciones or {}).get(variable) or variable,
                       "sin_dato": sorted(sin_dato), "sin_valor": int(round(sin_valor)),
                       "chicas": chicas,
                       "unidades": sum(n for _c, _e, n in sin_dato) + int(round(sin_valor))})
    return salida


def _detalle(f, unidad):
    partes = []
    if f["sin_dato"]:
        n = sum(x[2] for x in f["sin_dato"])
        cuales = ", ".join(
            ("código %s: %s" % (c, e) if e and len(e) <= 30 else "código %s" % c)
            for c, e, _n in f["sin_dato"])
        partes.append("%s %s sin dato en «%s» (%s)" % (_miles(n), unidad, f["denominacion"], cuales))
    if f["sin_valor"]:
        partes.append("%s %s sin valor registrado en «%s» (no corresponde o no fue relevado)"
                      % (_miles(f["sin_valor"]), unidad, f["denominacion"]))
    if f["chicas"] and not partes:
        partes.append("menos de %d %s sin dato en «%s»" % (UMBRAL, unidad, f["denominacion"]))
    return " ni ".join(partes)


def _miles(n):
    return "{:,}".format(int(n)).replace(",", ".")


def nota(fuera, unidad):
    """Nota que la respuesta lleva SIEMPRE, la escriba o no el redactor."""
    if not fuera:
        return ""
    return ("\n\n_La suma de las categorías mostradas no es el total: no incluye %s._"
            % "; ".join(_detalle(f, unidad) for f in fuera))


def instruccion(fuera, unidad):
    """Aviso para el redactor: la suma de las filas no es el total del universo."""
    if not fuera:
        return ""
    return (" ATENCIÓN: esa suma NO es el total del universo: quedan fuera %s. NO escribas "
            "«en total» ni «total» para ese número: si lo mencionás, decí «la suma de las "
            "categorías mostradas» y avisá cuántas quedan fuera."
            % "; ".join(_detalle(f, unidad) for f in fuera))


_SUMA = "sumando las categorías mostradas"


def sin_total_falso(texto, filas, columnas_conteo, fuera):
    """Red determinista: si el redactor igual llamó «total» a la suma, se corrige.

    Solo toca la oración (o la fila de tabla) que cita exactamente esa suma.
    """
    import re
    if not fuera or not texto:
        return texto
    conteo = {c.lower() for c in columnas_conteo}
    sumas = {}
    for fila in filas:
        for col, valor in fila.items():
            if col.lower() in conteo and isinstance(valor, (int, float)) \
                    and not isinstance(valor, bool):
                sumas[col] = sumas.get(col, 0) + valor
    cifras = {t for s in sumas.values() for t in (_miles(int(s)), "%d" % int(s))}
    if not cifras:
        return texto

    def corregir(trozo):
        if not any(re.search(r"(?<![\d.])%s(?![\d.]*\d)" % re.escape(c), trozo) for c in cifras):
            return trozo
        if trozo.lstrip().startswith("|"):
            return re.sub(r"\*{0,2}\bTotal(?:es)?\b\*{0,2}", "Suma de las categorías mostradas",
                          trozo, count=1, flags=re.I)
        trozo = re.sub(r"\bEn total\b", _SUMA.capitalize(), trozo)
        trozo = re.sub(r"\ben total\b", _SUMA, trozo)
        trozo = re.sub(r"\b[Uu]n total de\b", "una suma de", trozo)
        trozo = re.sub(r"\bEl total (es|asciende a|suma)\b", "La suma de las categorías mostradas es", trozo)
        trozo = re.sub(r"\bel total (es|asciende a|suma)\b", "la suma de las categorías mostradas es", trozo)
        return trozo

    lineas = []
    for linea in texto.split("\n"):
        if linea.lstrip().startswith("|"):
            lineas.append(corregir(linea))
        else:
            lineas.append("".join(corregir(t) for t in re.split(r"(?<=[.!?])(\s+)", linea)))
    return "\n".join(lineas)
