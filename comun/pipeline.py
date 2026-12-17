"""comun/pipeline.py — Pasos compartidos por los cuatro motores.

Los motores siguen siendo cuatro porque sus esquemas, sus nomenclátores y su
forma de contar son distintos, pero los pasos que el INE encontró rotos son los
mismos en todos. Ponerlos acá es lo que garantiza que un fix no quede en un censo
y falte en otro.

Orden de una consulta, con el paso compartido entre paréntesis:

  1. ¿el indicador es ambiguo?          -> (antes)  responde opciones, sin SQL ni LLM
  2. ¿hay un corte etario en el texto?  -> (antes)  criterio obligatorio para el prompt
  3. el modelo genera el SQL
  4. ¿el SQL nombra entidades?          -> (sobre_sql) resuelve, reescribe o pregunta
  5. el guard valida y se ejecuta
  6. supresión de celdas chicas         -> (sobre_filas) distingue vacío de suprimido
  7. el redactor narra                  -> (nota_final) declara interpretación y criterio
"""
import re

import sqlglot
from sqlglot import exp

import usage_log   # telemetría: marcar los aciertos de caché (solo métricas)

from comun import razones
from comun import (cache, diagnostico, edad, edad_no_publicada, indicadores, nacidos_exterior, nbi_personas,
                   nivel_terminado,
                   nivel_universitario, rechazos, supresion)
from comun.sql_entidades import (EntidadNoResuelta, canonizar, preparar_1996,
                                 resolver_en_sql)

# Columna de edad de cada censo: es lo único que cambia entre motores para el
# criterio etario.
COLUMNA_EDAD = {"1996": "edad", "2004": "edad", "2011": "edad", "2023": "PERNA01"}


def antes(texto, censo):
    """Chequeos previos a cualquier llamada al modelo.

    Devuelve (respuesta_corta, contexto). Si `respuesta_corta` no es None hay que
    devolverla tal cual: es una desambiguación o un "no relevado", y no cuesta
    ninguna llamada al modelo.
    """
    corta = indicadores.desambiguar(texto, censo)
    if corta is not None:
        return corta, {}
    contexto = {
        "instruccion_edad": edad.instruccion(texto, COLUMNA_EDAD.get(censo, "edad"), censo),
        "declaraciones_edad": edad.declaraciones(texto),
        "instruccion_nivel": nivel_universitario.instruccion(texto, censo),
        "declaraciones_nivel": nivel_universitario.declaraciones(texto, censo),
        "instruccion_terminado": nivel_terminado.instruccion(texto, censo),
        "declaraciones_terminado": nivel_terminado.declaraciones(texto, censo),
        "instruccion_nbi": nbi_personas.instruccion(texto, censo),
        "declaraciones_nbi": nbi_personas.declaraciones(texto, censo),
        "instruccion_exterior": nacidos_exterior.instruccion(texto, censo),
        "instruccion_sin_edad": edad_no_publicada.instruccion(texto, censo),
        "declaraciones_sin_edad": edad_no_publicada.declaraciones(texto, censo),
        "declaraciones_exterior": nacidos_exterior.declaraciones(texto, censo),
        "redactor_exterior": nacidos_exterior.para_el_redactor(texto, censo),
    }
    return None, contexto


# Las convenciones que se leen de la pregunta, se le imponen al modelo y se declaran
# en la respuesta. Agregar una es agregarla acá y en `antes()`: el resto del pipeline
# no necesita saber cuántas hay.
INSTRUCCIONES = ("instruccion_edad", "instruccion_nivel", "instruccion_terminado",
                 "instruccion_nbi", "instruccion_exterior",
                 "instruccion_sin_edad", "instruccion_correccion")
DECLARACIONES = ("declaraciones_edad", "declaraciones_nivel", "declaraciones_terminado",
                 "declaraciones_nbi", "declaraciones_exterior",
                 "declaraciones_sin_edad")


def mensaje_usuario(texto, contexto):
    """El mensaje `user` que recibe el generador de SQL.

    La pregunta va SIEMPRE al final: el prefijo del prompt tiene que quedar
    estable para que la API lo sirva desde el caché (99 % del prompt de 2023).
    """
    instrucciones = [(contexto or {}).get(k) or "" for k in INSTRUCCIONES]
    instr = "\n\n".join(i for i in instrucciones if i)
    return (instr + "\n\n" + texto) if instr else texto


_RX_CERCA = re.compile(r"^\s*```[a-zA-Z]*\s*|\s*```\s*$")


def sql_generado(texto):
    """Saca la cerca de markdown con que el modelo envuelve el SQL.

    El prompt pide "sin markdown", pero hay modelos que igual devuelven
    ```sql ... ```. Con la cerca puesta el guard ve un texto que no empieza en
    SELECT y rechaza la consulta por "Solo se permiten consultas SELECT": la
    pregunta era correcta y el SQL también, se caía por el envoltorio.

    Se limpia acá, en el paso compartido, y no en cada motor: es la misma cerca en
    los cuatro censos. Es puro desenvolver — no toca el SQL de adentro, así que un
    modelo que ya respete el formato pasa sin cambios.
    """
    return _RX_CERCA.sub("", (texto or "").strip()).strip()


FILA_APARTE = "no se puede determinar"


def _fila_aparte(fila):
    return isinstance(fila, dict) and any(
        isinstance(v, str) and v.strip().lower() == FILA_APARTE for v in fila.values())


def totales_para_redactor(filas, columnas_conteo, suprimidas=0, sin_dato=""):
    """Línea con los totales YA SUMADOS de cada columna de conteo.

    El redactor sumaba las filas de cabeza para dar el total y a veces erraba: en
    un desglose de cuatro categorías que suman 240.191 escribió 234.291. Una cifra
    equivocada por aritmética es el peor error posible acá, y es evitable: la suma
    la hace Python y el modelo solo la transcribe. Vacío si hay una sola fila (no
    hay nada que sumar) o si no hay columnas de conteo.
    """
    if not filas or len(filas) < 2:
        return ""
    conteo = {c.lower() for c in columnas_conteo}
    sumas = {}
    # Una fila rotulada como indeterminada va APARTE: no forma parte del total (p. ej.
    # quienes no se sabe si terminaron un nivel no son "los que no lo terminaron").
    aparte = [f for f in filas if _fila_aparte(f)]
    for fila in filas:
        if fila in aparte:
            continue
        for col, valor in fila.items():
            if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                continue
            clave = col.lower()
            if clave in conteo and not clave.startswith(("pct", "porc", "proporcion")):
                sumas[col] = sumas.get(col, 0) + valor
    if not sumas:
        return ""
    detalle = "; ".join("%s=%d" % (c, v) for c, v in sumas.items())
    if aparte:
        detalle += ("; el total NO incluye la fila «%s», que va aparte y no se suma: "
                    "nombrala por separado" % FILA_APARTE.capitalize())
    if suprimidas:
        # Con celdas suprimidas la suma de lo publicado NO es el total del universo:
        # presentarla como «en total» afirma una cifra menor que la real.
        return ("\nSUMA DE LAS FILAS PUBLICADAS, calculada por el sistema (%s). ATENCIÓN: hay %d "
                "celda(s) suprimida(s) por confidencialidad que NO están en esa suma, así que "
                "NO es el total del universo. No escribas «en total» ni «total» para ese "
                "número: si lo mencionás, decí «suma de las categorías publicadas». NO sumes "
                "las filas vos." % (detalle, suprimidas))
    if sin_dato:
        # Igual que con la supresión: hay unidades del universo que no están en
        # ninguna fila (ver comun/sin_dato.py), así que la suma no es el total.
        return ("\nSUMA DE LAS CATEGORÍAS MOSTRADAS, calculada por el sistema (%s). NO sumes "
                "las filas vos.%s" % (detalle, sin_dato))
    return ("\nTOTALES ya calculados por el sistema (%s). Si narrás un total, usá EXACTAMENTE "
            "estos números: NO sumes las filas vos." % detalle)


def sql_cacheado(pregunta, censo, contexto):
    """SQL ya generado para esta misma pregunta, o None.

    Ahorra la llamada CARA (la que razona). Devuelve el SQL CRUDO: el post-paso de
    entidades, el guard y la supresión se siguen ejecutando igual.
    """
    sql = cache.obtener(cache.SQL_DE_PREGUNTA, censo, mensaje_usuario(pregunta, contexto))
    if sql is not None:
        usage_log.marcar_cache("A")
    return sql


def recordar_sql(pregunta, censo, contexto, sql):
    if sql and not sql.strip().startswith("NO_RESPONDIBLE"):
        cache.guardar(cache.SQL_DE_PREGUNTA, censo,
                      mensaje_usuario(pregunta, contexto), sql)


# Lo que NO se cachea con el resultado: las opciones dependen de la PREGUNTA,
# no del SQL. "¿Cuánta gente vive en Salto?" y "¿...en el departamento de Salto?"
# ejecutan el MISMO SQL, pero la primera debe ofrecer el chip de la ciudad y la
# segunda no —el usuario ya aclaró—. Guardarlas bajo la clave del SQL le daría a
# una el chip de la otra, según cuál llegara primero.
_POR_PREGUNTA = ("opciones",)


def resultado_cacheado(sql_seguro, censo, alternativas=()):
    """Filas y texto ya calculados para este SQL, o None.

    La clave es el SQL CANONIZADO: dos consultas equivalentes que llegan con
    distinto formato comparten entrada. Las opciones se vuelven a adjuntar con
    las de ESTA consulta, no con las de la que llenó la caché.
    """
    guardado = cache.obtener(cache.RESULTADO_DE_SQL, censo, canonizar(sql_seguro))
    if guardado is None:
        return None
    usage_log.marcar_cache("B")
    salida = dict(guardado)
    if alternativas:
        salida["opciones"] = list(alternativas)
    return salida


def recordar_resultado(sql_seguro, censo, valor):
    limpio = {k: v for k, v in valor.items() if k not in _POR_PREGUNTA}
    cache.guardar(cache.RESULTADO_DE_SQL, censo, canonizar(sql_seguro), limpio)


def _sin_alias_huerfano(sql):
    """Quita el calificador de una columna cuando nombra una tabla que no está.

    El modelo a veces escribe `t.dpto` en una consulta sobre una sola tabla a la que
    no le puso el alias `t`: el motor la rechaza y la pregunta terminaba en «No pude
    procesar». Con una sola tabla y sin subconsultas la columna no puede ser de otro
    lado, así que el calificador sobra. En cualquier otro caso no se toca nada.
    """
    try:
        arbol = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return sql
    tablas = list(arbol.find_all(exp.Table))
    if (not isinstance(arbol, exp.Select) or len(tablas) != 1
            or arbol.find(exp.Subquery) or arbol.find(exp.CTE)):
        return sql
    validos = {tablas[0].name.lower(), (tablas[0].alias or "").lower()}
    huerfanas = [c for c in arbol.find_all(exp.Column)
                 if c.table and c.table.lower() not in validos]
    if not huerfanas:
        return sql
    for c in huerfanas:
        c.set("table", None)
    return arbol.sql(dialect="sqlite")


def sobre_sql(sql, censo, pregunta=None):
    """Correcciones deterministas sobre el SQL generado.

    Devuelve (sql, interpretaciones, alternativas). `alternativas` son las otras
    lecturas posibles de un nombre ambiguo, que se ofrecen como chips junto a la
    respuesta. Lanza EntidadNoResuelta si hay que preguntar en vez de ejecutar.
    """
    corregido = _sin_alias_huerfano(sql)
    if censo == "1996":
        corregido, _ = preparar_1996(corregido)
    corregido, interpretaciones, alternativas = resolver_en_sql(corregido, censo, pregunta)
    return corregido, interpretaciones, alternativas


def segundo_intento(texto, censo, contexto, sql_fallido, motivo, generar, validar, base,
                    preparar=None):
    """Una segunda oportunidad cuando el SQL del modelo no se pudo usar.

    El validador o el motor rechazaron la consulta. Antes eso terminaba ahí, en
    «No pude procesar esa consulta», aunque la pregunta fuera perfectamente
    respondible: el modelo había escrito mal el SQL (un alias que no existe, dos
    sentencias, una función que el motor no admite). Acá se le devuelve el SQL junto
    con el motivo del rechazo y se le pide que lo escriba de nuevo, UNA vez.

    El segundo SQL pasa por exactamente los mismos pasos que el primero —entidades,
    validador, motor—: no se relaja ningún control. Si tampoco sirve, o si pide una
    aclaración, devuelve None y quien llama responde el rechazo original.

    Devuelve (sql_seguro, columnas_conteo, filas, interpretaciones, alternativas).
    """
    from comun import ejecutor, llm, no_respondible
    import registro
    if not llm.queda_tiempo():
        # La consulta ya gastó su tiempo en el primer SQL (un timeout o una salida
        # agotada, con su reintento): otro intento más dejaría al usuario esperando
        # más de lo que el navegador aguanta. Se responde el rechazo original.
        registro.log.warning("REINTENTO censo=%s OMITIDO por tiempo | motivo original=%s",
                             censo, " ".join(str(motivo).split())[:200])
        return None
    corregir = dict(contexto or {})
    corregir["instruccion_correccion"] = (
        "CORRECCIÓN: para esta misma pregunta ya escribiste la consulta de abajo y fue "
        "RECHAZADA. Motivo del rechazo: %s\nConsulta rechazada: %s\nEscribila de nuevo "
        "evitando ese problema, con las mismas reglas de siempre."
        % (" ".join(str(motivo).split())[:600], " ".join((sql_fallido or "").split())[:3000]))
    try:
        sql_nuevo = generar(texto, corregir)
        if not sql_nuevo or no_respondible.es(sql_nuevo):
            raise ValueError("el modelo no devolvió una consulta")
        crudo = preparar(sql_nuevo) if preparar else sql_nuevo
        crudo, interpretaciones, alternativas = sobre_sql(crudo, censo, texto)
        sql_seguro, columnas_conteo = validar(crudo)
        filas = ejecutor.filas(base, sql_seguro)
    except Exception as e:                                         # noqa: BLE001
        registro.log.warning("REINTENTO censo=%s SIN EXITO (%s: %s) | motivo original=%s",
                             censo, type(e).__name__, " ".join(str(e).split())[:200],
                             " ".join(str(motivo).split())[:200])
        return None
    registro.log.info("REINTENTO censo=%s RESUELTO | motivo original=%s",
                      censo, " ".join(str(motivo).split())[:200])
    # La caché de preguntas guardaba el SQL que falló: se reemplaza por el que sirve.
    recordar_sql(texto, censo, contexto, sql_nuevo)
    return sql_seguro, columnas_conteo, filas, interpretaciones, alternativas


SIN_CASOS = ("La consulta se ejecutó correctamente pero no encontró ningún caso que "
             "cumpla esas condiciones en este censo. No es un problema de "
             "confidencialidad: sencillamente no hay registros.")


def _por_que_vacio(mensaje, sql, base, censo):
    """Cambia el mensaje de vacío cuando la culpa es de un filtro, no del censo.

    "Sencillamente no hay registros" es una afirmación sobre el país, y era falsa
    cada vez que un filtro no coincidía con ningún valor de su variable: la
    consulta del municipio 'B' contestaba que no hay solteros universitarios de 40
    a 47 en el Municipio B, y había 628. Cuando se puede señalar el filtro, se
    señala; cuando no, el mensaje de siempre, que ahí sí es cierto.
    """
    if not (sql and base):
        return mensaje
    try:
        diag = diagnostico.filtro_sin_coincidencias(base, sql, censo)
        explicacion = diagnostico.explicar(diag)
    except Exception:                                    # noqa: BLE001
        return mensaje      # el diagnóstico mejora el mensaje, nunca impide responder
    if not explicacion:
        return mensaje
    return ("La consulta volvió vacía, pero no porque el censo no tenga esos casos. "
            + explicacion)


def sobre_filas(filas, columnas_conteo, unidad="personas", sql=None, base=None, censo=None):
    """Supresión con la regla corregida.

    Devuelve (filas, suprimidas, vacias, rechazo). `rechazo` no es None cuando no
    queda nada publicable, y distingue los dos casos que antes se confundían:
    no hubo casos (vacío) o los hubo pero son menos de cinco (supresión).

    `sql`, `base` y `censo` son opcionales y sirven solo para diagnosticar el vacío
    (ver `_por_que_vacio`); sin ellos el comportamiento es el de antes.
    """
    try:
        filas, suprimidas, vacias = supresion.suprimir_celdas_chicas(filas, columnas_conteo)
    except supresion.ConteoAusente:
        # Segunda barrera: sin conteo de control verificable no se publica nada.
        return [], 0, 0, rechazos.sin_conteo()
    # Las columnas de control de las proporciones (comun/razones.py) ya cumplieron: no
    # se muestran, porque al lado del porcentaje son justo lo que se resguarda.
    filas = razones.sin_controles(filas)
    if filas:
        return filas, suprimidas, vacias, None
    if suprimidas:
        return filas, suprimidas, vacias, rechazos.supresion(suprimidas, unidad)
    base_msg = SIN_CASOS if vacias else "La consulta no devolvió resultados."
    return filas, suprimidas, vacias, rechazos._r(
        "sin_casos", _por_que_vacio(base_msg, sql, base, censo))


def nota_final(interpretaciones, contexto):
    """Lo que la respuesta DEBE declarar: cómo se interpretó y qué se contó."""
    partes = []
    for i in dict.fromkeys(interpretaciones or []):
        partes.append("Se interpretó como %s." % i)
    partes += _criterios(dict.fromkeys(_declaraciones(contexto)))
    return " ".join(partes)


def _criterios(declaraciones):
    """«Criterio:» una sola vez; las demás declaraciones siguen como oraciones."""
    salida = []
    for d in declaraciones:
        salida.append(("Criterio: %s." % d) if not salida else (d[0].upper() + d[1:] + "."))
    return salida


def _declaraciones(contexto):
    """Todas las declaraciones del contexto, en orden y sin repetir."""
    salida = []
    for clave in DECLARACIONES:
        salida += list((contexto or {}).get(clave) or [])
    return list(dict.fromkeys(salida))


def instruccion_redactor(interpretaciones, contexto):
    """Instrucción para el redactor: la interpretación y el criterio no son
    opcionales, se declaran siempre en el texto de la respuesta."""
    nota = nota_final(interpretaciones, contexto)
    extra = (contexto or {}).get("redactor_exterior") or ""
    if not nota:
        return extra
    return ("\nDECLARÁ SIEMPRE, en la primera oración, cómo se interpretó la "
            "pregunta y qué población se contó, con estas palabras: " + nota + extra)


def asegurar_declaracion(respuesta, interpretaciones, contexto):
    """Garantiza que la respuesta declare la interpretación y el criterio usados.

    La instrucción al redactor no alcanza: obedece casi siempre, pero "casi" no
    sirve para una declaración metodológica. Si el texto ya la trae —que es lo
    normal y se lee mejor porque va integrada en la oración— se deja como está;
    si falta, se antepone. Así la declaración deja de depender del modelo.
    """
    nota = nota_final(interpretaciones, contexto)
    if not nota:
        return respuesta
    texto = respuesta or ""
    bajo = texto.lower()
    # Solo se antepone lo que FALTA: si el redactor ya dijo un criterio y se anteponía
    # la nota entera, ese criterio quedaba escrito dos veces.
    partes = ["Se interpretó como %s." % i for i in dict.fromkeys(interpretaciones or [])
              if i.lower() not in bajo]
    faltan = [d for d in _declaraciones(contexto) if d.lower() not in bajo]
    if "criterio:" in bajo:            # el redactor ya abrió con «Criterio:»
        partes += [d[0].upper() + d[1:] + "." for d in faltan]
    else:
        partes += _criterios(faltan)
    if not partes:
        return respuesta
    return " ".join(partes) + " " + texto.lstrip()


def _claves(interpretaciones, contexto):
    """Las frases cuya presencia se verifica en el texto de la respuesta."""
    claves = list(dict.fromkeys(interpretaciones or []))
    claves += _declaraciones(contexto)
    return claves


__all__ = ["antes", "mensaje_usuario", "sobre_sql", "sobre_filas", "nota_final",
           "instruccion_redactor", "asegurar_declaracion", "EntidadNoResuelta",
           "COLUMNA_EDAD"]
