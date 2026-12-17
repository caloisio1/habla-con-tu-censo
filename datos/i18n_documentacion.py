"""Traducciones de la DOCUMENTACIÓN de cada censo (lo que muestra el desplegable
«Documentación») al inglés, francés y portugués.

La documentación se genera en español (datos/generar_diccionarios.py -> dicc_*.json, clave
`doc`). Este archivo tiene la traducción de cada texto y la escribe dentro de
app/static/i18n.js, entre las marcas DOCUMENTACION. Si cambia un texto de la documentación,
`python datos/i18n_documentacion.py` avisa cuál quedó sin traducción (y hay un test).

Las cifras van escritas en el formato de cada idioma (3,163,763 / 3 163 763 / 3.163.763).
Los nombres de tablas, columnas y SQL no se traducen. El nombre oficial de cada censo queda
en español: es un nombre propio.
"""
import json, re, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CENSOS = ("1996", "2004", "2011", "2023")
CAMPOS = ("ponderacion", "unidades", "mapas", "avisos", "comun")   # + las claves y valores de `cifras`

_P = {  # nombres de los valores perdidos, como en comun/idiomas.py
    "en": {"Ignorado": "Unknown", "No sabe": "Does not know", "No corresponde": "Not applicable", "No relevado": "Not collected",
           "No recuerda": "Does not remember", "Sin dato": "No data", "Secreto estadístico": "Statistical confidentiality",
           "códigos sin etiqueta": "codes without a label"},
    "fr": {"Ignorado": "Inconnu", "No sabe": "Ne sait pas", "No corresponde": "Sans objet", "No relevado": "Non recueilli",
           "No recuerda": "Ne se souvient pas", "Sin dato": "Sans donnée", "Secreto estadístico": "Secret statistique",
           "códigos sin etiqueta": "codes sans libellé"},
    "pt": {"Ignorado": "Ignorado", "No sabe": "Não sabe", "No corresponde": "Não se aplica", "No relevado": "Não coletado",
           "No recuerda": "Não lembra", "Sin dato": "Sem dado", "Secreto estadístico": "Segredo estatístico",
           "códigos sin etiqueta": "códigos sem rótulo"},
}


def _perdidos(lista):
    """La frase de los códigos perdidos es la misma en los cuatro censos; cambia la lista."""
    es = ("Los códigos marcados como PERDIDOS (%s) no entran en los porcentajes, promedios ni tasas de su variable. "
          "El total de personas, hogares o viviendas sí los incluye, y cuando una distribución los deja afuera la "
          "respuesta avisa cuántos casos quedaron sin dato.") % ", ".join(lista)
    f = lambda l: ", ".join(_P[l][x] for x in lista)
    return es, [
        "Codes marked as MISSING (%s) are left out of the percentages, averages and rates of their variable. The total of "
        "persons, households or dwellings does include them, and when a distribution leaves them out the answer says how many "
        "cases had no data." % f("en"),
        "Les codes marqués comme MANQUANTS (%s) n’entrent pas dans les pourcentages, moyennes ni taux de leur variable. Le total "
        "de personnes, de ménages ou de logements les inclut, et lorsqu’une répartition les exclut, la réponse indique combien "
        "de cas sont restés sans donnée." % f("fr"),
        "Os códigos marcados como AUSENTES (%s) não entram nas porcentagens, médias nem taxas da sua variável. O total de "
        "pessoas, agregados familiares ou moradias os inclui, e quando uma distribuição os deixa de fora a resposta avisa quantos casos "
        "ficaram sem dado." % f("pt"),
    ]


T = dict([
    _perdidos(["Ignorado", "No sabe"]),
    _perdidos(["No corresponde", "códigos sin etiqueta"]),
    _perdidos(["No relevado", "No corresponde", "Ignorado", "Sin dato", "Secreto estadístico"]),
    _perdidos(["No corresponde", "No relevado", "Ignorado", "No recuerda"]),
])
T.update({
    # ── comunes
    "Solo se publican resultados agregados: nunca registros individuales.": [
        "Only aggregate results are published: never individual records.",
        "Seuls des résultats agrégés sont publiés : jamais d’enregistrements individuels.",
        "Só são publicados resultados agregados: nunca registros individuais."],
    "Las celdas de 1 a 4 casos se suprimen, en tablas y en mapas. En un porcentaje se suprime también cuando el numerador o su complemento es de 1 a 4 casos. Una celda sin casos no se suprime: se informa que no hay casos.": [
        "Cells with 1 to 4 cases are suppressed, in tables and maps. A percentage is also suppressed when its numerator or its complement has 1 to 4 cases. A cell with no cases is not suppressed: the answer says there are no cases.",
        "Les cellules de 1 à 4 cas sont supprimées, dans les tableaux et les cartes. Un pourcentage est aussi supprimé lorsque son numérateur ou son complément est de 1 à 4 cas. Une cellule sans cas n’est pas supprimée : la réponse indique qu’il n’y a pas de cas.",
        "As células de 1 a 4 casos são suprimidas, em tabelas e mapas. Uma porcentagem também é suprimida quando o numerador ou o seu complemento é de 1 a 4 casos. Uma célula sem casos não é suprimida: informa-se que não há casos."],
    "Las celdas de 1 a 4 casos se suprimen, en tablas y en mapas. En un porcentaje se suprime también cuando el numerador o su complemento es de 1 a 4 casos. Una celda sin casos no se suprime: se informa que no hay casos. (En el censo ponderado, la supresión se evalúa sobre la cantidad de registros relevados, no sobre la cifra ponderada.)": [
        "Cells with 1 to 4 cases are suppressed, in tables and maps. A percentage is also suppressed when its numerator or its complement has 1 to 4 cases. A cell with no cases is not suppressed: the answer says there are no cases. (In the weighted census, suppression is assessed on the number of enumerated records, not on the weighted figure.)",
        "Les cellules de 1 à 4 cas sont supprimées, dans les tableaux et les cartes. Un pourcentage est aussi supprimé lorsque son numérateur ou son complément est de 1 à 4 cas. Une cellule sans cas n’est pas supprimée : la réponse indique qu’il n’y a pas de cas. (Dans le recensement pondéré, la suppression est évaluée sur le nombre d’enregistrements recensés, non sur le chiffre pondéré.)",
        "As células de 1 a 4 casos são suprimidas, em tabelas e mapas. Uma porcentagem também é suprimida quando o numerador ou o seu complemento é de 1 a 4 casos. Uma célula sem casos não é suprimida: informa-se que não há casos. (No censo ponderado, a supressão é avaliada sobre a quantidade de registros levantados, não sobre o número ponderado.)"],

    # ── 1996
    "Censo completo, sin ponderación: todas las cifras son conteos exactos.": [
        "Full census, unweighted: all figures are exact counts.",
        "Recensement complet, sans pondération : tous les chiffres sont des dénombrements exacts.",
        "Censo completo, sem ponderação: todos os números são contagens exatas."],
    "Personas": ["Persons", "Personnes", "Pessoas"],
    "Hogares": ["Households", "Ménages", "Agregados familiares"],
    "Viviendas": ["Dwellings", "Logements", "Moradias"],
    "Viviendas ocupadas": ["Occupied dwellings", "Logements occupés", "Moradias ocupadas"],
    "1.126.502 (182.708 desocupadas)": ["1,126,502 (182,708 vacant)", "1\u202f126\u202f502 (182\u202f708 vacants)", "1.126.502 (182.708 desocupadas)"],
    "Personas: COUNT(*) sobre personas_1996. Hogares: COUNT(DISTINCT hogar_key). Viviendas: tabla viviendas_1996.": [
        "Persons: COUNT(*) on personas_1996. Households: COUNT(DISTINCT hogar_key). Dwellings: table viviendas_1996.",
        "Personnes : COUNT(*) sur personas_1996. Ménages : COUNT(DISTINCT hogar_key). Logements : table viviendas_1996.",
        "Pessoas: COUNT(*) sobre personas_1996. Agregados familiares: COUNT(DISTINCT hogar_key). Moradias: tabela viviendas_1996."],
    "Departamento, sección censal y barrio de Montevideo.": [
        "Department, census section and neighbourhood of Montevideo.",
        "Département, section de recensement et quartier de Montevideo.",
        "Departamento, seção censitária e bairro de Montevideo."],
    "No se pueden unir personas_1996 y viviendas_1996: son universos distintos. Las variables de vivienda ya están copiadas en la tabla de personas.": [
        "personas_1996 and viviendas_1996 cannot be joined: they are different universes. The dwelling variables are already copied into the persons table.",
        "personas_1996 et viviendas_1996 ne peuvent pas être jointes : ce sont des univers différents. Les variables de logement sont déjà copiées dans la table des personnes.",
        "Não é possível unir personas_1996 e viviendas_1996: são universos distintos. As variáveis de moradia já estão copiadas na tabela de pessoas."],
    "El código de barrio se guarda sin cero a la izquierda ('1') y el nomenclátor con cero ('01'): el join va con CAST a entero en las dos patas.": [
        "The neighbourhood code is stored without a leading zero ('1') and the gazetteer with one ('01'): the join uses CAST to integer on both sides.",
        "Le code de quartier est stocké sans zéro initial ('1') et la nomenclature avec zéro ('01') : la jointure se fait avec CAST en entier des deux côtés.",
        "O código de bairro é guardado sem zero à esquerda ('1') e o nomenclátor com zero ('01'): o join vai com CAST para inteiro nos dois lados."],
    "edad = 99 es el tope de la variable, no un código de no respuesta.": [
        "edad = 99 is the top value of the variable, not a non-response code.",
        "edad = 99 est la valeur maximale de la variable, non un code de non-réponse.",
        "edad = 99 é o teto da variável, não um código de não resposta."],

    # ── 2004
    "Censo de conteo, sin ponderación: todas las cifras son conteos exactos.": [
        "Count census, unweighted: all figures are exact counts.",
        "Recensement de dénombrement, sans pondération : tous les chiffres sont des dénombrements exacts.",
        "Censo de contagem, sem ponderação: todos os números são contagens exatas."],
    "Una sola tabla (censo2004) con banderas de registro: personas WHERE per=1, hogares WHERE hog=1, viviendas WHERE viv=1.": [
        "A single table (censo2004) with record flags: persons WHERE per=1, households WHERE hog=1, dwellings WHERE viv=1.",
        "Une seule table (censo2004) avec des indicateurs d’enregistrement : personnes WHERE per=1, ménages WHERE hog=1, logements WHERE viv=1.",
        "Uma única tabela (censo2004) com marcadores de registro: pessoas WHERE per=1, agregados familiares WHERE hog=1, moradias WHERE viv=1."],
    "Es un CONTEO: releva solo geografía, vivienda, hogar, sexo y edad. No tiene educación, ocupación, migración ni ascendencia.": [
        "It is a COUNT: it covers only geography, dwelling, household, sex and age. It has no education, occupation, migration or ancestry.",
        "C’est un DÉNOMBREMENT : il ne couvre que la géographie, le logement, le ménage, le sexe et l’âge. Il ne contient ni éducation, ni profession, ni migration, ni ascendance.",
        "É uma CONTAGEM: levanta apenas geografia, moradia, agregado familiar, sexo e idade. Não tem educação, ocupação, migração nem ascendência."],
    "El 0 significa NO APLICA, no una categoría.": [
        "0 means NOT APPLICABLE, not a category.",
        "Le 0 signifie SANS OBJET, non une catégorie.",
        "O 0 significa NÃO SE APLICA, não uma categoria."],
    "Sin filtrar la bandera correspondiente la tabla repite los datos de la vivienda en cada persona y las cifras salen infladas.": [
        "Without filtering by the corresponding flag, the table repeats the dwelling data for every person and the figures come out inflated.",
        "Sans filtrer l’indicateur correspondant, la table répète les données du logement pour chaque personne et les chiffres sont gonflés.",
        "Sem filtrar o marcador correspondente, a tabela repete os dados da moradia em cada pessoa e os números saem inflados."],

    # ── 2011
    "Conteos exactos de los microdatos (sin ponderación).": [
        "Exact counts from the microdata (unweighted).",
        "Dénombrements exacts des microdonnées (sans pondération).",
        "Contagens exatas dos microdados (sem ponderação)."],
    "Población contabilizada (INE)": ["Counted population (INE)", "Population comptabilisée (INE)", "População contabilizada (INE)"],
    "Población censada": ["Enumerated population", "Population recensée", "População recenseada"],
    "Imputadas por moradores ausentes": ["Imputed for absent residents", "Imputées pour occupants absents", "Imputadas por moradores ausentes"],
    "Registros en la base": ["Records in the database", "Enregistrements dans la base", "Registros na base"],
    "Variables": ["Variables", "Variables", "Variáveis"],
    "145 del INE + 10 derivadas": ["145 from INE + 10 derived", "145 de l’INE + 10 dérivées", "145 do INE + 10 derivadas"],
    "Personas: COUNT(*). Hogares: COUNT(DISTINCT hogar_key). Viviendas: COUNT(DISTINCT vivienda_key).": [
        "Persons: COUNT(*). Households: COUNT(DISTINCT hogar_key). Dwellings: COUNT(DISTINCT vivienda_key).",
        "Personnes : COUNT(*). Ménages : COUNT(DISTINCT hogar_key). Logements : COUNT(DISTINCT vivienda_key).",
        "Pessoas: COUNT(*). Agregados familiares: COUNT(DISTINCT hogar_key). Moradias: COUNT(DISTINCT vivienda_key)."],
    "Departamento, sección censal, barrio de Montevideo y CCZ.": [
        "Department, census section, neighbourhood of Montevideo and CCZ.",
        "Département, section de recensement, quartier de Montevideo et CCZ.",
        "Departamento, seção censitária, bairro de Montevideo e CCZ."],
    "La cifra oficial del censo es la población CONTABILIZADA: 3.286.314 personas (los 3.252.091 censados más 34.223 imputados en viviendas con moradores ausentes). La base cargada tiene 3.285.877 registros, que son TODAS las filas del archivo público de microdatos, el 99,987% de esa cifra: el archivo publicado por el INE ya trae 437 registros menos que el total contabilizado (ver datos/NOTAS_CALIDAD.md). Las respuestas son conteos sobre los microdatos, no los tabulados oficiales.": [
        "The official census figure is the COUNTED population: 3,286,314 persons (the 3,252,091 enumerated plus 34,223 imputed in dwellings with absent residents). The loaded database has 3,285,877 records, which are ALL the rows of the public microdata file, 99.987% of that figure: the file published by INE already has 437 fewer records than the counted total (see datos/NOTAS_CALIDAD.md). The answers are counts on the microdata, not the official tabulations.",
        "Le chiffre officiel du recensement est la population COMPTABILISÉE : 3\u202f286\u202f314 personnes (les 3\u202f252\u202f091 recensées plus 34\u202f223 imputées dans des logements dont les occupants étaient absents). La base chargée contient 3\u202f285\u202f877 enregistrements, soit TOUTES les lignes du fichier public de microdonnées, 99,987 % de ce chiffre : le fichier publié par l’INE compte déjà 437 enregistrements de moins que le total comptabilisé (voir datos/NOTAS_CALIDAD.md). Les réponses sont des dénombrements sur les microdonnées, non les tableaux officiels.",
        "O número oficial do censo é a população CONTABILIZADA: 3.286.314 pessoas (os 3.252.091 recenseados mais 34.223 imputados em moradias com moradores ausentes). A base carregada tem 3.285.877 registros, que são TODAS as linhas do arquivo público de microdados, 99,987% desse número: o arquivo publicado pelo INE já traz 437 registros a menos que o total contabilizado (ver datos/NOTAS_CALIDAD.md). As respostas são contagens sobre os microdados, não as tabulações oficiais."],
    "53 personas, en 19 hogares, tienen el cuestionario protegido por SECRETO ESTADÍSTICO: de ellas solo constan departamento, sexo y el hogar al que pertenecen. Suman a la población total pero quedan fuera de cualquier otro corte, igual que cualquier dato faltante.": [
        "53 persons, in 19 households, have their questionnaire protected by STATISTICAL CONFIDENTIALITY: only their department, sex and household are recorded. They count towards the total population but are left out of any other breakdown, like any missing data.",
        "53 personnes, dans 19 ménages, ont leur questionnaire protégé par le SECRET STATISTIQUE : seuls leur département, leur sexe et leur ménage sont enregistrés. Elles comptent dans la population totale mais sont exclues de toute autre ventilation, comme toute donnée manquante.",
        "53 pessoas, em 19 agregados familiares, têm o questionário protegido por SEGREDO ESTATÍSTICO: delas constam apenas departamento, sexo e o agregado familiar a que pertencem. Somam à população total, mas ficam fora de qualquer outro recorte, como qualquer dado faltante."],
    "Las variables de hogar y de vivienda se repiten en cada integrante: para contar hogares o viviendas es obligatorio COUNT(DISTINCT ...).": [
        "Household and dwelling variables are repeated for every member: to count households or dwellings, COUNT(DISTINCT ...) is mandatory.",
        "Les variables de ménage et de logement sont répétées pour chaque membre : pour compter des ménages ou des logements, COUNT(DISTINCT ...) est obligatoire.",
        "As variáveis de agregado familiar e de moradia se repetem em cada integrante: para contar agregados familiares ou moradias é obrigatório COUNT(DISTINCT ...)."],
    "Para contar afrodescendientes va asc_afro, que es la MENCIÓN de ascendencia afro. asc_principal es otra variable: la responden todas las personas que declararon al menos una ascendencia, y da menos afrodescendientes porque solo cuenta a quienes eligieron esa como la principal.": [
        "To count Afro-descendants, asc_afro is used, which is the MENTION of Afro ancestry. asc_principal is a different variable: it is answered by everyone who declared at least one ancestry, and it gives fewer Afro-descendants because it only counts those who chose that one as their main ancestry.",
        "Pour compter les afrodescendants, on utilise asc_afro, qui est la MENTION d’ascendance afro. asc_principal est une autre variable : y répondent toutes les personnes ayant déclaré au moins une ascendance, et elle donne moins d’afrodescendants car elle ne compte que celles qui l’ont choisie comme ascendance principale.",
        "Para contar afrodescendentes usa-se asc_afro, que é a MENÇÃO de ascendência afro. asc_principal é outra variável: respondem todas as pessoas que declararam ao menos uma ascendência, e dá menos afrodescendentes porque só conta quem escolheu essa como a principal."],

    # ── 2023
    "Censo PONDERADO: las cifras de personas y de hogares son estimaciones, calculadas con el ponderador W del INE. Las viviendas son recuentos sin ponderar: la tabla de viviendas no tiene ponderador.": [
        "WEIGHTED census: the figures for persons and households are estimates, calculated with INE’s weight W. Dwellings are unweighted counts: the dwellings table has no weight.",
        "Recensement PONDÉRÉ : les chiffres de personnes et de ménages sont des estimations, calculées avec le poids W de l’INE. Les logements sont des dénombrements non pondérés : la table des logements n’a pas de poids.",
        "Censo PONDERADO: os números de pessoas e de agregados familiares são estimativas, calculadas com o ponderador W do INE. As moradias são contagens não ponderadas: a tabela de moradias não tem ponderador."],
    "3.499.451 (estimación ponderada)": ["3,499,451 (weighted estimate)", "3\u202f499\u202f451 (estimation pondérée)", "3.499.451 (estimativa ponderada)"],
    "1.376.921 (estimación ponderada)": ["1,376,921 (weighted estimate)", "1\u202f376\u202f921 (estimation pondérée)", "1.376.921 (estimativa ponderada)"],
    "Hogares registrados": ["Recorded households", "Ménages enregistrés", "Agregados familiares registrados"],
    "1.255.062 (recuento sin ponderar)": ["1,255,062 (unweighted count)", "1\u202f255\u202f062 (dénombrement non pondéré)", "1.255.062 (contagem não ponderada)"],
    "1.659.044 (recuento sin ponderar)": ["1,659,044 (unweighted count)", "1\u202f659\u202f044 (dénombrement non pondéré)", "1.659.044 (contagem não ponderada)"],
    "Registros censados": ["Enumerated records", "Enregistrements recensés", "Registros recenseados"],
    "Personas: SUM(W), nunca COUNT(*). Hogares: se suma el ponderador de cada hogar una sola vez (COUNT(DISTINCT hogar_key) da el recuento sin ponderar). Viviendas: COUNT(*) sobre viviendas_2023.": [
        "Persons: SUM(W), never COUNT(*). Households: the weight of each household is added only once (COUNT(DISTINCT hogar_key) gives the unweighted count). Dwellings: COUNT(*) on viviendas_2023.",
        "Personnes : SUM(W), jamais COUNT(*). Ménages : le poids de chaque ménage est additionné une seule fois (COUNT(DISTINCT hogar_key) donne le dénombrement non pondéré). Logements : COUNT(*) sur viviendas_2023.",
        "Pessoas: SUM(W), nunca COUNT(*). Agregados familiares: soma-se o ponderador de cada agregado familiar uma única vez (COUNT(DISTINCT hogar_key) dá a contagem não ponderada). Moradias: COUNT(*) sobre viviendas_2023."],
    "Departamentos, secciones censales, segmentos censales, localidades, y barrios de Montevideo.": [
        "Departments, census sections, census segments, localities, and neighbourhoods of Montevideo.",
        "Départements, sections de recensement, segments de recensement, localités et quartiers de Montevideo.",
        "Departamentos, seções censitárias, segmentos censitários, localidades e bairros de Montevideo."],
    "No se pueden unir personas_2023 y viviendas_2023: universos distintos (el INE lo desaconseja).": [
        "personas_2023 and viviendas_2023 cannot be joined: different universes (INE advises against it).",
        "personas_2023 et viviendas_2023 ne peuvent pas être jointes : univers différents (l’INE le déconseille).",
        "Não é possível unir personas_2023 e viviendas_2023: universos distintos (o INE desaconselha)."],
})


def textos_mostrados():
    """Cada texto de la documentación que la página muestra, salvo los números solos."""
    vistos = []
    for c in CENSOS:
        doc = json.loads((RAIZ / "app/static/dicc" / ("dicc_%s.json" % c)).read_text(encoding="utf-8"))["doc"]
        for campo in CAMPOS:
            v = doc.get(campo)
            vistos += v if isinstance(v, list) else ([v] if v else [])
        for clave, valor in doc.get("cifras") or []:
            vistos += [clave, valor]
    return [t for t in dict.fromkeys(vistos) if not re.fullmatch(r"[\d.]+", t)]


def faltantes():
    return [t for t in textos_mostrados() if t not in T]


INI, FIN = "  // ── DOCUMENTACION (generado por datos/i18n_documentacion.py: no editar a mano)\n", "  // ── FIN DOCUMENTACION\n"


def escribir():
    p = RAIZ / "app/static/i18n.js"
    s = p.read_text(encoding="utf-8")
    usados = textos_mostrados()
    bloque = INI + "".join("  %s: %s,\n" % (json.dumps(t, ensure_ascii=False), json.dumps(T[t], ensure_ascii=False))
                           for t in usados if t in T) + FIN
    s = s[:s.index(INI)] + bloque + s[s.index(FIN) + len(FIN):]
    p.write_text(s, encoding="utf-8")
    return len(usados)


if __name__ == "__main__":
    f = faltantes()
    for t in f:
        print("SIN TRADUCCIÓN:", t)
    if f:
        sys.exit(1)
    print("documentación: %d textos traducidos y escritos en app/static/i18n.js" % escribir())
