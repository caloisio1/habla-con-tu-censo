"""comun/ponderacion.py — Qué unidad lleva ponderada una consulta del Censo 2023.

La nota al pie de una respuesta de 2023 dice de qué son las estimaciones. Antes se
agregaba «Cifras de personas…» a toda consulta con SUM(W), y una pregunta por
HOGARES —que también se pondera, sumando una vez el peso de cada hogar— salía con
una nota que hablaba de personas (QA2, 17-dic-2026).

Fuente: INE, «Documento para uso de microdatos del Censo 2023», noviembre de 2026,
cuadros 1 y 2: personas 3.151.118 sin ponderar / 3.499.451 ponderado; hogares
1.255.062 sin ponderar / 1.376.921 ponderado. La tabla de viviendas no tiene
ponderador.

Cómo se reconoce cada unidad, mirando el SQL ya validado:
- HOGARES: un SUM sobre el peso que sale de una subconsulta (o CTE) que colapsa el
  hogar a una fila con MAX(W) ... GROUP BY hogar_key. Es la forma canónica del prompt
  y la única que el guard deja pasar como cifra de hogares.
- PERSONAS: cualquier otro SUM(W), incluido el SUM(W) que va DENTRO de esa
  subconsulta (las personas de cada hogar, en el tamaño medio del hogar).
"""
import re

import sqlglot
from sqlglot import exp

_RX_SUMW = re.compile(r"\bsum\s*\(\s*[^)]*\bw\b", re.I)

NOTA = {
    frozenset({"personas"}):
        "Cifras de personas del Censo 2023: estimaciones basadas en el censo ponderado del INE.",
    frozenset({"hogares"}):
        "Cifras de hogares del Censo 2023: estimaciones basadas en el censo ponderado del INE.",
    frozenset({"personas", "hogares"}):
        "Cifras de personas y de hogares del Censo 2023: estimaciones basadas en el censo "
        "ponderado del INE.",
}


def _colapsa_hogar(sel) -> bool:
    """True si el SELECT deja una fila por hogar con su peso: MAX(W) ... GROUP BY hogar_key."""
    if not isinstance(sel, exp.Select):
        return False
    grupo = sel.args.get("group")
    if not grupo or not any(c.name.lower() == "hogar_key" for c in grupo.find_all(exp.Column)):
        return False
    return any(isinstance(m.this, exp.Column) and m.this.name.lower() == "w"
               for proj in sel.expressions for m in proj.find_all(exp.Max))


def _fuente(sel, ctes):
    """El SELECT del que lee `sel`, si lee de una subconsulta o de un CTE; si no, None."""
    desde = sel.args.get("from") or sel.args.get("from_")
    origen = desde.this if desde is not None else None
    if isinstance(origen, exp.Subquery):
        return origen.this
    if isinstance(origen, exp.Table) and origen.name.lower() in ctes:
        return ctes[origen.name.lower()]
    return None


def unidades(sql: str) -> frozenset:
    """{'personas'}, {'hogares'}, las dos, o vacío si la consulta no pondera."""
    if not sql or not _RX_SUMW.search(sql):
        return frozenset()
    try:
        arbol = sqlglot.parse_one(sql, read="duckdb")
    except Exception:
        return frozenset({"personas"})       # no se pudo leer: la nota de siempre
    ctes = {c.alias.lower(): c.this for c in arbol.find_all(exp.CTE)}
    halladas = set()
    for suma in arbol.find_all(exp.Sum):
        cols = [c for c in suma.find_all(exp.Column)]
        if not any(c.name.lower() == "w" for c in cols):
            continue
        sel = suma.find_ancestor(exp.Select)
        if sel is None:
            continue
        fuente = _fuente(sel, ctes)
        if fuente is not None and _colapsa_hogar(fuente) and not _colapsa_hogar(sel):
            halladas.add("hogares")
        else:
            halladas.add("personas")
    return frozenset(halladas) or frozenset({"personas"})


def nota(sql: str):
    """La línea al pie que corresponde a la consulta, o None si no pondera."""
    return NOTA.get(unidades(sql))
