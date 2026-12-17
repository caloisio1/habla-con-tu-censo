#!/usr/bin/env python3
"""bateria_censos.py — Batería de regresión de los CUATRO censos.

Antes de este trabajo solo el Censo 2023 tenía una batería de punta a punta; 1996
y 2004 tenían verificación de la base pero no del motor, y 2011 no tenía ninguna.
Justamente por eso el fan-out del nomenclátor de 1996 —que inflaba el total del
país un 416 %— pudo llegar a producción sin que nada lo detectara.

Dos capas:

  CAPA A (determinista, sin modelo, segundos): las cifras ancla de cada censo por
         SQL directo, más los controles del módulo compartido. Es la que tiene que
         estar VERDE sí o sí antes de cualquier despliegue.

  CAPA B (extremo a extremo, con modelo): las preguntas de los tres bugs del INE
         en los cuatro censos. Cuesta tokens y tarda; se corre antes de desplegar.

Uso:  bateria_censos.py [A|B|AB]     (por defecto A)
"""
import json
import os
import sys
import time

import usage_log   # telemetría: la batería se marca aparte

AQUI = os.path.dirname(os.path.abspath(__file__))
os.chdir(AQUI)
sys.path.insert(0, AQUI)

from comun import formato
from comun import (edad, ejecutor, indicadores, nomenclator as nom, pipeline, rechazos,
                   supresion)
from comun.resolver import (AMBIGUO, FRAGMENTADO, NO_ENCONTRADO, OTRO_CENSO, UNICO,
                            colision_entre_tipos, resolver, tipo_declarado)
from comun.sql_entidades import EntidadNoResuelta, preparar_1996, resolver_en_sql

MODO = (sys.argv[1] if len(sys.argv) > 1 else "A").upper()
CENSOS = ("1996", "2004", "2011", "2023")

# ── cifras ancla, verificadas ────────────────────────────────────────────
# Las de 2023 son las publicadas por el INE y ya estaban verificadas contra ellos.
ANCLAS = {
    "1996": [("personas", "SELECT COUNT(*) FROM personas_1996", 3163763),
             ("viviendas", "SELECT COUNT(*) FROM viviendas_1996", 1126502),
             ("hogares", "SELECT COUNT(DISTINCT hogar_key) FROM personas_1996", 975056),
             # 14-dic-2026: clasificador de educación CNED-95 (tabla cned95). Todo código
             # de carrerc y de tecnsc tiene fila en el catálogo: el JOIN no pierde a nadie.
             ("carrerc: todos los códigos están en cned95",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cned95 c ON p.carrerc = c.codigo", 638596),
             ("tecnsc: todos los códigos están en cned95",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cned95 c ON p.tecnsc = c.codigo", 622321),
             # 14-dic-2026: paises_1996, un país por código. El JOIN por nacdepc || naclocc
             # no puede multiplicar personas (cod_localidad_1996 repite 21 códigos).
             ("país de nacimiento: el JOIN a paises_1996 no multiplica",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k "
              "ON p.nacdepc || p.naclocc = k.codigo WHERE p.nacdepc >= '30'", 176474),
             ("nacidos en China (las tres denominaciones)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k "
              "ON p.nacdepc || p.naclocc = k.codigo WHERE k.nombre IN ('CHINA CONTINENTAL', "
              "'CHINA TAIWAN (EX TAIWAN)', 'CHINA (SIN ESPECIFICAR)')", 254),
             ("carrerc: medicina y cirugía (65006)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cned95 c ON p.carrerc = c.codigo "
              "WHERE c.grado = '6' AND c.area = '50' AND c.descripcion = 'Programas de medicina y cirugía'",
              20609),
             # 14-dic-2026: clasificador de ocupaciones CNUO-95 (tabla cnuo96), una fila por
             # código. Antes el 31199 estaba repetido y faltaban el 99999 y otros 9 códigos:
             # el JOIN daba 1.288.575 en vez de las 1.414.005 personas con ocupación.
             ("ciuo88: todos los códigos están en cnuo96 y el JOIN no multiplica",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo",
              1414005),
             # 16-dic-2026: finalizo (13G) con sus códigos. Asisten = 1, 2 y 5 (el 5 asiste
             # sin especificar público o privado); no asisten = 3, 4 y 6.
             ("asistencia: asisten al nivel declarado (finalizo 1, 2 y 5)",
              "SELECT COUNT(*) FROM personas_1996 WHERE finalizo IN ('1','2','5')", 560279),
             ("educación: terminaron primaria, hayan seguido o no",
              "SELECT COUNT(*) FROM personas_1996 WHERE (nivel = '3' AND finalizo = '4') "
              "OR nivel IN ('4','5','6','7','8')", 1920328),
             ("educación: primaria terminada como máximo nivel",
              "SELECT COUNT(*) FROM personas_1996 WHERE nivel = '3' AND finalizo = '4'", 674731),
             ("educación: terminaron liceo o ciclo básico",
              "SELECT COUNT(*) FROM personas_1996 WHERE (nivel = '4' AND finalizo = '4') "
              "OR nivel IN ('5','6','7','8')", 742962),
             ("educación: terminaron secundaria completa (2º ciclo)",
              "SELECT COUNT(*) FROM personas_1996 WHERE (nivel = '5' AND finalizo = '4') "
              "OR nivel IN ('6','7','8')", 325480),
             ("educación: terminaron la universidad",
              "SELECT COUNT(*) FROM personas_1996 WHERE nivel = '6' AND finalizo = '4'", 82098),
             ("educación: secundaria completa, solo lo declarado (nivel 5 y finalizó)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nivel = '5' AND finalizo = '4'", 45101),
             ("educación: secundaria completa, declarada + universidad (sin docente ni militar)",
              "SELECT COUNT(*) FROM personas_1996 WHERE (nivel = '5' AND finalizo = '4') "
              "OR nivel = '6'", 248201),
             ("educación: formación docente y carrera militar o policial (parte más incierta)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nivel IN ('7','8')", 77279),
             ("educación: no terminaron primaria (no llegaron + cursan + abandonaron)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nivel IN ('1','2') OR (nivel = '3' "
              "AND finalizo IN ('1','2','3','5'))", 833383),
             ("educación: primaria indeterminada (finalizo 6 o 9, o nivel ignorado)",
              "SELECT COUNT(*) FROM personas_1996 WHERE (nivel = '3' AND finalizo IN "
              "('6','9')) OR nivel = '9'", 248640),
             ("educación: terminaron + no terminaron + indeterminados = con nivel declarado",
              "SELECT COUNT(*) FROM personas_1996 WHERE nivel IS NOT NULL", 1920328 + 833383 + 248640),
             ("educación: aestudio es generada (nivel 6, 7 y 8 = 12 + años aprobados)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nivel IN ('6','7','8') AND ultimo <> '9' "
              "AND aestudio <> '99' AND CAST(aestudio AS INTEGER) - CAST(ultimo AS INTEGER) = 12",
              264065),
             ("migración: nacidos en el exterior, todas las personas censadas",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc >= '30' AND nacdepc <> '99'", 95443),
             ("migración: nacidos en el exterior con residencia habitual en Uruguay (INE)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc >= '30' AND nacdepc <> '99' AND habdepc < '30'", 92378),
             ("migración: residentes nacidos en el exterior, hombres (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc >= '30' AND nacdepc <> '99' AND habdepc < '30' "
              "AND sexo = '1'", 42703),
             ("migración: residentes nacidos en el exterior, mujeres (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc >= '30' AND nacdepc <> '99' AND habdepc < '30' "
              "AND sexo = '2'", 49675),
             ("migración: nacidos en el exterior con residencia habitual en el exterior",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc >= '30' AND nacdepc <> '99' AND habdepc >= '30'", 3065),
             ("migración: la residencia habitual nunca es nula ni ignorada",
              "SELECT COUNT(*) FROM personas_1996 WHERE habdepc IS NULL OR habdepc = '99'", 0),
             ("migración: residentes habituales en Uruguay (denominador)",
              "SELECT COUNT(*) FROM personas_1996 WHERE habdepc < '30'", 3158098),
             ("migración: residentes nacidos en Argentina (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k ON p.nacdepc || p.naclocc = k.codigo WHERE p.habdepc < '30' AND k.nombre = 'ARGENTINA'", 26256),
             ("migración: residentes nacidos en Brasil (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k ON p.nacdepc || p.naclocc = k.codigo WHERE p.habdepc < '30' AND k.nombre = 'BRASIL'", 13521),
             ("migración: residentes nacidos en España (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k ON p.nacdepc || p.naclocc = k.codigo WHERE p.habdepc < '30' AND k.nombre = 'ESPAÑA'", 21594),
             ("migración: residentes nacidos en Italia (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k ON p.nacdepc || p.naclocc = k.codigo WHERE p.habdepc < '30' AND k.nombre = 'ITALIA'", 10193),
             ("migración: residentes nacidos en Alemania, tres denominaciones (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k ON p.nacdepc || p.naclocc "
              "= k.codigo WHERE p.habdepc < '30' AND k.nombre IN ('ALEMANIA FEDERAL', "
              "'ALEMANIA RPCA.DEMOC.', 'ALEMANIA (SIN ESPECIFICAR)')", 1666),
             ("migración: residentes nacidos en Medio Oriente (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc = '60' AND habdepc < '30'", 1797),
             ("migración: residentes nacidos en el resto de las regiones (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc IN ('70','80','90') "
              "AND habdepc < '30'", 1069),
             ("migración: la distribución por país conserva a todos los residentes",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k ON p.nacdepc || p.naclocc = k.codigo WHERE p.nacdepc >= '30' AND p.nacdepc <> '99' AND p.habdepc < '30'", 92378),
             ("migración: la distribución por país conserva a todos los censados",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k ON p.nacdepc || p.naclocc = k.codigo WHERE p.nacdepc >= '30' AND p.nacdepc <> '99'", 95443),
             ("migración: residentes con país sin catalogar, conservados con su código",
              "SELECT COUNT(*) FROM personas_1996 p JOIN paises_1996 k ON p.nacdepc || p.naclocc = k.codigo WHERE p.nacdepc >= '30' AND p.nacdepc <> '99' AND p.habdepc < '30' AND SUBSTR(k.nombre, 1, 18) = 'PAÍS SIN CATALOGAR'", 142),
             ("migración: el catálogo de países no repite códigos",
              "SELECT COUNT(*) - COUNT(DISTINCT codigo) FROM paises_1996", 0),
             ("migración: los 74 con «nació aquí» y departamento ignorado son residentes sin llegada",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacioaqui = '1' AND nacdepc = '99' "
              "AND habdepc < '30' AND llegada IS NULL", 74),
             ("migración: residentes nacidos en América (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc IN ('30','31','32','35') "
              "AND habdepc < '30'", 48242),
             ("migración: residentes nacidos en Europa (cifra oficial)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc = '40' AND habdepc < '30'", 41270),
             ("migración: % de residentes nacidos en el exterior (INE publica 2,9)",
              "SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE nacdepc >= '30' AND nacdepc <> '99') "
              "/ COUNT(*), 2) FROM personas_1996 WHERE habdepc < '30'", 2.93),
             ("migración: llegada = 99 (ignorado)",
              "SELECT COUNT(*) FROM personas_1996 WHERE llegada = '99'", 97335),
             ("migración: llegada = 99 en nacidos en el exterior",
              "SELECT COUNT(*) FROM personas_1996 WHERE llegada = '99' AND nacdepc >= '30' "
              "AND nacdepc <> '99'", 18546),
             ("migración: llegada = 99 con lugar de nacimiento ignorado",
              "SELECT COUNT(*) FROM personas_1996 WHERE llegada = '99' AND nacdepc = '99'", 78789),
             ("migración: residentes con nacimiento ignorado (78.789 + 2.291 + 74)",
              "SELECT COUNT(*) FROM personas_1996 WHERE nacdepc = '99' AND habdepc < '30'", 81154),
             ("migración: llegada solo tiene dato en residentes habituales",
              "SELECT COUNT(*) FROM personas_1996 WHERE llegada IS NOT NULL AND habdepc >= '30'", 0),
             ("migración: los años de llegada válidos nunca superan 96",
              "SELECT COUNT(*) FROM personas_1996 WHERE llegada <> '99' AND llegada > '96'", 0),
             ("diccionario: llegada declara el 99 como perdido",
              "SELECT COUNT(*) FROM diccionario_valores WHERE variable = 'llegada' AND "
              "codigo = '99' AND es_perdido = 1", 1),
             ("migración: residentes con ORIGEN conocido (74 «nació aquí» dentro, el 00 fuera)",
              "SELECT COUNT(*) FROM personas_1996 WHERE habdepc < '30' AND ((nacdepc <> '99' AND nacdepc <> '00') OR nacioaqui = '1')", 3077017),
             ("migración: % sobre residentes con origen conocido",
              "SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE nacdepc >= '30' AND nacdepc <> '99') "
              "/ COUNT(*), 2) FROM personas_1996 WHERE habdepc < '30' AND ((nacdepc <> '99' AND nacdepc <> '00') OR nacioaqui = '1')", 3.0),
             ("migración: residentes nacidos en Uruguay (con los 74 de «nació aquí»)",
              "SELECT COUNT(*) FROM personas_1996 WHERE habdepc < '30' AND "
              "(nacdepc BETWEEN '01' AND '19' OR nacioaqui = '1')", 2984639),
             ("migración: residentes con origen indeterminado",
              "SELECT COUNT(*) FROM personas_1996 WHERE habdepc < '30' AND nacdepc IN ('99', '00') "
              "AND COALESCE(nacioaqui, '') <> '1'", 81081),
             ("migración: % sobre todas las personas censadas",
              "SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE nacdepc >= '30' AND nacdepc <> '99') "
              "/ COUNT(*), 2) FROM personas_1996", 3.02),
             ("educación: años de estudio, valores efectivos de 0 a 21 (sin el 99)",
              "SELECT MAX(CAST(aestudio AS INTEGER)) FROM personas_1996 WHERE aestudio <> '99'", 21),
             ("educación: años de estudio con el 99 (NS/NC), fuera de los cálculos",
              "SELECT COUNT(*) FROM personas_1996 WHERE aestudio = '99'", 406561),
             ("migración: residentes con lugar de nacimiento conocido (denominador del %)",
              "SELECT COUNT(*) FROM personas_1996 WHERE habdepc < '30' AND nacdepc <> '99'",
              3076944),
             ("NBI: personas sin carencias en hogares particulares (sin colectivos)",
              "SELECT COUNT(*) FROM personas_1996 WHERE cant_nbi = '0' AND hogarviv <> '00'", 2497840),
             ("NBI: esas personas = integrantes de hogares cuyo jefe tiene totnbi 0",
              "SELECT COUNT(*) FROM personas_1996 WHERE hogar_key IN (SELECT hogar_key FROM "
              "personas_1996 WHERE parentesco = '01' AND totnbi = '0')", 2497840),
             ("NBI: las personas en colectivos traen 0 en cant_nbi (no es 'sin carencias')",
              "SELECT COUNT(*) FROM personas_1996 WHERE hogarviv = '00' AND cant_nbi = '0'", 52815),
             ("NBI: personas en particulares, 0 + 1 a 5 + ignorado = total",
              "SELECT COUNT(*) FILTER (WHERE cant_nbi = '0') + COUNT(*) FILTER (WHERE cant_nbi "
              "BETWEEN 1 AND 5) + COUNT(*) FILTER (WHERE cant_nbi = '9') FROM personas_1996 "
              "WHERE hogarviv <> '00'", 3110948),
             ("NBI evacuación: personas en hogares particulares con carencia",
              "SELECT COUNT(*) FROM personas_1996 WHERE evacnbi = '1' AND hogarviv <> '00'", 166649),
             ("NBI evacuación: hogares sin carencia",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco = '01' AND evacnbi = '0'", 916081),
             ("asistencia: no asisten (finalizo 3, 4 y 6)",
              "SELECT COUNT(*) FROM personas_1996 WHERE finalizo IN ('3','4','6')", 2059071),
             ("asistencia: los 7 códigos de finalizo están en el diccionario",
              "SELECT COUNT(*) FROM diccionario_valores WHERE variable = 'finalizo'", 7),
             # 16-dic-2026: tipo de hogar, contra el cuadro 8 de «La familia y el hogar» (INE).
             ("tipo de hogar: unipersonales",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipohogar = '1'", 164246),
             ("tipo de hogar: nucleares (2, 3 y 4)",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipohogar IN ('2','3','4')", 566950),
             ("tipo de hogar: extendidos (5 a 8)",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipohogar IN ('5','6','7','8')", 194870),
             ("tipo de hogar: compuestos",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipohogar = '9'", 43971),
             ("tipo de hogar: total de hogares particulares clasificados",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipohogar IS NOT NULL", 970037),
             # 16-dic-2026: totnbi vale solo en la fila del jefe (ficha del INE: JEFE=1).
             ("NBI: hogares con carencias (totnbi=1 en jefaturas)",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco = '01' AND totnbi = '1'", 151720),
             ("NBI: en las jefaturas totnbi=1 equivale a cant_nbi de 1 a 5, sin excepción",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco = '01' AND "
              "(totnbi = '1') <> (cant_nbi BETWEEN 1 AND 5)", 0),
             ("NBI: ninguna fila que no sea del jefe trae totnbi distinto de 0",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco <> '01' AND totnbi <> '0'", 0),
             ("NBI: personas en hogares con carencias (cant_nbi de 1 a 5)",
              "SELECT COUNT(*) FROM personas_1996 WHERE cant_nbi BETWEEN 1 AND 5", 604772),
             # 16-dic-2026: tipo85, tipoacti y cada indicador NBI (catálogo ANDA del INE).
             ("tipo85: compuestos con el criterio de 1985",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipo85 = '9'", 49815),
             ("tipo85: hogares que cambian de tipo respecto de tipohogar (todos pasan a 9)",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipohogar <> tipo85 AND tipo85 = '9'", 5844),
             ("tipo85: ninguno cambia hacia otro tipo que no sea compuesto",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipohogar <> tipo85 AND tipo85 <> '9'", 0),
             ("tipoacti: ocupados",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipoacti = '1'", 1283295),
             ("tipoacti: desocupados (2 y 3)",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipoacti IN ('2','3')", 157194),
             ("tipoacti: inactivos (4 a 8)",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipoacti IN ('4','5','6','7','8')", 1033169),
             ("tipoacti: población económicamente activa (1, 2 y 3)",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipoacti IN ('1','2','3')", 1440489),
             ("tipoacti: activos + inactivos, sin el 9 (denominador de las tasas)",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipoacti IN ('1','2','3','4','5','6','7','8')",
              2473658),
             ("tipoacti: el código 5 no tiene casos",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipoacti = '5'", 0),
             ("jubilados o pensionistas que estudian: jubopen = 1 y finalizo 1, 2 o 5",
              "SELECT COUNT(*) FROM personas_1996 WHERE jubopen = '1' AND finalizo IN ('1','2','5')",
              17258),
             ("tipoacti: sin dato de actividad (9)",
              "SELECT COUNT(*) FROM personas_1996 WHERE tipoacti = '9'", 51993),
             ("tipoacti: nadie menor de 12 años tiene condición de actividad",
              "SELECT COUNT(*) FROM personas_1996 WHERE edad < 12 AND tipoacti IS NOT NULL", 0),
             ("NBI vivienda: hogares con carencias",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco = '01' AND vivnbi = '1'", 23841),
             ("NBI hacinamiento: hogares con carencias",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco = '01' AND hacinbi = '1'", 64608),
             ("NBI agua potable: hogares con carencias",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco = '01' AND agponbi = '1'", 36663),
             ("NBI evacuación: hogares con carencias",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco = '01' AND evacnbi = '1'", 53956),
             ("NBI energía eléctrica: hogares con carencias",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco = '01' AND enernbi = '1'", 39433),
             ("NBI hacinamiento: personas",
              "SELECT COUNT(*) FROM personas_1996 WHERE hacinbi = '1'", 373331),
             ("NBI: cant_nbi es la suma de los cinco indicadores (o 9 si es ignorado)",
              "SELECT COUNT(*) FROM personas_1996 WHERE cant_nbi <> 9 AND cant_nbi <> "
              "(vivnbi='1')::INT + (hacinbi='1')::INT + (agponbi='1')::INT + (evacnbi='1')::INT "
              "+ (enernbi='1')::INT", 0),
             ("NBI: los indicadores y cant_nbi no varían dentro de un hogar particular",
              "SELECT COUNT(*) FROM (SELECT hogar_key FROM personas_1996 WHERE hogarviv <> '00' "
              "GROUP BY 1 HAVING COUNT(DISTINCT vivnbi || hacinbi || agponbi || evacnbi || enernbi "
              "|| cant_nbi::VARCHAR) > 1)", 0),
             ("NBI: los 453.052 no jefes de hogares con carencias (totnbi=0, cant_nbi 1 a 5)",
              "SELECT COUNT(*) FROM personas_1996 WHERE parentesco <> '01' AND totnbi = '0' "
              "AND cant_nbi BETWEEN 1 AND 5", 453052),
             ("códigos 1996: las 11 variables tienen sus códigos en el diccionario",
              "SELECT COUNT(DISTINCT variable) FROM diccionario_valores WHERE variable IN "
              "('finalizo','tipohogar','tipo85','tipoacti','vivnbi','hacinbi','agponbi','evacnbi',"
              "'enernbi','totnbi','cant_nbi')", 11),
             ("ocupación: no declara (99999), fuera de los grupos",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.descripcion = 'No declara ocupación' AND k.gran_grupo IS NULL", 126100),
             ("ocupación: gran grupo 2, profesionales",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.gran_grupo = '2' AND k.en_clasificador = 'Sí'", 100811),
             # 15-dic-2026: equivalencia CNUO-95 -> gran grupo CIUO-08 (la del Censo 2023).
             ("ocupación: todo código del manual tiene gran grupo CIUO-08",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.ciuo08_gran_grupo IS NOT NULL", 1287797),
             ("ocupación: gran grupo CIUO-08 2, profesionales",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.ciuo08_gran_grupo = '2'", 107787),
             ("ocupación: gran grupo CIUO-08 5, servicios y vendedores",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.ciuo08_gran_grupo_nombre = 'Trabajadores de los servicios y "
              "vendedores de comercios y mercados'", 285429),
             ("ocupación: subgrupo CIUO-08 asignado (2 y 3 dígitos)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.ciuo08_subgrupo IS NOT NULL AND k.ciuo08_subgrupo_principal IS NOT NULL",
              1287797),
             ("ocupación: subgrupo CIUO-08 911, limpiadores y asistentes domésticos",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.ciuo08_subgrupo = '911'", 125087),
             ("ocupación: grupo primario CIUO-08 asignado (4 dígitos)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.ciuo08_grupo_primario IS NOT NULL", 1287797),
             ("ocupación: grupo primario CIUO-08 9111, limpiadores y asistentes domésticos",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.ciuo08_grupo_primario_nombre = 'Limpiadores y asistentes domésticos'",
              93921),
             ("ocupación: el grupo primario CIUO-08 cuelga de su subgrupo",
              "SELECT COUNT(*) FROM cnuo96 WHERE ciuo08_grupo_primario IS NOT NULL AND NOT "
              "starts_with(ciuo08_grupo_primario, ciuo08_subgrupo)", 0),
             ("ocupación: los tres niveles CIUO-08 son coherentes entre sí",
              "SELECT COUNT(*) FROM cnuo96 WHERE ciuo08_subgrupo IS NOT NULL AND NOT "
              "(starts_with(ciuo08_subgrupo, ciuo08_subgrupo_principal) AND "
              "starts_with(ciuo08_subgrupo_principal, ciuo08_gran_grupo))", 0),
             # 15-dic-2026: clasificador de ramas de actividad (tabla ciiu3, CIIU Rev. 3
             # adaptada a Uruguay). Todo código de ciur3 tiene fila y el JOIN no multiplica.
             ("ciur3: todos los códigos están en ciiu3 y el JOIN no multiplica",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo", 1414005),
             ("rama: construcción (sección F)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.seccion = 'F'", 85795),
             ("rama: industrias manufactureras (sección D)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.seccion = 'D'", 214590),
             ("rama: actividades no bien especificadas no tienen sección",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.seccion IS NULL", 156889),
             ("rama: obras de arquitectura (denominación del manual)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.denominacion = 'Obras de arquitectura'", 53219),
             # 17-dic-2026: sección de la CIIU Rev. 4 para cada rama (tabla de correspondencia
             # del INE, sin repartir) y nombres de la CIIU Rev. 2 hasta división.
             ("rama Rev. 4: personas con sección única",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.ciiu4_seccion IS NOT NULL", 1139787),
             ("rama Rev. 4: construcción (sección F)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.ciiu4_seccion = 'F'", 85795),
             ("rama Rev. 4: construcción entre los ocupados",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.ciiu4_seccion = 'F' AND p.tipoacti = '1'", 74117),
             ("rama Rev. 4: sin sección única (no se reparte)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.ciiu4_seccion_nombre = 'Sin sección única en la CIIU Rev. 4'", 110678),
             ("rama Rev. 4: sin correspondencia en la tabla del INE",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
              "WHERE k.ciiu4_seccion_nombre = 'Sin correspondencia en la CIIU Rev. 4'", 6651),
             ("rama Rev. 4: 21 secciones",
              "SELECT COUNT(DISTINCT ciiu4_seccion) FROM ciiu3", 21),
             ("ciur2: todos los códigos están en ciiu2 y el JOIN no multiplica",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu2 k ON p.ciur2 = k.codigo", 1414005),
             ("ciur2: personas con división de la CIIU Rev. 2 de Naciones Unidas",
              "SELECT COUNT(*) FROM personas_1996 p JOIN ciiu2 k ON p.ciur2 = k.codigo "
              "WHERE k.division_en_documento", 1327659),
             ("ocupación: albañil de construcción (denominación completa)",
              "SELECT COUNT(*) FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
              "WHERE k.descripcion = 'Albañil de construcción'", 37981)],
    "2004": [("personas", "SELECT COUNT(*) FROM censo2004 WHERE per=1", 3241003),
             ("viviendas", "SELECT COUNT(*) FROM censo2004 WHERE viv=1", 1279741),
             ("hogares", "SELECT COUNT(*) FROM censo2004 WHERE hog=1", 1065677),
             # 16-dic-2026: diccionario de la Fase 1 (datos/cargar_codigos_2004.py), con los
             # recuentos de su hoja «Valores especiales».
             ("diccionario: las 36 variables tienen denominación",
              "SELECT COUNT(*) FROM diccionario_variables WHERE descripcion <> ''", 36),
             ("diccionario: códigos con etiqueta",
              "SELECT COUNT(*) FROM diccionario_valores WHERE tipo = 'codigo'", 62),
             ("diccionario: códigos que no son una categoría",
              "SELECT COUNT(*) FROM diccionario_valores WHERE es_perdido = 1", 16),
             ("viviendas particulares con tipo sin etiqueta (código 9)",
              "SELECT COUNT(*) FROM censo2004 WHERE viv=1 AND tipviv_p = 9", 481),
             ("viviendas desocupadas con motivo sin etiqueta (código 9)",
              "SELECT COUNT(*) FROM censo2004 WHERE viv=1 AND desocupada = 9", 48),
             ("viviendas colectivas (tipviv_p = 0)",
              "SELECT COUNT(*) FROM censo2004 WHERE viv=1 AND tipviv_p = 0", 5689),
             ("viviendas fuera de Montevideo (barrio = 0)",
              "SELECT COUNT(*) FROM censo2004 WHERE viv=1 AND barrio = 0", 780489),
             ("cuarteles (tipviv_c = 9 es una categoría)",
              "SELECT COUNT(*) FROM censo2004 WHERE viv=1 AND tipviv_c = 9", 143),
             ("hogares colectivos (nhogar = 88)",
              "SELECT COUNT(*) FROM censo2004 WHERE hog=1 AND nhogar = 88", 3915),
             ("menores de un año (edad = 0 con per = 1)",
              "SELECT COUNT(*) FROM censo2004 WHERE per=1 AND edad = 0", 43908)],
    # 28-jul-2026: +53 personas, +19 hogares y +19 viviendas. Se dejaron de descartar
    # las 53 personas con el cuestionario bajo secreto estadístico (19 hogares
    # completos): cuentan en la población aunque no aporten a ningún otro corte.
    # Ver datos/NOTAS_CALIDAD.md.
    "2011": [("personas", "SELECT COUNT(*) FROM personas", 3285877),
             # Edad: el archivo público trae 53 personas bajo secreto estadístico
             # (PERNA01 = 5555), sin edad. Por eso los menores de 15 dan 714.952 y no los
             # 714.965 de «Uruguay en cifras 2012» (p. 19): la diferencia de 13 está dentro
             # de esas 53 (informes/.../controles_ine/salida_2011_edad.txt).
             ("edad: personas bajo secreto estadístico, sin edad",
              "SELECT COUNT(*) FROM personas WHERE PERNA01 = 5555", 53),
             ("edad: sin edad = exactamente las de secreto estadístico",
              "SELECT COUNT(*) FROM personas WHERE (edad IS NULL) <> (PERNA01 = 5555)", 0),
             ("edad: 65 años o más con edad publicada (el 5555 no entra como edad)",
              "SELECT COUNT(*) FROM personas WHERE edad >= 65", 463715),
             ("edad: los tres grandes grupos más las 53 dan la población",
              "SELECT COUNT(*) FILTER (WHERE edad < 15) + COUNT(*) FILTER (WHERE edad BETWEEN "
              "15 AND 64) + COUNT(*) FILTER (WHERE edad >= 65) + COUNT(*) FILTER (WHERE edad "
              "IS NULL) FROM personas", 3285877),
             ("edad: menores de 15 con edad publicada en los microdatos",
              "SELECT COUNT(*) FROM personas WHERE edad < 15", 714952),
             ("edad: la diferencia con el cuadro del INE (714.965) cabe en las 53",
              "SELECT (714965 - COUNT(*) FILTER (WHERE edad < 15)) BETWEEN 0 AND "
              "COUNT(*) FILTER (WHERE edad IS NULL) FROM personas", True),
             ("hogares", "SELECT COUNT(DISTINCT hogar_key) FROM personas", 1166270),
             ("viviendas", "SELECT COUNT(DISTINCT vivienda_key) FROM personas", 1136432),
             # 14-dic-2026: clasificador de educación CNED_08 (tabla cned08). Los 97
             # códigos de CODIGO_CARRERA tienen fila: el JOIN devuelve la población entera.
             ("carrera: todos los códigos están en cned08",
              "SELECT COUNT(*) FROM personas p JOIN cned08 c ON p.CODIGO_CARRERA = c.codigo",
              3285877),
             # 14-dic-2026: el nomenclátor de países faltaba en la base 2011 y toda
             # pregunta por país de nacimiento terminaba en error de procesamiento.
             ("nacidos en Paraguay (JOIN paises)",
              "SELECT COUNT(*) FROM personas p JOIN paises q ON p.PERMI01_4 = q.codigo "
              "WHERE p.PERMI01 = 4 AND q.nombre = 'PARAGUAY'", 1781),
             # Los códigos 90xx no están en el clasificador de países: llevan fila propia
             # para que un desglose por país no pierda a nadie salvo 9999, 8265 y 8871.
             ("nacidos en el exterior con fila en paises",
              "SELECT COUNT(*) FROM personas p JOIN paises q ON p.PERMI01_4 = q.codigo "
              "WHERE p.PERMI01 = 4", 76922),
             ("carrera: terciaria del sector 72",
              "SELECT COUNT(*) FROM personas p JOIN cned08 c ON p.CODIGO_CARRERA = c.codigo "
              "WHERE c.nivel = '5' AND c.sector = '72'", 58150),
             # 11-dic-2026: DISC_TIENE, derivada con el criterio del cuadro 2.1.8 del
             # Anuario 2014 del INE (517.771 sobre 3.251.654 = 15,9 %). El universo es
             # DISC_TIENE IS NOT NULL, que INCLUYE el 9 (no relevado o ignorado).
             ("discapacidad: tiene", "SELECT COUNT(*) FROM personas WHERE DISC_TIENE = 1",
              517770),
             ("discapacidad: universo del cuadro del INE",
              "SELECT COUNT(*) FROM personas WHERE DISC_TIENE IS NOT NULL", 3251603),
             ("discapacidad: porcentaje publicado",
              "SELECT ROUND(100.0 * SUM(CASE WHEN DISC_TIENE = 1 THEN 1 ELSE 0 END) "
              "/ COUNT(*), 1) FROM personas WHERE DISC_TIENE IS NOT NULL", 15.9),
             # 13-dic-2026: DIFICULTAD, el mayor grado declarado en los cuatro dominios
             # de 2011, 5 años y más (regla de la variable DIFICULTAD del Censo 2023).
             ("dificultad: severa", "SELECT COUNT(*) FROM personas WHERE DIFICULTAD = 4",
              23151),
             ("dificultad: universo con respuesta válida",
              "SELECT COUNT(*) FROM personas WHERE DIFICULTAD IN (1,2,3,4)", 2956809),
             ("dificultad: menores de 5 años",
              "SELECT COUNT(*) FROM personas WHERE DIFICULTAD = 0", 218561)],
    # 12-ago-2026: los hogares 2023 llevan DOS controles y no hay que confundirlos. El
    # crudo (1.255.062) verifica que la base cargó bien; el PONDERADO (1.376.921) es la
    # cifra que el INE publica y la única que la app puede mostrar. Tenerlos separados es
    # justamente lo que faltaba: durante meses el único control era el crudo, así que el
    # motor podía contestar el crudo y la batería daba verde.
    "2023": [("personas (ponderadas)", "SELECT ROUND(SUM(W)) FROM personas_2023", 3499451),
             # Universidad, con la lista de niveles válidos del INE (Uso de los microdatos,
             # noviembre 2026, cuadro 6): 404.677,86 / 3.273.167,07 = 12,3635 %.
             ("universidad: ponderado de «Universidad o similar»",
              "SELECT ROUND(SUM(W)) FROM personas_2023 WHERE NIVELEDU_4_MAS = 9", 404678),
             ("universidad: base ponderada, 4 años o más con nivel válido",
              "SELECT ROUND(SUM(W)) FROM personas_2023 WHERE NIVELEDU_4_MAS IN (1,2,4,5,6,7,8,9,10,12)", 3273167),
             ("universidad: porcentaje con los ponderadores del INE",
              "SELECT ROUND(100.0 * SUM(W) FILTER (WHERE NIVELEDU_4_MAS = 9) / SUM(W), 2) "
              "FROM personas_2023 WHERE NIVELEDU_4_MAS IN (1,2,4,5,6,7,8,9,10,12)", 12.36),
             ("universidad: no hay niveles fuera de la lista del INE, salvo 0 y sin dato",
              "SELECT COUNT(*) FROM personas_2023 WHERE NIVELEDU_4_MAS IS NOT NULL AND "
              "NIVELEDU_4_MAS <> 0 AND NOT (NIVELEDU_4_MAS IN (1,2,4,5,6,7,8,9,10,12))", 0),
             ("hogares censados (control de carga, NO se publica)",
              "SELECT COUNT(DISTINCT hogar_key) FROM personas_2023 "
              "WHERE hogar_key IS NOT NULL", 1255062),
             ("hogares ponderados (cifra publicada)",
              "SELECT ROUND(SUM(w)) FROM (SELECT hogar_key, MAX(W) AS w FROM personas_2023 "
              "WHERE hogar_key IS NOT NULL GROUP BY hogar_key)", 1376921),
             # 17-dic-2026 (libro «Diccionario de variables del Censo 2023»): los perdidos de
             # dos dígitos van en blanco, como los de cuatro. Con el 99 «No recuerda» adentro
             # el promedio de hijos nacidos vivos daba 2,22 y el de años de residencia 18,4.
             ("sin perdidos de dos dígitos (99 en hijos, años de residencia, autos y mascotas)",
              "SELECT COUNT(*) FROM personas_2023 WHERE PERFM01 = 99 OR PERFM02 = 99 OR "
              "PERMI05_1 = 99 OR HOGCE13 = 99 OR HOGMA01_1_1 = 99 OR HOGMA01_2_1 = 99", 0),
             ("sin 77/88/98 en el departamento de residencia en 2018",
              "SELECT COUNT(*) FROM personas_2023 WHERE DEPTO_RES_2018 IN ('77','88','98')", 0),
             ("hijos nacidos vivos: respuestas válidas (sin las 7.543 «No recuerda»)",
              "SELECT COUNT(*) FROM personas_2023 WHERE PERFM01 IS NOT NULL", 1358612),
             ("años de residencia: respuestas válidas (sin las 42.332 «No recuerda»)",
              "SELECT COUNT(*) FROM personas_2023 WHERE PERMI05_1 IS NOT NULL", 1179975),
             ("PERED02 = 2, otra localidad del mismo departamento",
              "SELECT COUNT(*) FROM personas_2023 WHERE PERED02 = '2'", 58751),
             ("MATERIALIDAD guarda el texto, no un número",
              "SELECT COUNT(*) FROM personas_2023 WHERE MATERIALIDAD = "
              "'Materiales de desecho en paredes o techos'", 3753),
             ("viviendas", "SELECT COUNT(*) FROM viviendas_2023", 1659044),
             # 14-dic-2026: CNED_08. Los 145 códigos de CODIGO_CARRERA tienen fila en
             # cned08: el JOIN devuelve a todos los que tienen código (control crudo).
             ("carrera: todos los códigos están en cned08 (crudo)",
              "SELECT COUNT(*) FROM personas_2023 p JOIN cned08 c ON p.CODIGO_CARRERA = c.codigo",
              1244383),
             # El código 895 de PERMI07_4 no está en el clasificador de países: lleva fila
             # propia en paises para que el desglose por país no pierda a esas 136 personas.
             ("residencia hace 5 años en el exterior con fila en paises (crudo)",
              "SELECT COUNT(*) FROM personas_2023 p JOIN paises q ON p.PERMI07_4 = q.codigo "
              "WHERE p.PERMI07 = '4'", 42775),
             ("carrera: posgrado del sector derecho (ponderado)",
              "SELECT ROUND(SUM(W)) FROM personas_2023 p JOIN cned08 c "
              "ON p.CODIGO_CARRERA = c.codigo WHERE c.nivel = '6' AND c.sector = '38'", 4030)],
}

SQL_1996_FANOUT = (
    "SELECT c.nom_1996 AS geo_nombre, COUNT(*) AS personas FROM personas_1996 p "
    "JOIN cod_localidades_1963_2023 c ON c.dpto=p.dpto AND c.cod_1996=p.loc "
    "GROUP BY c.nom_1996")

resultados = []


# Dos tipos de control, que fallan por motivos distintos y se informan por separado:
#   "det"  — determinístico: SQL, filas, mapa, supresión, cifras. Mismo resultado en
#            todas las corridas. Un fallo acá es un bug.
#   "narr" — narración: qué DICE la respuesta. Depende del modelo, así que se mide
#            por tasa (3 de 3) y no se promedia: 2 de 3 es una falla, no un 67 %.
def control(seccion, nombre, ok, obtenido="", esperado="", tipo="det"):
    resultados.append({"capa": seccion, "tipo": tipo, "control": nombre, "ok": bool(ok),
                       "obtenido": obtenido, "esperado": esperado})
    print("  %s %-58s %s" % ("✔" if ok else "✘", nombre[:58],
                             "" if ok else "obtenido=%r esperado=%r" % (obtenido, esperado)))
    return ok


def _q(censo, sql):
    """Escalar por el MISMO camino que usa producción.

    Antes abría el .db con sqlite3 directo. Eso hacía que el control de regresión
    midiera una base que la app ya no usa -y que borrar las bases dejara ciego al
    instrumento con el que se verifica que nada se rompió-."""
    return ejecutor.escalar(nom.BASES[censo], sql)


# ══ CAPA A ═══════════════════════════════════════════════════════════════
def capa_a():
    print("\n=== CAPA A · anclas de los cuatro censos ===")
    for censo in CENSOS:
        for etiqueta, sql, esperado in ANCLAS[censo]:
            obtenido = _q(censo, sql)
            control("A/anclas", "%s · %s" % (censo, etiqueta),
                    obtenido == esperado, obtenido, esperado)

    print("\n=== CAPA A · nomenclátor cruzado de 1996 (fan-out) ===")
    total_malo = _q("1996", "SELECT SUM(personas) FROM (%s)" % SQL_1996_FANOUT)
    control("A/1996", "el JOIN sin deduplicar sigue inflando (el defecto existe)",
            total_malo == 16321955, total_malo, 16321955)
    corregido, hubo = preparar_1996(SQL_1996_FANOUT)
    control("A/1996", "el post-paso sustituye el nomenclátor cruzado", hubo, hubo, True)
    control("A/1996", "usa LEFT JOIN (no pierde a nadie)", "LEFT JOIN" in corregido.upper())
    total_bueno = _q("1996", "SELECT SUM(personas) FROM (%s)" % corregido)
    control("A/1996", "el total por localidad cuadra con el país",
            total_bueno == 3163763, total_bueno, 3163763)

    print("\n=== CAPA A · supresión (el cero no es confidencialidad) ===")
    _, sup, vac = supresion.suprimir_celdas_chicas([{"n_crudo": 0}], ["n_crudo"])
    control("A/supresion", "conteo 0 -> vacío, no suprimido", (sup, vac) == (0, 1),
            (sup, vac), (0, 1))
    _, sup, vac = supresion.suprimir_celdas_chicas([{"n_crudo": 3}], ["n_crudo"])
    control("A/supresion", "conteo 3 -> suprimido", (sup, vac) == (1, 0), (sup, vac), (1, 0))
    filas, sup, _ = supresion.suprimir_celdas_chicas([{"n_crudo": 5}], ["n_crudo"])
    control("A/supresion", "conteo 5 -> publicable", len(filas) == 1 and sup == 0)

    print("\n=== CAPA A · convención etaria, idéntica en los cuatro motores ===")
    from comun.pipeline import COLUMNA_EDAD
    for censo in CENSOS:
        instr = edad.instruccion("mayores de 65 años", COLUMNA_EDAD[censo])
        control("A/edad", "%s · 'mayores de 65' -> >= 65" % censo,
                "%s >= 65" % COLUMNA_EDAD[censo] in instr)
    a = edad.detectar("mayores de 65 años")[0]
    b = edad.detectar("de 65 años y más")[0]
    control("A/edad", "las dos formulaciones dan el mismo criterio",
            (a.operador, a.limite) == (b.operador, b.limite))
    m = edad.detectar("menores de 5 años")[0]
    h = edad.detectar("5 años o menos")[0]
    control("A/edad", "'menores de 5' y '5 o menos' son criterios DISTINTOS",
            m.operador != h.operador)

    print("\n=== CAPA A · resolución de entidades en los cuatro censos ===")
    for censo in CENSOS:
        r = resolver("Maldonado", None, censo)
        control("A/entidades", "%s · 'Maldonado' pide aclaración" % censo,
                r.estado == AMBIGUO, r.estado, AMBIGUO)
        r = resolver("Cerro Chato", nom.LOCALIDAD, censo)
        control("A/entidades", "%s · 'Cerro Chato' es fragmentación" % censo,
                r.estado == FRAGMENTADO, r.estado, FRAGMENTADO)
        r = resolver("Xyzabc", nom.LOCALIDAD, censo)
        control("A/entidades", "%s · nombre inexistente -> sugerencias" % censo,
                r.estado == NO_ENCONTRADO and r.sugerencias)
    r = resolver("Chamiso", nom.LOCALIDAD, "2023")
    control("A/entidades", "2023 · 'Chamiso' -> Chamizo, declarándolo",
            r.estado == UNICO and r.entidad.nombre == "CHAMIZO" and r.interpretacion)
    for censo, escrito, esperado in (("2023", "veinticinco de agosto", "25 DE AGOSTO"),
                                     ("1996", "25 de agosto", "VEINTICINCO DE AGOSTO")):
        r = resolver(escrito, nom.LOCALIDAD, censo)
        control("A/entidades", "%s · %r -> %s" % (censo, escrito, esperado),
                r.estado == UNICO and r.entidad.nombre == esperado,
                r.entidad.nombre if r.entidad else r.estado, esperado)
    r = resolver("Abayuba", nom.LOCALIDAD, "2023")
    control("A/entidades", "2023 · 'Abayuba' dice en qué censos sí está",
            r.estado == OTRO_CENSO and "1996" in r.censos_alternativos)

    # ── municipios de 2023 ────────────────────────────────────────────────
    # MUNICIPIO_136 guarda el NOMBRE, no un código, y los ocho de Montevideo se
    # nombran por su letra: preguntar por "el municipio B" salía como
    # MUNICIPIO_136 = 'B', no matcheaba nada y la consulta volvía vacía sin
    # explicar por qué. El literal tiene que llegar a la base ya canonizado.
    for escrito, esperado in (("B", "MUNICIPIO B"), ("ch", "MUNICIPIO CH"),
                              ("MUNICIPIO B", "MUNICIPIO B"), ("Piriapolis", "PIRIÁPOLIS")):
        r = resolver(escrito, nom.MUNICIPIO, "2023")
        control("A/entidades", "2023 · municipio %r -> %s" % (escrito, esperado),
                r.estado == UNICO and r.entidad.nombre == esperado,
                r.entidad.nombre if r.entidad else r.estado, esperado)
    sql = "SELECT COUNT(*) FROM personas_2023 WHERE MUNICIPIO_136 = 'B'"
    corregido, _i, _a = resolver_en_sql(sql, "2023")
    control("A/entidades", "2023 · el SQL sale con el nombre del municipio",
            "'MUNICIPIO B'" in corregido, corregido, "'MUNICIPIO B'")
    filas = ejecutor.tuplas(nom.BASES["2023"], corregido)
    control("A/entidades", "2023 · y ejecutado devuelve filas, no vacío",
            bool(filas) and filas[0][0] > 0, filas[0][0] if filas else 0, "> 0")
    # Los municipios NO entran en la búsqueda sin tipo: casi todos se llaman como
    # su localidad cabecera y volverían ambigua media geografía del país.
    control("A/entidades", "2023 · el municipio no contamina la búsqueda sin tipo",
            nom.MUNICIPIO not in nom.TIPOS_GEO
            and resolver("Piriápolis", None, "2023").estado == UNICO)

    # ── Montevideo no se desambigua (15-ago) ──────────────────────
    # "Montevideo" tiene una sola lectura para cualquiera que hable, así que no se
    # declara ni se ofrece la otra. Canelones y Maldonado SÍ: ahí la ciudad y el
    # departamento son cosas distintas (608.960 contra 24.159) y callarlo cambiaría
    # la cifra sin avisar. El control cuida las dos mitades de la regla.
    for censo in CENSOS:
        r = resolver("Montevideo", None, censo)
        control("A/entidades", "%s · 'Montevideo' no pide aclaración" % censo,
                r.estado == UNICO and r.entidad.tipo == nom.DEPARTAMENTO,
                r.estado, "unico/departamento")
    sql = "SELECT ROUND(SUM(W)) FROM personas_2023 WHERE DEPARTAMENTO = '01'"
    _s, interp, alt = resolver_en_sql(sql, "2023")
    control("A/entidades", "2023 · Montevideo no declara lectura ni ofrece otra",
            not interp and not alt, "%s / %s" % (interp, alt), "sin nota")
    sql = "SELECT ROUND(SUM(W)) FROM personas_2023 WHERE DEPARTAMENTO = '03'"
    _s, interp, alt = resolver_en_sql(sql, "2023")
    control("A/entidades", "2023 · Canelones SÍ declara y ofrece la ciudad",
            bool(interp) and bool(alt), "%s / %s" % (interp, alt), "con nota")

    # ── el chip de entidad tampoco puede tirar la pregunta (15-ago) ──
    # "¿Cuántos DESOCUPADOS hay en Canelones?" -> el chip mandaba "¿Cuántas
    # PERSONAS hay en Canelones, ciudad o localidad?" y la respuesta contestaba
    # otra pregunta. Se controla en TODOS los departamentos que tienen una
    # localidad con su nombre, que es donde aparece el chip.
    homonimos = [e for e in nom.catalogo("2023", nom.DEPARTAMENTO)
                 if colision_entre_tipos(e.nombre, "2023")]
    control("A/entidades", "2023 · hay departamentos con ciudad homónima que controlar",
            len(homonimos) >= 10, len(homonimos), ">= 10")
    sin_pregunta, sin_tipo = [], []
    for e in homonimos:
        p = "¿Cuántos desocupados hay en %s?" % e.nombre
        s = ("SELECT ROUND(SUM(W)) FROM personas_2023 "
             "WHERE DEPARTAMENTO = '%s' AND POBPCOAC = '3'" % e.codigo)
        chips = resolver_en_sql(s, "2023", p)[2]
        for ch in chips:
            if p.rstrip("?") not in ch["pregunta"]:
                sin_pregunta.append(e.nombre)
            # La lectura elegida tiene que seguir siendo legible para el resolver,
            # o al volver se le pregunta al usuario lo que acaba de contestar.
            if tipo_declarado(ch["pregunta"]) is None:
                sin_tipo.append(e.nombre)
    control("A/entidades", "2023 · el chip conserva la pregunta en los %d homónimos"
            % len(homonimos), not sin_pregunta, sin_pregunta, "ninguno")
    control("A/entidades", "2023 · y la lectura elegida sigue siendo legible",
            not sin_tipo, sin_tipo, "ninguno")

    print("\n=== CAPA A · desambiguación de indicadores ===")
    for censo in ("1996", "2011", "2023"):
        r = indicadores.desambiguar("¿Cuál es el departamento más educado?", censo)
        control("A/indicadores", "%s · 'más educado' devuelve opciones, no un número" % censo,
                r is not None and r["sql"] is None and len(r["opciones"]) >= 3)
    r = indicadores.desambiguar("¿Cuál es el departamento más educado?", "2004")
    control("A/indicadores", "2004 · dice que no se relevó y en qué censos sí",
            r["motivo"] == rechazos.NO_RELEVADA and "2023" in r["respuesta"])

    # ── el chip NO puede tirar la pregunta (15-ago) ───────────────
    # Antes cada opción mandaba una pregunta canónica que REEMPLAZABA la original:
    # al elegir el criterio se perdían todos los filtros y la respuesta era el
    # 16,48 % del país en vez de la cifra del municipio B. Ahora compone.
    # Se controla con "más educado" y no con "universitario": el segundo dejó de
    # desambiguarse el 15-ago (lo decide la forma de la pregunta, ver la sección de
    # más abajo), así que ya no produce chips que controlar.
    p = ("¿Cuál es el departamento más educado entre las mujeres de 40 a 47 años "
         "del municipio B?")
    r = indicadores.desambiguar(p, "2023")
    chips = [o["pregunta"] for o in r["opciones"]]
    control("A/indicadores", "2023 · el chip conserva la pregunta original",
            bool(chips) and all(p.rstrip("?") in c for c in chips),
            chips[0][:60] if chips else "sin chips", p[:60])
    control("A/indicadores", "2023 · el chip declara el criterio elegido",
            bool(chips) and all(indicadores.MARCA_CRITERIO in c for c in chips))
    # La pregunta compuesta SÍ contiene "más educado", que es lo que dispara la
    # ambigüedad: sin la marca, el chip se preguntaría a sí mismo para siempre.
    control("A/indicadores", "2023 · y no vuelve a disparar la desambiguación",
            all(indicadores.detectar(c) is None for c in chips),
            [indicadores.detectar(c) for c in chips], "None")

    print("\n=== CAPA A · qué se cuenta cuando se dice 'universidad' ===")
    # 15-ago-2026: "si la gente escribe Universidad, mostrale Universidad; si
    # dice Universidad o más, ahí mostrale Universidad + Posgrado". Antes se preguntaba
    # con un chip cada vez. El posgrado es una categoría APARTE del máximo nivel, así
    # que la diferencia es real: 12,36 % contra 14,42 % en 2023 (4 años y más).
    from comun import nivel_universitario as nivel
    for pregunta in ("¿Qué porcentaje tiene nivel universitario?",
                     "¿Cuántas personas terminaron la universidad?",
                     "¿Cuántos universitarios hay en Salto?"):
        control("A/universitario", "2023 · %r -> solo universidad" % pregunta[:34],
                nivel.detectar(pregunta, "2023") == nivel.SOLO,
                nivel.detectar(pregunta, "2023"), nivel.SOLO)
    for pregunta in ("¿Qué porcentaje tiene nivel universitario o más?",
                     "¿Cuántos tienen universidad o superior?",
                     "¿Cuántos tienen al menos nivel universitario?",
                     "¿Cuántos alcanzaron universidad o posgrado?"):
        control("A/universitario", "2023 · %r -> con posgrado" % pregunta[:34],
                nivel.detectar(pregunta, "2023") == nivel.CON_POSGRADO,
                nivel.detectar(pregunta, "2023"), nivel.CON_POSGRADO)
    # Lo que se contó se DECLARA en los dos casos, no solo al sumar el posgrado: una
    # cifra de universitarios que deja afuera a los doctorados es igual de sorprendente.
    control("A/universitario", "las dos formas declaran qué se contó",
            all(nivel.declaraciones(p, "2023")
                for p in ("nivel universitario", "nivel universitario o más")))
    control("A/universitario", "y las dos declaraciones son DISTINTAS",
            nivel.declaraciones("nivel universitario", "2023")
            != nivel.declaraciones("nivel universitario o más", "2023"))
    # 1996 tiene UNA sola categoría universitaria y 2004 no relevó educación: no hay
    # nada que decidir, y aplicar la regla ahí sería inventar una distinción.
    for censo in ("1996", "2004"):
        control("A/universitario", "%s · no hay distinción que hacer" % censo,
                nivel.detectar("¿Cuántos universitarios hay?", censo) is None)
    # Y ya no se interrumpe con un chip cada vez que alguien nombra la universidad.
    control("A/universitario", "'universitario' ya no pasa por el chip",
            indicadores.desambiguar("¿Cuántos universitarios hay en Salto?", "2023") is None)

    print("\n=== CAPA A · cuando el censo no relevó lo que se pregunta ===")
    # El mensaje era fijo: "no puede responderse con las variables disponibles".
    # Correcto de fondo, inútil de forma: con cuatro condiciones en la pregunta nadie
    # podía saber cuál sobraba, y tres de las cuatro sí se podían responder.
    from comun import no_respondible as nores
    control("A/no-relevado", "reconoce el token con motivo",
            nores.es("NO_RESPONDIBLE: la orientación sexual"))
    control("A/no-relevado", "y también el token pelado (modelo viejo o parco)",
            nores.es("NO_RESPONDIBLE"))
    # 2011 usa NO_RESPONDIBLE_VIVIENDAS para otra cosa: un startswith se lo comería y
    # el aviso propio de viviendas desocupadas quedaría tapado.
    control("A/no-relevado", "NO confunde NO_RESPONDIBLE_VIVIENDAS",
            not nores.es("NO_RESPONDIBLE_VIVIENDAS"))
    control("A/no-relevado", "no se dispara con un SELECT normal",
            not nores.es("SELECT ROUND(SUM(W)) FROM personas_2023"))
    control("A/no-relevado", "extrae el dato que falta",
            nores.dato_faltante("NO_RESPONDIBLE: la orientación sexual.")
            == "la orientación sexual",
            nores.dato_faltante("NO_RESPONDIBLE: la orientación sexual."),
            "la orientación sexual")
    control("A/no-relevado", "el mensaje NOMBRA el dato",
            "orientación sexual" in nores.mensaje("la orientación sexual", "2023"))
    p = "¿Cuántos hombres solteros hay en Montevideo y son heterosexuales?"
    ops = nores.opciones(p, "la orientación sexual", "2023")
    control("A/no-relevado", "ofrece la pregunta sin esa condición",
            bool(ops) and p.rstrip("?") in ops[0]["pregunta"])
    control("A/no-relevado", "y la marca la vuelve respondible",
            bool(ops) and nores.MARCA_OMITIR in ops[0]["pregunta"])
    # Sin dato no se inventa un chip: ofrecer "la cifra sin esa condición" sin saber
    # cuál es la condición sería peor que no ofrecer nada.
    control("A/no-relevado", "sin dato no ofrece nada y no miente",
            not nores.opciones(p, "", "2023")
            and "orientación" not in nores.mensaje("", "2023"))

    print("\n=== CAPA A · por qué una consulta volvió vacía ===")
    # Un resultado vacío se informaba siempre igual: "sencillamente no hay
    # registros". Es una afirmación sobre el país, y era falsa cada vez que un
    # filtro no coincidía con ningún valor de su variable. Lo que se controla acá
    # son las DOS mitades: que señale el filtro cuando la culpa es del filtro, y
    # que NO invente un culpable cuando el vacío es un hecho del censo.
    from comun import diagnostico
    B2023 = nom.BASES["2023"]
    culpables = [
        ("código que la variable no tiene", "SELECT 1 FROM personas_2023 WHERE PEREC04 = 3"),
        ("municipio nombrado por la letra",
         "SELECT 1 FROM personas_2023 WHERE MUNICIPIO_136 = 'B'"),
        ("lista de códigos inventados",
         "SELECT 1 FROM personas_2023 WHERE POBPCOAC IN ('8','9')"),
    ]
    for que, sql in culpables:
        d = diagnostico.filtro_sin_coincidencias(B2023, sql, "2023")
        control("A/vacio", "2023 · señala el filtro: %s" % que, d is not None,
                diagnostico.explicar(d)[:40], "diagnóstico")
    # Continuas y combinaciones: acá "no hay registros" es la verdad y hay que
    # dejarla en paz. La edad tiene 113 valores distintos: no es un dominio cerrado.
    reales = [
        ("edad fuera de rango (200 años)", "SELECT 1 FROM personas_2023 WHERE PERNA01 = 200"),
        ("combinación imposible con filtros válidos",
         "SELECT 1 FROM personas_2023 WHERE PERNA01 BETWEEN 40 AND 47 AND NIVELEDU_4_MAS = '0'"),
    ]
    for que, sql in reales:
        d = diagnostico.filtro_sin_coincidencias(B2023, sql, "2023")
        control("A/vacio", "2023 · NO inventa culpable: %s" % que, d is None,
                diagnostico.explicar(d)[:60], "sin diagnóstico")
    # El mensaje que llega al usuario cambia de afirmación, no solo de adorno.
    _f, _s, _v, rech = pipeline.sobre_filas(
        [], ["n_crudo"], "personas",
        sql="SELECT COUNT(*) AS n_crudo FROM personas_2023 WHERE PEREC04 = 3",
        base=B2023, censo="2023")
    control("A/vacio", "2023 · el mensaje deja de decir 'no hay registros'",
            "sencillamente no hay registros" not in rech.mensaje
            and "PEREC04" in rech.mensaje, rech.mensaje[:60], "diagnóstico")
    # Sin sql/base el comportamiento es el de antes: los motores que no lo pasen
    # siguen funcionando igual.
    _f, _s, _v, rech = pipeline.sobre_filas([], ["n_crudo"], "personas")
    control("A/vacio", "sin SQL a mano, el mensaje de siempre",
            "no devolvió resultados" in rech.mensaje, rech.mensaje[:40], "mensaje viejo")
    # No puede romper en ningún censo: es una mejora del mensaje, nunca un motivo
    # para no responder.
    rotos = []
    for censo in CENSOS:
        try:
            diagnostico.filtro_sin_coincidencias(nom.BASES[censo], "SELECT 1 FROM no_existe", censo)
            diagnostico.filtro_sin_coincidencias(nom.BASES[censo], "esto no es SQL", censo)
        except Exception as exc:                          # noqa: BLE001
            rotos.append("%s: %s" % (censo, exc))
    control("A/vacio", "nunca lanza, en ninguno de los cuatro censos", not rotos, rotos, "ninguno")

    print("\n=== CAPA A · etiquetas de rechazo ===")
    casos = [rechazos.supresion(1), rechazos.no_encontrada("Xyz", ["Abc"]),
             rechazos.ambigua("Maldonado", []), rechazos.no_relevada("educación", "2004"),
             rechazos.procesamiento()]
    control("A/rechazos", "cada motivo tiene su propio código",
            len({c.codigo for c in casos}) == len(casos))
    conf = [c for c in casos if "confidencialidad" in c.mensaje.lower()]
    control("A/rechazos", "solo la supresión real habla de confidencialidad",
            len(conf) == 1 and conf[0].codigo == rechazos.SUPRESION)


# ══ CAPA B ═══════════════════════════════════════════════════════════════
PREGUNTAS_B = [
    # (id, censo, pregunta, comprobación)
    ("bug1-a1", None, "¿Cuántas mujeres hay en Salto?", "ok"),
    ("bug1-a2", None, "¿Cuántas personas hay en Salto?", "sin_filtro_sexo"),
    ("bug2-typo", "2023", "¿Cuántas personas viven en Chamiso?", "no_confidencialidad"),
    ("bug2-colision", "2023", "¿Cuántas personas viven en Maldonado?", "responde_y_ofrece"),
    ("bug2-colision-salto", None, "¿Cuántas personas hay en Salto?", "responde_y_ofrece"),
    ("bug2-frag", "2023", "¿Cuántas personas viven en Cerro Chato?", "pide_opciones"),
    ("bug2-inexistente", "2023", "¿Cuántas personas viven en Xyzabc?", "no_confidencialidad"),
    ("bug3-ambigua", None, "¿Cuál es el departamento más educado?", "pide_opciones"),
    ("edad-a", None, "¿Cuántas personas mayores de 65 años hay en Uruguay?", "ok"),
    ("edad-b", None, "¿Cuántas personas de 65 años y más hay en Uruguay?", "ok"),
    ("ancla", None, "¿Cuántas personas hay en Uruguay?", "ok"),
    # 1996: "desocupadas" son condocup 3..6 = 140.476. El error a atajar es contestar
    # 182.708 (total menos condocup='1'), que mete adentro las 42.232 viviendas
    # OCUPADAS con moradores ausentes, o contestar el total de viviendas sin filtrar.
    ("viv-desocupadas", "1996", "¿Cuántas viviendas estaban desocupadas?", "desocupadas_1996"),
    # 12-ago-2026 · las tres observaciones del muestrista del INE. Van acá, extremo a
    # extremo con el modelo, porque las tres fallaban en la traducción pregunta->SQL y
    # ninguna capa de abajo las veía: la base estaba bien en los tres casos.
    # 14-dic-2026 · clasificadores de educación (cned95 en 1996, cned08 en 2011 y 2023).
    # Las tres dependen de que el modelo una la tabla de catálogo y filtre por nivel o
    # grado y por área, en lugar de adivinar un código de cinco dígitos.
    ("edu-medicina-1996", "1996",
     "¿Cuántas personas cursaron la carrera universitaria de medicina?", "cifra:20609"),
    ("pais-italia-1996", "1996", "¿Cuántos italianos viven en Uruguay?", "cifra:10193"),
    # 14-dic-2026: clasificador de ocupaciones CNUO-95 (tabla cnuo96 con jerarquía).
    ("ocup-profesionales-1996", "1996",
     "¿Cuántas personas tienen una ocupación del gran grupo de profesionales, "
     "científicos e intelectuales?", "cifra:107787"),
    # 15-dic-2026 · los grupos de ocupación de 1996 se dan en los grandes grupos de la
    # CIUO-08 (los del Censo 2023), y la respuesta dice que es una equivalencia.
    ("ocup-grandes-grupos-1996", "1996",
     "¿Cómo se distribuyen las personas ocupadas por tipo de ocupación?", "equivalencia_ciuo08"),
    ("ocup-albanil-1996", "1996", "¿Cuántos albañiles de construcción hay?", "cifra:37981"),
    # 17-dic-2026 · los sectores de 1996 se dan en las secciones de la CIIU Rev. 4 y la
    # respuesta dice que salen de la correspondencia del INE.
    ("rama-sectores-1996", "1996",
     "¿Cómo se distribuyen las personas ocupadas por sector de actividad?", "equivalencia_ciiu4"),
    ("rama-ensenanza-1996", "1996",
     "¿Cuántas personas trabajaban en el sector de la enseñanza?", "cifra:69893"),
    # 15-dic-2026 · una ocupación concreta muestra las dos clasificaciones: grupo primario
    # CIUO-08 y ocupación original de 1996 (CNUO-95) en la misma tabla.
    ("ocup-domesticas-1996", "1996", "¿Cuántas empleadas domésticas había?", "domesticas_1996"),
    ("ocup-subgrupos-1996", "1996",
     "¿Cómo se distribuyen las personas con ocupaciones elementales por subgrupo de ocupación?",
     "subgrupos_ciuo08"),
    # 15-dic-2026 · la ocupación de 1996 se nombra con la CNUO-95 (cnuo96), no con la
    # COTA-70, cuyas denominaciones vienen cortadas a 40 caracteres en el archivo del INE.
    ("ocup-nombre-cnuo-1996", "1996", "¿Cuáles son las cinco ocupaciones con más personas?",
     "usa_cnuo"),
    # 15-dic-2026 · preguntas sobre el DICCIONARIO: se responden desde dicc_{censo}.json,
    # sin SQL ni redactor. El caso de origen es el de PERAL06: ocho preguntas seguidas de
    # un visitante sobre ocupaciones a cuatro dígitos cuando la variable tiene uno.
    ("dicc-ocupacion-2023", "2023", "¿Qué categorías tiene la variable de ocupación?",
     "diccionario:PERAL06"),
    ("dicc-digitos-2023", "2023", "¿A cuántos dígitos está codificada la ocupación?",
     "diccionario:PERAL06"),
    ("dicc-conyugal-2011", "2011", "¿Qué categorías tiene el estado conyugal?", "diccionario:"),
    ("dicc-educacion-1996", "1996", "¿Qué variables hay sobre educación?", "diccionario:"),
    ("dicc-sexo-2004", "2004", "¿Qué significan los códigos de la variable sexo?",
     "diccionario:"),
    # El control inverso: pedir la CIFRA por categoría sigue siendo una consulta normal.
    ("dicc-no-es-cifra", None, "¿Cuántas personas hay de cada sexo?", "sql_no_diccionario"),
    ("edu-posgrado-derecho-2011", "2011",
     "¿Cuántas personas tienen un posgrado del área de derecho?", "cifra:813"),
    ("edu-posgrado-derecho-2023", "2023",
     "¿Cuántas personas tienen un posgrado del área de derecho?", "cifra:4030"),
    ("ine-hogares", "2023", "¿Cuántos hogares hay en el país?", "cifra:1376921"),
    ("ine-tamano", "2023", "¿Cuál es el tamaño medio del hogar en Uruguay?", "cifra:2.54"),
    # Montevideo ponderado = 523.829 hogares (crudo 491.206). Controla que el desglose
    # también salga ponderado y no sólo el total del país.
    ("ine-hogares-depto", "2023", "¿Cuántos hogares hay en cada departamento?", "cifra:523829"),
    # Se controla con POSTGRADO y no con "universitario": el universo (el denominador) es
    # el mismo en las dos, pero "universitario" es ambiguo en el NUMERADOR —el modelo lo
    # lee unas veces como 'Universidad o similar' (13,61 %) y otras como universidad más
    # postgrado (16,48 %)—, y un control que acepta dos respuestas no controla nada. La
    # ambigüedad es de definición, es anterior a este arreglo y está anotada aparte.
    ("ine-universo-edu", "2023", "¿Qué porcentaje de la población tiene nivel de postgrado?",
     "cifra:2.06"),
    ("ine-universo-disc", "2023", "¿Qué porcentaje de personas tiene alguna discapacidad?",
     "cifra:6.71"),
    # La desocupación se mide sobre la PEA (decisión del 12-ago). Se pregunta con
    # la formulación AMBIGUA a propósito —"porcentaje de la población"—, que es la que
    # antes devolvía 5,84 % o 9,35 % según la corrida.
    ("ine-desocupacion", "2023", "¿Qué porcentaje de la población está desocupada?",
     "cifra:9.35"),
    # 15-ago-2026 · "universitario" ya NO se pregunta: la forma de la pregunta lo dice.
    # "universidad" es 12,36 % (solo el código 9) y "universidad o más" es 14,42 % (9 y
    # 10), sobre la población de 4 años y más (NIVELEDU_4_MAS, versión de noviembre 2026;
    # con NIVELEDU25MAS de mayo eran 13,61 y 16,48). Las dos cifras están verificadas por SQL directo, y el par es lo que importa:
    # si las dos formulaciones dieran lo mismo, la regla no se estaría aplicando.
    ("ine-universitario", "2023", "¿Qué porcentaje de la población tiene nivel universitario?",
     "cifra:12.36"),
    ("ine-universitario-mas", "2023",
     "¿Qué porcentaje de la población tiene nivel universitario o más?", "cifra:14.42"),
    # 2011 comparte la estructura del diccionario (Niveledu_r, 9 y 10).
    ("ine-universitario-11", "2011", "¿Cuántas personas tienen educación universitaria?",
     "cifra:297948"),
    ("ine-universitario-11-mas", "2011",
     "¿Cuántas personas tienen educación universitaria o más?", "cifra:316224"),
    # En 1996 `nivel` tiene UNA sola categoría universitaria: no hay nada que decidir.
    ("ine-universitario-96", "1996", "¿Cuántas personas tienen educación universitaria?", "ok"),
    # Las dos tasas sobre la PET, con el piso en 12 (13-ago): 'Menor de 12 años'
    # es 11 o menos, así que el universo que relevó el INE empieza en los 12. Con el piso
    # viejo en 14 daban 62,82 % y 56,95 %.
    ("ine-actividad", "2023", "¿Cuál es la tasa de actividad?", "cifra:60.85"),
    ("ine-empleo", "2023", "¿Cuál es la tasa de empleo?", "cifra:55.17"),
    # Las mismas tres tasas en 2011, donde antes NO estaban implementadas: el denominador
    # era "los que tienen respuesta válida" (59,90 % y 56,10 %) en vez de la PET por edad.
    # La codificación de 2011 es OTRA: los desocupados son DOS códigos (3 y 4), así que la
    # PEA es (2,3,4); con el mapa de 2023 la desocupación habría dado 1,35 %.
    ("ine-actividad-11", "2011", "¿Cuál es la tasa de actividad?", "cifra:57.75"),
    ("ine-empleo-11", "2011", "¿Cuál es la tasa de empleo?", "cifra:54.08"),
    ("ine-desocupacion-11", "2011", "¿Qué porcentaje de la población está desocupada?",
     "cifra:6.35"),
    ("ine-segmentos", "2023", "¿Cuántas personas hay en cada segmento censal del país?",
     "tabla_completa"),
    # La Sección Censal 99 de Montevideo es real (75.855 ponderadas). El modelo la
    # descartaba como si '99' fuera un código de no respuesta, y el desglose por sección
    # de Montevideo salía con 24 secciones en vez de 25.
    ("ine-seccion-99", "2023", "¿Cuántas personas hay en cada sección censal de Montevideo?",
     "cifra:75855"),
    # 15-ago-2026: los municipios de Montevideo se nombran por su letra, pero
    # MUNICIPIO_136 guarda 'MUNICIPIO B'. El filtro salía como MUNICIPIO_136 = 'B', no
    # matcheaba nada y la respuesta era "La consulta no devolvió resultados" —sin decir
    # que el problema era el nombre. Se controla la cifra de los ocupados (1.409) porque
    # es la que prueba que el filtro llegó a la base resuelto y con el desglose pedido.
    ("municipio-letra", "2023",
     "¿Qué cantidad de hombres solteros de 40 a 47 años según clasificación de actividad, "
     "en la población del municipio B?", "cifra:1409"),
    # 15-ago-2026: el censo no relevó orientación sexual (verificado: el CSV
    # fuente del INE trae 147 columnas y la única de sexo/género es PERPH02, "sexo al
    # nacer"). Rechazar está bien; lo que faltaba era decir CUÁL de las condiciones
    # sobra y ofrecer la cifra sin ella —había 10.963 esperando del otro lado—.
    ("no-relevado-nombra-el-dato", "2023",
     "¿Cuántos hombres solteros hay de entre 40 y 47 años en Montevideo y son "
     "heterosexuales?", "no_relevado:orientación sexual"),
    ("no-relevado-y-la-cifra-sin-eso", "2023",
     "¿Cuántos hombres solteros hay de entre 40 y 47 años en Montevideo y son "
     "heterosexuales? — Omitir la condición que este censo no relevó: la orientación "
     "sexual", "cifra:10963"),
    # 15-ago-2026: la MISMA pregunta después de elegir el criterio en el chip.
    # Es el texto que el chip manda ahora (original + criterio), y la cifra verificada
    # contra la base es 619. Antes esta vuelta devolvía 16,48 -el porcentaje del país-
    # porque el chip reemplazaba la pregunta en vez de precisarla.
    ("criterio-conserva-filtros", "2023",
     "¿Cuántos hombres solteros hay de entre 40 y 47 años en el municipio B de Montevideo "
     "y están ocupados y tienen un nivel educativo universitario o de postgrado? "
     "— Criterio elegido: Universidad o similar Y posgrado (lo habitual); excluye 0 "
     "(menor de 4) y los códigos de no respuesta.", "cifra:619"),
]


def _cifra_esperada(r, esperado):
    """¿Alguna cifra de la primera fila es la esperada? Se controla el NÚMERO y no el
    SQL: hay más de una forma correcta de escribirlo y una sola respuesta correcta."""
    tolerancia = 1.0 if abs(esperado) >= 1000 else 0.011
    for fila in (r.get("datos") or []):
        for v in fila.values():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if abs(float(v) - esperado) <= tolerancia:
                    return True
    return False


def _narracion_desglose(texto, filas):
    """¿La narración de un desglose dice lo que tiene que decir?

    Cuatro condiciones, ninguna basada en el LARGO del texto:
      (a) no está vacía;
      (b) trae el TOTAL de la métrica, con separador de miles como lo escribe
          comun/formato.py. El total se calcula acá sumando el resultado: si se
          escribiera a mano, el control dejaría de valer el día que cambie la base;
      (c) trae CUÁNTAS unidades componen ese total;
      (d) menciona el censo o el año, para que la cifra no quede sin fuente.
    """
    if not texto or len(texto.strip()) <= 20:
        return False
    metricas = [c for f in filas[:1] for c, v in f.items()
                if c.lower() != "geo_codigo" and isinstance(v, (int, float))]
    if not metricas:
        return False
    total = sum((f.get(metricas[0]) or 0) for f in filas)
    if formato.fmt_miles(int(round(total))) not in texto:
        return False
    if formato.fmt_miles(len(filas)) not in texto:
        return False
    return ("censo" in texto.lower()) or ("2023" in texto)


def capa_b():
    import consultar_1996, consultar_2004, consultar_2023
    from app import main as m2011
    m2011_mod = m2011
    motores = {"1996": consultar_1996.preguntar, "2004": consultar_2004.preguntar,
               "2011": m2011.responder_2011, "2023": consultar_2023.preguntar}
    print("\n=== CAPA B · extremo a extremo (con modelo) ===")
    respuestas = {}
    for ident, censo_fijo, pregunta, comprobacion in PREGUNTAS_B:
        for censo in ([censo_fijo] if censo_fijo else CENSOS):
            t0 = time.time()
            try:
                # La batería tampoco es una pregunta de usuario: se marca, para que
                # correrla no le meta llamadas sin dueño al log del piloto.
                usage_log.iniciar(censo)
                r = motores[censo](pregunta)
            except Exception as exc:                      # noqa: BLE001
                r = {"ok": False, "respuesta": "EXCEPCIÓN: %s" % exc, "motivo": "excepcion"}
            finally:
                usage_log.cerrar("bateria")
            respuestas[(ident, censo)] = r
            # Lo que se controla es la respuesta TAL COMO la ve el usuario: la línea
            # de ponderación —lo único que nombra "Censo 2023"— la agrega app/main.py,
            # no el motor. Controlar el texto del motor era controlar algo que nadie ve.
            publico = m2011_mod.respuesta_publica(censo, r)
            texto = publico.lower()
            sql = (r.get("sql") or "").lower()

            if comprobacion == "no_confidencialidad":
                ok = "confidencialidad" not in texto
            elif comprobacion == "pide_opciones":
                ok = bool(r.get("opciones")) or r.get("motivo") in (
                    rechazos.AMBIGUA, rechazos.FRAGMENTADA, rechazos.NO_RELEVADA)
            elif comprobacion == "responde_y_ofrece":
                # La colisión departamento/ciudad no bloquea: responde, declara cuál
                # leyó y ofrece la otra lectura como chip.
                ok = bool(r.get("ok")) and bool(r.get("opciones"))
            elif comprobacion.startswith("no_relevado:"):
                # No alcanza con rechazar: el rechazo tiene que NOMBRAR el dato que
                # falta y ofrecer la pregunta sin esa condición. El mensaje fijo de
                # antes ("no puede responderse con las variables disponibles") dejaba
                # al usuario sin saber cuál de sus cuatro condiciones sobraba.
                esperado = comprobacion.split(":", 1)[1].lower()
                ok = (r.get("veredicto") == "NO_RESPONDIBLE"
                      and esperado in texto and bool(r.get("opciones")))
            elif comprobacion.startswith("diccionario:"):
                # Respondida desde el diccionario: sin SQL, y nombrando la variable.
                variable = comprobacion.split(":", 1)[1]
                ok = (r.get("veredicto") == "DICCIONARIO" and not r.get("sql")
                      and bool(r.get("variables"))
                      and (not variable or variable in r.get("variables", [])))
            elif comprobacion == "sql_no_diccionario":
                ok = bool(r.get("ok")) and bool(r.get("sql")) and bool(r.get("datos"))
            elif comprobacion == "equivalencia_ciuo08":
                nombres = {str(v) for f in (r.get("datos") or []) for v in f.values()}
                ok = (bool(r.get("ok")) and "ciuo08_gran_grupo" in sql
                      and "Directores y gerentes" in nombres
                      and m2011_mod.EQUIVALENCIA_CIUO08_1996.lower() in texto)
            elif comprobacion == "equivalencia_ciiu4":
                # Sectores en las secciones de la CIIU Rev. 4: la construcción con su cifra,
                # la fila de las ramas que no se reparten a la vista, y la nota que dice de
                # dónde sale la correspondencia.
                filas = r.get("datos") or []
                vals = {v for f in filas for v in f.values() if isinstance(v, (int, float))}
                nombres = {str(v) for f in filas for v in f.values()}
                ok = (bool(r.get("ok")) and "ciiu4_seccion" in sql
                      # 74.117 = construcción entre los OCUPADOS (tipoacti='1'), que es lo
                      # que pide la pregunta; 85.795 son todos los que tienen rama.
                      and "Construcción" in nombres and 74117 in vals
                      and "Sin sección única en la CIIU Rev. 4" in nombres
                      and m2011_mod.EQUIVALENCIA_CIIU4_1996.lower() in texto)
            elif comprobacion == "domesticas_1996":
                # Una ocupación concreta muestra las DOS clasificaciones: se filtra por la
                # CIUO-08 y el desglose trae la ocupación original de 1996. Tiene que
                # aparecer 'Empleada o criada doméstica' con su cifra (64.467; 63.544
                # mujeres) y la respuesta decir que la CIUO-08 es una equivalencia.
                filas = r.get("datos") or []
                vals = {v for f in filas for v in f.values() if isinstance(v, (int, float))}
                nombres = {str(v) for f in filas for v in f.values()}
                ok = (bool(r.get("ok")) and "ciuo08_" in sql and "descripcion" in sql
                      and "Empleada o criada doméstica" in nombres
                      and bool(vals & {64467, 63544})
                      # el total no puede ser el del subgrupo 911 entero, que suma a
                      # los limpiadores de oficinas y hoteles (125.087)
                      and "125.087" not in texto and "125087" not in texto
                      # el grupo CIUO-08 no puede salir rotulado como CNUO-95
                      and "grupo cnuo" not in texto
                      and m2011_mod.EQUIVALENCIA_CIUO08_1996.lower() in texto)
            elif comprobacion == "subgrupos_ciuo08":
                nombres = {str(v) for f in (r.get("datos") or []) for v in f.values()}
                ok = (bool(r.get("ok")) and "ciuo08_subgrupo" in sql
                      and any(n.startswith("Limpiadores y asistentes") for n in nombres)
                      and m2011_mod.EQUIVALENCIA_CIUO08_1996.lower() in texto)
            elif comprobacion == "usa_cnuo":
                ok = bool(r.get("ok")) and "cnuo96" in sql and "cota70" not in sql
            elif comprobacion == "sin_filtro_sexo":
                ok = not any(p in sql for p in ("perph02", "sexo ="))
            elif comprobacion.startswith("cifra:"):
                ok = bool(r.get("ok")) and _cifra_esperada(r, float(comprobacion.split(":")[1]))
            elif comprobacion == "tabla_completa":
                # DOS capas separadas, porque fallan por motivos distintos.
                #
                # DETERMINÍSTICA: la tabla llega entera (4.355 segmentos, antes 300) y
                # el mapa nacional POR SEGMENTO se dibuja con una unidad por fila. Esto
                # es lo que se rompería en silencio: un desglose sin mapa sigue
                # contestando bien, así que nadie lo notaría hasta mirar la pantalla.
                #
                # NARRACIÓN: hasta el 14-sep-2026 esto era `len(texto) > 80`, un
                # sustituto de "no se quedó mudo" calibrado para gpt-5.5. Con el
                # redactor en gpt-5.4-mini, que narra más corto, fallaba 4 de 5 veces
                # sin que nada estuviera mal: la tabla y el mapa salían perfectos. Un
                # umbral de largo no mide si la respuesta dice lo que tiene que decir.
                # Ahora se controla el CONTENIDO, y las cifras salen del resultado de
                # la consulta —no escritas a mano acá—, formateadas por comun/formato.py,
                # que es el mismo formateo que ve el usuario.
                filas = r.get("datos") or []
                mapa = r.get("mapa") or {}
                det = (bool(r.get("ok")) and len(filas) >= 4000
                       and mapa.get("nivel") == "segmento_2023"
                       and len(mapa.get("datos") or []) == len(filas))
                # Se registran por separado, no como un and: si falla, hay que poder
                # ver CUÁL de las dos capas falló sin volver a correr nada.
                control("B/%s-det" % ident, "%s · %s [tabla+mapa]" % (censo, pregunta[:32]),
                        det, len(filas), ">=4000 filas y mapa segmento_2023")
                control("B/%s-narr" % ident, "%s · %s [narración]" % (censo, pregunta[:32]),
                        _narracion_desglose(publico, filas), publico[:60],
                        "total + nº de unidades + censo", tipo="narr")
                continue
            elif comprobacion == "desocupadas_1996":
                # Se controla la CIFRA, no el SQL: hay más de una forma correcta de
                # escribir el filtro, y una sola respuesta correcta.
                vals = [v for f in (r.get("datos") or [{}]) for v in f.values()
                        if isinstance(v, (int, float))]
                ok = bool(r.get("ok")) and vals[:1] == [140476]
            else:
                ok = bool(r.get("ok"))
            control("B/%s" % ident, "%s · %s" % (censo, pregunta[:40]), ok,
                    (r.get("motivo") or r.get("veredicto") or "")[:40], comprobacion,
                    tipo=("narr" if comprobacion == "no_confidencialidad"
                          or comprobacion.startswith("no_relevado:") else "det"))
            print("      (%.1fs) %s" % (time.time() - t0, (r.get("respuesta") or "")[:110]))

    # La fuente en el TEXTO de toda respuesta respondida, no solo en la etiqueta
    # de la página: "Copiar respuesta" copia solo el texto. La pone el código, así
    # que es determinística: si falta en una sola, es un bug.
    for censo in CENSOS:
        linea = m2011_mod.linea_fuente(censo)
        ok_r = [(i, r) for (i, c), r in respuestas.items() if c == censo and r.get("ok")]
        # Exactamente UNA vez: el redactor también la escribía y salía duplicada.
        sin = [i for i, r in ok_r
               if linea not in (t := m2011_mod.respuesta_publica(censo, r))
               or t.lower().count("fuente:") != 1]
        control("B/fuente", "%s · fuente en el texto (%d respondidas)" % (censo, len(ok_r)),
                bool(ok_r) and not sin, sin[:5], linea)

    # controles cruzados
    for censo in CENSOS:
        a = respuestas.get(("edad-a", censo), {}).get("datos")
        b = respuestas.get(("edad-b", censo), {}).get("datos")
        if a and b:
            va = [v for v in a[0].values() if isinstance(v, (int, float))]
            vb = [v for v in b[0].values() if isinstance(v, (int, float))]
            control("B/edad", "%s · 'mayores de 65' == '65 y más'" % censo,
                    va and vb and va[0] == vb[0], va[:1], vb[:1])


if __name__ == "__main__":
    if "A" in MODO:
        capa_a()
    if "B" in MODO:
        capa_b()
    fallos = [r for r in resultados if not r["ok"]]
    det = [r for r in resultados if r.get("tipo", "det") == "det"]
    narr = [r for r in resultados if r.get("tipo") == "narr"]
    print("\n  determinística: %d controles, %d fallos  (debe ser 0 SIEMPRE)"
          % (len(det), sum(1 for r in det if not r["ok"])))
    print("  narración:      %d controles, %d fallos  (se mide por tasa, 3 de 3)"
          % (len(narr), sum(1 for r in narr if not r["ok"])))
    print("\n%s  %d controles, %d fallos"
          % ("VERDE" if not fallos else "ROJO", len(resultados), len(fallos)))
    for f in fallos:
        print("   ✘ [%s] %s | obtenido=%r esperado=%r"
              % (f["capa"], f["control"], f["obtenido"], f["esperado"]))
    with open(os.environ.get("BATERIA_SALIDA", "logs/bateria_censos.json"), "w",
              encoding="utf-8") as fh:
        json.dump(resultados, fh, ensure_ascii=False, indent=1, default=str)
    sys.exit(1 if fallos else 0)
