"""comun/presentacion.py — cómo se MUESTRAN los nombres y las etiquetas.

En las bases los nombres geográficos, los países y parte de las etiquetas de código
están en MAYÚSCULAS sostenidas y sin tilde ('CERRO LARGO', 'PAYSANDU', 'NO TIENE').
Eso no se corrige en la base —son los valores con los que filtra el SQL, resuelve el
resolver y cruza la cartografía—: se corrige al mostrar.

La forma prolija de cada valor conocido está en app/static/presentacion.json, que
genera datos/generar_presentacion.py recorriendo las cuatro bases. Acá solo se
consulta esa tabla. Para un texto en mayúsculas que no esté en la tabla (un valor que
arme la propia consulta) se aplica la regla general de etiqueta: mayúscula inicial y
el resto en minúscula, respetando siglas.

Qué NO se toca:
- textos que ya traen minúsculas (están bien escritos o son de otro tipo);
- textos cortos en mayúsculas (menos de cuatro letras: 'INE', 'NC', 'B', códigos);
- una sola palabra en mayúsculas que no esté en la tabla ('UYMO', 'CAPI'): puede ser
  un código o una sigla, y adivinar ahí es peor que dejarlo;
- las columnas de código geográfico (geo_codigo), que la página usa para el mapa.
"""
import json
import os
import re

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = os.path.join(AQUI, "app", "static", "presentacion.json")

_LETRA = "A-ZÁÉÍÓÚÜÑ"
_PALABRA = re.compile(r"[%s]+" % _LETRA)
_MINUSCULA = re.compile(r"[a-záéíóúüñ]")
_SIGLAS = {"INE", "ANCAP", "UTE", "OSE", "UTU", "BPS", "NBI", "CCZ", "PEA", "PET", "CIUO", "CNUO",
           "CIIU", "COTA", "CNED", "ANEP", "ASSE", "IAMC", "MEVIR", "CAPI", "CAWI", "CATI"}
# Columnas que la página usa como clave y no como texto.
NO_TOCAR = ("geo_codigo",)
# Respuestas de una sola palabra que sí se sabe cómo van.
_SUELTAS = {"SI": "Sí", "NO": "No", "IGNORADO": "Ignorado", "IGNORADA": "Ignorada",
            "NINGUNO": "Ninguno", "NINGUNA": "Ninguna", "OTRO": "Otro", "OTRA": "Otra",
            "OTROS": "Otros", "OTRAS": "Otras", "RURAL": "Rural", "URBANO": "Urbano",
            "URBANA": "Urbana", "HOMBRE": "Hombre", "MUJER": "Mujer", "TOTAL": "Total"}

_tabla = None


def _cargar():
    global _tabla
    if _tabla is None:
        try:
            with open(RUTA, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            d = {}
        conocidos = dict(d.get("etiquetas") or {})
        conocidos.update(d.get("nombres") or {})        # ante la duda, nombre propio
        _tabla = (conocidos, d.get("tildes") or {})
    return _tabla


def _regla_general(texto, tildes):
    partes, inicio = [], True
    for trozo in re.split(r"([%s]+)" % _LETRA, texto):
        if not trozo:
            continue
        if not _PALABRA.fullmatch(trozo):
            partes.append(trozo)
            continue
        if trozo in _SIGLAS or (len(trozo) >= 3 and not re.search(r"[AEIOUÁÉÍÓÚ]", trozo)):
            partes.append(trozo)
        else:
            t = tildes.get(trozo, trozo)
            partes.append(t[0] + t[1:].lower() if inicio else t.lower())
        inicio = False
    return "".join(partes)


_SIN_TILDE = str.maketrans("ÁÉÍÓÚÜ", "AEIOUU")


def texto(valor):
    """La forma de presentación de un valor; lo que no es texto vuelve igual."""
    if not isinstance(valor, str) or not valor:
        return valor
    conocidos, tildes = _cargar()
    limpio = valor.strip()
    if limpio in _SUELTAS:
        return _SUELTAS[limpio]
    if limpio in conocidos:
        return conocidos[limpio]
    # El mismo nombre, pero escrito CON tilde ('PAYSANDÚ'): la tabla lo tiene sin ella.
    sin = limpio.translate(_SIN_TILDE)
    if sin != limpio and sin in conocidos:
        return conocidos[sin]
    # Textos compuestos: '9=IGNORADO' (código pegado a su etiqueta) y
    # 'Secc 08 (MALDONADO)' (un nombre entre paréntesis dentro de un rótulo).
    m = re.match(r"^(\d+\s*[=:]\s*)(.+)$", limpio)
    if m:
        return m.group(1) + texto(m.group(2))
    if "(" in limpio and _MINUSCULA.search(limpio):
        # solo si lo de adentro es un nombre (letras, espacios, puntos): '(SIT_CALLE = 1)'
        # es una condición con el nombre de una variable y no se toca
        return re.sub(r"\(([A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ. ]+)\)",
                      lambda g: "(" + texto(g.group(1)) + ")", valor)
    if _MINUSCULA.search(limpio):
        return valor
    palabras = _PALABRA.findall(limpio)
    if len(palabras) < 2 or sum(len(p) for p in palabras) < 6:
        return valor
    if not any(len(p) >= 4 for p in palabras):
        return valor
    return _regla_general(limpio, tildes)


def filas(filas_):
    """Copia de las filas con los textos en su forma de presentación. Función pura."""
    if not filas_:
        return filas_
    salida = []
    for fila in filas_:
        if not isinstance(fila, dict):
            salida.append(fila)
            continue
        salida.append({col: (v if str(col).lower() in NO_TOCAR else texto(v))
                       for col, v in fila.items()})
    return salida


def respuesta(r):
    """Aplica la presentación a los `datos` de una respuesta ya armada (el mapa se
    construyó antes, con los valores crudos). Devuelve una copia."""
    if not isinstance(r, dict) or not r.get("datos"):
        return r
    return dict(r, datos=filas(r["datos"]))
