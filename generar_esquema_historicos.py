#!/usr/bin/env python3
"""generar_esquema_historicos.py — Genera los artefactos de esquema de los motores
1996 y 2004 a partir de las propias bases.

Produce, para cada censo:
  esquema_llm_XXXX.txt  — el esquema que ve el LLM (una línea por variable:
                          "- NOMBRE | etiqueta | códigos"), mismo formato que 2023.
  cols_XXXX.json        — whitelist de columnas por tabla, que consume el guard.

Se genera en vez de escribirse a mano para que esquema y base no se puedan
desincronizar: las etiquetas salen de las tablas diccionario_variables /
diccionario_valores de cada base, que son las que se cargaron y verificaron.

Uso:  python3 generar_esquema_historicos.py
"""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "datos")
sys.path.insert(0, AQUI)

from comun import ejecutor  # noqa: E402  (después de fijar el sys.path)

# Variables cuyos códigos NO se enumeran en el esquema: son de alta cardinalidad
# (geografía, clasificadores de ocupación y de estudios). Listarlas gastaría miles
# de tokens por consulta y el LLM las resuelve por JOIN al nomenclátor.
NO_ENUMERAR = {
    "dpto", "secc", "segm", "loc", "barrio", "ccz", "vivienda", "hogarviv",
    "habdepc", "hablocc", "hac5depc", "hac5loc", "nacdepc", "naclocc",
    "cota70", "ciuo88", "ciur2", "ciur3", "carrerc", "tecnsc",
    "edad", "totalper", "tothombres", "totmujeres", "llegada",
    "id_viv", "nro_person", "nhogar", "nom_dpto", "nom_loc", "nom_barrio",
    "vivienda_key", "hogar_key",
}
# Tablas de metadatos: no se exponen al LLM como consultables.
METADATOS = {"dominios_observados", "perfil_columnas",
             "diccionario_variables", "diccionario_valores"}


def columnas_de(cx, tabla):
    return [r[1] for r in cx.execute("PRAGMA table_info(%s)" % tabla)]


def tablas_de(cx):
    # information_schema y no sqlite_master: es lo que corresponde ahora que la
    # base se lee con DuckDB, y además evita el LIKE del filtro viejo, que el
    # ejecutor rechaza por resolverse distinto en cada motor.
    return [r[0] for r in cx.execute(
        "SELECT table_name FROM information_schema.tables ORDER BY table_name")]


def _linea(nombre, etiqueta, codigos, perdidos):
    partes = [nombre, (etiqueta or "").strip()]
    cods = "; ".join("%s=%s" % (c, e) for c, e in codigos)
    if perdidos:
        cods += ("; " if cods else "") + "PERDIDOS: " + ", ".join(perdidos)
    partes.append(cods)
    return "- " + " | ".join(partes)


def bloque_tabla(cx, tabla, dicc_var, dicc_val, perdidos_por_var):
    out = []
    for col in columnas_de(cx, tabla):
        clave = (tabla, col)
        etiqueta = dicc_var.get(clave, "")
        if col in NO_ENUMERAR:
            codigos = []
        else:
            codigos = dicc_val.get(clave, [])
        out.append(_linea(col, etiqueta, codigos, perdidos_por_var.get(clave, [])))
    return out


def cargar_diccionario_1996(cx):
    var = {(t, v): d for t, v, d in cx.execute(
        "SELECT tabla, variable, descripcion FROM diccionario_variables")}
    val, perd = {}, {}
    for t, v, c, e, p in cx.execute(
            "SELECT tabla, variable, codigo, etiqueta, es_perdido FROM diccionario_valores "
            "ORDER BY tabla, variable, CAST(orden AS INTEGER), codigo"):
        if p:
            perd.setdefault((t, v), []).append("%s=%s" % (c, e))
        else:
            val.setdefault((t, v), []).append((c, e))
    return var, val, perd


def cargar_diccionario_2004(cx, tabla):
    var = {(tabla, v): d for v, d in cx.execute(
        "SELECT variable, descripcion FROM diccionario_variables")}
    # El diccionario de 2004 (datos/cargar_codigos_2004.py) guarda tres clases de fila:
    # códigos, intervalos observados ('1 a 19') y blancos. Al generador de SQL le sirven
    # los códigos; los que no son una categoría (0 = no corresponde, 9 = posible dato
    # perdido, vacío) van como PERDIDOS, igual que en 1996. Los intervalos son una nota
    # de lectura para el desplegable y no entran al esquema.
    val, perd = {}, {}
    for v, c, e, p, t in cx.execute(
            "SELECT variable, codigo, etiqueta, es_perdido, tipo FROM diccionario_valores "
            "ORDER BY variable, orden"):
        if t == "rango":
            continue
        if p:
            perd.setdefault((tabla, v), []).append(
                "%s=%s" % ("NULL" if t == "blanco" else c, e.replace(",", "")))
        elif t == "codigo":
            val.setdefault((tabla, v), []).append((c, e))
    return var, val, perd


CABECERA_1996 = """CENSO 1996 (VII Censo General de Población, III de Hogares y V de Viviendas, INE Uruguay).
Censo COMPLETO, SIN ponderación: todas las cifras son conteos EXACTOS.
(a) PERSONAS: COUNT(*) sobre personas_1996 (3.163.763 registros = la población del censo).
(b) HOGARES: COUNT(DISTINCT hogar_key) sobre personas_1996 (975.056). NUNCA rearmes la clave
    desde dpto/secc/segm/loc/vivienda/hogarviv: usá hogar_key, que ya viene materializada.
(c) VIVIENDAS: COUNT(*) sobre viviendas_1996 (1.126.502 en total). La condición de ocupación
    es condocup y tiene TRES grupos, no dos; no los mezcles:
      - OCUPADAS: condocup IN ('1','2') = 986.026. Son 943.794 con moradores presentes
        ('1') más 42.232 con moradores AUSENTES ('2'), que están ocupadas igual.
      - DESOCUPADAS: condocup IN ('3','4','5','6') = 140.476 (de temporada, en construcción,
        para alquiler o venta, y otra razón). ESTE es el filtro de "viviendas desocupadas".
      - No hay perdidos en condocup: los seis códigos suman el total.
    OJO: 1.126.502 - 943.794 = 182.708 NO son las desocupadas, son las viviendas SIN MORADORES
    PRESENTES (desocupadas + las ocupadas con moradores ausentes). Si te preguntan por
    desocupadas, la respuesta es 140.476; 182.708 solo vale si preguntan explícitamente por
    viviendas sin moradores presentes.
(d) PROHIBIDO unir personas_1996 con viviendas_1996. Si necesitás una variable de vivienda al
    analizar personas, usá la copia que ya está en personas_1996 (tipviv, tenencia, higienico,
    los artefactos del hogar, etc. viven en la tabla de personas).
(e) Los códigos PERDIDOS de cada variable (marcados abajo) van SIEMPRE excluidos de conteos,
    totales y denominadores. Los NULL también.
(f) UNIVERSOS: muchas variables sólo se preguntaron a un subconjunto (3 años o más, 12 años o
    más, mujeres de 15 o más, viviendas particulares ocupadas con moradores presentes). El
    universo está escrito en la etiqueta de cada variable: respetalo en el denominador.
(g) La geografía es por CÓDIGO TEXTO con ceros a la izquierda ('01', '020'). Para responder por
    NOMBRE, unir al nomenclátor: personas_1996.dpto = cod_departamentos.dpto ; para localidad,
    cod_localidades_1963_2023 ON (dpto, cod_1996 = loc).
(h) OCUPACIÓN (clasificador CNUO-95, adaptación uruguaya de la CIUO-88): ciuo88 es un
    código de 5 dígitos; cota70 es la misma ocupación en el clasificador anterior (3 dígitos,
    tabla cota70(codigo, descripcion)). Tienen ocupación 1.414.005 personas; el resto es NULL.
    · La ocupación se responde SIEMPRE con ciuo88 y cnuo96. Usá cota70 SOLO si
      la pregunta nombra expresamente la COTA-70: sus denominaciones vienen cortadas a 40
      caracteres en el archivo del INE (192 de 408) y cnuo96 las tiene completas.
    JOIN cnuo96 ON personas_1996.ciuo88 = cnuo96.codigo   (una fila por código).
    · cnuo96.descripcion es la ocupación ('Albañil de construcción'), con tildes y casi
      siempre en singular masculino.
    · GRANDES GRUPOS: para agrupar, repartir, comparar o nombrar grupos de ocupación usá
      SIEMPRE el gran grupo de la CIUO-08, que es la clasificación del Censo 2023 y hace
      comparables los dos censos: cnuo96.ciuo08_gran_grupo (código) y
      cnuo96.ciuo08_gran_grupo_nombre (nombre). Mostrá siempre el NOMBRE.
      0 = Ocupaciones militares
      1 = Directores y gerentes
      2 = Profesionales científicos e intelectuales
      3 = Técnicos y profesionales de nivel medio
      4 = Personal de apoyo administrativo
      5 = Trabajadores de los servicios y vendedores de comercios y mercados
      6 = Agricultores y trabajadores calificados agropecuarios, forestales y pesqueros
      7 = Oficiales, operarios y artesanos de artes mecánicas y de otros oficios
      8 = Operadores de instalaciones y máquinas y ensambladores
      9 = Ocupaciones elementales
      Es una EQUIVALENCIA: el censo codificó con la CNUO-95 y cada ocupación se pasó a la
      CIUO-08 con el listado de denominaciones del INE y la Encuesta Continua de Hogares
      2011. No es una clasificación oficial del INE. La aplicación lo aclara sola al pie
      de la respuesta: no hace falta que lo agregues al SQL.
    · NIVELES MÁS FINOS de la CIUO-08, de la misma equivalencia: subgrupo principal
      (2 dígitos: cnuo96.ciuo08_subgrupo_principal y ciuo08_subgrupo_principal_nombre),
      subgrupo (3 dígitos: cnuo96.ciuo08_subgrupo y ciuo08_subgrupo_nombre) y grupo
      primario (4 dígitos: cnuo96.ciuo08_grupo_primario y ciuo08_grupo_primario_nombre;
      ej. '7112' Albañiles, '9111' Limpiadores y asistentes domésticos). Usalos cuando
      pidan los grupos de ocupación con MÁS DETALLE que el gran grupo ("por subgrupo",
      "más desagregado", "dentro de las ocupaciones elementales"), agrupando por código y
      nombre y mostrando el NOMBRE. Ej.: '91' Limpiadores y asistentes; '911' Limpiadores
      y asistentes domésticos de hoteles y oficinas; '52' Vendedores; '23' Profesionales
      de la enseñanza. Toda ocupación con gran grupo CIUO-08 tiene también los otros tres
      niveles. Quedan sin equivalencia (los cuatro niveles NULL) 108 personas con ocupación
      declarada, en 12 códigos: no las excluyas en silencio, mostralas como 'Sin
      equivalencia' con COALESCE(k.ciuo08_subgrupo_nombre, 'Sin equivalencia').
    · OCUPACIÓN CONCRETA (albañiles, empleadas domésticas, maestros, choferes): la respuesta
      muestra SIEMPRE LAS DOS clasificaciones juntas. Filtrá por la CIUO-08 y desglosá
      por el grupo primario CIUO-08 y por la ocupación original de 1996:
        SELECT k.ciuo08_grupo_primario_nombre AS grupo_ciuo08, k.descripcion AS ocupacion_1996,
               COUNT(*) AS personas ... GROUP BY 1, 2
      La CIUO-08 es una clasificación internacional: si la ocupación pedida ES un grupo
      primario (4 dígitos), filtrá por cnuo96.ciuo08_grupo_primario, para que el total sea
      el de esa ocupación y no el de un grupo más amplio: '9111' limpiadores y asistentes
      domésticos (empleadas domésticas), '7112' albañiles, '2341' maestros de primaria,
      '5414' guardias de protección, '8322' conductores de automóviles, taxis y camionetas.
      Si NO estás seguro del código de 4 dígitos, NO lo adivines ni busques por texto
      (LIKE no está permitido):
      filtrá por cnuo96.ciuo08_subgrupo (3 dígitos de la CIUO-08: '711' obra gruesa de la
      construcción, '712' trabajos de acabado, '713' pintores, '911' limpiadores y
      asistentes domésticos, '234' maestros de primaria y preescolar, '233' profesores de
      secundaria, '221' médicos, '832' y '833' conductores, '522' vendedores de tiendas,
      '541' servicios de protección), o por ciuo08_subgrupo_principal si dudás, y dejá que
      el desglose muestre cada grupo primario y cada ocupación, para que la respuesta elija
      las filas y dé el total.
    · Niveles ORIGINALES de la CNUO-95: gran_grupo (1 dígito) y gran_grupo_nombre;
      subgrupo_principal (2) y subgrupo_principal_nombre; subgrupo (3) y subgrupo_nombre;
      grupo_primario (4) y grupo_primario_nombre. Los nombres de los tres primeros están EN
      MAYÚSCULAS. Usalos para agrupar o filtrar SOLO si la pregunta pide expresamente la
      CNUO-95, la CIUO-88 o "la clasificación original del censo"; en ese caso filtrá por
      cnuo96.subgrupo ('913' personal doméstico y limpiadores, '712' oficiales de la
      construcción) y desglosá por cnuo96.descripcion.
    · ciuo88='99999' es "No declara ocupación" (126.100 personas): excluilo de
      distribuciones y porcentajes, y decilo. cnuo96.en_clasificador='No' marca ese código y
      otros 11 que la base usa y el manual no trae (63 personas); tienen gran_grupo y
      ciuo08_gran_grupo NULL. También tiene ciuo08_gran_grupo NULL el código 12371
      (45 personas).
      Para repartir por grupos filtrá cnuo96.en_clasificador='Sí'.
(i) ESTUDIOS CURSADOS (clasificador CNED-95): carrerc (orientación o carrera; solo quienes
    tienen nivel 5 a 8) y tecnsc (estudio técnico o comercial; solo quienes tienen tecnicos
    1, 2 o 3) son códigos de 5 dígitos. La descripción está en la tabla cned95:
    JOIN cned95 ON personas_1996.carrerc = cned95.codigo   (o personas_1996.tecnsc).
    · cned95.grado (primer dígito): 2=secundaria primer ciclo, 3=secundaria segundo ciclo,
      5=terciario no universitario, 6=universitario (primer título), 7=postgrado,
      9=no definible por grados. OJO: en grado 3 están las ORIENTACIONES DE BACHILLERATO
      ('sexto de medicina', 'sexto de derecho'), que NO son la carrera: una pregunta por
      quienes estudiaron una carrera universitaria va con cned95.grado IN ('6','7').
    · cned95.area (dígitos 2-3) y cned95.area_nombre agrupan por campo de estudio:
      01 generales · 02 sextos de bachillerato · 14 docencia y educación · 18 bellas artes ·
      22 humanidades · 26 religión · 30 ciencias sociales · 34 comercial y administración ·
      38 derecho · 42 ciencias naturales · 46 matemática e informática · 50 ciencias médicas
      y sanidad · 52 artes y oficios industriales · 54 ingeniería y técnicos · 58 arquitectura ·
      62 agraria, silvícola y pesquera · 66 economía doméstica · 70 transporte y
      comunicaciones · 78 servicios · 84 comunicación social · 89 otros.
    · Si preguntan por una carrera o un curso concreto, NO adivines el código: filtrá por
      area (y grado) y desglosá por cned95.descripcion, para que la respuesta elija la fila.
    · '99999' = información insuficientemente especificada (194.544 personas en carrerc y
      86.504 en tecnsc): excluilo de los porcentajes por carrera y decilo.
    · El CNED-95 NO es comparable código a código con el CNED_08 de los censos 2011 y 2023.
(j) PAÍS DE NACIMIENTO Y DE RESIDENCIA ANTERIOR (el censo SÍ lo relevó). El código de país
    son DOS columnas unidas: nacdepc || naclocc (dónde pasó a vivir al nacer), hac5depc ||
    hac5loc (dónde vivía hace 5 años) y habdepc || hablocc (residencia habitual). Los dos
    primeros dígitos de '01' a '19' son un departamento de Uruguay; de '30' en adelante es
    OTRO PAÍS (30=América del Sur, 31=Caribe, 32=América Central, 35=América del Norte,
    40=Europa, 60=Asia occidental, 70=Asia, 80=Oceanía, 90=África); '99' = no declarado
    (81.368 personas en nacimiento): nunca lo cuentes como nacido en el exterior.
    · Nacidos en el exterior: WHERE nacdepc >= '30' AND nacdepc <> '99'. El censo registró
      también a personas con residencia habitual en el exterior: por defecto agregá
      habdepc < '30' (residentes habituales en Uruguay); si piden a TODAS las personas
      censadas no filtres habdepc; si piden solo a los no residentes, habdepc >= '30'.
      En un porcentaje el denominador lleva el mismo criterio de residencia.
    · Nacidos en Uruguay: nacdepc BETWEEN '01' AND '19' OR nacioaqui = '1' (quien «nació aquí»
      nació en Uruguay aunque su departamento venga ignorado; 74 personas). nacdepc = '00'
      (1 persona) es origen indeterminado: ni Uruguay ni exterior.
    · Año de llegada: llegada (dos dígitos del año, 19xx). Solo en residentes habituales.
      llegada = '99' es IGNORADO (nunca un año): excluilo de años, promedios y períodos.
    · Por país: JOIN paises_1996 k ON personas_1996.nacdepc || personas_1996.naclocc = k.codigo
      y filtrá o agrupá por k.nombre (un país por fila; NUNCA uses cod_localidad_1996 para
      países: repite códigos y multiplica personas). Por continente: k.continente_nombre.
    · k.nombre va EXACTO como en la lista PAÍSES de abajo (MAYÚSCULAS, sin tildes). Un país
      puede tener más de una fila: "China" o "chinos" -> k.nombre IN ('CHINA CONTINENTAL',
      'CHINA TAIWAN (EX TAIWAN)', 'CHINA (SIN ESPECIFICAR)') Y desglosá por k.nombre; lo mismo
      Alemania y Corea. Gentilicios ("chinos", "italianos") = nacidos en ese país.
Supresión de confidencialidad: SIEMPRE agregá COUNT(*) AS n_crudo por celda.
(k) RAMA DE ACTIVIDAD: ciur3 dice A QUÉ SE DEDICA EL ESTABLECIMIENTO donde la persona
    trabaja; ciuo88 dice QUÉ HACE la persona. Son dos preguntas distintas: un administrativo
    de una empresa constructora está en la rama construcción y no tiene ocupación de la
    construcción. Tienen rama las mismas 1.414.005 personas que tienen ocupación; el resto
    es NULL.
    JOIN ciiu3 ON personas_1996.ciur3 = ciiu3.codigo   (una fila por código).
    El censo codificó la rama con la CIIU Revisión 3 adaptada a Uruguay; la tabla trae
    además, para cada código, la SECCIÓN de la CIIU Revisión 4 (la clasificación vigente).
    · SECTORES Y DISTRIBUCIONES POR RAMA: agrupá y nombrá SIEMPRE con la sección de la
      CIIU Rev. 4: ciiu3.ciiu4_seccion (letra) y ciiu3.ciiu4_seccion_nombre. Mostrá el NOMBRE.
      Secciones Rev. 4: A producción agropecuaria, forestación y pesca · B minas y canteras ·
      C industrias manufactureras · D electricidad, gas, vapor y aire acondicionado · E agua,
      alcantarillado, desechos y saneamiento · F construcción · G comercio y reparación de
      vehículos · H transporte y almacenamiento · I alojamiento y servicios de comida ·
      J informática y comunicación · K actividades financieras y de seguros · L actividades
      inmobiliarias · M actividades profesionales, científicas y técnicas · N actividades
      administrativas y servicios de apoyo · O administración pública y defensa · P enseñanza ·
      Q servicios sociales y de salud · R artes, entretenimiento y recreación · S otras
      actividades de servicio · T hogares como empleadores (servicio doméstico) ·
      U organizaciones extraterritoriales.
    · ciiu3.ciiu4_seccion es NULL en tres casos, que ciiu4_seccion_nombre distingue y que NO
      son un sector:
        'Actividades no bien especificadas'      (156.889 personas)
        'Sin sección única en la CIIU Rev. 4'    (110.678: el código de 1996 corresponde a
                                                  más de una sección y no se reparte)
        'Sin correspondencia en la CIIU Rev. 4'  (6.651)
      En una DISTRIBUCIÓN
      por sector agrupá por ciiu4_seccion_nombre SIN filtrar, para que esas tres filas se vean;
      para UN sector filtrá por ciiu3.ciiu4_seccion = 'letra'. En un PORCENTAJE por sector el
      denominador son las personas con sección (ciiu3.ciiu4_seccion IS NOT NULL), y decilo.
    · ACTIVIDAD CONCRETA dentro de un sector ('qué actividades de la construcción'): filtrá
      por ciiu3.ciiu4_seccion y desglosá por ciiu3.denominacion (la actividad tal como la
      registró el censo, CIIU Rev. 3: 'Obras de arquitectura'). NO adivines el código ni
      busques por texto (LIKE no está permitido).
    · La jerarquía original de la CIIU Rev. 3 (ciiu3.division, ciiu3.division_nombre,
      ciiu3.seccion, ciiu3.seccion_nombre) usala SOLO si la pregunta nombra la CIIU 3, la
      Revisión 3 o 'la clasificación original del censo'.
    · Si preguntan por un SECTOR, una INDUSTRIA o una RAMA ('el sector de la construcción',
      'cuánta gente trabaja en el comercio', 'la industria'), respondé con la rama. Si
      preguntan por un OFICIO o por lo que la persona hace ('albañiles', 'maestros',
      'vendedores'), respondé con la ocupación (h).
    · ciur2 es la MISMA rama en la clasificación anterior (CIIU Revisión 2). Usala SOLO si
      la pregunta nombra la CIIU 2 o la Revisión 2:
      JOIN ciiu2 ON personas_1996.ciur2 = ciiu2.codigo   (una fila por código).
      Solo tiene nombre para la gran división (ciiu2.gran_division,
      ciiu2.gran_division_nombre) y la división (ciiu2.division, ciiu2.division_nombre).
      No hay nombres de la Rev. 2 a más detalle: si los piden, respondé por división y decilo.
"""

CABECERA_2004 = """CENSO 2004 FASE 1 (Conteo de Población y Viviendas, INE Uruguay).
Censo de CONTEO, SIN ponderación: todas las cifras son conteos EXACTOS.
Releva SOLO geografía, vivienda, hogar, sexo y edad. NO tiene educación, ocupación,
migración ni ascendencia: si la pregunta requiere alguna de esas, devolvé NO_RESPONDIBLE.
Hay UNA sola tabla, censo2004, con una fila por PERSONA y banderas de registro:
(a) PERSONAS: COUNT(*) ... WHERE per=1   (3.241.003)
(b) HOGARES:  COUNT(*) ... WHERE hog=1   (1.065.677)
(c) VIVIENDAS:COUNT(*) ... WHERE viv=1   (1.279.741)
    Las tres banderas marcan exactamente una fila por unidad: NUNCA cuentes personas sin
    filtrar per=1, ni viviendas sin viv=1, porque la tabla repite los datos de la vivienda
    en cada persona.
(d) Los códigos marcados abajo como PERDIDOS no son una categoría: van SIEMPRE excluidos
    de conteos, totales y denominadores. Casi todos son el 0 de «no corresponde»
    (tipviv_p=0 en viviendas colectivas, tipviv_c=0 en particulares, sexo=0 en filas que
    no son de persona, barrio=0 y ccz=0 fuera de Montevideo).
(e) El código 9 en tipviv_p y desocupada no tiene etiqueta en el diccionario del INE
    (posible dato perdido): excluilo. En tipviv_c el 9 SÍ es una categoría (cuartel).
    edad=0 con per=1 es una persona menor de un año: es un valor válido, no un perdido.
    nhogar=88 identifica a los hogares colectivos.
    VIVIENDAS DESOCUPADAS: desocupada <> 0 (240.239). Las 48 con código 9 ESTÁN desocupadas,
    solo les falta el motivo: se cuentan en el total y se dejan fuera únicamente al
    distribuir POR MOTIVO (códigos 1 a 4), avisando que 48 no tienen motivo registrado.
    VIVIENDAS PARTICULARES: uso_viv = 1 (1.274.052). Las 481 con tipviv_p = 9 SON
    particulares: se cuentan en el total y se dejan fuera únicamente al distribuir POR TIPO.
(f) La geografía es por CÓDIGO TEXTO con ceros a la izquierda ('01', '020'). Los nombres ya
    vienen en la tabla (nom_dpto, nom_loc, nom_barrio) en MAYÚSCULAS y SIN tildes.
    Para un barrio o una localidad filtrá con IGUALDAD y el nombre como lo dijo el usuario
    (nom_barrio = 'PEÑAROL', nom_loc = 'JOSE BATLLE Y ORDOÑEZ'): el sistema lo traduce al
    valor exacto que guarda la tabla. NUNCA uses LIKE, REPLACE ni comodines para nombres.
Supresión de confidencialidad: SIEMPRE agregá COUNT(*) AS n_crudo por celda.
"""


class _Conexion:
    """Adaptador mínimo: expone `.execute()` como sqlite3 pero ejecuta por el
    ejecutor, o sea por DuckDB.

    Se hace así, y no reescribiendo cada función, porque las de este archivo
    reciben una conexión y hacen `cx.execute(...).__iter__()`. El adaptador
    devuelve tuplas, que es lo que ya esperaban. `PRAGMA table_info` sigue
    funcionando: DuckDB lo soporta igual."""

    def __init__(self, db):
        self.db = db

    def execute(self, sql):
        return ejecutor.tuplas(self.db, sql)

    def close(self):
        pass


def generar(censo, db, cabecera, tablas_hechos, nomenclator):
    cx = _Conexion(db)
    if censo == "1996":
        dv, dval, dperd = cargar_diccionario_1996(cx)
    else:
        dv, dval, dperd = cargar_diccionario_2004(cx, "censo2004")

    lineas = [cabecera]
    for t in tablas_hechos:
        lineas.append("\nTABLA %s:" % t)
        lineas += bloque_tabla(cx, t, dv, dval, dperd)
    if censo == "1996":
        # Nombres de país que la base usa de verdad (nacimiento, residencia habitual o
        # hace cinco años). El modelo no puede buscar por aproximación: los necesita exactos.
        paises = [r[0] for r in cx.execute(
            "SELECT DISTINCT k.nombre FROM paises_1996 k JOIN ("
            "SELECT nacdepc || naclocc AS c FROM personas_1996 UNION "
            "SELECT habdepc || hablocc FROM personas_1996 UNION "
            "SELECT hac5depc || hac5loc FROM personas_1996) x ON x.c = k.codigo "
            "WHERE k.continente <> '99' ORDER BY 1")]
        lineas.append("\nPAÍSES (paises_1996.nombre, exactos): " + "; ".join(paises))
    lineas.append("\nNOMENCLÁTOR (solo para JOIN por nombre, nunca como tabla de hechos):")
    for t in nomenclator:
        lineas.append("- %s(%s)" % (t, ", ".join(columnas_de(cx, t))))

    ruta_esq = os.path.join(AQUI, "esquema_llm_%s.txt" % censo)
    with open(ruta_esq, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lineas) + "\n")

    cols = {t: columnas_de(cx, t) for t in list(tablas_hechos) + list(nomenclator)}
    ruta_cols = os.path.join(AQUI, "cols_%s.json" % censo)
    with open(ruta_cols, "w", encoding="utf-8") as fh:
        json.dump(cols, fh, ensure_ascii=False, indent=1)
    cx.close()

    n_cols = sum(len(v) for v in cols.values())
    print("%s: %s (%d líneas) y %s (%d columnas en %d tablas)"
          % (censo, os.path.basename(ruta_esq), len(lineas),
             os.path.basename(ruta_cols), n_cols, len(cols)))


def main():
    generar("1996", os.path.join(DATOS, "censo1996.db"), CABECERA_1996,
            ["personas_1996", "viviendas_1996"],
            ["cod_departamentos", "cod_localidades_1963_2023", "cod_localidad_1996",
             "cod_barrios_mvd", "cnuo96", "cota70", "cned95", "paises_1996", "ciiu3", "ciiu2"])
    generar("2004", os.path.join(DATOS, "censo2004.db"), CABECERA_2004,
            ["censo2004"],
            ["cod_departamentos", "cod_localidades_1963_2023", "ref_localidades_2004",
             "cod_barrios_mvd"])


if __name__ == "__main__":
    main()
