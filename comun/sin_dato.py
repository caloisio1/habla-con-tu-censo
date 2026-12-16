"""comun/sin_dato.py — Unidades que una distribución deja afuera por no tener el dato.

El diccionario del Censo 2004 Fase 1 marca códigos que no son una categoría pero cuyas
unidades SÍ integran el universo: 481 viviendas particulares con tipo 9 (sin etiqueta),
48 viviendas desocupadas con motivo 9. La consulta las excluye de la distribución, como
corresponde, y entonces la suma de las categorías mostradas NO es el total: los cuatro
tipos de vivienda particular suman 1.273.571 y las particulares son 1.274.052.

Presentar esa suma como «en total» afirma una cifra menor que la real. Acá se mide,
sobre el MISMO universo de la consulta, cuántas unidades quedaron fuera por ese motivo,
para que la respuesta diga «suma de las categorías» y avise cuántas faltan.

No alcanza a los «No corresponde» (una vivienda colectiva no tiene tipo de vivienda
particular): esos están fuera del universo, no les falta el dato.
"""
import sqlglot
from sqlglot import exp

from comun import ejecutor

CENSOS = ("2004",)
_FUERA_DE_UNIVERSO = "no corresponde"
_SIN_DATO = {}


def _sin_dato(censo, base):
    """{variable: ([códigos sin dato], denominación, [todos los códigos que no son una
    categoría])} según el diccionario."""
    if censo not in _SIN_DATO:
        salida = {}
        filas = ejecutor.tuplas(
            base, "SELECT v.variable, v.codigo, v.etiqueta, d.descripcion "
                  "FROM diccionario_valores v JOIN diccionario_variables d "
                  "ON d.variable = v.variable WHERE v.es_perdido = 1 AND v.tipo = 'codigo'")
        for variable, codigo, etiqueta, descripcion in filas:
            item = salida.setdefault(variable.lower(), ([], descripcion or variable, []))
            item[2].append(str(codigo))
            if not (etiqueta or "").strip().lower().startswith(_FUERA_DE_UNIVERSO):
                item[0].append(str(codigo))
        _SIN_DATO[censo] = {v: i for v, i in salida.items() if i[0]}
    return _SIN_DATO[censo]


def _conjuntos(condicion):
    if isinstance(condicion, exp.And):
        return _conjuntos(condicion.this) + _conjuntos(condicion.expression)
    if isinstance(condicion, exp.Paren):
        return _conjuntos(condicion.this)
    return [condicion]


def _solo_sobre(condicion, variable):
    columnas = list(condicion.find_all(exp.Column))
    return bool(columnas) and all(c.name.lower() == variable for c in columnas)


def _contar(arbol, agregado, condiciones):
    consulta = exp.Select(expressions=[agregado.copy()]).from_(arbol.args["from_"].this.copy())
    for c in condiciones:
        consulta = consulta.where(c.copy())
    return consulta.sql(dialect="sqlite")


def fuera_de_la_suma(sql, base, censo):
    """[{variable, denominacion, codigos, unidades}] que la distribución no muestra.

    Devuelve [] ante cualquier forma de consulta que no sea un SELECT simple agrupado
    sobre una tabla: ahí no se afirma nada.
    """
    if censo not in CENSOS or not sql:
        return []
    try:
        arbol = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return []
    if (not isinstance(arbol, exp.Select) or arbol.args.get("with_") or arbol.args.get("with")
            or arbol.args.get("joins") or arbol.args.get("having")
            or not arbol.args.get("group") or not arbol.args.get("from_")
            or not isinstance(arbol.args["from_"].this, exp.Table)
            or list(arbol.find_all(exp.Subquery))):
        return []
    agregado = next((p.unalias() for p in arbol.expressions
                     if isinstance(p.unalias(), (exp.Count, exp.Sum))), None)
    if agregado is None:
        return []
    agrupadas = {c.name.lower() for c in arbol.args["group"].find_all(exp.Column)}
    # GROUP BY 1 / por alias: se mira la proyección que no es un agregado, que suele
    # ser la variable envuelta en un CASE que le pone nombre a cada código.
    for p in arbol.expressions:
        if not p.find(exp.AggFunc):
            agrupadas |= {c.name.lower() for c in p.find_all(exp.Column)}
    donde = arbol.args.get("where")
    conjuntos = _conjuntos(donde.this) if donde else []
    salida = []
    for variable, (codigos, denominacion, no_categoria) in _sin_dato(censo, base).items():
        if variable not in agrupadas:
            continue
        universo = [c for c in conjuntos if not _solo_sobre(c, variable)]

        def contar(condiciones, lista=None):
            extra = [] if lista is None else [sqlglot.parse_one(
                "CAST(%s AS INTEGER) IN (%s)" % (variable, ", ".join(
                    str(int(c)) for c in lista)), read="sqlite")]
            return int(ejecutor.escalar(base, _contar(arbol, agregado, condiciones + extra)) or 0)

        try:
            fuera = contar(universo, codigos) - contar(conjuntos, codigos)
            # Si la consulta dejó afuera también categorías válidas («solo casas y
            # apartamentos»), es un recorte que pidió el usuario: nadie va a leer esa
            # suma como el total, y no se avisa nada.
            recorte = (contar(universo) - contar(conjuntos)) \
                - (contar(universo, no_categoria) - contar(conjuntos, no_categoria))
        except Exception:
            continue
        if fuera > 0 and recorte == 0:
            salida.append({"variable": variable, "denominacion": denominacion,
                           "codigos": codigos, "unidades": fuera})
    return salida


def _miles(n):
    return ("%d" % n if n < 10000 else "{:,}".format(n)).replace(",", ".")


def nota(fuera, unidad):
    """Nota que la respuesta lleva SIEMPRE, la escriba o no el redactor."""
    if not fuera:
        return ""
    partes = ["%s %s sin dato en «%s» (código %s)" % (
        _miles(f["unidades"]), unidad, f["denominacion"], ", ".join(f["codigos"]))
        for f in fuera]
    return ("\n\n_La suma de las categorías mostradas no es el total: no incluye %s._"
            % "; ".join(partes))


def instruccion(fuera, unidad):
    """Aviso para el redactor: la suma de las filas no es el total del universo."""
    if not fuera:
        return ""
    return (" ATENCIÓN: esa suma NO es el total del universo: quedan fuera %s. NO escribas "
            "«en total» ni «total» para ese número: si lo mencionás, decí «la suma de las "
            "categorías mostradas» y avisá cuántas quedan fuera."
            % "; ".join("%d %s sin dato en «%s»" % (f["unidades"], unidad, f["denominacion"])
                        for f in fuera))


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
