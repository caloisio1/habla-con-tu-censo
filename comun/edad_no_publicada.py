"""comun/edad_no_publicada.py — Las 53 personas de 2011 sin edad en los microdatos.

El archivo público del Censo 2011 trae 53 personas bajo SECRETO ESTADÍSTICO: su edad
(PERNA01) viene con el código 5555 y en la base queda en NULL. Integran la población
(3.285.877) pero no se pueden ubicar en ningún grupo de edad. Por eso los menores de 15
identificables son 714.952 y el cuadro del INE («Uruguay en cifras 2012», p. 19) informa
714.965: en los 21 grupos de edad del cuadro, las diferencias suman exactamente 53.

Criterio (16-dic-2026): no se imputan edades. Se avisa siempre que la pregunta corte por
edad, y en una distribución completa por edad se muestra una fila «Edad no publicada».
El aviso es NACIONAL: no afirma cuántas de las 53 caen en el universo consultado.
"""
import re

from comun import edad
from comun.texto import normalizar

CENSOS = ("2011",)
SIN_EDAD = 53

_RX_EDAD = re.compile(
    r"\bEDAD(?:ES)?\b|\bETARI\w+|\bNI[NÑ][AO]S?\b|\bADOLESCENT\w+|\bJOVEN(?:ES)?\b|"
    r"\bADULT[AO]S? MAYOR(?:ES)?\b|\bTERCERA EDAD\b|\bINFAN\w+|\bQUINQUENAL\w*|"
    r"\bMENORES\b|\bMAYORES DE EDAD\b")
_RX_DISTRIBUCION = re.compile(
    r"\b(?:POR|SEGUN) (?:\w+ ){0,3}?(?:EDAD(?:ES)?|ETARI\w+)\b|\bPIRAMIDE\b|"
    r"\bDISTRIBUCION (?:\w+ ){0,3}?(?:EDAD(?:ES)?|ETARI\w+)\b|\bCADA EDAD\b|"
    r"\b(?:GRUPOS?|TRAMOS?|FRANJAS?) (?:DE EDAD(?:ES)?|ETARI\w+|QUINQUENAL\w*)\b")


def aplica(pregunta, censo):
    if not pregunta or censo not in CENSOS:
        return False
    return bool(edad.detectar(pregunta) or _RX_EDAD.search(normalizar(pregunta)))


def es_distribucion(pregunta):
    return bool(_RX_DISTRIBUCION.search(normalizar(pregunta or "")))


def instruccion(pregunta, censo):
    if not aplica(pregunta, censo):
        return ""
    base = ("EDAD NO PUBLICADA: %d personas tienen edad IS NULL (secreto estadístico del "
            "INE). Nunca les asignes una edad ni un grupo. " % SIN_EDAD)
    if es_distribucion(pregunta):
        return (base + "Como la pregunta pide la distribución por edad, agregá una fila "
                "propia con la etiqueta exacta 'Edad no publicada' para las personas con "
                "edad IS NULL del mismo universo, así la distribución suma a todas las "
                "personas; es una excepción a la regla de excluir los NULL.")
    return base + "En el conteo de un grupo de edad no entran."


def declaraciones(pregunta, censo):
    if not aplica(pregunta, censo):
        return []
    return ["en los microdatos públicos del Censo 2011 hay %d personas sin edad publicada "
            "en el total nacional (secreto estadístico); integran la población y no "
            "figuran en ningún grupo de edad" % SIN_EDAD]
