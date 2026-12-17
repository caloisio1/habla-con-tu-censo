"""La suma de una distribución no se presenta como total si faltan unidades sin dato.

Vale para los cuatro censos: el archivo conserva el nombre con que nació (2004).
"""
import pytest

import consultar_1996
import consultar_2004
import consultar_2023
import motor_historico
from app import main as censo2011
from comun import pipeline, sin_dato


def _motor(modulo):
    return [v for v in vars(modulo).values() if isinstance(v, motor_historico.Motor)][0]


M96, M04 = _motor(consultar_1996), _motor(consultar_2004)
MAPAS = {"1996": sin_dato.mapas_desde_lineas(M96._lineas),
         "2004": sin_dato.mapas_desde_lineas(M04._lineas),
         "2011": censo2011._mapas_sin_dato(),
         "2023": consultar_2023._MAPAS_SIN_DATO}
BASES = {"1996": M96.db, "2004": M04.db, "2011": censo2011.DB_PATH, "2023": consultar_2023.DB}

POR_TIPO = ("SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
            "uso_viv = 1 AND tipviv_p IN (1,2,3,4) GROUP BY tipviv_p ORDER BY 1 LIMIT 5000")
FILAS = [{"tipo": "Casa", "viviendas": 979141}, {"tipo": "Apartamento", "viviendas": 288748},
         {"tipo": "Local", "viviendas": 4666}, {"tipo": "Otro", "viviendas": 1016}]
# SQL tal como lo escribe el modelo: la variable va dentro de un CASE y se agrupa por 1
SQL_MODELO = ("SELECT CASE tipviv_p WHEN 1 THEN 'Casa' WHEN 2 THEN 'Apartamento' WHEN 3 THEN "
              "'Local' WHEN 4 THEN 'Otro' END AS tipo_vivienda, COUNT(*) AS viviendas, "
              "COUNT(*) AS n_crudo FROM censo2004 WHERE viv = 1 AND uso_viv = 1 AND "
              "tipviv_p IN (1, 2, 3, 4) GROUP BY 1 ORDER BY MIN(tipviv_p), 1, 2, 3 LIMIT 50000")
SQL_MODELO_DESOC = ("SELECT CASE t.desocupada WHEN 1 THEN 'a' WHEN 2 THEN 'b' WHEN 3 THEN 'c' "
                    "WHEN 4 THEN 'd' END AS motivo, COUNT(*) AS viviendas, COUNT(*) AS n_crudo "
                    "FROM censo2004 AS t WHERE t.viv = 1 AND t.desocupada IN (1, 2, 3, 4) "
                    "GROUP BY 1 ORDER BY MIN(t.desocupada), 1, 2, 3 LIMIT 50000")


def _fuera(sql, censo="2004"):
    return sin_dato.fuera_de_la_suma(sql, BASES[censo], *MAPAS[censo])


def _resumen(sql, censo="2004"):
    return [(f["variable"], sum(n for _c, _e, n in f["sin_dato"]), f["sin_valor"])
            for f in _fuera(sql, censo)]


@pytest.mark.parametrize("censo, sql, esperado", [
    ("2004", POR_TIPO, [("tipviv_p", 481, 0)]),
    ("2004", SQL_MODELO, [("tipviv_p", 481, 0)]),
    ("2004", SQL_MODELO_DESOC, [("desocupada", 48, 0)]),
    # las colectivas (código 0, «No corresponde») están fuera del universo: no se avisan
    ("2004", "SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
             "tipviv_p NOT IN (0, 9) GROUP BY 1", [("tipviv_p", 481, 0)]),
    # se mide en el universo de la consulta
    ("2004", "SELECT nom_dpto, tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 "
             "AND nom_dpto = 'MONTEVIDEO' AND tipviv_p BETWEEN 1 AND 4 GROUP BY 1, 2",
     [("tipviv_p", 198, 0)]),
    # el código 9 ya está en el resultado: no falta nada
    ("2004", "SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
             "uso_viv = 1 GROUP BY tipviv_p", []),
    # recorte pedido por la pregunta: quedan fuera categorías válidas
    ("2004", "SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
             "tipviv_p IN (1,2) GROUP BY 1", []),
    ("2004", "SELECT sexo, COUNT(*) AS personas FROM censo2004 WHERE per = 1 GROUP BY sexo", []),
    ("2004", "SELECT COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1", []),
    ("2004", "WITH t AS (SELECT tipviv_p FROM censo2004) SELECT tipviv_p, COUNT(*) FROM t "
             "WHERE tipviv_p IN (1,2,3,4) GROUP BY 1", []),
    # 1996: los «Ignorado» que el esquema manda excluir
    ("1996", "SELECT jubopen, COUNT(*) AS personas FROM personas_1996 WHERE jubopen IN "
             "('1','2') GROUP BY jubopen", [("jubopen", 242213, 0)]),
    ("1996", "SELECT leeryesc, COUNT(*) AS personas FROM personas_1996 WHERE leeryesc IN "
             "('1','2') GROUP BY 1", [("leeryesc", 7609, 161412)]),
    ("1996", "SELECT edad, COUNT(*) AS personas FROM personas_1996 WHERE edad BETWEEN 15 "
             "AND 64 GROUP BY edad", []),
    ("1996", "SELECT sexo, COUNT(*) AS personas FROM personas_1996 GROUP BY sexo", []),
    # 2023: el INE entrega en blanco lo que no corresponde y lo no relevado
    ("2023", "SELECT HOGSH01, ROUND(SUM(W)) AS personas, COUNT(*) AS n_crudo FROM "
             "personas_2023 WHERE HOGSH01 IS NOT NULL GROUP BY HOGSH01",
     [("hogsh01", 0, 67465)]),
    ("2023", "SELECT SEXO, ROUND(SUM(W)) AS personas, COUNT(*) AS n_crudo FROM personas_2023 "
             "GROUP BY SEXO", []),
])
def test_cuanto_queda_fuera_de_la_distribucion(censo, sql, esperado):
    assert _resumen(sql, censo) == esperado


def test_un_porcentaje_no_es_una_suma():
    assert _fuera("SELECT tipviv_p, ROUND(100.0 * COUNT(*) / 1000, 2) AS porcentaje FROM "
                  "censo2004 WHERE viv = 1 AND tipviv_p IN (1,2,3,4) GROUP BY 1") == []


def test_la_respuesta_no_llama_total_a_la_suma():
    fuera = _fuera(POR_TIPO)
    texto = ("| Tipo | Viviendas |\n|---|---:|\n| Casa | 979.141 |\n| **Total** | 1.273.571 |\n\n"
             "En total, hay 1.273.571 viviendas particulares. Las casas son 979.141 en total.")
    salida = sin_dato.sin_total_falso(texto, FILAS, ["viviendas"], fuera) \
        + sin_dato.nota(fuera, "viviendas")
    assert "En total, hay 1.273.571" not in salida and "Total** | 1.273.571" not in salida
    assert "Sumando las categorías mostradas, hay 1.273.571" in salida
    assert "| Suma de las categorías mostradas | 1.273.571 |" in salida
    assert "Las casas son 979.141 en total." in salida          # otra cifra: no se toca
    assert "no incluye 481 viviendas sin dato en «Tipo de vivienda particular»" in salida


def test_la_nota_nombra_el_motivo():
    nota = sin_dato.nota(_fuera(
        "SELECT leeryesc, COUNT(*) AS personas FROM personas_1996 WHERE leeryesc IN "
        "('1','2') GROUP BY 1", "1996"), "personas")
    assert "7.609 personas sin dato en «¿Sabe leer y escribir?» (código 9: IGNORADO)" in nota
    assert "161.412 personas sin valor registrado" in nota


def test_sin_faltantes_el_texto_queda_igual():
    texto = "En total, hay 1.273.571 viviendas."
    assert sin_dato.sin_total_falso(texto, FILAS, ["viviendas"], []) == texto
    assert sin_dato.nota([], "viviendas") == "" and sin_dato.instruccion([], "viviendas") == ""


def test_el_redactor_recibe_suma_y_no_total():
    aviso = pipeline.totales_para_redactor(
        FILAS, ["viviendas"], 0, sin_dato.instruccion(_fuera(POR_TIPO), "viviendas"))
    assert "SUMA DE LAS CATEGORÍAS MOSTRADAS" in aviso and "viviendas=1273571" in aviso
    assert "TOTALES ya calculados" not in aviso and "481 viviendas sin dato" in aviso
    assert "TOTALES ya calculados" in pipeline.totales_para_redactor(FILAS, ["viviendas"])


def test_calificador_de_una_tabla_que_no_esta():
    malo = ("SELECT COUNT(*) AS personas FROM censo2004 WHERE per = 1 AND t.dpto = '01' "
            "AND nom_barrio = 'CENTRO'")
    assert "t.dpto" not in pipeline._sin_alias_huerfano(malo)
    for bien in ("SELECT COUNT(*) FROM censo2004 AS t WHERE t.per = 1",
                 "SELECT COUNT(*) FROM censo2004 WHERE censo2004.per = 1",
                 "SELECT COUNT(*) FROM personas_1996 p JOIN cod_barrios_mvd b ON b.x = p.y "
                 "WHERE z.w = 1"):
        assert pipeline._sin_alias_huerfano(bien) == bien
