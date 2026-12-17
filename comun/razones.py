"""comun/razones.py — Conteos de control del numerador y del denominador de una proporción.

La supresión miraba un solo conteo por celda: los casos sobre los que se calculó la cifra
(el denominador). Con eso, «0,2 % de 1.000 personas» se publica y revela que el numerador
es 2; y «99,8 %» revela lo mismo por el complemento. Una celda de 1 a 4 casos queda a la
vista sin que ningún conteo de la salida sea chico.

Acá no se le pide nada al modelo: el validador, con la consulta ya aceptada, AGREGA a la
proyección dos columnas de control por cada proporción que reconoce

    control_numerador_<i>     casos SIN PONDERAR que cumplen la condición
    control_denominador_<i>   casos SIN PONDERAR sobre los que se calcula

y `comun/supresion.py` suprime la fila cuando el numerador, el denominador o la diferencia
entre los dos (el complemento) vale de 1 a 4. Las columnas se quitan antes de mostrar nada
(`pipeline.sobre_filas`); quedan a la vista en el SQL ejecutado, que es lo que se corrió.

Qué se reconoce como proporción: una división en la proyección externa cuyo numerador es
un agregado condicional —SUM(CASE WHEN c THEN 1|W ELSE 0 END), COUNT(CASE WHEN c THEN ..
END), COUNT(*)/SUM(W) FILTER (WHERE c), COUNT_IF(c)— o un COUNT(*) liso (la fila sobre el
total). Un promedio (SUM(edad)/COUNT(*)) no es una proporción y no lleva control de
numerador. Lo que no se reconoce queda como estaba: resguardado solo por el conteo
obligatorio del denominador.

No cubre: la proporción que se calcula sobre columnas de un CTE ya agregado (ahí el conteo
de la fila ES el numerador y ya se resguarda, pero no el complemento), ni la reconstrucción
restando entre filas o entre consultas.
"""
from sqlglot import exp

PREFIJO_NUM = "control_numerador_"
PREFIJO_DEN = "control_denominador_"


def es_control(nombre):
    n = str(nombre).lower()
    return n.startswith(PREFIJO_NUM) or n.startswith(PREFIJO_DEN)


def _pelar(nodo):
    """Saca lo que no cambia de qué se cuenta: paréntesis, CAST, ROUND, COALESCE/NULLIF
    sobre un agregado y la multiplicación por un número (100.0 * ...)."""
    while True:
        if isinstance(nodo, (exp.Paren, exp.Cast, exp.TryCast, exp.Round)):
            nodo = nodo.this
        elif isinstance(nodo, (exp.Nullif, exp.Coalesce)):
            nodo = nodo.this
        elif isinstance(nodo, exp.Mul):
            izq, der = nodo.this, nodo.expression
            if isinstance(_sin_parentesis(izq), exp.Literal):
                nodo = der
            elif isinstance(_sin_parentesis(der), exp.Literal):
                nodo = izq
            else:
                return nodo
        else:
            return nodo


def _sin_parentesis(n):
    while isinstance(n, exp.Paren):
        n = n.this
    return n


def _es_peso_o_numero(n):
    n = _sin_parentesis(n)
    if isinstance(n, exp.Cast):
        n = _sin_parentesis(n.this)
    return isinstance(n, exp.Literal) and n.is_number or (
        isinstance(n, exp.Column) and n.name.lower() == "w")


def _conteo_si(cond):
    return exp.Sum(this=exp.Case(ifs=[exp.If(this=cond.copy(), true=exp.Literal.number(1))],
                                 default=exp.Literal.number(0)))


def _condicional(nodo):
    """El conteo crudo de un agregado CONDICIONAL, o None si no lo es."""
    if isinstance(nodo, exp.Filter):                       # COUNT(*) FILTER (WHERE c)
        agg, donde = nodo.this, nodo.expression
        if isinstance(agg, exp.Count) or (isinstance(agg, exp.Sum) and _es_peso_o_numero(agg.this)):
            return _conteo_si(donde.this)
        return None
    if isinstance(nodo, exp.CountIf):
        return _conteo_si(nodo.this)
    if isinstance(nodo, (exp.Sum, exp.Count)):
        caso = _sin_parentesis(nodo.this)
        if not isinstance(caso, exp.Case) or caso.this is not None:
            return None
        ifs = caso.args.get("ifs") or []
        if len(ifs) != 1:
            return None
        por_defecto = caso.args.get("default")
        if por_defecto is not None and not (
                isinstance(por_defecto, exp.Null)
                or (isinstance(por_defecto, exp.Literal) and por_defecto.is_number
                    and float(por_defecto.this) == 0)):
            return None
        if isinstance(nodo, exp.Sum) and not _es_peso_o_numero(ifs[0].args["true"]):
            return None                                   # SUM(CASE WHEN c THEN edad ...): no cuenta casos
        return _conteo_si(ifs[0].this)
    return None


def _liso(nodo):
    """El conteo crudo de un agregado SIN condición que cuenta casos: COUNT(*) o SUM(W)."""
    if isinstance(nodo, exp.Count) and not nodo.find(exp.Distinct):
        return exp.Count(this=exp.Star())
    if isinstance(nodo, exp.Sum) and isinstance(_sin_parentesis(nodo.this), exp.Column) \
            and _sin_parentesis(nodo.this).name.lower() == "w":
        return exp.Count(this=exp.Star())
    return None


def _crudo(nodo, permitir_liso):
    nodo = _pelar(nodo)
    if isinstance(nodo, exp.Window):                       # SUM(COUNT(*)) OVER (...): el total
        interno = _pelar(nodo.this)
        if isinstance(interno, exp.Sum):
            base = _condicional(_pelar(interno.this)) or _liso(_pelar(interno.this))
            if base is not None:
                nuevo = nodo.copy()
                nuevo.set("this", exp.Sum(this=base))
                return nuevo
        return None
    return _condicional(nodo) or (_liso(nodo) if permitir_liso else None)


def _division(proj):
    """La división que define la cifra de una columna de salida, si la hay."""
    nodo = proj.this if isinstance(proj, exp.Alias) else proj
    nodo = _pelar(nodo)
    return nodo if isinstance(nodo, exp.Div) else None


def agregar_controles(arbol):
    """Agrega a la proyección externa las columnas de control de cada proporción que
    reconoce. Modifica `arbol` y devuelve cuántas proporciones quedaron resguardadas."""
    if not isinstance(arbol, exp.Select):
        return 0
    nuevas, i = [], 0
    for proj in list(arbol.expressions):
        div = _division(proj)
        if div is None:
            continue
        den = _crudo(div.expression, permitir_liso=True)
        # Numerador condicional: es una proporción. Numerador liso (COUNT(*) de la fila)
        # solo cuenta como proporción si el denominador es el total por ventana.
        num = _crudo(div.this, permitir_liso=isinstance(_pelar(div.expression), exp.Window))
        if num is None:
            continue
        i += 1
        nuevas.append(exp.alias_(num, "%s%d" % (PREFIJO_NUM, i)))
        if den is not None:
            nuevas.append(exp.alias_(den, "%s%d" % (PREFIJO_DEN, i)))
    for n in nuevas:
        arbol.append("expressions", n)
    return i


def pares(fila):
    """[(numerador, denominador o None)] de las columnas de control de una fila."""
    nums = {k.lower()[len(PREFIJO_NUM):]: v for k, v in fila.items()
            if k.lower().startswith(PREFIJO_NUM)}
    dens = {k.lower()[len(PREFIJO_DEN):]: v for k, v in fila.items()
            if k.lower().startswith(PREFIJO_DEN)}
    return [(v, dens.get(i)) for i, v in nums.items()]


def sin_controles(filas):
    return [{k: v for k, v in f.items() if not es_control(k)} for f in filas]
