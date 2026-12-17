"""comun/supresion.py — Control de divulgación, único para los cuatro censos.

Corrige el defecto que producía el falso "confidencialidad" reportado por el INE.

La regla del INE es que no se publica ninguna celda con MENOS DE 5 casos. El
código aplicaba `n < 5`, que también atrapa el **cero**. Y el cero no es una celda
chica: es el conjunto vacío. Aparece cada vez que un nombre no se resuelve —una
consulta agregada sin GROUP BY sobre un filtro que no matchea nada devuelve UNA
fila con COUNT(*) = 0—, y entonces el sistema respondía "suprimido por
confidencialidad" cuando lo que había pasado es que no encontró la localidad.

La regla correcta es `1 <= n < 5`. Un cero no revela a nadie: revela que no hay
nadie, que es justamente lo que hay que poder decir.

La supresión se aplica SIEMPRE sobre el conteo CRUDO (sin ponderar), también en
2023, donde la cifra publicada es SUM(W) pero el resguardo se decide con COUNT(*).

Segunda barrera (17-dic-2026). Antes, una fila SIN conteo se daba por publicable:
«sin columna de conteo no hay nada que resguardar». Era al revés: sin conteo no se
puede saber si la celda es chica, y un porcentaje calculado sobre 3 personas salía
publicado (medido en 2004 y 2011, informes/consideraciones_20261217). Ahora el conteo
de control es OBLIGATORIO: si la consulta no lo trae, o lo trae ilegible, no se publica
nada y se levanta `ConteoAusente`. Los validadores exigen lo mismo antes de ejecutar;
esto no depende de ellos.
"""
from decimal import Decimal

from comun import razones

UMBRAL = 5


class ConteoAusente(Exception):
    """El resultado no trae un conteo de control verificable: no se puede publicar."""


def _entero(v):
    """El conteo como int, o None si no es un entero no negativo."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v if v >= 0 else None
    if isinstance(v, (float, Decimal)) and v == int(v) and v >= 0:
        return int(v)       # un COUNT arrastrado por un CTE puede llegar como 12.0
    return None


def clasificar(conteos):
    """'publicable' | 'suprimir' | 'vacio' para una celda, según sus conteos crudos."""
    validos = [_entero(c) for c in conteos]
    if not validos or any(c is None for c in validos):
        raise ConteoAusente("la celda no trae un conteo de control válido")
    minimo = min(validos)
    if minimo == 0:
        return "vacio"           # no hay casos: NO es un secreto estadístico
    return "suprimir" if minimo < UMBRAL else "publicable"


def _proporcion_chica(fila):
    """True si alguna proporción de la fila deja a la vista una celda de 1 a 4 casos: por
    el numerador, por el denominador o por el complemento (denominador - numerador). Las
    columnas de control las agrega el validador (comun/razones.py)."""
    for num, den in razones.pares(fila):
        n = _entero(num)
        if n is None:
            raise ConteoAusente("el numerador de control no es un conteo válido")
        if 1 <= n < UMBRAL:
            return True
        if den is None:
            continue
        d = _entero(den)
        if d is None or d < n:
            raise ConteoAusente("el denominador de control no es un conteo válido")
        if 1 <= d < UMBRAL or 1 <= d - n < UMBRAL:
            return True
    return False


def suprimir_celdas_chicas(filas, columnas_conteo):
    """Descarta las filas con conteo crudo entre 1 y 4.

    Devuelve (filas_publicables, celdas_suprimidas, celdas_vacias). Las dos
    últimas se cuentan por separado a propósito: solo `celdas_suprimidas` puede
    dar lugar a un mensaje de confidencialidad. `celdas_vacias` significa que la
    consulta no encontró casos, y eso se le dice al usuario tal cual.
    """
    claves = {c.lower() for c in columnas_conteo}
    if not claves:
        raise ConteoAusente("la consulta no trae ninguna columna de conteo de control")
    seguras, suprimidas, vacias = [], 0, 0
    for fila in filas:
        conteos = [v for k, v in fila.items() if k.lower() in claves]
        estado = clasificar(conteos)
        if estado == "publicable" and _proporcion_chica(fila):
            estado = "suprimir"
        if estado == "suprimir":
            suprimidas += 1
        elif estado == "vacio":
            vacias += 1
        else:
            seguras.append(fila)
    return seguras, suprimidas, vacias

