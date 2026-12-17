"""Traducción de los diccionarios de variables de los cuatro censos (inglés, francés, portugués).

El diccionario en español (app/static/dicc/dicc_<censo>.json) sigue siendo la única fuente:
acá no se toca. Este script junta sus textos (título y descripción de cada tabla; etiqueta
y descripción de cada variable; etiqueta de cada código), los traduce por tandas con el
modelo y escribe una tabla por censo e idioma:

    app/static/dicc/i18n/dicc_<censo>_<idioma>.json      {texto en español: traducción}

La página la carga cuando el idioma no es español y muestra la traducción de cada texto; lo
que no esté en la tabla se muestra en español. Los nombres de las variables y los códigos no
se traducen: son los que aparecen en la consulta.

Es incremental: solo manda a traducir lo que falta en la tabla, y quita lo que ya no está
en el diccionario. Cada traducción se verifica por código antes de guardarse (no vacía, los
mismos números y en el mismo orden); la que no pasa se pide una vez más y, si tampoco pasa,
queda sin traducir y se lista al final.

Uso, desde la raíz y con el venv:
    python datos/i18n_diccionarios.py --contar            # cuántos textos faltan; no llama al modelo
    python datos/i18n_diccionarios.py                     # traduce lo que falta
    python datos/i18n_diccionarios.py --censo 2004 --idioma en
"""
import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

CENSOS = ("1996", "2004", "2011", "2023")
IDIOMAS = ("en", "fr", "pt")
DICC = RAIZ / "app" / "static" / "dicc"
SALIDA = DICC / "i18n"
TANDA = 40

_DESTINO = {"en": "English", "fr": "français", "pt": "português (do Brasil)"}
# El mismo vocabulario que usan las respuestas y la interfaz (comun/idiomas.py, i18n.js).
_VOCABULARIO = {
    "en": "personas = persons (no «people»); hogar = household; vivienda = dwelling; "
          "departamento = department; localidad = locality; sección censal = census section; "
          "segmento censal = census segment; barrio = neighbourhood; ascendencia = ancestry; "
          "No corresponde = Not applicable; No relevado = Not collected; Ignorado = Unknown; "
          "Sin dato = No data",
    "fr": "personas = personnes; hogar = ménage; vivienda = logement; departamento = département; "
          "localidad = localité; sección censal = section de recensement; segmento censal = "
          "segment de recensement; barrio = quartier; ascendencia = ascendance; "
          "No corresponde = Sans objet; No relevado = Non collecté; Ignorado = Inconnu; "
          "Sin dato = Sans donnée",
    "pt": "personas = pessoas; hogar = agregado familiar; vivienda = moradia; departamento = "
          "departamento; localidad = localidade; sección censal = seção censitária; segmento "
          "censal = segmento censitário; barrio = bairro; ascendencia = ascendência; "
          "No corresponde = Não se aplica; No relevado = Não coletado; Ignorado = Ignorado; "
          "Sin dato = Sem dado",
}


def sistema(idioma):
    return (
        "Traducís al %s textos del diccionario de variables de un censo de población de Uruguay "
        "(INE): nombres de variables, preguntas del cuestionario y categorías de respuesta, "
        "incluidas clasificaciones de ocupación, rama de actividad, educación y países.\n"
        "Recibís un arreglo JSON de textos en español y devolvés SOLO un arreglo JSON con la "
        "misma cantidad de textos, en el mismo orden, cada uno traducido.\n"
        "Reglas:\n"
        "- Traducción fiel y breve, en el registro de una publicación estadística. No agregues "
        "ni quites información, ni notas ni aclaraciones.\n"
        "- Los números, códigos, años y signos quedan idénticos y en el mismo orden.\n"
        "- NO se traducen: los nombres de lugares de Uruguay (departamentos, localidades, "
        "barrios, municipios: «Treinta y Tres», «Paso de los Toros», «Ciudad Vieja»), las "
        "siglas (INE, NBI, CCZ, UTU, CIUO, CIIU, ANEP), los nombres de instituciones y los "
        "nombres de variables en mayúsculas o con guion bajo (PERNA01, asc_afro). Los países "
        "SÍ se traducen.\n"
        "- Un texto que es solo un nombre propio, una sigla o un número se devuelve igual.\n"
        "- Mantené las mayúsculas iniciales como en el original; no escribas todo en mayúsculas.\n"
        "- Vocabulario fijo: %s.\n" % (_DESTINO[idioma], _VOCABULARIO[idioma]))


def textos_de(censo):
    """Los textos traducibles del diccionario de un censo, sin repetir y en orden estable."""
    d = json.loads((DICC / ("dicc_%s.json" % censo)).read_text(encoding="utf-8"))
    vistos, salida = set(), []

    def poner(s):
        s = (s or "").strip() if isinstance(s, str) else ""
        if s and s not in vistos and re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{2}", s):
            vistos.add(s)
            salida.append(s)

    for t in d["tablas"]:
        poner(t.get("titulo"))
        poner(t.get("descripcion"))
        for v in t["variables"]:
            poner(v.get("etiqueta"))
            poner(v.get("descripcion"))
            for c in v.get("codigos") or []:
                poner(c.get("etiqueta"))
    return salida


_NUM = re.compile(r"\d+")


def defecto(original, traducido):
    """Por qué una traducción no se acepta, o None."""
    if not isinstance(traducido, str) or not traducido.strip():
        return "vacía"
    if _NUM.findall(original) != _NUM.findall(traducido):
        return "cambian los números"
    if len(traducido) > 3 * len(original) + 40:
        return "demasiado larga"
    if "\n" in traducido and "\n" not in original:
        return "agrega saltos de línea"
    return None


def ruta(censo, idioma):
    return SALIDA / ("dicc_%s_%s.json" % (censo, idioma))


def cargar(censo, idioma):
    p = ruta(censo, idioma)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def faltantes(censo, idioma):
    tabla = cargar(censo, idioma)
    return [s for s in textos_de(censo) if s not in tabla]


def _tanda(textos, idioma, censo):
    """Traduce una tanda. Devuelve {original: traducción} solo con las que pasan."""
    import usage_log
    from comun import idiomas, llm
    r = llm.completar(modelo=idiomas.MODELO, esfuerzo=idiomas.ESFUERZO, tope=6000,
                      sistema=sistema(idioma), usuario=json.dumps(textos, ensure_ascii=False),
                      cache_key="censo-diccionario-" + idioma)
    usage_log.registrar(censo, "traduccion_diccionario", r.uso, idiomas.MODELO, idiomas.ESFUERZO)
    try:
        arr = idiomas._parsear_arreglo(r.texto, len(textos))
    except idiomas.TraduccionNoVerificada:
        return {}
    return {o: t.strip() for o, t in zip(textos, arr) if defecto(o, t) is None}


def traducir(censo, idioma, hilos=6):
    SALIDA.mkdir(parents=True, exist_ok=True)
    vigentes = textos_de(censo)
    tabla = {k: v for k, v in cargar(censo, idioma).items() if k in set(vigentes)}
    for vuelta in (1, 2):
        faltan = [s for s in vigentes if s not in tabla]
        if not faltan:
            break
        tandas = [faltan[i:i + TANDA] for i in range(0, len(faltan), TANDA)]
        with ThreadPoolExecutor(hilos) as ex:
            for hecho in ex.map(lambda t: _tanda(t, idioma, censo), tandas):
                tabla.update(hecho)
        # se guarda en el orden del diccionario, para que los cambios se lean en el diff
        ordenada = {s: tabla[s] for s in vigentes if s in tabla}
        ruta(censo, idioma).write_text(json.dumps(ordenada, ensure_ascii=False, indent=0),
                                       encoding="utf-8")
    return [s for s in vigentes if s not in tabla]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--contar", action="store_true")
    ap.add_argument("--censo", choices=CENSOS)
    ap.add_argument("--idioma", choices=IDIOMAS)
    a = ap.parse_args()
    total = 0
    for c in ([a.censo] if a.censo else CENSOS):
        for l in ([a.idioma] if a.idioma else IDIOMAS):
            if a.contar:
                f = faltantes(c, l)
                print("%s %s: %d textos, faltan %d (%d tandas)" % (c, l, len(textos_de(c)), len(f), -(-len(f) // TANDA)))
                total += -(-len(f) // TANDA)
            else:
                sin = traducir(c, l)
                print("%s %s: %d textos, sin traducir %d" % (c, l, len(textos_de(c)), len(sin)), flush=True)
                for s in sin[:20]:
                    print("    ·", s[:110])
                total += len(sin)
    print(("tandas (llamadas) pendientes: %d" if a.contar else "textos que quedaron sin traducir: %d") % total)
