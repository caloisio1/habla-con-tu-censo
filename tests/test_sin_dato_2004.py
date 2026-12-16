"""La suma de una distribución no se presenta como total si faltan unidades sin dato."""
import os

import pytest

from comun import pipeline, sin_dato

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "datos", "censo2004.db")
POR_TIPO = ("SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
            "uso_viv = 1 AND tipviv_p IN (1,2,3,4) GROUP BY tipviv_p ORDER BY 1 LIMIT 5000")
FILAS = [{"tipo": "Casa", "viviendas": 979141}, {"tipo": "Apartamento", "viviendas": 288748},
         {"tipo": "Local", "viviendas": 4666}, {"tipo": "Otro", "viviendas": 1016}]


def _fuera(sql):
    return [(f["variable"], f["unidades"]) for f in sin_dato.fuera_de_la_suma(sql, BASE, "2004")]


@pytest.mark.parametrize("sql, esperado", [
    (POR_TIPO, [("tipviv_p", 481)]),
    ("SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
     "tipviv_p NOT IN (0, 9) GROUP BY 1", [("tipviv_p", 481)]),
    ("SELECT desocupada, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
     "desocupada IN (1,2,3,4) GROUP BY desocupada", [("desocupada", 48)]),
    # el código 9 ya está en el resultado: no falta nada
    ("SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND uso_viv = 1 "
     "GROUP BY tipviv_p", []),
    # recorte pedido por el usuario (solo casas y apartamentos): no es una distribución
    ("SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
     "tipviv_p IN (1,2) GROUP BY 1", []),
    ("SELECT sexo, COUNT(*) AS personas FROM censo2004 WHERE per = 1 GROUP BY sexo", []),
    ("SELECT COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1", []),
    ("WITH t AS (SELECT tipviv_p FROM censo2004) SELECT tipviv_p, COUNT(*) FROM t GROUP BY 1", []),
])
def test_cuantas_unidades_sin_dato_quedan_fuera(sql, esperado):
    assert _fuera(sql) == esperado


def test_se_mide_en_el_universo_de_la_consulta():
    assert _fuera("SELECT tipviv_p, COUNT(*) AS viviendas FROM censo2004 WHERE viv = 1 AND "
                  "nom_dpto = 'MONTEVIDEO' AND tipviv_p BETWEEN 1 AND 4 GROUP BY 1") \
        == [("tipviv_p", 198)]


def test_otros_censos_no_se_tocan():
    assert sin_dato.fuera_de_la_suma(POR_TIPO, BASE, "1996") == []


def test_la_respuesta_no_llama_total_a_la_suma():
    fuera = sin_dato.fuera_de_la_suma(POR_TIPO, BASE, "2004")
    texto = ("| Tipo | Viviendas |\n|---|---:|\n| Casa | 979.141 |\n| **Total** | 1.273.571 |\n\n"
             "En total, hay 1.273.571 viviendas particulares. Las casas son 979.141 en total.")
    salida = sin_dato.sin_total_falso(texto, FILAS, ["viviendas"], fuera) \
        + sin_dato.nota(fuera, "viviendas")
    assert "En total, hay 1.273.571" not in salida and "Total** | 1.273.571" not in salida
    assert "Sumando las categorías mostradas, hay 1.273.571" in salida
    assert "| Suma de las categorías mostradas | 1.273.571 |" in salida
    assert "Las casas son 979.141 en total." in salida          # otra cifra: no se toca
    assert "no incluye 481 viviendas sin dato en «Tipo de vivienda particular»" in salida


def test_sin_faltantes_el_texto_queda_igual():
    texto = "En total, hay 1.273.571 viviendas."
    assert sin_dato.sin_total_falso(texto, FILAS, ["viviendas"], []) == texto
    assert sin_dato.nota([], "viviendas") == "" and sin_dato.instruccion([], "viviendas") == ""


def test_el_redactor_recibe_suma_y_no_total():
    fuera = sin_dato.fuera_de_la_suma(POR_TIPO, BASE, "2004")
    aviso = pipeline.totales_para_redactor(FILAS, ["viviendas"], 0,
                                           sin_dato.instruccion(fuera, "viviendas"))
    assert "SUMA DE LAS CATEGORÍAS MOSTRADAS" in aviso and "viviendas=1273571" in aviso
    assert "TOTALES ya calculados" not in aviso and "481 viviendas sin dato" in aviso
    assert "TOTALES ya calculados" in pipeline.totales_para_redactor(FILAS, ["viviendas"])


# SQL tal como lo escribe el modelo: la variable va dentro de un CASE y se agrupa por 1
SQL_MODELO = ("SELECT CASE tipviv_p WHEN 1 THEN 'Casa' WHEN 2 THEN 'Apartamento' WHEN 3 THEN "
              "'Local' WHEN 4 THEN 'Otro' END AS tipo_vivienda, COUNT(*) AS viviendas, "
              "COUNT(*) AS n_crudo FROM censo2004 WHERE viv = 1 AND uso_viv = 1 AND "
              "tipviv_p IN (1, 2, 3, 4) GROUP BY 1 ORDER BY MIN(tipviv_p), 1, 2, 3 LIMIT 50000")
SQL_MODELO_DESOC = ("SELECT CASE t.desocupada WHEN 1 THEN 'a' WHEN 2 THEN 'b' WHEN 3 THEN 'c' "
                    "WHEN 4 THEN 'd' END AS motivo, COUNT(*) AS viviendas, COUNT(*) AS n_crudo "
                    "FROM censo2004 AS t WHERE t.viv = 1 AND t.desocupada IN (1, 2, 3, 4) "
                    "GROUP BY 1 ORDER BY MIN(t.desocupada), 1, 2, 3 LIMIT 50000")


def test_con_el_sql_que_escribe_el_modelo():
    assert _fuera(SQL_MODELO) == [("tipviv_p", 481)]
    assert _fuera(SQL_MODELO_DESOC) == [("desocupada", 48)]


def test_calificador_de_una_tabla_que_no_esta():
    malo = ("SELECT COUNT(*) AS personas FROM censo2004 WHERE per = 1 AND t.dpto = '01' "
            "AND nom_barrio = 'CENTRO'")
    assert "t.dpto" not in pipeline._sin_alias_huerfano(malo)
    for bien in ("SELECT COUNT(*) FROM censo2004 AS t WHERE t.per = 1",
                 "SELECT COUNT(*) FROM censo2004 WHERE censo2004.per = 1",
                 "SELECT COUNT(*) FROM personas_1996 p JOIN cod_barrios_mvd b ON b.x = p.y "
                 "WHERE z.w = 1"):
        assert pipeline._sin_alias_huerfano(bien) == bien
