"""generar_presentacion.py — tabla de PRESENTACIÓN de nombres y etiquetas.

En las bases, los nombres geográficos, los países y parte de las etiquetas de
código vienen en MAYÚSCULAS sostenidas y casi siempre sin tilde ('CERRO LARGO',
'PAYSANDU', 'NO TIENE', 'MAMPOSTERIA'), y algunas eñes llegaron rotas
('BA-ADOS DE CARRASCO', 'GO\\I', 'EL ENSUE¥O'). Las bases NO se tocan: esos
valores son los que usan los filtros del SQL, el resolver y el cruce con la
cartografía. Lo que se corrige es cómo se MUESTRAN.

Este script recorre las cuatro bases y la cartografía, junta cada valor en
mayúsculas que puede llegar a una respuesta y escribe su forma de presentación:

    app/static/presentacion.json   {"nombres": {crudo: prolijo}, "etiquetas": {...}}

Encima de las reglas van las correcciones hechas a mano (datos/correcciones_presentacion.json):
por texto (nombres y etiquetas), por variable y código cuando la etiqueta depende de la
variable ('8 o más' no dice lo mismo en habitaciones que en años aprobados) y las
denominaciones de variable. Esas dos últimas se copian a la tabla en "por_variable" y
"denominaciones".

- nombres propios (departamentos, localidades, barrios, municipios, países):
  mayúscula inicial en cada palabra, artículos y preposiciones en minúscula;
- etiquetas de categoría: mayúscula solo al comienzo ('No tiene');
- tildes: (1) las que el propio INE escribe en otra tabla para la misma palabra
  (ACEGUA / ACEGUÁ) y (2) las de TILDES, declaradas acá abajo. Lo que no está en
  ninguna de las dos queda sin tilde: no se adivina.

Lo usan comun/presentacion.py (respuestas, tablas, Excel, diccionario) y la página
(nombres en los mapas). Se regenera con:  venv/bin/python datos/generar_presentacion.py
También deja informes/.../presentacion_revision.csv para revisar caso por caso.
"""
import csv
import json
import os
import re
import sys
import unicodedata

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)
SALIDA = os.path.join(AQUI, "app", "static", "presentacion.json")
# Correcciones hechas a mano, caso por caso, sobre lo que arman las reglas de abajo
# (revisión del 16-dic-2026). Las escribe datos/importar_correcciones.py desde los
# Excel de revisión; acá mandan sobre la regla.
CORRECCIONES = os.path.join(AQUI, "datos", "correcciones_presentacion.json")

# ── de dónde salen los valores ──────────────────────────────────────────
# (censo, base, tabla, columna). Nombres propios.
NOMBRES_EN = [
    ("2011", "censo", "localidades", "nombre"), ("2011", "censo", "localidades", "departamento"),
    ("2011", "censo", "paises", "nombre"), ("2011", "censo", "personas", "departamento"),
    ("1996", "censo1996", "cod_barrios_mvd", "nombre"), ("1996", "censo1996", "cod_departamentos", "nombre"),
    ("1996", "censo1996", "cod_localidad_1996", "nombre"),
    ("1996", "censo1996", "cod_localidades_1963_2023", "nom_1996"),
    ("1996", "censo1996", "cod_localidades_1963_2023", "nom_1985"),
    ("1996", "censo1996", "geo_barrios_segmento_mvd", "nombre"),
    ("1996", "censo1996", "paises_1996", "nombre"), ("1996", "censo1996", "paises_1996", "otros_nombres"),
    ("2004", "censo2004", "censo2004", "nom_dpto"), ("2004", "censo2004", "censo2004", "nom_barrio"),
    # nom_loc trae diez localidades con la Ñ rota ('LAS CA-AS'): sin esta línea no se
    # reparaban, porque solo se leía el listado de referencia, que las trae bien.
    ("2004", "censo2004", "censo2004", "nom_loc"),
    ("2004", "censo2004", "cod_barrios_mvd", "nombre"), ("2004", "censo2004", "cod_departamentos", "nombre"),
    ("2004", "censo2004", "cod_localidad_1996", "nombre"),
    ("2004", "censo2004", "cod_localidades_1963_2023", "nom_1996"),
    ("2004", "censo2004", "cod_localidades_1963_2023", "nom_1985"),
    ("2004", "censo2004", "geo_barrios_segmento_mvd", "nombre"),
    ("2004", "censo2004", "ref_localidades_2004", "nom_dpto"),
    ("2004", "censo2004", "ref_localidades_2004", "nom_loc"),
    ("2023", "censo2023", "barrios_mvd_2023", "nombre"), ("2023", "censo2023", "departamentos_2023", "nombre"),
    ("2023", "censo2023", "localidades_2023", "nombre"), ("2023", "censo2023", "localidades_2023", "nomdepto"),
    ("2023", "censo2023", "paises", "nombre"), ("2023", "censo2023", "personas_2023", "BARRIO85"),
    ("2023", "censo2023", "personas_2023", "MUNICIPIO_136"),
]
# Etiquetas de categoría. Las tablas que no existen en una base se saltean (la de
# ramas, ciiu3, todavía no está en todas).
ETIQUETAS_EN = [
    ("1996", "censo1996", "diccionario_valores", "etiqueta"),
    ("1996", "censo1996", "cnuo96", "gran_grupo_nombre"),
    ("1996", "censo1996", "cnuo96", "subgrupo_principal_nombre"),
    ("1996", "censo1996", "cnuo96", "subgrupo_nombre"),
    ("1996", "censo1996", "ciiu3", "denominacion"), ("1996", "censo1996", "ciiu3", "descripcion"),
    ("1996", "censo1996", "ciiu3", "division_nombre"), ("1996", "censo1996", "ciiu3", "seccion_nombre"),
    ("1996", "censo1996", "ciiu3", "ciiu4_seccion_nombre"),
    ("1996", "censo1996", "ciiu2", "gran_division_nombre"), ("1996", "censo1996", "ciiu2", "division_nombre"),
]
# Cartografía: propiedades con nombres que la página muestra al pasar por el mapa.
GEOJSON = [
    ("app/static/departamentos.geojson", ("departamento",)),
    ("app/static/secciones_censales.geojson", ("depto",)),
    ("app/static/localidades_2011.geojson", ("nombre", "depto")),
    ("app/static/barrios_montevideo.geojson", ("barrio",)),
    ("app/static/geo_2023/geo_2023_departamentos.json", ("nombre",)),
    ("app/static/geo_2023/geo_2023_localidades.json", ("nombre",)),
    ("app/static/geo_2023/geo_2023_barrios_mvd.json", ("nombre",)),
]

# ── tildes declaradas ───────────────────────────────────────────────────
# Ortografía corriente del español y de la toponimia uruguaya. Clave = palabra en
# mayúsculas SIN tilde; valor = la misma palabra con tilde. Solo palabras cuya
# forma con tilde no admite duda; las dudosas se dejan fuera a propósito.
TILDES = {p_sin: p_con for p_sin, p_con in (par.split(":") for par in """
AFGANISTAN:AFGANISTÁN ALEGRIA:ALEGRÍA ALMIRON:ALMIRÓN ALVAREZ:ÁLVAREZ ANDRES:ANDRÉS
ANTARTICO:ANTÁRTICO ANTOLIN:ANTOLÍN AQUI:AQUÍ ARABE:ÁRABE ARABES:ÁRABES ARERUNGUA:ARERUNGUÁ
ASUNCION:ASUNCIÓN AZNAREZ:AZNÁREZ BATOVI:BATOVÍ BELGICA:BÉLGICA BENIN:BENÍN BENITEZ:BENÍTEZ
BERNABE:BERNABÉ BRITANICA:BRITÁNICA BRITANICAS:BRITÁNICAS BRITANICO:BRITÁNICO
BRITOPOLIS:BRITÓPOLIS BURICAYUPI:BURICAYUPÍ BUTAN:BUTÁN CAIMAN:CAIMÁN CAMERUN:CAMERÚN
CAMPODONICO:CAMPODÓNICO CANADA:CANADÁ CANTON:CANTÓN CARPINTERIA:CARPINTERÍA CASERIO:CASERÍO
CEBOLLATI:CEBOLLATÍ CEILAN:CEILÁN CERAMICAS:CERÁMICAS CODIGO:CÓDIGO COLOLO:COLOLÓ
CRISTOBAL:CRISTÓBAL CUARO:CUARÓ DAYMAN:DAYMÁN DEMOCRATICA:DEMOCRÁTICA ECHEVARRIA:ECHEVARRÍA
EDEN:EDÉN ESTACION:ESTACIÓN ETIOPIA:ETIOPÍA FARIAS:FARÍAS FEDERACION:FEDERACIÓN FELIX:FÉLIX
FERNANDEZ:FERNÁNDEZ FORTIN:FORTÍN FRIGORIFICO:FRIGORÍFICO FUNDACION:FUNDACIÓN GABON:GABÓN
GALEON:GALEÓN GEOGRAFICA:GEOGRÁFICA GONZALEZ:GONZÁLEZ GUAVIYU:GUAVIYÚ GUAZU:GUAZÚ
GUAZUNAMBI:GUAZUNAMBÍ GUTIERREZ:GUTIÉRREZ HAITI:HAITÍ HEBRIDAS:HÉBRIDAS HERNANDEZ:HERNÁNDEZ
HIPICA:HÍPICA HIPICO:HÍPICO HUNGRIA:HUNGRÍA IDENTIFICACION:IDENTIFICACIÓN INDICO:ÍNDICO
INGLES:INGLÉS IPORA:IPORÁ IRAN:IRÁN ITAPEBI:ITAPEBÍ JAPON:JAPÓN KAZAJSTAN:KAZAJSTÁN
KIYU:KIYÚ LAGUNON:LAGUNÓN LIBANO:LÍBANO LOPEZ:LÓPEZ MALI:MALÍ MANDUBI:MANDUBÍ MARIA:MARÍA
MARTIN:MARTÍN MENDIZABAL:MENDIZÁBAL MEXICO:MÉXICO MONACO:MÓNACO MONICA:MÓNICA NIGER:NÍGER
NUÑEZ:NÚÑEZ OCEANIA:OCEANÍA OCEANO:OCÉANO OMAN:OMÁN OMBU:OMBÚ PACIFICO:PACÍFICO PAISES:PAÍSES
PAJARO:PÁJARO PAKISTAN:PAKISTÁN PANAMA:PANAMÁ PARIS:PARÍS PENINSULA:PENÍNSULA PEREZ:PÉREZ
PERU:PERÚ PRINCIPE:PRÍNCIPE RAIGON:RAIGÓN RAMIREZ:RAMÍREZ REGION:REGIÓN REPUBLICA:REPÚBLICA
REUNION:REUNIÓN SALOME:SALOMÉ SALOMON:SALOMÓN SOFIA:SOFÍA SUDAFRICA:SUDÁFRICA SUDAN:SUDÁN
TACUAREMBO:TACUAREMBÓ TACUARI:TACUARÍ TAIWAN:TAIWÁN TENTACION:TENTACIÓN TOME:TOMÉ
TROPEZON:TROPEZÓN TUNEZ:TÚNEZ TURKMENISTAN:TURKMENISTÁN TURQUIA:TURQUÍA UZBEKISTAN:UZBEKISTÁN
AREAS:ÁREAS VAZQUEZ:VÁZQUEZ VELAZQUEZ:VELÁZQUEZ VIBORAS:VÍBORAS VIRGENES:VÍRGENES YAGUARI:YAGUARÍ
ZAGARZAZU:ZAGARZAZÚ ÑANGAPIRE:ÑANGAPIRÉ
ACUATICA:ACUÁTICA ADMINISTRACION:ADMINISTRACIÓN AEREA:AÉREA AFILIACION:AFILIACIÓN
BASICAS:BÁSICAS CAPTACION:CAPTACIÓN CARBON:CARBÓN CAÑERIA:CAÑERÍA CERAMICA:CERÁMICA
COMISION:COMISIÓN COMUNICACION:COMUNICACIÓN CONSTRUCCION:CONSTRUCCIÓN CONYUGE:CÓNYUGE
DEPURACION:DEPURACIÓN DISTRIBUCION:DISTRIBUCIÓN DIVERSION:DIVERSIÓN DOMESTICO:DOMÉSTICO
DOMESTICOS:DOMÉSTICOS EDICION:EDICIÓN ELABORACION:ELABORACIÓN ELECTRICA:ELÉCTRICA
ELECTRICOS:ELÉCTRICOS ELIMINACION:ELIMINACIÓN ENCUADERNACION:ENCUADERNACIÓN
EXPLOTACION:EXPLOTACIÓN EXTRACCION:EXTRACCIÓN FABRICACION:FABRICACIÓN
FINANCIACION:FINANCIACIÓN GANADERIA:GANADERÍA IMPRESION:IMPRESIÓN INFORMATICA:INFORMÁTICA
INTERMEDIACION:INTERMEDIACIÓN INVESTIGACION:INVESTIGACIÓN MAMPOSTERIA:MAMPOSTERÍA
MAQUINAS:MÁQUINAS MEDICOS:MÉDICOS METALICAS:METÁLICAS METALICOS:METÁLICOS
METALIFEROS:METALÍFEROS MOVIL:MÓVIL OPTICOS:ÓPTICOS ORGANOS:ÓRGANOS PETROLEO:PETRÓLEO
PLASTICO:PLÁSTICO PRECISION:PRECISIÓN PRODUCCION:PRODUCCIÓN PUBLICA:PÚBLICA PUBLICO:PÚBLICO
QUIMICOS:QUÍMICOS RAZON:RAZÓN REPARACION:REPARACIÓN REPRODUCCION:REPRODUCCIÓN SEGUN:SEGÚN
TELEVISION:TELEVISIÓN TUBERIA:TUBERÍA VEHICULOS:VEHÍCULOS VIA:VÍA VIDRIERIA:VIDRIERÍA
""".split())}

# Palabras que el INE escribe a veces con tilde y a veces sin, donde la forma con
# tilde NO vale para todos los usos: se dejan como vienen.
NO_GENERALIZAR = {"MAS", "SOLO", "ESTA", "ESTE", "SI", "EL", "TU", "MI", "DE", "SE", "TE"}

# Siglas: van siempre en mayúsculas.
SIGLAS = {"ANCAP", "CALNU", "CAINSA", "MEVIR", "UTE", "OSE", "INIA", "AFE", "INE", "UTU", "BPS",
          "EE", "UU", "KM", "PNR", "CAPI", "CAWI", "CATI", "N/A", "NS", "NC", "NR"}
# Artículos, preposiciones y conjunciones: en minúscula dentro de un nombre propio.
MENORES = {"DE", "DEL", "Y", "E", "EN", "A", "AL", "CON", "SIN", "POR", "O", "U", "SOBRE"}
ARTICULOS = {"EL", "LA", "LOS", "LAS"}
# Tras una de estas, el artículo va en minúscula: 'de la', 'a los', 'y las'.
ENLACES = {"DE", "A", "EN", "CON", "POR", "SIN", "SOBRE", "Y", "E", "O"}
# Un "nombre" que empieza así no es un nombre propio sino un rótulo genérico
# ('DEPARTAMENTO IGNORADO', 'SIN ESPECIFICAR'): va como etiqueta.
GENERICOS = ("NO ", "SIN ", "IGNORAD", "OTROS", "OTRAS", "OTRO ", "OTRA ", "RESTO", "FUERA ",
             "DEPARTAMENTO ", "DEPTO ", "CODIGO ", "CÓDIGO ", "AQUI ", "ZONA RURAL", "LOCALIDAD NO",
             "ZONAS FRANCAS", "N/A", "LOCALIDAD IGNORAD")
ROMANOS = re.compile(r"^(?=[IVX]{2,}$)(X{0,3})(IX|IV|V?I{0,3})$")
LETRA = "A-ZÁÉÍÓÚÜÑ"
PALABRA = re.compile(r"[%s]+" % LETRA)


def sin_tildes(s):
    """Clave de comparación: mayúsculas, sin tildes (la Ñ se conserva)."""
    s = s.upper().replace("Ñ", "\0")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return s.replace("\0", "Ñ")


def es_mayusculas(s):
    """Texto en mayúsculas sostenidas, con tres letras o más en total."""
    return (isinstance(s, str) and not re.search(r"[a-záéíóúüñ]", s)
            and len(re.findall(r"[%s]" % LETRA, s)) >= 3)


def reparar_enie(s, claves_conocidas):
    """Eñes rotas en la carga del INE: '\\' y '¥' siempre son Ñ; un '-' entre dos
    letras lo es solo si con Ñ el nombre existe en otra tabla (BA-ADOS -> BAÑADOS,
    pero 'DEPTO IGNORADO - LOCALIDAD IGNORADA' y 'GUINEA-BISSAU' no se tocan). El
    archivo de 2004 rompió también una N: 'PASO DE LAS DURA-AS' es 'DURANAS' en el
    catálogo de barrios, así que se prueba con Ñ y después con N."""
    s = s.replace("\\", "Ñ").replace("¥", "Ñ")
    if re.search(r"[%s]-[%s]" % (LETRA, LETRA), s):
        for letra in ("Ñ", "N"):
            candidato = re.sub(r"(?<=[%s])-(?=[%s])" % (LETRA, LETRA), letra, s)
            if sin_tildes(candidato) in claves_conocidas:
                return candidato
    return s


def construir(tildes):
    def con_tilde(palabra):
        return tildes.get(palabra, palabra)

    def nombre_propio(s):
        trozos = [t for t in re.split(r"([%s]+)" % LETRA, s) if t]
        partes, inicio, anterior = [], True, ""
        for i, trozo in enumerate(trozos):
            if not PALABRA.fullmatch(trozo):
                partes.append(trozo)
                # tras coma, paréntesis, comillas, punto y coma, barra o guion suelto
                # empieza otro nombre ('Pinares - Las Delicias')
                if re.search(r"[,(;/\"“]| - ", trozo):
                    inicio = True
                elif re.search(r"\d", trozo):
                    inicio = False                   # '18 de Julio': el número ya abrió el nombre
                continue
            previo = trozos[i - 1] if i else ""
            siguiente = trozos[i + 1] if i + 1 < len(trozos) else ""
            if trozo in SIGLAS or ROMANOS.match(trozo):
                partes.append(trozo)
            elif anterior == "MUNICIPIO" and len(trozo) <= 2:
                partes.append(trozo)                 # 'Municipio A', 'Municipio CH'
            elif len(trozo) == 1 and (siguiente.startswith(".") or previo.endswith(".")):
                partes.append(trozo)                 # inicial: 'S.A.'
            elif trozo in ("HOY", "EX") and partes:
                partes.append(trozo.lower())         # '(hoy Myanmar)', '(ex Dahomey)'
                anterior = trozo
                continue                             # el nombre empieza en la palabra siguiente
            elif trozo in ARTICULOS and not inicio:
                # El artículo va en minúscula solo si lo trae una preposición ('Paso de
                # la Cadena'); si no, es parte del nombre ('Barrio La Lucha').
                partes.append(trozo.lower() if anterior in ENLACES else trozo[0] + trozo[1:].lower())
            elif trozo in MENORES and not inicio:
                partes.append(trozo.lower())
            elif len(trozo) == 1 and not inicio:
                partes.append(trozo)                 # 'Ruta 8 KM 12 A'
            else:
                t = con_tilde(trozo)
                partes.append(t[0] + t[1:].lower())
            inicio = False
            anterior = trozo
        return "".join(partes).replace("(Sin Especificar)", "(sin especificar)")

    def etiqueta(s, propios=frozenset()):
        partes, inicio = [], True
        for trozo in re.split(r"([%s]+)" % LETRA, s):
            if not trozo:
                continue
            if not PALABRA.fullmatch(trozo):
                partes.append(trozo)
                if re.search(r"\. ", trozo):
                    inicio = True                    # tras punto y espacio empieza otra oración
                continue
            if trozo in SIGLAS or (len(trozo) >= 3 and not re.search(r"[AEIOUÁÉÍÓÚ]", trozo)):
                partes.append(trozo)                     # sigla o abreviatura sin vocales
            else:
                t = con_tilde(trozo)
                if inicio or trozo in propios:
                    partes.append(t[0] + t[1:].lower())
                else:
                    partes.append(t.lower())
            inicio = False
        return "".join(partes)

    return nombre_propio, etiqueta


def leer_bases():
    import duckdb
    from comun import nomenclator as nom
    nombres, etiquetas, origen = {}, {}, {}
    rutas = {}
    for censo, ruta in nom.BASES.items():
        rutas[os.path.basename(ruta).rsplit(".", 1)[0]] = os.path.splitext(ruta)[0] + ".duckdb"

    def leer(lista, destino, clase):
        for censo, base, tabla, col in lista:
            cx = duckdb.connect(rutas[base], read_only=True)
            try:
                filas = cx.execute('SELECT DISTINCT "%s" FROM "%s" WHERE "%s" IS NOT NULL'
                                   % (col, tabla, col)).fetchall()
            except duckdb.Error:
                filas = []                               # la tabla no está en esta base
            finally:
                cx.close()
            for (v,) in filas:
                if isinstance(v, str) and es_mayusculas(v):
                    destino[v] = clase
                    origen.setdefault(v, set()).add("%s:%s.%s" % (censo, tabla, col))

    leer(NOMBRES_EN, nombres, "nombre")
    leer(ETIQUETAS_EN, etiquetas, "etiqueta")
    for archivo, props in GEOJSON:
        ruta = os.path.join(AQUI, archivo)
        if not os.path.exists(ruta):
            continue
        with open(ruta, encoding="utf-8") as fh:
            for feat in json.load(fh).get("features", []):
                for p in props:
                    v = (feat.get("properties") or {}).get(p)
                    if isinstance(v, str) and es_mayusculas(v):
                        nombres[v] = "nombre"
                        origen.setdefault(v, set()).add("mapa:%s.%s" % (os.path.basename(archivo), p))
    return nombres, etiquetas, origen


def tildes_del_ine(textos):
    """Palabras que el INE escribe con tilde en alguna tabla: valen para la misma
    palabra donde vino sin tilde. Si una misma forma sin tilde aparece con dos
    acentuaciones distintas, no se generaliza ninguna."""
    vistas = {}
    for t in textos:
        for p in PALABRA.findall(t):
            if re.search(r"[ÁÉÍÓÚ]", p):
                vistas.setdefault(sin_tildes(p), set()).add(p)
    return {k: next(iter(v)) for k, v in vistas.items()
            if len(v) == 1 and k not in NO_GENERALIZAR}


def generar():
    nombres, etiquetas, origen = leer_bases()
    del_ine = tildes_del_ine(list(nombres) + list(etiquetas))
    tildes = dict(del_ine)
    tildes.update(TILDES)                    # lo declarado manda si coincidiera
    nombre_propio, etiqueta = construir(tildes)

    claves = {sin_tildes(n) for n in nombres}
    # Palabras sueltas que son nombre propio (departamentos y países de una palabra):
    # conservan la mayúscula dentro de una etiqueta ('Nacidos en Uruguay').
    propios = frozenset(
        n for n in nombres if PALABRA.fullmatch(n) and len(n) > 3
        and any(("paises" in o or "departament" in o or "dpto" in o or "depto" in o) for o in origen[n]))

    salida_n, salida_e, revision = {}, {}, []
    for crudo in sorted(nombres):
        reparado = reparar_enie(crudo, claves)
        generico = reparado.startswith(GENERICOS) or reparado in ("RURAL", "IGNORADO")
        prolijo = etiqueta(reparado, propios) if generico else nombre_propio(reparado)
        salida_n[crudo] = prolijo
        revision.append(("nombre", crudo, prolijo, "; ".join(sorted(origen[crudo]))))
    for crudo in sorted(etiquetas):
        if crudo in salida_n:
            continue
        prolijo = etiqueta(crudo, propios)
        salida_e[crudo] = prolijo
        revision.append(("etiqueta", crudo, prolijo, "; ".join(sorted(origen[crudo]))))

    # Correcciones declaradas: mandan sobre la regla. Un texto corregido que esta base
    # no trae (un catálogo todavía sin cargar) se agrega igual, para que la tabla sea la
    # misma en todos los árboles.
    corr = {}
    if os.path.exists(CORRECCIONES):
        with open(CORRECCIONES, encoding="utf-8") as fh:
            corr = json.load(fh)
    # No son nombres propios: son la marca de un código que el catálogo del INE no trae
    # (datos/cargar_paises_1996.py). Van como oración, no con Mayúsculas De Nombre.
    for crudo in list(salida_n):
        if crudo.startswith("PAÍS SIN CATALOGAR (CÓDIGO "):
            salida_n[crudo] = "País sin catalogar (código %s" % crudo.split("CÓDIGO ")[1]
    for crudo, prolijo in (corr.get("nombres") or {}).items():
        salida_n[crudo] = prolijo
    for crudo, prolijo in (corr.get("etiquetas") or {}).items():
        (salida_n if crudo in salida_n else salida_e)[crudo] = prolijo
    corregidos = dict(corr.get("etiquetas") or {}, **(corr.get("nombres") or {}))
    revision = [(clase, crudo, corregidos.get(crudo, prolijo), donde)
                for clase, crudo, prolijo, donde in revision]

    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump({"nombres": salida_n, "etiquetas": salida_e, "tildes": tildes,
                   "por_variable": corr.get("por_variable") or {},
                   "denominaciones": corr.get("denominaciones") or {}},
                  fh, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return salida_n, salida_e, revision, del_ine


if __name__ == "__main__":
    n, e, revision, del_ine = generar()
    destino = sys.argv[1] if len(sys.argv) > 1 else None
    if destino:
        with open(destino, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["clase", "como viene en la base", "como se muestra", "dónde aparece"])
            w.writerows(revision)
    print("nombres: %d · etiquetas: %d · tildes tomadas del INE: %d · declaradas: %d"
          % (len(n), len(e), len(del_ine), len(TILDES)))
    print("escrito:", SALIDA)
