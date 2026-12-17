"""
main.py — Habla con tu Censo: natural-language interface over census microdata.

Flow:  question (ES) → LLM generates SQL → sql_guard validates (aggregate-only)
       → SQLite executes over microdata → small cells suppressed
       → LLM writes the answer citing the actual numbers returned.

The LLM never answers from memory and the user never sees individual records:
if a query fails validation or a cell is too small, the system says so.
"""

import functools
import json
import os
import queue
import re
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import dicc
from app.sql_guard import (
    validar, suprimir_celdas_chicas, SQLNoSeguro, UMBRAL_SUPRESION, LIMITE_MAXIMO,
)
import consultar_2023   # motor Censo 2023 (ponderado): interfaz preguntar(texto)
import consultar_1996   # motor Censo 1996 (completo, sin ponderar)
import consultar_2004   # motor Censo 2004 Fase 1 (conteo, sin ponderar)

# Censos históricos: misma interfaz preguntar(texto), sin ponderación ni mapa.
MOTORES_HISTORICOS = {"1996": consultar_1996, "2004": consultar_2004}
import usage_log         # registro de métricas de tokens (solo métricas, sin contenido)
import registro          # rastro de las consultas rechazadas (pregunta + SQL + motivo)
from comun import presentacion, sin_dato, codigos, ponderacion, idiomas
from comun import (diccionario, ejecutor, llm, mapa_resumen, no_respondible, perdidos, pipeline,
                   formato, precalentar, presupuesto, rechazos, sinonimos)  # módulo compartido

DB_PATH = os.environ.get("CENSO_DB", "datos/censo.db")
MODELO = os.environ.get("CENSO_MODELO", llm.MODELO_POR_DEFECTO)
# Configuración por ETAPA (igual que el motor 2023): el SQL razona (esfuerzo alto),
# el redactor solo narra (esfuerzo bajo). Vocabulario de gpt-5.5: none|low|medium|high.
MODELO_SQL = os.environ.get("CENSO_MODELO_SQL", MODELO)
MODELO_REDACTOR = os.environ.get("CENSO_MODELO_REDACTOR", MODELO)
ESFUERZO_SQL = os.environ.get("CENSO_ESFUERZO_SQL", "high")
ESFUERZO_REDACTOR = os.environ.get("CENSO_ESFUERZO_REDACTOR", "low")
TOPE_SQL = int(os.environ.get("CENSO_TOPE_SQL", "4000"))
TOPE_REDACTOR = int(os.environ.get("CENSO_TOPE_REDACTOR", "2000"))

# Cuántas filas ve el REDACTOR. No es un tope de resultados —la tabla y 'datos' salen
# completos—: es cuánto dato crudo necesita el narrador, que trabaja con los totales
# calculados aparte. Mismo valor que en 2023.
FILAS_AL_REDACTOR = 60

# 13-dic-2026: sube de 300 a 1.000 para que entre el mapa por localidad (615 polígonos en
# el país). Sigue siendo resguardo: el corte más fino que se dibuja en 2011 no lo alcanza.
# Máximo de unidades que se dibujan en un mapa a la vez. Estaba pegado a LIMITE_MAXIMO y
# eran dos cosas distintas: una tabla de 4.268 segmentos es útil, un mapa de 4.268
# polígonos es una mancha. Se separan, como se hizo en 2023 el 12-ago.
LIMITE_MAPA = 1000

# Línea fija que acompaña las cifras PONDERADAS del Censo 2023. Dice de qué son las
# estimaciones: de personas, de hogares o de las dos (comun/ponderacion.py lo lee del
# SQL). Los hogares TAMBIÉN se ponderan: 1.376.921 estimados contra 1.255.062
# registrados (INE, documento de uso de microdatos de noviembre 2026, cuadro 2). No
# lleva nota la tabla de viviendas, que no tiene ponderador.
PONDERACION_2023 = ponderacion.NOTA[frozenset({"personas"})]
_RX_SUMW = re.compile(r"\bsum\s*\(\s*[^)]*\bw\b", re.I)

# La fuente va EN EL TEXTO de toda respuesta, no solo en la etiqueta de la página.
# La etiqueta se ve en pantalla, pero el botón "Copiar respuesta" copia solo el
# texto, y una cifra que circula sin decir de qué censo sale es fácil de discutir
# ("no es lo que yo veo"). La pone el código, no el redactor: no depende del modelo.
# Mismo nombre que la etiqueta de la página (2004 es "Fase 1", index.html).
NOMBRE_CENSO = {"1996": "Censo 1996", "2004": "Censo 2004 Fase 1",
                "2011": "Censo 2011", "2023": "Censo 2023"}


def linea_fuente(censo):
    return "Fuente: %s, INE Uruguay." % NOMBRE_CENSO[censo]


# Los redactores tienen la instrucción "Citá la fuente" y a veces la escriben como
# frase suelta ("**Fuente: Censo 2011, INE Uruguay**."). Con la línea fija quedaba
# DUPLICADA (visto en vivo el 10-dic-2026). Se saca SOLO esa frase —"Fuente:" +
# censo + "INE Uruguay", con sus marcas de formato—, nunca una mención en la prosa
# ("Según el Censo 2011..."), que no estorba.
_RX_FUENTE_MODELO = re.compile(
    r"[ \t]*[(\[]?[*_]*Fuente:[*_ ]*['\"«]?Censo \d{4}[^\n.)]*?INE Uruguay"
    r"['\"»]?[*_]*[)\]]?\.?[*_]*\.?", re.I)


def _sin_fuente_del_modelo(texto):
    def quitar(m):
        # "(Fuente: ...)." cierra la oración anterior: se le devuelve su punto.
        t = m.group(0).strip()
        return "." if t[:1] in "([" and t.endswith(".") else ""
    limpio = _RX_FUENTE_MODELO.sub(quitar, texto)
    return re.sub(r"[ \t]+\n", "\n", limpio).rstrip()

# El cliente (proveedor, clave, timeout acotado y reintentos) vive en comun/llm.py,
# compartido por los cuatro censos.


@asynccontextmanager
async def ciclo_de_vida(_app):
    """Al arrancar, deja las preguntas de ejemplo listas en la caché.

    Corre en segundo plano y nunca bloquea: si falla, el servicio atiende igual,
    solo que el primer clic en un chip paga el tiempo completo.
    """
    precalentar.arrancar({
        "1996": consultar_1996.preguntar,
        "2004": consultar_2004.preguntar,
        "2011": responder_2011,
        "2023": consultar_2023.preguntar,
    })
    yield


# Sin /docs, /redoc ni /openapi.json. FastAPI los publica por defecto y en producción
# respondían 200: le describían la API entera a cualquiera y la app no los usa.
app = FastAPI(title="Habla con tu Censo", lifespan=ciclo_de_vida,
              docs_url=None, redoc_url=None, openapi_url=None)

# Sirve los geojson de mapas (relativo a la página, funciona tras nginx /censo/).
app.mount("/static", StaticFiles(directory="app/static"), name="static")


class Pregunta(BaseModel):
    texto: str
    censo: str = "2023"   # censo por defecto de la interfaz pública
    # Idioma en que se entrega la respuesta: es (por defecto), en, fr o pt. Lo desconocido
    # se trata como español. Ver comun/idiomas.py.
    idioma: str = "es"
    # "es" cuando el texto ya está en español aunque el idioma elegido sea otro: las
    # opciones y sugerencias que arma el propio circuito se reenvían como salieron.
    origen: str = ""


CENSOS = ("1996", "2004", "2011", "2023")


def _censo_desconocido(p: Pregunta):
    """400 si el censo pedido no existe; None si existe.

    Antes cualquier valor que no fuera 1996, 2004 o 2011 caía en el motor de 2023:
    "censo": "1900" se respondía con cifras de 2023 sin avisar. El rechazo cierra la
    consulta en la telemetría como "rechazada", igual que un rechazo del validador,
    para que cuente en el denominador. El valor pedido NO se repite en el mensaje
    (el frontend renderiza la respuesta) y en el log se trunca.
    """
    if p.censo in CENSOS:
        return None
    usage_log.iniciar(str(p.censo)[:16])
    usage_log.cerrar("rechazada", "CENSO_DESCONOCIDO")
    return JSONResponse(status_code=400, content={
        "ok": False,
        "respuesta": "Ese censo no existe. Los censos disponibles son 1996, 2004, 2011 y 2023.",
        "motivo": "censo_desconocido",
    })


# Cada cuántos segundos de silencio se manda un comentario SSE. Tiene que quedar
# holgadamente por DEBAJO del proxy_read_timeout de nginx (180 s en el bloque del
# censo): si el modelo razona 15 s sin emitir nada y nadie escribe en el socket,
# el proxy puede dar la conexión por muerta.
LATIDO_SSE = 10


# Capa 1: columnas DERIVADAS legibles (semántica v3). El LLM las prefiere sobre
# las crudas equivalentes. Capa 2: las 145 variables crudas (dicc.esquema_variables()).
ESQUEMA_LEGIBLE = """Una fila = una persona censada (Censo 2011, INE Uruguay).

TABLA personas: 145 variables CRUDAS del INE (listadas abajo) + estas columnas
DERIVADAS, legibles, que DEBÉS PREFERIR sobre sus equivalentes crudas:
- departamento TEXT: 19 valores exactos, MAYÚSCULAS y SIN tildes:
  'MONTEVIDEO','ARTIGAS','CANELONES','CERRO LARGO','COLONIA','DURAZNO','FLORES',
  'FLORIDA','LAVALLEJA','MALDONADO','PAYSANDU','RIO NEGRO','RIVERA','ROCHA',
  'SALTO','SAN JOSE','SORIANO','TACUAREMBO','TREINTA Y TRES'. (Usá departamento, no DPTO.)
- sexo TEXT: 'Hombres' | 'Mujeres'. (Usá sexo, no PERPH02.)
- edad INTEGER: años cumplidos, 0 a 111. (Usá edad, no PERNA01.)
- asc_afro TEXT: 'Si' | 'No' | NULL. MENCIÓN de ascendencia afro o negra.
  "afrodescendiente"/"afro" = asc_afro='Si'. NULL = perdido. (Preferí sobre PERER01_1.)
- asc_principal TEXT: 'Afro o Negra','Asiática o Amarilla','Blanca','Indígena',
  'Otra','Ninguna' o NULL. Es la ascendencia que la persona eligió como PRINCIPAL:
  la responden TODAS las que declararon al menos una ascendencia (NULL = no declaró
  ninguna; 'Ninguna' = declaró varias y no eligió una principal). Es DISTINTA de la
  mención: NO la uses para contar afrodescendientes, para eso va asc_afro.
- DISC_TIENE INTEGER: discapacidad, con el criterio del cuadro que publica el INE para
  2011: 1 = TIENE al menos una dificultad permanente (alguna, mucha o no puede) para ver,
  oír, caminar o subir escalones, o entender y/o aprender; 0 = no tiene; 9 = no relevado
  o ignorado; NULL = fuera del cuadro del INE (viviendas con moradores ausentes y secreto
  estadístico). "Personas con discapacidad" = DISC_TIENE = 1 (517.770). Usá DISC_TIENE,
  no las PERDI, salvo que pregunten por UN tipo de dificultad (ver, oír...). Si preguntan
  por el GRADO de dificultad (leve, moderada, severa), usá DIFICULTAD.
  PORCENTAJE CON DISCAPACIDAD: el denominador son TODAS las personas con
  DISC_TIENE IS NOT NULL, INCLUIDO el código 9 -> 15,9 %, que es la cifra del INE.
  Acá el 9 NO se excluye: el INE cuenta a los no relevados en el total de su cuadro, y
  sacarlos da 16,3 % en vez de 15,9 %. Forma canónica:
    SELECT ROUND(100.0 * SUM(CASE WHEN DISC_TIENE = 1 THEN 1 ELSE 0 END) / COUNT(*), 1)
    AS porcentaje, COUNT(*) AS poblacion_cuadro_ine FROM personas WHERE DISC_TIENE IS NOT NULL
  El denominador va SIEMPRE como columna y acá se llama poblacion_cuadro_ine (NO
  n_validos: incluye no relevados).
  Vale igual con cualquier corte (departamento, sexo, edad). En un desglose por
  DISC_TIENE mostrá las tres categorías (1, 0 y 9) y filtrá DISC_TIENE IS NOT NULL.
  El criterio de 2011 es más amplio que el del Censo 2023 (que exige mucha dificultad o
  no poder): las dos cifras NO son comparables.
- DIFICULTAD INTEGER: grado de dificultad, con la misma regla que la variable DIFICULTAD
  del Censo 2023: el MAYOR grado declarado entre los dominios relevados, en la población
  de 5 años y más. En 2011 los dominios son cuatro (ver, oír, caminar o subir escalones,
  entender y/o aprender). 0 = menor de 5 años; 1 = no tiene; 2 = leve (alguna
  dificultad); 3 = moderada (mucha dificultad); 4 = severa (no puede hacerlo); 5 = no
  relevado; 6 = ignorado; NULL = viviendas con moradores ausentes y secreto estadístico.
  Usala cuando pregunten por el grado o la severidad de la dificultad ("dificultad
  severa", "moderada o severa" = DIFICULTAD IN (3,4)). Para "personas con discapacidad"
  a secas sigue valiendo DISC_TIENE y su 15,9 %.
  PORCENTAJES POR GRADO: el universo son las personas con respuesta válida,
  DIFICULTAD IN (1,2,3,4). El 0 (menor de 5 años) es FUERA DE UNIVERSO y el 5 y el 6 son
  perdidos: excluilos del numerador Y del denominador y no los muestres como categoría
  en un desglose. Forma canónica:
    SELECT DIFICULTAD, COUNT(*) AS personas,
           ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS porcentaje
    FROM personas WHERE DIFICULTAD IN (1,2,3,4) GROUP BY DIFICULTAD ORDER BY DIFICULTAD
  Etiquetá los códigos con su nombre (No tiene, Leve, Moderada, Severa).
- nbi INTEGER: cantidad de NBI del HOGAR, 0..3 (3 = "3 o MÁS"; topeada, no hay 4).
  Se repite en cada integrante del hogar. NULL = perdido. (Preferí sobre NBI_CANTIDAD.)
- hogar_key TEXT: identificador de hogar (= ID_VIVIENDA || '-' || HOGID).
- vivienda_key TEXT: identificador de vivienda (= ID_VIVIENDA).
- codsec INTEGER: código de sección censal (departamento*100 + SECC). Válido en salida.
- codloc INTEGER: código de localidad (departamento*1000 + LOC). Para el JOIN con localidades.
  Válido en salida (es la clave del mapa por localidad).
- BARRIO85 TEXT: nombre del barrio, SOLO Montevideo ('Ciudad Vieja'). Válido en salida.
- CCZ INTEGER: centro comunal zonal, SOLO Montevideo. Válido en salida.

TABLA localidades(codloc INTEGER, nombre TEXT, departamento TEXT): referencia.
  nombre en MAYÚSCULAS y SIN tilde ('PASO DE LOS TOROS','BELLA UNION'). Preguntas por
  una localidad -> JOIN localidades ON personas.codloc = localidades.codloc y filtro
  por localidades.nombre.

TABLA paises(codigo INTEGER, nombre TEXT, nombre_oficial TEXT, alfa3 TEXT): nomenclátor
  de países del INE. nombre en MAYÚSCULAS sin acento ('PARAGUAY','VENEZUELA','ESPAÑA',
  'ARGENTINA','BRASIL','ESTADOS UNIDOS','ITALIA'). Se usa para las personas nacidas en el
  exterior (ver LUGAR DE NACIMIENTO).

LUGAR DE NACIMIENTO Y MIGRACIÓN INTERNA (bloque PERMI; el censo SÍ relevó lugar de nacimiento):
- PERMI01 = lugar de nacimiento: 1=en esta localidad, 2=en otra localidad del mismo
  departamento, 3=en otro departamento (del país), 4=en otro país, 8=no relevado.
- Nacidos en el EXTERIOR (otro país): WHERE PERMI01=4. El país está en el CÓDIGO PERMI01_4;
  para filtrar o desglosar por país hacé JOIN paises ON personas.PERMI01_4 = paises.codigo y
  usá paises.nombre (ej.: nacidos en Paraguay -> WHERE PERMI01=4 AND paises.nombre='PARAGUAY').
- DEPARTAMENTO de nacimiento: si PERMI01 IN (1,2) la persona nació en su departamento ACTUAL
  de residencia (columna departamento); si PERMI01=3 nació en OTRO departamento, cuyo código
  está en PERMI01_2 (texto con cero inicial). Códigos: 01=MONTEVIDEO 02=ARTIGAS 03=CANELONES
  04=CERRO LARGO 05=COLONIA 06=DURAZNO 07=FLORES 08=FLORIDA 09=LAVALLEJA 10=MALDONADO
  11=PAYSANDU 12=RIO NEGRO 13=RIVERA 14=ROCHA 15=SALTO 16=SAN JOSE 17=SORIANO 18=TACUAREMBO
  19=TREINTA Y TRES.
- PERMI07 = lugar de residencia 5 años antes: misma codificación 1/2/3/4 que PERMI01
  (departamento en PERMI07_2, país en PERMI07_4).
- PERMI06 = lugar de residencia ANTERIOR: la codificación es OTRA, sin "esta localidad":
  1=en otra localidad del mismo departamento, 2=en otro departamento (código en
  PERMI06_2), 3=en otro país (código en PERMI06_4, JOIN paises), 0=no corresponde
  (siempre residió aquí), 8=no relevado. NO existe PERMI06=4.

TABLA cned08(codigo TEXT, descripcion TEXT, nivel TEXT, nivel_nombre TEXT, destino TEXT,
  sector TEXT, sector_nombre TEXT, grupo TEXT, grupo_nombre TEXT, incluye TEXT): Clasificador
  Nacional de Educación (CNED_08) del INE. Describe personas.CODIGO_CARRERA (área, orientación,
  curso o carrera del nivel más alto): JOIN cned08 ON personas.CODIGO_CARRERA = cned08.codigo.

ÁREA, CURSO O CARRERA (CODIGO_CARRERA, texto de 5 dígitos = nivel + destino + sector):
- cned08.nivel (primer dígito): 0=inicial, 1=primaria, 2=media básica, 3=media superior,
  5=terciaria, 6=terciaria superior (posgrados).
- cned08.sector (dos últimos dígitos) es el área de estudio:
  01 programas básicos · 08 alfabetización · 09 desarrollo personal · 14 formación docente y
  ciencias de la educación · 21 artes · 22 humanidades · 31 ciencias sociales y del comportamiento ·
  32 periodismo e información · 34 enseñanza comercial y administración · 38 derecho · 42 ciencias de
  la vida · 44 ciencias físicas · 46 matemáticas y estadística · 48 informática · 52 ingeniería y
  profesiones afines · 54 industria y producción · 58 arquitectura y construcción · 62 agricultura,
  silvicultura y pesca · 64 veterinaria · 72 medicina (toda el área salud) · 76 servicios sociales ·
  81 servicios personales · 84 servicios de transporte · 85 protección del medio ambiente ·
  86 servicios de seguridad · 99 no especificado.
- Un código es un GRUPO de carreras, no una carrera: '55172' (terciaria, sector 72) reúne
  Medicina, Odontología, Enfermería, Nutrición y más. El censo NO permite aislar una sola
  carrera: respondé con el sector (p. ej. terciaria del área salud -> cned08.nivel='5' AND
  cned08.sector='72'), traé cned08.incluye y decí qué carreras abarca el grupo.
- "universitarios / terciarios por área" -> WHERE cned08.nivel IN ('5','6') GROUP BY
  cned08.sector_nombre.
- No especifican área y van FUERA de los porcentajes por área (decilo): '99999' = no relevado
  (109.929 personas); '22000','33000','55000','66000' = nivel conocido, área sin especificar;
  '5555' = secreto estadístico; cned08.sector IS NULL en general.
- El CNED_08 no es comparable código a código con el CNED-95 del Censo 1996."""

REGLAS = """Reglas estrictas:
- Devolvé SOLO la consulta SQL (dialecto SQLite), sin explicaciones ni markdown.
- Solo SELECT y SIEMPRE agregado: cada columna del SELECT externo es un agregado
  (COUNT/SUM/…) o una columna del GROUP BY. Nunca devuelvas filas individuales.
- Toda consulta debe incluir al menos un COUNT.

UNIDADES DE CONTEO (elegí el alias según lo que se pregunta):
- personas  -> COUNT(*) AS personas
- hogares   -> COUNT(DISTINCT hogar_key) AS hogares
- viviendas -> COUNT(DISTINCT vivienda_key) AS viviendas
Las variables de HOGAR (HOG*, nbi) y de VIVIENDA (VIV*) se REPITEN en cada integrante;
para contar hogares o viviendas es OBLIGATORIO COUNT(DISTINCT ...). hogar_key y
vivienda_key en el SELECT externo SOLO dentro de COUNT(DISTINCT ...); en subconsultas,
WHERE, JOIN y GROUP BY internos son libres.

PERDIDOS: los códigos anotados con NR/NC/IG/SD/SE (ver leyenda arriba) y los NULL son
PERDIDOS: EXCLUILOS SIEMPRE de conteos, totales y denominadores (filtrá esos códigos o
IS NOT NULL). Un código NO anotado con esas siglas es una categoría VÁLIDA aunque sea 8
o 9. Excepción que vale para TODAS las variables crudas de este censo, esté o no listada
abajo: el código 5555 es SECRETO ESTADÍSTICO y por lo tanto perdido — son 53 personas
con el cuestionario protegido, de las que solo valen departamento, sexo y el hogar al
que pertenecen; suman a la población total pero se excluyen de cualquier otro corte. En un porcentaje, el denominador debe excluir los perdidos de esa variable. NUNCA
uses la población total como denominador de una variable con perdidos.

PORCENTAJES, PROMEDIOS, TASAS Y RAZONES: la métrica es la cifra calculada (primera métrica
del SELECT) y es OBLIGATORIO agregar, como columna aparte, el conteo de casos sobre el que
se calculó (el denominador): COUNT(*) AS n_validos (no 'personas'/'hogares', para no
confundir el mapa). Sin esa columna la consulta se RECHAZA: es lo que permite suprimir las
celdas con menos de 5 casos. Con desglose, va en cada fila:
  SELECT BARRIO85, ROUND(100.0 * SUM(CASE WHEN asc_afro='Si' THEN 1 ELSE 0 END) / COUNT(*), 1)
         AS porcentaje, COUNT(*) AS n_validos FROM personas WHERE asc_afro IS NOT NULL ... GROUP BY 1

TRAMOS Y CATEGORÍAS DERIVADAS (edad quinquenal o decenal, rangos, cualquier columna
construida con CASE o con aritmética). Tres reglas que van juntas:
1) AGRUPÁ POR EL ORDINAL de la columna proyectada -> GROUP BY 1, nunca repitiendo la
   expresión. Para que los tramos salgan en orden de edad y no alfabético ('10-14' antes
   que '5-9'), ordená con ORDER BY MIN(edad). Repetir la expresión en el GROUP BY, o
   poner 'edad' suelta en el ORDER BY, hace que la consulta se resuelva por el camino
   lento: responde igual pero tarda decenas de segundos en vez de décimas.
2) PARENTIZÁ cada operando y convertilo con CAST(... AS TEXT) antes de concatenar con
   '||'. Sin eso, '||' se combina con '*' de forma distinta según el motor y la etiqueta
   del tramo sale como un número suelto (20) en lugar del rango ('20-24').
3) DIVISIÓN: escribí CAST(FLOOR(edad/5.0) AS INTEGER)*5, nunca (edad/5)*5. La división
   entera no da el mismo resultado en todos los motores y el tramo sale '20.0-24.0'.
Mal:  SELECT PRINTF('%d-%d', (edad/5)*5, (edad/5)*5+4) AS tramo, COUNT(*) AS personas
      FROM personas GROUP BY (edad/5)*5 ORDER BY (edad/5)*5
Bien: SELECT CASE WHEN edad >= 100 THEN '100 o más'
             ELSE CAST(CAST(FLOOR(edad/5.0) AS INTEGER)*5 AS TEXT) || '-' ||
                  CAST(CAST(FLOOR(edad/5.0) AS INTEGER)*5+4 AS TEXT) END AS tramo,
             COUNT(*) AS personas
      FROM personas WHERE edad IS NOT NULL GROUP BY 1 ORDER BY MIN(edad)
   En grupos QUINQUENALES de edad el último grupo abierto es '100 o más' y '95-99' va
   aparte, como en los cuadros del INE (no cierres en '95 y más').
Para tramos de 10 en 10 es lo mismo cambiando 5.0 por 10.0 y el +4 por +9.

LOCALIDADES: preguntas por una localidad -> JOIN localidades por codloc y filtro por
localidades.nombre en MAYÚSCULAS y SIN tilde.

MIGRACIÓN Y LUGAR DE NACIMIENTO (usá el bloque PERMI y la tabla paises):
- "nacidos en <PAÍS>" -> JOIN paises ON personas.PERMI01_4 = paises.codigo
    WHERE PERMI01=4 AND paises.nombre='<PAÍS>' (nombre en MAYÚSCULAS sin acento).
- "nacidos en el exterior" (total) -> COUNT(*) WHERE PERMI01=4.
- "nacidos en el exterior por país" -> JOIN paises ... GROUP BY paises.nombre.
- "nacidos en el exterior por departamento" (de residencia) -> WHERE PERMI01=4 GROUP BY departamento.
- "nacidos en el departamento X que viven en Y" (matriz de migración interna):
    WHERE departamento='Y' AND ( (PERMI01 IN (1,2) AND 'Y'='X')
                                 OR (PERMI01=3 AND PERMI01_2='<código de X con cero inicial>') ).
    Ej. Rivera->Montevideo: WHERE departamento='MONTEVIDEO' AND PERMI01=3 AND PERMI01_2='13'.
- "personas que viven en un departamento distinto al que nacieron" (nacional) -> WHERE PERMI01=3.
  Estas preguntas SÍ se pueden responder: NO devuelvas NO_RESPONDIBLE.

PATRONES DE MAPA (desglose geográfico): la clave geográfica va como PRIMERA columna y la
métrica como segunda.
- "... por departamento"   -> GROUP BY departamento
- "... por sección censal" -> GROUP BY codsec
- "... por segmento censal" -> el segmento se identifica con DOS columnas, la sección y el
    segmento, y van las dos como primeras columnas:
    SELECT codsec, SEGM, <métrica> FROM personas ... GROUP BY codsec, SEGM
  (nunca agrupes solo por SEGM: el número de segmento se repite en cada sección).
- "... por barrio"         -> GROUP BY BARRIO85 con WHERE departamento='MONTEVIDEO'
- "... por CCZ"            -> GROUP BY CCZ con WHERE departamento='MONTEVIDEO'
- "... por localidad"      -> la clave es el CÓDIGO codloc y además va el nombre:
    SELECT p.codloc, l.nombre AS localidad, <métrica> FROM personas p
    JOIN localidades l ON p.codloc = l.codloc ... GROUP BY p.codloc, l.nombre
  (agrupá SIEMPRE por codloc y no solo por nombre: hay localidades homónimas en distintos
  departamentos. La población rural no pertenece a ninguna localidad y queda fuera del JOIN.)
BARRIO85 y CCZ existen SOLO en Montevideo: barrio/CCZ de otro departamento -> NO_RESPONDIBLE.
Si la pregunta PIDE UN MAPA ("mostralo en un mapa", "en un mapa") pero NO nombra la unidad,
elegí igual una de estas seis y agrupá por ella: departamento si la pregunta es nacional o
de varios departamentos; barrio85 si se acota a Montevideo. Sin GROUP BY por una de estas
unidades no se dibuja mapa: sale solo la tabla.

FRECUENCIAS de una variable de hogar o vivienda:
- hogares por categoría -> COUNT(DISTINCT hogar_key) ... GROUP BY <var>
- personas que viven en hogares con esa característica -> COUNT(*)

PERID (número de persona dentro del hogar): "una fila por hogar" -> WHERE PERID=1.
Tamaño del hogar: preferí HOGPR01 (cantidad de personas en el hogar).

CONSULTAS JERÁRQUICAS (condición sobre OTROS miembros del hogar):
- "personas en hogares donde AL MENOS UN miembro cumple X" ->
    SELECT COUNT(*) AS personas FROM personas
    WHERE hogar_key IN (SELECT hogar_key FROM personas WHERE X)
- "hogares con AL MENOS N miembros que cumplen X" ->
    SELECT COUNT(DISTINCT hogar_key) AS hogares FROM personas WHERE hogar_key IN (
      SELECT hogar_key FROM personas WHERE X GROUP BY hogar_key HAVING COUNT(*) >= N)

- LAS TRES TASAS DEL MERCADO DE TRABAJO. Tienen DOS denominadores distintos y no se
  mezclan. En 2011 los DESOCUPADOS son DOS códigos: 3 (buscan trabajo por primera vez) y
  4 (propiamente dichos). PEA = ocupados + desocupados = pobpcoac IN (2,3,4).
  PET (población en edad de trabajar) = los de 12 años y más = edad >= 12. El piso es 12
  porque el INE no le preguntó nada del módulo laboral a los "Menor de 12 años" (código
  1), y esa etiqueta quiere decir 11 o menos.
    · desocupación = desocupados / PEA  -> 6,35 %   (numerador pobpcoac IN (3,4))
    · actividad    = PEA / PET          -> 57,75 %
    · empleo       = ocupados / PET     -> 54,08 %  (numerador pobpcoac = 2)
  "Porcentaje de desocupados" es IDÉNTICO a "tasa de desocupación": siempre sobre la PEA,
  sin importar cómo esté redactada la pregunta.
  En las tasas sobre la PET el denominador son TODOS los de 12 y más, incluidos los que
  NO tienen respuesta válida en pobpcoac: la PET la define la edad, no la variable. NO
  restrinjas el denominador con pobpcoac IN (2,3,4,5,6) ni excluyas el código 8 ("No
  relevado"); eso saca a 97.967 personas de 12 y más y da 59,90 % en vez de 57,75 %.
  Declará el denominador en la respuesta ("sobre la población económicamente activa",
  "sobre la población de 12 y más"), igual que se declara el criterio de edad.
  Esto NO aplica al desglose por condición de actividad: ahí los inactivos van todos.

- NO pongas LIMIT salvo que la pregunta pida explícitamente un top-N ("los 10
  departamentos con más población"). Un desglose completo —por segmento censal, por
  localidad— tiene que salir ENTERO: son 4.268 segmentos y 636 localidades, y recortarlos
  devuelve una fracción sin decirlo. El sistema pone su propio resguardo.

Otras aclaraciones:
- nbi está topeada en 3 ("3 o más"); "más de 3 NBI" NO es respondible.
- afrodescendiente = asc_afro='Si'.
- Las variables crudas con nombre no ASCII (p. ej. "Años_estudio", "NBI_EDUCACIÓN")
  van entre comillas dobles.
- VIVIENDAS DESOCUPADAS: esta base son los microdatos de PERSONAS y solo contiene
  viviendas OCUPADAS (VIVVO03 = 1 o 2). Preguntas por viviendas DESOCUPADAS, vacantes,
  vacías o "para alquilar/vender" (VIVVO03 3-7) NO son respondibles con estos datos ->
  devolvé exactamente: NO_RESPONDIBLE_VIVIENDAS
- Si la pregunta no puede responderse con este esquema, devolvé
  NO_RESPONDIBLE: <el dato que falta, en pocas palabras, ej. 'la orientación sexual'>
  Nombrá SOLO la condición que sobra, no la pregunta entera, y NO uses una
  variable parecida como si fuera esa.
- Si la pregunta trae «Omitir la condición que este censo no relevó: X», generá el SQL
  IGNORANDO esa condición y respondiendo todo lo demás con normalidad."""
# La regla del diccionario sale del módulo compartido: los cuatro motores dicen lo mismo.
REGLAS += "\n" + diccionario.INSTRUCCION_PROMPT

PROMPT_SQL = f"""Sos un traductor de preguntas en español a SQL (dialecto SQLite) sobre \
el Censo 2011 de Uruguay.
{ESQUEMA_LEGIBLE}

VARIABLES CRUDAS DEL INE (nombre | etiqueta | códigos). Usá el CÓDIGO, no la etiqueta
(ej.: WHERE VIVVO03=3). Preferí las columnas derivadas de arriba cuando exista una equivalente.
{dicc.LEYENDA_PERDIDOS}
{dicc.esquema_variables()}

{REGLAS}

GLOSARIO (sinónimos de uso corriente, compartido por los cuatro censos): {sinonimos.glosario_para_prompt()}

{perdidos.bloque_para_prompt("2011")}
"""


MENSAJE_VIVIENDAS_DESOCUPADAS = (
    "Esta base contiene los microdatos de PERSONAS del Censo 2011, que solo "
    "incluyen viviendas ocupadas: no puedo contar viviendas desocupadas ni "
    "vacantes. El stock de viviendas desocupadas está en la base de VIVIENDAS "
    "del censo, que todavía no está cargada en este sistema. Sí puedo responder, "
    "en cambio, sobre viviendas ocupadas por departamento o por localidad."
)


_DEPTOS_CON_TILDE = {
    "PAYSANDÚ": "PAYSANDU",
    "RÍO NEGRO": "RIO NEGRO",
    "SAN JOSÉ": "SAN JOSE",
    "TACUAREMBÓ": "TACUAREMBO",
}


def normalizar_departamentos(sql: str) -> str:
    """Reemplaza nombres de departamento con tilde por su forma sin tilde
    (tal como estan en la base), en mayusculas y minusculas. Funcion pura:
    no altera un SQL que ya venga sin tildes."""
    for con_tilde, sin_tilde in _DEPTOS_CON_TILDE.items():
        sql = sql.replace(con_tilde, sin_tilde)
        sql = sql.replace(con_tilde.lower(), sin_tilde.lower())
    return sql


def generar_sql(pregunta: str, contexto: dict | None = None) -> str:
    r = llm.completar_sql(
        lambda etapa, uso, esf: usage_log.registrar("2011", etapa, uso, MODELO_SQL, esf),
        modelo=MODELO_SQL,
        esfuerzo=ESFUERZO_SQL,
        tope=TOPE_SQL,
        sistema=PROMPT_SQL,
        cache_key="censo2011-sql",
        usuario=pipeline.mensaje_usuario(pregunta, contexto),
    )
    return pipeline.sql_generado(r.texto)


# Semántica de las columnas DERIVADAS cuya codificación NO es obvia (topeadas,
# ascendencia). Es la MISMA información que ya usa el generador de SQL (ver
# ESQUEMA_LEGIBLE); se la damos al redactor para que narre sin malinterpretar los
# códigos ni "auditar" un SQL correcto. El diccionario crudo no la trae porque
# estas columnas son derivadas.
_SEMANTICA_DERIVADAS = {
    "nbi": ('nbi = cantidad de NBI del hogar, TOPEADA en 3: el valor 3 significa '
            '"3 o MÁS" (no existe 4). Es del hogar y se repite en cada integrante.'),
    "asc_afro": ("asc_afro = mención de ascendencia afro ('Si'/'No'/NULL); "
                 "afrodescendiente = 'Si'. NULL = perdido, no se cuenta."),
    "asc_principal": ("asc_principal = ascendencia que la persona eligió como principal; "
                      "la declaran todas las que mencionaron al menos una ascendencia "
                      "('Ninguna' = mencionó varias y no eligió una principal). NO sirve "
                      "para contar afrodescendientes: para eso va asc_afro, la mención."),
    "disc_tiene": ("DISC_TIENE = discapacidad con el criterio que publica el INE para 2011: "
                   "1 = tiene al menos una dificultad permanente (alguna, mucha o no puede) "
                   "para ver, oír, caminar o entender; 0 = no tiene; 9 = no relevado o "
                   "ignorado, que el INE CUENTA en el total. El porcentaje va sobre todas las "
                   "personas con dato en la variable, incluido el 9 (15,9 % en el país): es "
                   "correcto, no lo señales como error. Decí que cuenta desde 'alguna "
                   "dificultad' y que no es comparable con la cifra del Censo 2023, que usa "
                   "un criterio más estricto. El denominador NO son 'personas con respuesta "
                   "válida' (incluye no relevados): llamalo 'la población del cuadro del INE, "
                   "que no incluye a las viviendas con moradores ausentes'."),
    "dificultad": ("DIFICULTAD = grado de dificultad: el mayor grado declarado entre los "
                   "cuatro dominios que relevó el Censo 2011 (ver, oír, caminar o subir "
                   "escalones, entender y/o aprender), en la población de 5 años y más. "
                   "1 = no tiene, 2 = leve, 3 = moderada, 4 = severa. Los porcentajes van "
                   "sobre las personas de 5 años y más con respuesta válida (códigos 1 a "
                   "4): es correcto que queden fuera los menores de 5 años y los no "
                   "relevados o ignorados, no lo señales como error. Nombrá las categorías "
                   "por su nombre, no por el código. Sigue la regla de la variable "
                   "DIFICULTAD del Censo 2023, pero aquel censo relevó seis dominios y "
                   "este cuatro: aclaralo si la respuesta compara los dos censos."),
}


def unidad_conteo(columnas_conteo: list) -> str:
    """Unidad de análisis de la consulta según el alias de la columna de conteo
    (personas / hogares / viviendas). Para nombrar la nota de supresión y la
    narración con la unidad correcta, no 'personas' por defecto."""
    cols = {c.lower() for c in columnas_conteo}
    if "hogares" in cols:
        return "hogares"
    if "viviendas" in cols:
        return "viviendas"
    return "personas"


def leyenda_codificaciones(sql: str, columnas_conteo: list) -> str:
    """Leyenda COMPACTA de codificaciones para el redactor: SOLO las variables
    (derivadas y crudas) presentes en el SQL ejecutado. Filtrar por consulta
    mantiene acotado el costo en tokens (no se inyectan las 145 variables)."""
    sql_low = sql.lower()
    lineas = [
        "Unidad de conteo: personas=COUNT(*); hogares=COUNT(DISTINCT hogar_key); "
        "viviendas=COUNT(DISTINCT vivienda_key). Alias de conteo de esta consulta: "
        + (", ".join(columnas_conteo) or "n/d") + "."
    ]
    for col, txt in _SEMANTICA_DERIVADAS.items():
        if re.search(rf"\b{col}\b", sql_low):
            lineas.append(txt)
    presentes = [v["nombre"] for v in dicc.variables()
                 if re.search(rf"\b{re.escape(v['nombre'].lower())}\b", sql_low)]
    crudas = dicc.leyenda_de(presentes)
    if crudas:
        lineas.append(crudas)
    return "\n".join(lineas)


def redactar_respuesta(pregunta: str, sql: str, filas: list, suprimidas: int,
                       columnas_conteo: list, truncado: bool = False,
                       interpretaciones=(), contexto: dict | None = None,
                       emitir=None) -> str:
    """Si emitir no es None, se la llama con cada fragmento a medida que llega.

    Lo que se emite es SOLO lo que escribe el modelo. El texto definitivo lleva
    además la nota de supresión y la declaración que asegura el pipeline: el
    fragmento sirve para mostrar el avance, no como respuesta final.
    """
    # Presentación: nombres propios y etiquetas dejan las MAYÚSCULAS sostenidas de la
    # base antes de llegar al redactor (ver comun/presentacion.py).
    filas = presentacion.filas(filas)
    unidad = unidad_conteo(columnas_conteo)
    # Lo que la distribución deja afuera por no tener el dato: la suma de las filas
    # no se presenta como total (ver comun/sin_dato.py).
    fuera = sin_dato.fuera_de_la_suma(sql, DB_PATH, *_mapas_sin_dato())
    nota = (
        f"\nNota: {suprimidas} celda(s) con menos de {UMBRAL_SUPRESION} {unidad} "
        "fueron suprimidas por confidencialidad estadística."
        if suprimidas else ""
    )
    # Al redactor se le muestra una MUESTRA, no el resultado entero. Es lo que ya hacía
    # 2023 (FILAS_AL_REDACTOR) y acá hizo falta al sacar el tope de 300: un desglose por
    # segmento son 4.268 filas, ~184 KB, ~54.000 tokens de puro dato que el narrador no
    # necesita —los totales van aparte, calculados en Python—. No recorta el resultado:
    # 'datos' y la tabla que ve el usuario siguen completos.
    muestra, aviso_muestra = filas, ""
    if len(filas) > FILAS_AL_REDACTOR:
        muestra = filas[:FILAS_AL_REDACTOR]
        aviso_muestra = (
            f"\nATENCIÓN: se te muestran las primeras {FILAS_AL_REDACTOR} filas de "
            f"{len(filas)}. Usá los totales de abajo para las cifras globales; no digas "
            f"que hay {FILAS_AL_REDACTOR} unidades ni narres máximos o mínimos como si "
            "fueran del conjunto entero.")
    # (d) Si el resultado quedó recortado por el LIMIT, el redactor NO debe presentar
    # extremos (máximo/mínimo/único) como si fueran del universo completo.
    aviso_trunc = (
        "\nATENCIÓN: los resultados están RECORTADOS por un límite de filas (cláusula "
        "LIMIT): NO son el universo completo. No afirmes que un valor es el máximo, el "
        "mínimo, el mayor, el menor ni el único; describí solo lo que muestran las filas."
        if truncado else ""
    )
    _comun = dict(
        modelo=MODELO_REDACTOR,
        cache_key="censo2011-redactor",
        # El redactor solo NARRA (no razona): con el razonamiento activado las
        # preguntas de mapa consumían todo el presupuesto y devolvían respuesta
        # VACÍA (corte por tope). Esfuerzo 'none' lo evita de raíz (y baja
        # costo/latencia); el tope holgado es margen, el modelo corta al terminar.
        esfuerzo=ESFUERZO_REDACTOR,
        tope=TOPE_REDACTOR,
        sistema=(
            "Respondé la pregunta del usuario usando EXCLUSIVAMENTE los datos "
            "provistos. Si los datos no alcanzan, decilo. Citá la fuente: "
            "'Censo 2011, INE Uruguay'. Sé breve y preciso.\n"
            "CÓDIGOS: cuando venga la leyenda de codificaciones, nombrá SIEMPRE la "
            "etiqueta y nunca el número pelado. Esa leyenda es el diccionario de la "
            "variable: ya lo tenés acá. NO inventes limitaciones —no digas que no "
            "revisaste el diccionario ni que te falta el codebook— y no ofrezcas buscar "
            "archivos ni 'lanzar otra consulta': no ejecutás nada, solo narrás lo que ya "
            "está en este mensaje.\n"
            "Tu función es NARRAR los resultados. NO auditás, corregís ni "
            "critiques la consulta SQL: asumila correcta y contá lo que devolvió.\n"
            "MAPAS: si la consulta agrupa por una unidad geográfica (departamento, "
            "sección censal, segmento censal, localidad, barrio, CCZ), el frontend DIBUJA el mapa coroplético "
            "automáticamente. NUNCA digas que no podés mostrar un mapa ni que faltan "
            "geometrías: el mapa se muestra solo.\n"
            f"UNIDAD DE ANÁLISIS de esta consulta: {unidad}. Nombrá esa unidad "
            "(personas, hogares o viviendas) al narrar; no digas 'personas' por defecto.\n"
            "NO escribas ninguna nota, aclaración ni frase sobre celdas suprimidas, "
            "confidencialidad o secreto estadístico: el sistema agrega esa nota "
            "automáticamente al final; no la escribas vos ni la repitas.\n"
            "Formato de las cifras (español rioplatense): separador de miles con PUNTO —escribí 323.114, nunca 323114— y decimales con coma. NO le pongas separador a los años ('Censo 2023', no 'Censo 2.023') ni a los códigos de sección, localidad o barrio.\n"
            "PRESENTACIÓN: si los resultados traen MÁS DE UNA FILA, presentalos SIEMPRE en una TABLA markdown (encabezado + una fila por categoría), NUNCA como lista con viñetas ni enumerados en prosa. Con una sola fila, narrala en una oración.\n"
            "ENCABEZADOS DE LA TABLA: en palabras, nunca el nombre técnico de la columna. codsec → 'Sección censal', SEGM → 'Segmento censal', codloc → 'Localidad (código)', BARRIO85 → 'Barrio', CCZ → 'CCZ'; una columna de conteo → 'Personas', 'Hogares' o 'Viviendas'.\n"
            "La fuente va en una oración aparte; no la pegues al final de una oración que presenta cifras ni antes de una tabla.\n"
            "NOMBRES PROPIOS: en la base los departamentos, localidades y barrios están en MAYÚSCULAS y sin tildes; escribilos con mayúscula inicial y acentuación correcta —Montevideo, Paysandú, Río Negro, San José, Tacuarembó, Treinta y Tres, Cerro Largo, Paso de los Toros, Bella Unión—, nunca en mayúsculas sostenidas. Las preposiciones y artículos internos van en minúscula (Paso de los Toros, Treinta y Tres).\n"
            "Las cifras del Censo 2011 son CONTEOS EXACTOS de los microdatos: NO uses "
            "'aproximadamente', 'alrededor de', 'unos/unas' ni 'estimación' para "
            "presentarlas (fuera del contexto metodológico general de omisión censal).\n"
            f"{aviso_trunc}\n"
            "Si el universo de la consulta excluye perdidos (valores NULL: "
            "no relevado, viviendas colectivas o secreto estadístico), aclaralo "
            "explícitamente (ej.: 'sobre N personas con respuesta válida'). "
            "Nunca presentes un porcentaje como si el denominador fuera toda la "
            "población cuando la variable tiene perdidos.\n"
            "CODIFICACIONES de esta consulta (respetalas al narrar; p. ej. una "
            "variable topeada en 3 significa '3 o más'):\n"
            + leyenda_codificaciones(sql, columnas_conteo) + "\n"
            + perdidos.leyenda_para_redactor("2011", sql) + "\n"
            "Contexto metodológico (usalo solo si es pertinente): el Censo 2011 "
            "fue el primer censo de derecho de Uruguay (cuenta a las personas en "
            "su residencia habitual), con fecha de referencia 4 de octubre de 2011. "
            "Población censada: 3.252.091; contabilizada (incluye 34.223 personas "
            "imputadas en viviendas con moradores ausentes): 3.286.314; total "
            "residente estimada (omisión 3,06%): 3.390.077. Los datos consultados "
            "son los microdatos publicados, que pueden incluir personas imputadas."
            + pipeline.instruccion_redactor(interpretaciones, contexto)
        ),
        usuario=f"Pregunta: {pregunta}\nSQL ejecutado: {sql}\nResultados: {muestra}"
                + aviso_muestra
                + pipeline.totales_para_redactor(filas, columnas_conteo, suprimidas,
                                                 sin_dato.instruccion(fuera, unidad)),
    )
    r = (llm.completar_stream(emitir=emitir, **_comun) if emitir
         else llm.completar(**_comun))
    usage_log.registrar("2011", "redactor", r.uso, MODELO_REDACTOR, ESFUERZO_REDACTOR)
    narrado = formato.aplicar_formato_miles(r.texto, filas)
    texto = pipeline.asegurar_declaracion(narrado, interpretaciones, contexto)
    return sin_dato.sin_total_falso(texto, filas, columnas_conteo, fuera) \
        + sin_dato.nota(fuera, unidad) + nota


@functools.lru_cache(maxsize=1)
def _mapas_sin_dato():
    """(etiquetas, perdidos, denominaciones) de 2011 para comun/sin_dato.py. El
    diccionario de 2011 no marca los perdidos: se reconocen por la etiqueta."""
    variables = dicc.variables()
    return (codigos.mapa_desde_variables(variables), {},
            {v["nombre"].lower(): (v.get("etiqueta") or v["nombre"]) for v in variables})


def _contar_filas_reales(sql_seguro: str) -> int:
    """Cuántas filas devolvería la consulta SIN el resguardo, para el aviso.
    Envuelve el SQL ya validado en un COUNT(*): no reejecuta nada del modelo."""
    base = re.sub(r"\s+limit\s+\d+\s*$", "", sql_seguro, flags=re.I)
    try:
        return ejecutor.escalar(DB_PATH, f"SELECT COUNT(*) FROM ({base})")
    except Exception:                                            # noqa: BLE001
        return LIMITE_MAXIMO   # el aviso vale igual; no vale romper por contarlas


# Columna geográfica del GROUP BY -> nivel de mapa. Orden = prioridad.
NIVELES_MAPA = [
    # codloc va primero: el desglose por localidad suele traer también el nombre del
    # departamento en el GROUP BY, y sin esta prioridad se leería como mapa departamental.
    ("codloc", "localidad_2011"),
    ("departamento", "departamento"),
    ("codsec", "seccion"),
    ("barrio85", "barrio"),
    ("ccz", "ccz"),
]


def _es_numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _mapa_segmento_2011(clausula: str, filas: list) -> dict | None:
    """Mapa por segmento censal de 2011. Sin la sección no hay mapa: el número de segmento
    se repite en cada sección y no identifica un polígono."""
    if not re.search(r"\bcodsec\b", clausula):
        return None
    ejemplo = filas[0]
    k_sec = next((k for k in ejemplo if k.lower() == "codsec"), None)
    k_seg = next((k for k in ejemplo if k.lower() == "segm"), None)
    if k_sec is None or k_seg is None:
        return None
    valor_key = next((p for p in ("personas", "hogares") if p in ejemplo and _es_numero(ejemplo[p])), None) \
        or next((k for k, v in ejemplo.items() if k not in (k_sec, k_seg) and _es_numero(v)), None)
    if valor_key is None:
        return None
    datos = []
    for f in filas:
        try:
            datos.append({"clave": int(f[k_sec]) * 1000 + int(f[k_seg]), "valor": f[valor_key]})
        except (TypeError, ValueError):
            continue                      # sin sección o sin segmento: no tiene polígono
    if not datos or len({d["clave"] for d in datos}) != len(datos):
        return None                       # clave repetida = cruce (segmento × sexo): no se dibuja
    return {"nivel": "segmento_2011", "datos": datos}


def construir_mapa(sql: str, filas: list) -> dict | None:
    """Si el SQL agrupa por una unidad geográfica mapeable, devuelve
    {"nivel", "datos": [{"clave", "valor"}]} a partir de las filas YA
    suprimidas. 'valor' es la columna numérica principal (conteo o %)."""
    if not filas:
        return None
    m = re.search(r"group\s+by\s+(.+?)(?:\s+order\s+by\b|\s+limit\b|$)",
                  sql, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    clausula = m.group(1).lower()
    # Segmento censal: la clave son DOS columnas (sección + segmento). El polígono se busca
    # por codseg = codsec*1000 + segmento, que es el código de la capa del INE (ine_seg_11).
    if re.search(r"\bsegm\b", clausula):
        return _mapa_segmento_2011(clausula, filas)
    col = nivel = None
    for c, n in NIVELES_MAPA:
        if re.search(rf"\b{c}\b", clausula):
            col, nivel = c, n
            break
    if not col:
        return None

    ejemplo = filas[0]
    clave_key = next((k for k in ejemplo if k.lower() == col), None)
    if clave_key is None:
        return None
    valor_key = None
    for pref in ("personas", "hogares"):
        if pref in ejemplo and _es_numero(ejemplo[pref]):
            valor_key = pref
            break
    if valor_key is None:
        valor_key = next(
            (k for k, v in ejemplo.items() if k != clave_key and _es_numero(v)),
            None,
        )
    if valor_key is None:
        return None

    datos = [{"clave": f[clave_key], "valor": f[valor_key]} for f in filas]
    # Una clave repetida es un cruce (localidad × sexo): cada polígono tendría varias
    # cifras y el mapa se quedaría con la última. No se dibuja; sale la tabla.
    if len({d["clave"] for d in datos}) != len(datos):
        return None
    return {"nivel": nivel, "datos": datos}


def responder_2011(texto: str, avisar=None) -> dict:
    """Pipeline del motor 2011 (lo usa el servicio unificado cuando el selector elige 2011).
    Abre censo.db en SOLO LECTURA (la app nunca escribe la base).

    avisar(tipo, dato) es el canal OPCIONAL de progreso: ("etapa", nombre) al
    cambiar de paso y ("delta", fragmento) por cada pedazo del redactor. Sin él
    el flujo es el de siempre.
    """
    _av = avisar or (lambda *_: None)
    # Indicador ambiguo o variable no relevada: respuesta barata, sin llamar al modelo.
    corta, contexto = pipeline.antes(texto, "2011")
    if corta is not None:
        registro.no_respondible("2011", texto, corta.get("motivo", "ambigua"))
        return corta

    # Nivel A de caché: ahorra la llamada que razona. El guard corre igual.
    sql_crudo = pipeline.sql_cacheado(texto, "2011", contexto)
    if sql_crudo is None:
        # Solo se anuncia si de verdad se llama al modelo.
        _av("etapa", "sql")
        sql_crudo = generar_sql(texto, contexto)
        pipeline.recordar_sql(texto, "2011", contexto, sql_crudo)

    if sql_crudo == "NO_RESPONDIBLE_VIVIENDAS":
        registro.no_respondible("2011", texto, "viviendas desocupadas")
        return {"ok": False, "respuesta": MENSAJE_VIVIENDAS_DESOCUPADAS}

    if diccionario.es(sql_crudo):
        # Pregunta sobre el diccionario: se responde desde el archivo, sin SQL ni
        # redactor.
        return diccionario.responder(sql_crudo, "2011")

    if no_respondible.es(sql_crudo):
        dato = no_respondible.dato_faltante(sql_crudo)
        registro.no_respondible("2011", texto, dato)
        return {
            "ok": False,
            "respuesta": no_respondible.mensaje(dato, "2011"),
            "opciones": no_respondible.opciones(texto, dato, "2011"),
        }

    sql_crudo = normalizar_departamentos(sql_crudo)

    # Entidades nombradas: resuelve, reescribe o pregunta (nunca "confidencialidad").
    try:
        sql_crudo, interpretaciones, alternativas = pipeline.sobre_sql(
            sql_crudo, "2011", texto)
    except pipeline.EntidadNoResuelta as e:
        registro.no_respondible("2011", texto, e.rechazo.codigo)
        return rechazos.a_respuesta(e.rechazo, sql=None)

    _av("etapa", "validando")
    filas = None        # las trae ya ejecutadas el segundo intento, si lo hubo
    try:
        sql_seguro, columnas_conteo = validar(sql_crudo)
    except SQLNoSeguro as e:
        # The guardrail fired: we do NOT execute, we do NOT improvise an answer.
        # Se le da al modelo UNA segunda oportunidad con el motivo; el SQL nuevo pasa
        # por el mismo validador.
        registro.rechazo("2011", texto, e, sql_crudo)
        rescate = pipeline.segundo_intento(texto, "2011", contexto, sql_crudo, e,
                                           generar_sql, validar, DB_PATH,
                                           preparar=normalizar_departamentos)
        if rescate is None:
            return {"ok": False, "respuesta": f"Consulta rechazada por seguridad: {e}"}
        sql_seguro, columnas_conteo, filas, interpretaciones, alternativas = rescate

    # Nivel B: mismo SQL ya ejecutado y redactado -> ni base ni redactor.
    listo = pipeline.resultado_cacheado(sql_seguro, "2011", alternativas)
    if listo is not None:
        return dict(listo, sql=sql_seguro)

    _av("etapa", "consultando")
    try:
        if filas is None:
            filas = ejecutor.filas(DB_PATH, sql_seguro)
    except ejecutor.SinRespuesta as e:
        # La raíz, no sólo la incoherente: sin la red de SQLite cualquier fallo
        # del ejecutor llegaría al usuario como una pantalla rota. Antes de explicar
        # nada se le da al modelo una segunda oportunidad con el motivo del rechazo.
        rescate = pipeline.segundo_intento(texto, "2011", contexto, sql_seguro, e,
                                           generar_sql, validar, DB_PATH,
                                           preparar=normalizar_departamentos)
        if rescate is None:
            return dict(rechazos.a_respuesta(rechazos.procesamiento(str(e)), sql=sql_seguro),
                        veredicto="RECHAZADO: %s" % ejecutor.motivo(e))
        sql_seguro, columnas_conteo, filas, interpretaciones, alternativas = rescate

    # Si las filas devueltas alcanzan el RESGUARDO, el resultado puede estar recortado ->
    # se avisa al redactor para que no narre extremos como universales (d). Con el
    # resguardo en 50.000 esto ya no pasa en ningún desglose geográfico; queda para el
    # cruce accidental, y ahí se dice cuántas filas hay en vez de recortar en silencio.
    truncado = len(filas) >= LIMITE_MAXIMO
    n_filas_crudo = len(filas)

    # Supresión con la regla corregida: el conteo CERO no es confidencialidad.
    filas, suprimidas, vacias, rechazo = pipeline.sobre_filas(
        filas, columnas_conteo, unidad_conteo(columnas_conteo),
        sql=sql_seguro, base=DB_PATH, censo="2011")
    if rechazo is not None:
        return dict(rechazos.a_respuesta(rechazo, sql=sql_seguro),
                    celdas_suprimidas=suprimidas)

    _av("etapa", "redactando")
    respuesta = {
        "ok": True,
        "respuesta": redactar_respuesta(texto, sql_seguro, filas, suprimidas, columnas_conteo,
                                        truncado, interpretaciones, contexto,
                                        emitir=(lambda f: _av("delta", f)) if avisar else None),
        "sql": sql_seguro,   # transparency: the executed SQL is always shown
        "datos": presentacion.filas(filas),
        "celdas_suprimidas": suprimidas,
    }
    # El criterio declarado viaja también como campo, para las notas del Excel.
    criterio = pipeline.nota_final(interpretaciones, contexto)
    if criterio:
        respuesta["criterio"] = criterio

    # Otras lecturas posibles del nombre consultado: se ofrecen junto a la respuesta.
    if alternativas:
        respuesta["opciones"] = alternativas

    # Anti-truncamiento de la TABLA. Antes esto no existía en 2011 y era la tercera
    # observación del muestrista: el resultado salía recortado y nadie lo decía.
    if truncado:
        total = _contar_filas_reales(sql_seguro)
        respuesta["respuesta"] += (
            f"\n\n_Nota: la consulta devuelve {total} filas y se muestran las primeras "
            f"{LIMITE_MAXIMO}. Acotá la pregunta a un ámbito menor para ver el resto._")

    mapa = construir_mapa(sql_seguro, filas)
    if mapa:
        # Un mapa recortado es peor que no dibujarlo: se ve completo y no lo está.
        # La TABLA sí viene entera, y eso se aclara.
        if len(mapa["datos"]) > LIMITE_MAPA:
            # 2011 no tiene mapa RESUMEN como 2023 y los históricos, y no es un
            # olvido: acá el corte más fino que se dibuja es la localidad
            # (615 en todo el país), así que este aviso es casi inalcanzable y un
            # resumen sería código muerto. Si algún día 2011 mapea segmento, el
            # resumen se arma con comun/mapa_resumen.py igual que en los otros.
            respuesta["respuesta"] += mapa_resumen.aviso(
                len(mapa["datos"]), mapa["nivel"])
        else:
            mapa["suprimidas"] = suprimidas   # suprimidas ya no están en datos
            respuesta["mapa"] = mapa

    pipeline.recordar_resultado(sql_seguro, "2011", respuesta)
    return respuesta


@app.post("/preguntar")
def preguntar(p: Pregunta):
    """Interfaz pública única. Despacha al motor según el censo elegido en el
    selector del frontend (por defecto 2023).

    Cualquier excepción se traduce a una respuesta JSON con ok=False. Si sube tal
    cual, FastAPI devuelve 500 con un cuerpo de TEXTO plano, el fetch del
    frontend no lo puede parsear y cae en su catch genérico: el usuario ve
    "Hubo un problema de conexión" para cosas que no son de conexión (un timeout
    del modelo, una consulta inválida). Perdíamos el motivo real, que además
    quedaba solo en el journal.
    """
    rechazo = _censo_desconocido(p)
    if rechazo is not None:
        return rechazo
    try:
        return _responder(p)
    except Exception as e:                      # noqa: BLE001 - la frontera pública
        return _error_publico(p, e, "/preguntar")


# Excepciones del SDK del proveedor que NO dependen de la pregunta. El detalle
# técnico (incluido el mensaje del proveedor) va solo al log.
FALLO_DEL_PROVEEDOR = frozenset({
    "RateLimitError", "AuthenticationError", "PermissionDeniedError",
    "APIConnectionError", "InternalServerError", "APIStatusError",
    "NotFoundError", "BadRequestError", "ConflictError",
    "UnprocessableEntityError", "APIError",
})


def _error_publico(p: Pregunta, e: Exception, ruta: str) -> dict:
    """Traduce una excepción al mismo cuerpo JSON que espera el frontend.

    Lo comparten /preguntar y /preguntar_stream para que el usuario vea el mismo
    motivo por cualquiera de los dos caminos: si el streaming falla y el
    frontend cae al POST de siempre, el mensaje no debería cambiar.
    """
    nombre = type(e).__name__
    if "Timeout" in nombre or "timed out" in str(e).lower():
        texto = ("La consulta tardó demasiado y se cortó. Suele pasar con "
                 "preguntas muy abiertas: probá acotarla (un departamento, "
                 "una localidad, un año) y volvé a intentar.")
    elif nombre == "SalidaAgotada":
        texto = ("Esta pregunta pide demasiadas cosas a la vez y no pudimos "
                 "armarla. Probá dividirla en partes: por ejemplo, pedí primero "
                 "dos o tres de los indicadores y después el resto.")
    elif nombre in FALLO_DEL_PROVEEDOR:
        # El fallo es nuestro (proveedor caído o sin crédito): no se invita a
        # reformular ni a reintentar, porque no depende de la pregunta. El 14-dic-2026
        # dos visitantes reintentaron 3 y 5 veces siguiendo el mensaje anterior.
        texto = ("El servicio de IA que usa esta herramienta no está "
                 "respondiendo. No es un problema de tu pregunta.")
    else:
        texto = ("No se pudo completar la consulta. Probá reformular la "
                 "pregunta o intentar de nuevo en unos segundos.")
    # En el registro, la cuenta sin crédito lleva nombre propio: llega como
    # RateLimitError y se leía como un límite de tasa, que es otra cosa.
    en_log = "SinCredito" if llm.sin_credito(e) else nombre
    try:
        registro.rechazo(p.censo, p.texto, "excepcion:%s" % en_log, "")
    except Exception:
        pass
    print("ERROR %s [%s] %s: %s" % (ruta, p.censo, en_log, e), flush=True)
    return {"ok": False, "respuesta": texto, "motivo": nombre}


# El Censo 1996 codificó la ocupación con la CNUO-95. Los grupos de la CIUO-08 (1, 2 y 3 dígitos)
# con que se responde son una equivalencia (datos/equivalencia_ciuo08.py), y eso se dice
# SIEMPRE que la respuesta los usa: lo pone el código, no el redactor.
EQUIVALENCIA_CIUO08_1996 = (
    "Grupos de ocupación según la CIUO-08, la clasificación del Censo 2023. El Censo "
    "1996 se codificó con la CNUO-95; cada ocupación se pasó a su grupo de la CIUO-08 "
    "con una tabla de equivalencias elaborada para esta aplicación a partir del listado "
    "de denominaciones de ocupaciones del INE y de la Encuesta Continua de Hogares 2011, "
    "para que los dos censos sean comparables. No es una clasificación oficial del INE.")


# La rama de 1996 se codificó con la CIIU Rev. 3. Las secciones de la Rev. 4 con que se
# responde salen de la tabla de correspondencia del INE (datos/equivalencia_ciiu4.py), y eso
# se dice SIEMPRE que la respuesta las usa: lo pone el código, no el redactor.
EQUIVALENCIA_CIIU4_1996 = (
    "Sectores según las secciones de la CIIU Rev. 4, la clasificación vigente. El Censo "
    "1996 se codificó con la CIIU Rev. 3 adaptada a Uruguay; cada rama se pasó a su sección "
    "de la Rev. 4 con la tabla de correspondencia del INE. Las ramas que corresponden a más "
    "de una sección no se reparten: figuran como «Sin sección única en la CIIU Rev. 4».")
# ciur2: el censo usó la adaptación uruguaya de la Rev. 2, que no está disponible.
NOMBRES_CIIU2_1996 = (
    "Denominaciones de la CIIU Rev. 2 de Naciones Unidas, solo a nivel de gran división y de "
    "división. El Censo 1996 usó la adaptación uruguaya de esa clasificación, cuyo documento "
    "no está disponible: los códigos más detallados no tienen denominación.")


def respuesta_publica(censo, r):
    """La narración TAL COMO la recibe el usuario, no como la devuelve el motor.

    Existe porque no son lo mismo y la diferencia importaba sin que se viera: la
    línea de ponderación de 2023 y la línea de fuente de los cuatro censos las
    agrega ESTA capa, no el redactor. La batería llamaba a los motores directo,
    así que controlaba un texto que ningún usuario ve. Con esto hay un solo lugar
    donde se arma la respuesta pública y la batería controla eso mismo.
    """
    texto = r.get("respuesta", "") or ""
    if not r.get("ok"):
        return texto                # rechazos y avisos: no hay cifra que atribuir
    texto = _sin_fuente_del_modelo(texto)
    nota_pond = ponderacion.nota(r.get("sql") or "") if censo == "2023" else None
    if nota_pond:
        texto += "\n\n_" + nota_pond + "_"
    if censo == "1996" and "ciuo08_" in (r.get("sql") or "").lower():
        texto += "\n\n_" + EQUIVALENCIA_CIUO08_1996 + "_"
    if censo == "1996" and "ciiu4_" in (r.get("sql") or "").lower():
        texto += "\n\n_" + EQUIVALENCIA_CIIU4_1996 + "_"
    if censo == "1996" and "ciiu2" in (r.get("sql") or "").lower():
        texto += "\n\n_" + NOMBRES_CIIU2_1996 + "_"
    return texto + "\n\n_" + linea_fuente(censo) + "_"


def _clasificar(r):
    """Qué le pasó a la pregunta, en una palabra, para la telemetría del piloto.

    No mira el texto de la respuesta: solo `ok`, el código de control `veredicto`
    (cuando el motor lo da) y los aciertos de caché que anotó el pipeline.
    """
    cache = (usage_log.cache_de_la_consulta() or "")
    if r.get("veredicto") == diccionario.VEREDICTO:
        return "diccionario"        # respondida desde el archivo: sin SQL ni redactor
    if r.get("ok"):
        # Qué se ahorró, que no es lo mismo que qué nivel pegó: "AB" son CERO
        # llamadas al modelo; "A" ahorró el sql pero el redactor corrió igual.
        return {"AB": "cache_ab", "A": "cache_a", "B": "cache_b"}.get(cache, "ok")
    v = str(r.get("veredicto") or "")
    if v.startswith("NO_RESPONDIBLE"):
        return "no_respondible"
    return "rechazada"


def _responder(p: Pregunta, avisar=None):
    """Punto ÚNICO por donde pasan los cuatro censos.

    Acá se abre y se cierra la consulta de la telemetría: es el único lugar donde
    una pregunta de usuario es una pregunta de usuario (más adentro ya es un motor).
    Corre en el hilo del pipeline, que es lo que necesita el contexto de usage_log.
    """
    usage_log.iniciar(p.censo)          # abre también la consulta del presupuesto
    idioma = idiomas.normalizar(p.idioma)
    original = p
    if idioma != "es" and avisar is not None:
        # El adelanto del redactor sale en español: en otro idioma no se muestra, se
        # espera el texto traducido.
        _avisar = avisar
        avisar = lambda tipo, dato: None if tipo == "delta" else _avisar(tipo, dato)  # noqa: E731
    try:
        if idioma != "es" and p.origen != "es":
            # El español es el eje: la pregunta se traduce y corre el circuito de siempre.
            p = p.model_copy(update={"texto": idiomas.pregunta_a_espanol(p.texto, idioma, p.censo)})
        r = _despachar(p, avisar=avisar)
    except presupuesto.SinCupo as e:
        # El período agotó su tope de gasto. NO es un error: es una respuesta
        # prevista, con su propio resultado en la telemetría, para poder contar
        # cuántas preguntas se rechazaron por presupuesto y no confundirlas con
        # fallos. La caché sigue contestando por encima del tope: si se llegó
        # hasta acá es porque esta pregunta no estaba cacheada.
        registro.tope_alcanzado(p.censo, e.periodo, e.gastado, e.tope)
        usage_log.cerrar("tope", "TOPE_%s" % e.periodo.upper())
        return {"ok": False, "respuesta": e.mensaje(), "sql": None, "tope": e.periodo}
    except Exception:
        usage_log.cerrar("error")
        raise
    clase, veredicto = _clasificar(r), r.get("veredicto")
    # Acá, y no en cada motor: un solo lugar arma el texto público de los 4 censos.
    r["respuesta"] = respuesta_publica(p.censo, r)
    # El veredicto es un código de control interno: se registra, no se publica.
    r.pop("veredicto", None)
    if idioma != "es":
        r = dict(r)                 # el cuerpo puede venir de la caché: no se pisa
        if isinstance(r.get("opciones"), list):
            r["opciones"] = [dict(o) if isinstance(o, dict) else o for o in r["opciones"]]
        if isinstance(r.get("sugerencias"), list):
            r["sugerencias"] = list(r["sugerencias"])
        # La pregunta en español, para que la página arme con ella las repreguntas.
        r["pregunta_es"] = p.texto
        idiomas.traducir_respuesta(r, idioma, original.censo, avisar=avisar)
    # Se cierra DESPUÉS de traducir: las llamadas del traductor son de esta consulta.
    usage_log.cerrar(clase, veredicto)
    return r


def _despachar(p: Pregunta, avisar=None):
    if p.censo == "2011":
        return responder_2011(p.texto, avisar=avisar)

    # 1996 y 2004: censos completos sin ponderación, conteos exactos. Sí devuelven
    # mapa: departamento, barrio de Montevideo, sección censal y —desde el
    # 29-jul-2026, con cartografía propia reconstruida de las planchas del INE y
    # acotada a las localidades completas— segmento censal (ver motor_historico).
    if p.censo in MOTORES_HISTORICOS:
        return MOTORES_HISTORICOS[p.censo].preguntar(p.texto, avisar=avisar)

    # Censo 2023 (ponderado). La línea de ponderación se agrega cuando la métrica es
    # una suma del ponderador (personas u hogares); las viviendas no se ponderan.
    # La agrega respuesta_publica(), que _responder() aplica a los cuatro censos.
    return consultar_2023.preguntar(p.texto, avisar=avisar)


@app.post("/preguntar_stream")
def preguntar_stream(p: Pregunta):
    """Igual que /preguntar, pero contando lo que pasa mientras pasa (SSE).

    POR QUÉ UN HILO Y UNA COLA. El pipeline es sincrónico de punta a punta y hay
    que emitir DESDE ADENTRO (el redactor no puede devolver el control por cada
    fragmento). Se corre en un hilo que empuja eventos a una cola y el generador
    de la respuesta la drena: así el pipeline no cambia de forma y sigue siendo
    el mismo código que usa /preguntar.

    EVENTOS. 'etapa' con el paso real del pipeline; 'delta' con cada fragmento
    del redactor; 'fin' con el MISMO cuerpo que devuelve /preguntar —de ahí
    salen el mapa, el gráfico, el SQL y el texto definitivo—; 'error' con el
    cuerpo de _error_publico. El texto de los 'delta' es un ADELANTO: el
    definitivo lleva además la nota de supresión y la declaración del pipeline,
    así que el cliente debe reemplazarlo por el de 'fin', no concatenarlo.

    X-Accel-Buffering: no le pide a nginx que NO bufferee esta respuesta. Sin
    eso, nginx la acumula y el streaming no se ve, aunque el backend lo emita
    perfecto. Evita tener que tocar la configuración del sitio.
    """
    rechazo = _censo_desconocido(p)
    if rechazo is not None:
        return rechazo              # 400 en JSON, sin abrir el flujo SSE
    cola: "queue.Queue" = queue.Queue()
    FIN = object()

    def avisar(tipo, dato):
        cola.put((tipo, dato))

    def trabajo():
        try:
            cola.put(("fin", _responder(p, avisar=avisar)))
        except Exception as e:                  # noqa: BLE001 - la frontera pública
            cola.put(("error", _error_publico(p, e, "/preguntar_stream")))
        finally:
            cola.put((FIN, None))

    threading.Thread(target=trabajo, daemon=True).start()

    def flujo():
        while True:
            try:
                tipo, dato = cola.get(timeout=LATIDO_SSE)
            except queue.Empty:
                # Comentario SSE: mantiene viva la conexión mientras el modelo
                # razona en silencio (el SQL puede tardar 15 s sin emitir nada).
                yield ": latido\n\n"
                continue
            if tipo is FIN:
                break
            yield "event: %s\ndata: %s\n\n" % (
                tipo, json.dumps(dato, ensure_ascii=False, default=str))

    return StreamingResponse(flujo(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    })


INDEX = "app/static/index.html"

# Clave del mapa base de CARTO. Desde fines de ago-2026 CARTO marca con "API KEY
# REQUIRED" las teselas pedidas sin clave. Es pública en el navegador (viaja en la
# URL de cada tesela), pero no va al repo: vive en el .env. Vacía = se sigue
# pidiendo sin clave, con marca de agua pero con mapa.
CARTO_BASEMAP_KEY = os.environ.get("CARTO_BASEMAP_KEY", "").strip()
VERSIONADOS = (
    "app/static/censo.css",
    "app/static/excel.js",
    "app/static/i18n.js",
    "app/static/idioma_burbujas.png", "app/static/idioma_flecha.png", "app/static/idioma_tilde.png",
    "app/static/presentacion.json",   # nombres y etiquetas: forma de presentación
    "app/static/dicc/dicc_2023.json",   # si cambia el diccionario, cambia el ?v=
    # las traducciones de los diccionarios (datos/i18n_diccionarios.py)
    *["app/static/dicc/i18n/dicc_%s_%s.json" % (c, l)
      for c in ("1996", "2004", "2011", "2023") for l in ("en", "fr", "pt")],
    "app/static/logo_ine.png",
    "app/static/favicon.png",
    "app/static/logo_censo.png",
    "app/static/logo_censo_dark.png",
)


def _version_estaticos() -> str:
    """Sello de versión de los estáticos: el mtime más reciente del CSS y del logo.

    Sin esto el navegador aplica frescura heurística (no hay Cache-Control) y
    puede servir una hoja de estilos vieja durante días después de un cambio de
    diseño. El sello viaja como ?v= en el HTML, así una versión nueva es una URL
    nueva y el navegador la pide sí o sí.
    """
    marcas = []
    for f in VERSIONADOS:
        try:
            marcas.append(int(os.path.getmtime(f)))
        except OSError:
            pass
    return str(max(marcas)) if marcas else "0"


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """El ícono de pestaña para quien pide /favicon.ico a ciegas (la página enlaza el PNG)."""
    return FileResponse("app/static/favicon.png", media_type="image/png",
                        headers={"Cache-Control": "public, max-age=86400"})


@app.get("/")
def home():
    with open(INDEX, encoding="utf-8") as fh:
        html = fh.read().replace("__V__", _version_estaticos())
    # Literal JS, no texto pegado: json.dumps escapa comillas y el \u003c impide
    # que un valor raro cierre el <script>.
    html = html.replace("__CARTO_KEY__",
                        json.dumps(CARTO_BASEMAP_KEY).replace("<", "\\u003c"))
    # no-cache = el navegador puede guardarlo, pero revalida siempre (304 barato).
    # El HTML es el índice del diseño: si queda pegado, no hay ?v= que lo salve.
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})
