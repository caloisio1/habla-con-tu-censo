-- Uruguay · Censo de 1996 · Controles de solo lectura para staging
-- Fuente de códigos https://www4.ine.gub.uy/anda/index.php/catalog/45/data-dictionary/F7?file_name=POB_96
-- Reemplazar POB_96 por la tabla o vista local de personas, una fila por persona.
-- Se usan los nombres del INE y códigos numéricos. Adaptar alias y tipos si difieren.
-- Ejecutar las consultas por separado. Los recuentos de referencia se tomaron del
-- diagnóstico compartido, salvo los totales publicados por el INE que se indican.
-- Conservar los NULL. Ninguna consulta modifica la base ni llama a un modelo.

-- 1. Cobertura antes de cualquier unión. INE publicó 3.163.763 personas y
-- 970.037 hogares particulares. Si hay diferencias, verificar primero el origen.
SELECT COUNT(*) AS personas,
       SUM(CASE WHEN parentesco = 1 THEN 1 ELSE 0 END) AS jefaturas,
       SUM(CASE WHEN parentesco = 11 THEN 1 ELSE 0 END) AS personas_en_colectivos,
       SUM(CASE WHEN parentesco IS NULL OR parentesco NOT BETWEEN 1 AND 11
                THEN 1 ELSE 0 END) AS parentesco_a_revisar
FROM POB_96;

-- 2. Clave candidata para los hogares particulares. Sustituir por el identificador
-- local si existe. Confirmar la función de hogarviv antes de propagar datos.
-- Toda clave utilizable debe ser completa, con una sola jefatura. Si el tamaño
-- declarado en la jefatura difiere del observado, revisar uniones y definición.
WITH hogares AS (
    SELECT dpto, secc, segm, zona, vivienda, hogarviv,
           COUNT(*) AS miembros,
           SUM(CASE WHEN parentesco = 1 THEN 1 ELSE 0 END) AS jefes,
           MAX(CASE WHEN parentesco = 1 THEN totalper END) AS declarados
    FROM POB_96
    WHERE parentesco BETWEEN 1 AND 10
    GROUP BY dpto, secc, segm, zona, vivienda, hogarviv
), control AS (
    SELECT CASE WHEN dpto IS NULL OR secc IS NULL OR segm IS NULL
                     OR zona IS NULL OR vivienda IS NULL OR hogarviv IS NULL
                THEN 'clave incompleta'
                WHEN jefes = 0 THEN 'sin jefatura'
                WHEN jefes > 1 THEN 'varias jefaturas'
                WHEN declarados IS NULL THEN 'sin total declarado'
                WHEN declarados <> miembros THEN 'revisar total de personas'
                ELSE 'coincide' END AS estado, miembros
    FROM hogares
)
SELECT estado, COUNT(*) AS claves, SUM(miembros) AS personas
FROM control GROUP BY estado ORDER BY estado;

-- 3. Cruce sin recodificar. Leer primero la fila de jefatura. Las demás filas
-- permiten rastrear si los campos están vacíos, repetidos o completados con cero.
WITH base AS (
    SELECT CASE WHEN parentesco = 1 THEN '1. Jefatura'
                WHEN parentesco BETWEEN 2 AND 10 THEN '2. Otro integrante'
                WHEN parentesco = 11 THEN '3. Colectivo'
                ELSE '4. Parentesco sin clasificar' END AS relacion,
           totnbi, cant_nbi,
           CASE WHEN vivnbi = 1 OR hacinbi = 1 OR agponbi = 1 OR evacnbi = 1 OR enernbi = 1
                THEN 1 ELSE 0 END AS alguna_marca
    FROM POB_96
)
SELECT relacion, totnbi, cant_nbi, COUNT(*) AS filas,
       SUM(alguna_marca) AS con_algun_componente_en_uno
FROM base GROUP BY relacion, totnbi, cant_nbi
ORDER BY relacion, totnbi, cant_nbi;

-- 4. ¿Qué filtro reproduce los 453.052 casos? Las columnas se solapan.
-- Un valor 9 en cant_nbi entra en > 0 pero queda fuera de BETWEEN 1 AND 5.
-- El cruce mide coincidencia empírica. ANDA no especifica una fórmula para totnbi.
SELECT parentesco,
       SUM(CASE WHEN cant_nbi > 0 THEN 1 ELSE 0 END) AS conteo_positivo_bruto,
       SUM(CASE WHEN cant_nbi BETWEEN 1 AND 5 THEN 1 ELSE 0 END) AS conteo_1_a_5,
       SUM(CASE WHEN cant_nbi = 9 THEN 1 ELSE 0 END) AS conteo_9,
       SUM(CASE WHEN cant_nbi IS NULL THEN 1 ELSE 0 END) AS conteo_nulo,
       SUM(CASE WHEN vivnbi = 1 OR hacinbi = 1 OR agponbi = 1 OR evacnbi = 1 OR enernbi = 1
                THEN 1 ELSE 0 END) AS algun_componente_en_uno
FROM POB_96 WHERE totnbi = 0
GROUP BY parentesco ORDER BY parentesco;

-- 5. Validar dominios de las siete NBI en la jefatura. Un código no documentado
-- requiere verificar el fichero fuente y las transformaciones de importación.
WITH j AS (
    SELECT vivnbi, hacinbi, agponbi, evacnbi, enernbi, totnbi, cant_nbi
    FROM POB_96 WHERE parentesco = 1
), valores AS (
    SELECT 'vivnbi' AS variable, vivnbi AS codigo, COUNT(*) AS hogares FROM j GROUP BY vivnbi
    UNION ALL SELECT 'hacinbi', hacinbi, COUNT(*) FROM j GROUP BY hacinbi
    UNION ALL SELECT 'agponbi', agponbi, COUNT(*) FROM j GROUP BY agponbi
    UNION ALL SELECT 'evacnbi', evacnbi, COUNT(*) FROM j GROUP BY evacnbi
    UNION ALL SELECT 'enernbi', enernbi, COUNT(*) FROM j GROUP BY enernbi
    UNION ALL SELECT 'totnbi', totnbi, COUNT(*) FROM j GROUP BY totnbi
    UNION ALL SELECT 'cant_nbi', cant_nbi, COUNT(*) FROM j GROUP BY cant_nbi
)
SELECT variable, codigo, hogares,
       CASE WHEN codigo IS NULL THEN 'nulo'
            WHEN variable = 'cant_nbi' AND codigo IN (0,1,2,3,4,5) THEN 'cantidad'
            WHEN codigo IN (0,1) THEN 'indicador'
            WHEN variable = 'vivnbi' AND codigo = 9 THEN 'ignorado'
            WHEN variable NOT IN ('vivnbi','cant_nbi') AND codigo = 2 THEN 'ignorado'
            ELSE 'fuera del dominio de ANDA' END AS control
FROM valores ORDER BY variable, codigo;

-- 6. Recalcular solo si los cinco componentes son binarios y están completos.
-- Los pares discordantes se desglosan por patrón de componentes para revisar si
-- se concentran en una dimensión o en cierta cantidad de carencias.
WITH patrones AS (
    SELECT vivnbi, hacinbi, agponbi, evacnbi, enernbi, totnbi, cant_nbi,
           CASE WHEN vivnbi IN (0,1) AND hacinbi IN (0,1) AND agponbi IN (0,1)
                     AND evacnbi IN (0,1) AND enernbi IN (0,1)
                THEN vivnbi + hacinbi + agponbi + evacnbi + enernbi END AS suma
    FROM POB_96 WHERE parentesco = 1
)
SELECT vivnbi, hacinbi, agponbi, evacnbi, enernbi, suma, cant_nbi, totnbi, COUNT(*) AS hogares
FROM patrones
GROUP BY vivnbi, hacinbi, agponbi, evacnbi, enernbi, suma, cant_nbi, totnbi
ORDER BY suma, cant_nbi, totnbi, vivnbi, hacinbi, agponbi, evacnbi, enernbi;

-- 7. Tipología. Comparar con el cuadro 8 del INE, La familia y el hogar.
-- 1 = 164.246 / 2 a 4 = 566.950 / 5 a 8 = 194.870 / 9 = 43.971.
-- Según el diagnóstico, 1.573 unipersonales tienen más de una persona
-- y 5.844 hogares de otros tipos pasan a 9 bajo la definición de 1985.
SELECT tipohogar, tipo85, COUNT(*) AS hogares,
       SUM(CASE WHEN totalper > 1 THEN 1 ELSE 0 END) AS con_mas_de_una_persona
FROM POB_96 WHERE parentesco = 1
GROUP BY tipohogar, tipo85 ORDER BY tipohogar, tipo85;

-- 8. Educación. La pregunta 12 envía a quienes nunca asistieron a la 16.
-- Diagnóstico sin filtros adicionales: 1,2,5 suman 560.279 y 3,4,6 suman
-- 2.059.071. El 9 aporta 254.173. Examinar los casos fuera del recorrido.
WITH educacion AS (
    SELECT CASE WHEN edad IS NULL THEN 'edad nula'
                WHEN edad < 3 THEN 'menor de 3'
                WHEN nivel = 1 THEN 'nunca asistió'
                WHEN nivel BETWEEN 2 AND 8 THEN 'nivel identificado'
                ELSE 'nivel ignorado o pendiente' END AS recorrido, finalizo
    FROM POB_96
)
SELECT recorrido, finalizo, COUNT(*) AS personas FROM educacion
GROUP BY recorrido, finalizo ORDER BY recorrido, finalizo;

-- 9. Actividad. El 5 identifica a un estudiante que también es jubilado o
-- pensionista. Figura sin casos en el diagnóstico compartido. Fuente del rótulo
-- https://montevideo.gub.uy/sites/default/files/documentos/memoriainformativa.pdf#page=86
-- Cruzar la pregunta 4 con la 13 y, por separado, incluir también la 17.
-- Comparar las dos últimas columnas por tipoacti, incluso para los códigos 4 y 6.
-- La última incluye la penúltima y cuenta a cada persona una sola vez.
-- Esta comprobación no reconstruye la regla de clasificación del INE.
SELECT tipoacti, COUNT(*) AS personas,
       SUM(CASE WHEN finalizo IN (1,2,5) THEN 1 ELSE 0 END) AS asiste_al_nivel,
       SUM(CASE WHEN jubopen = 1 THEN 1 ELSE 0 END) AS jubilado_o_pensionista,
       SUM(CASE WHEN jubopen = 1 AND finalizo IN (1,2,5)
                THEN 1 ELSE 0 END) AS jubopen_y_asiste_al_nivel,
       SUM(CASE WHEN jubopen = 1 AND (finalizo IN (1,2,5) OR niveltec = 1)
                THEN 1 ELSE 0 END) AS jubopen_y_asiste_al_nivel_o_curso_tecnico
FROM POB_96 WHERE edad >= 12
GROUP BY tipoacti ORDER BY tipoacti;

-- 10. Llegada. La pregunta 10 exige residencia habitual en Uruguay y nacimiento
-- en el exterior. Revisar el catálogo de países antes de clasificar como extranjero
-- un código de origen no departamental. Conservar las respuestas "aquí".
-- Comparar los 97.335 con 99 y las combinaciones de país y residencia.
-- Usar el catálogo local para resolver códigos especiales y filtrar el universo.
-- El INE publicó 92.378 personas nacidas en el extranjero en 1996.
WITH migracion AS (
    SELECT habitaqui, habdepc, nacioaqui, nacdepc,
           CASE WHEN llegada IS NULL THEN 'nulo'
                WHEN llegada = 99 THEN '99'
                WHEN llegada = 98 THEN '98'
                WHEN llegada = 0 THEN '00, incluye anteriores a 1900'
                WHEN llegada BETWEEN 1 AND 96 THEN '01 a 96'
                ELSE 'otro valor' END AS grupo_llegada
    FROM POB_96
)
SELECT grupo_llegada, habitaqui, habdepc, nacioaqui, nacdepc, COUNT(*) AS personas
FROM migracion
GROUP BY grupo_llegada, habitaqui, habdepc, nacioaqui, nacdepc
ORDER BY grupo_llegada, personas DESC;

-- 11. Insumo para contrastar los 288 códigos comunicados de ciur2 con el
-- codificador de la revisión correspondiente. Conservar el ancho de cuatro
-- posiciones al exportar. Un cruce frecuente con ciur3 no garantiza equivalencia.
SELECT ciur2, COUNT(*) AS personas, COUNT(DISTINCT ciur3) AS valores_ciur3,
       SUM(CASE WHEN ciur3 IS NULL THEN 1 ELSE 0 END) AS personas_sin_ciur3
FROM POB_96 GROUP BY ciur2 ORDER BY ciur2;
