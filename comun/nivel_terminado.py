"""comun/nivel_terminado.py — Qué se cuenta cuando alguien pregunta quiénes TERMINARON un nivel.

Censo 1996. La pregunta 12 (`nivel`) registra el nivel MÁS ALTO al que asistió la
persona y la 13 (`finalizo`) habla solo de ese nivel. Por eso
`nivel = '3' AND finalizo = '4'` NO son "los que terminaron primaria": son los que la
tienen como nivel más alto y la finalizaron (674.731). Quien siguió estudiando también
la terminó, y no está ahí.

Criterio (16-dic-2026): terminaron un nivel quienes DECLARAN haberlo finalizado más
quienes asistieron a un nivel posterior. La segunda parte es una INFERENCIA y se
declara siempre, con sus dos componentes a la vista:

  primaria            declarada 674.731 + nivel posterior 1.245.597 = 1.920.328
  ciclo básico        declarada 139.277 + nivel posterior   603.685 =   742.962
  secundaria completa declarada  45.101 + universidad 203.100 + formación docente
                      66.206 + carrera militar o policial 11.073   =   325.480

En secundaria el 86 % es inferido y el supuesto NO es seguro para todos: hubo planes de
Magisterio (1939, 1955) y de formación policial (reglamento de 1986) que admitían el
ingreso con cuarto año de secundaria. Por eso se presenta como estimación y con los
tres caminos por separado. `aestudio` no sirve para validarlo: es una variable generada
que suma `ultimo` a una base fija por nivel (12 años para los niveles 6, 7 y 8), es
decir, trae adentro el mismo supuesto.

Universidad (6), formación docente (7) y carrera militar o policial (8) son
trayectorias PARALELAS, no escalones: ninguna contiene a otra, y el 9 es ignorado.
Los códigos de `nivel` no se comparan nunca con > o >=.

Mismo patrón que comun/edad.py y comun/nivel_universitario.py: se lee de la pregunta,
se le impone al generador de SQL y se DECLARA en la respuesta.
"""
import re

from comun.texto import normalizar

CENSOS = ("1996",)

# nivel: (código, cómo se nombra, códigos de niveles posteriores, códigos de niveles anteriores)
NIVELES = {
    "primaria": ("3", "primaria", ("4", "5", "6", "7", "8"), ("1", "2")),
    "ciclo_basico": ("4", "el liceo o ciclo básico", ("5", "6", "7", "8"), ("1", "2", "3")),
    "secundaria": ("5", "el segundo ciclo de secundaria (bachillerato o preparatorios)",
                   ("6", "7", "8"), ("1", "2", "3", "4")),
    "universidad": ("6", "la universidad", (), ()),
    "docente": ("7", "formación docente", (), ()),
    "militar": ("8", "la carrera militar o policial", (), ()),
}

# El orden importa: "ciclo básico" antes que "secundaria"/"liceo".
_RX_NIVEL = (
    ("ciclo_basico", re.compile(r"\bCICLO BASICO\b|\bPRIMER CICLO\b|\bLICEO O CICLO\b")),
    ("secundaria", re.compile(r"\bSECUNDARI[AO]\b|\bBACHILLERATO\b|\bPREPARATORIOS?\b|"
                              r"\bLICEO\b|\bEDUCACION MEDIA\b|\bENSENANZA MEDIA\b|"
                              r"\bSEGUNDO CICLO\b")),
    ("primaria", re.compile(r"\bPRIMARIA\b|\bLA ESCUELA\b")),
    ("docente", re.compile(r"\bMAGISTERIO\b|\bFORMACION DOCENTE\b|\bPROFESORADO\b")),
    ("militar", re.compile(r"\bCARRERA (?:MILITAR|POLICIAL)\b|\bMILITAR O POLICIAL\b")),
    ("universidad", re.compile(r"\bUNIVERSIDAD\b|\bUNIVERSITARI\w+|\bFACULTAD\b|"
                               r"\bCARRERA DE GRADO\b")),
)

# Que la pregunta hable de TERMINAR (no de asistir, abandonar ni de "incompleta").
_RX_TERMINAR = re.compile(
    r"\bTERMIN\w+|\bFINALIZ\w+|\bCOMPLET(?:O|A|AS|OS|ARON|ADO|ADA|ADOS|ADAS|AR|AN)\b|"
    r"\bCULMIN\w+|\bEGRES\w+|\bCONCLUY\w+|\bACAB(?:O|ARON|ADO|ADA)\b|\bRECIBI\w+|"
    r"\bGRADU\w+|\bTITUL\w+")
_RX_INCOMPLETA = re.compile(r"\bINCOMPLET\w+|\bSIN (?:TERMINAR|FINALIZAR|COMPLETAR)\b")
_RX_NEGACION = re.compile(
    r"\b(?:NO|NUNCA|SIN)\s+(?:\w+\s+){0,2}?(?:TERMIN\w+|FINALIZ\w+|COMPLET\w+|CULMIN\w+|"
    r"EGRES\w+|CONCLUY\w+|ACAB\w+)")
# Que pida el nivel como MÁXIMO alcanzado.
_RX_MAXIMO = re.compile(
    r"\bMAXIMO NIVEL\b|\bNIVEL MAXIMO\b|\bCOMO MAXIMO\b|\bNIVEL MAS ALTO\b|\bSOLO\b|"
    r"\bSOLAMENTE\b|\bUNICAMENTE\b|\bNO SIGUIERON\b|\bNO CONTINUARON\b|\bY NADA MAS\b")

TERMINARON, MAXIMO, NO_TERMINARON = "terminaron", "maximo", "no_terminaron"


def detectar(pregunta, censo="1996"):
    """(nivel, modo) o None si la pregunta no trata de terminar un nivel concreto."""
    if not pregunta or censo not in CENSOS:
        return None
    t = normalizar(pregunta)
    nivel = next((n for n, rx in _RX_NIVEL if rx.search(t)), None)
    if nivel is None:
        return None
    if _RX_INCOMPLETA.search(t) or _RX_NEGACION.search(t):
        return (nivel, NO_TERMINARON) if NIVELES[nivel][3] else None
    if not _RX_TERMINAR.search(t):
        return None
    if _RX_MAXIMO.search(t) or not NIVELES[nivel][2]:
        return nivel, MAXIMO
    return nivel, TERMINARON


def _lista(codigos):
    return ", ".join("'%s'" % c for c in codigos)


def condicion(nivel):
    """La condición SQL de 'terminaron ese nivel' (declarada + inferida)."""
    cod, _, posteriores, _ = NIVELES[nivel]
    declarada = "(nivel = '%s' AND finalizo = '4')" % cod
    if not posteriores:
        return declarada
    return "(%s OR nivel IN (%s))" % (declarada, _lista(posteriores))


_FORMA = (" Hacelo en UN solo SELECT, con CASE ... END AS la columna de texto y GROUP BY 1: "
          "NO uses UNION (el sistema lo rechaza). Ordená con ORDER BY MIN(nivel), o "
          "ORDER BY 1; no pongas el alias ni un CASE dentro de una función en el ORDER BY.")

_JERARQUIA = (" Los códigos de `nivel` NO son una escala: universidad ('6'), formación "
              "docente ('7') y carrera militar o policial ('8') son trayectorias paralelas "
              "y el '9' es ignorado. NUNCA compares nivel con >, >=, < ni BETWEEN: usá "
              "siempre listas IN explícitas.")


def instruccion(pregunta, censo="1996"):
    """La instrucción obligatoria para el generador de SQL, o '' si no aplica."""
    d = detectar(pregunta, censo)
    if d is None:
        return ""
    nivel, modo = d
    cod, nombre, posteriores, anteriores = NIVELES[nivel]
    if modo == MAXIMO:
        return ("NIVEL TERMINADO: contá nivel = '%s' AND finalizo = '4' (quienes tienen %s "
                "como nivel más alto al que asistieron y lo finalizaron)." % (cod, nombre)
                + _JERARQUIA)
    if modo == NO_TERMINARON:
        cuerpo = (
            "NIVEL NO TERMINADO: `nivel` es el nivel MÁS ALTO al que asistió la persona y "
            "`finalizo` habla solo de ese nivel. NO terminaron %s: nivel IN (%s) [no "
            "llegaron a ese nivel] OR (nivel = '%s' AND finalizo IN ('1','2','5')) [lo "
            "cursan actualmente] OR (nivel = '%s' AND finalizo = '3') [lo abandonaron]. "
            "INDETERMINADOS, que NO se suman a los anteriores y van en fila aparte: "
            "(nivel = '%s' AND finalizo IN ('6','9')) OR nivel = '9'. Si la pregunta pide "
            "solo la cifra, devolvé UNA fila por cada uno de esos cuatro grupos con una "
            "columna de texto `situacion` ('NO LLEGARON A ESE NIVEL', 'LO CURSAN "
            "ACTUALMENTE', 'LO ABANDONARON', 'NO SE PUEDE DETERMINAR') y el conteo."
            % (nombre, _lista(anteriores), cod, cod, cod))
        return (cuerpo + _FORMA + " Si pide un desglose por otra variable o un porcentaje, "
                "usá los tres primeros grupos como filtro y dejá fuera a los "
                "indeterminados." + _JERARQUIA)
    if nivel == "secundaria":
        filas = ("una fila por componente, con una columna de texto `componente` y el "
                 "conteo: 'DECLARARON HABERLO FINALIZADO' (nivel = '5' AND finalizo = '4'), "
                 "'CURSARON UNIVERSIDAD' (nivel = '6'), 'CURSARON FORMACIÓN DOCENTE' "
                 "(nivel = '7') y 'CURSARON CARRERA MILITAR O POLICIAL' (nivel = '8')")
    else:
        filas = ("dos filas, con una columna de texto `componente` y el conteo: "
                 "'DECLARARON HABERLO FINALIZADO' (nivel = '%s' AND finalizo = '4') y "
                 "'ASISTIERON A UN NIVEL POSTERIOR' (nivel IN (%s))"
                 % (cod, _lista(posteriores)))
    cuerpo = (
        "NIVEL TERMINADO: `nivel` es el nivel MÁS ALTO al que asistió la persona y "
        "`finalizo` habla solo de ese nivel; quien asistió a un nivel posterior ya había "
        "terminado %s. Por eso NO alcanza con nivel = '%s' AND finalizo = '4'. La "
        "condición completa es %s. Si la pregunta pide solo la cifra (aunque sea de un "
        "subgrupo, p. ej. mujeres), devolvé %s; el sistema suma el total."
        % (nombre, cod, condicion(nivel), filas))
    return (cuerpo + _FORMA + " Si pide un desglose por otra variable (sexo, departamento, "
            "edad) o un porcentaje, usá la condición completa como un solo filtro o "
            "numerador. No sumes a quienes tienen finalizo '6' o '9' en ese nivel ni nivel "
            "'9': no se sabe si lo terminaron." + _JERARQUIA)


def declaraciones(pregunta, censo="1996"):
    """Las frases que la respuesta DEBE declarar. Lista (vacía si no aplica)."""
    d = detectar(pregunta, censo)
    if d is None:
        return []
    nivel, modo = d
    _, nombre, _, _ = NIVELES[nivel]
    if modo == MAXIMO:
        if NIVELES[nivel][2]:
            return ["se contó a quienes tienen %s como nivel más alto al que asistieron y "
                    "lo finalizaron; no incluye a quienes siguieron estudiando" % nombre]
        return ["se contó a quienes declararon haber finalizado %s" % nombre]
    if modo == NO_TERMINARON:
        return ["las personas de las que no se puede determinar si terminaron %s van "
                "aparte y no están incluidas en el total de quienes no terminaron ese nivel" % nombre]
    if nivel == "primaria":
        return ["es una estimación: incluye a quienes declararon haber finalizado primaria "
                "y a quienes asistieron a un nivel posterior, para lo que era necesario "
                "haberla terminado"]
    if nivel == "ciclo_basico":
        return ["es una estimación: incluye a quienes declararon haber finalizado el liceo "
                "o ciclo básico y a quienes asistieron a un nivel posterior, suponiendo "
                "que lo habían completado"]
    return ["es una estimación: incluye a quienes declararon haber finalizado el segundo "
            "ciclo de secundaria y a quienes cursaron estudios universitarios, de "
            "formación docente o de carrera militar o policial, suponiendo que habían "
            "completado antes la secundaria"]
