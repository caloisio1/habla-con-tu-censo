"""La nota de ponderación del Censo 2023 dice de qué unidad es la estimación.

QA2 (17-dic-2026): una pregunta por hogares salía con «Cifras de personas…». Los
hogares también se ponderan (INE, cuadro 2: 1.376.921 contra 1.255.062 registrados).

Run: pytest tests/test_ponderacion_nota.py -q
"""
import os
import sys

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)

from comun import ponderacion          # noqa: E402
from app import main                   # noqa: E402

HOGARES = ("SELECT ROUND(SUM(w)) AS hogares, COUNT(*) AS n_crudo FROM "
           "(SELECT hogar_key, MAX(W) AS w FROM personas_2023 WHERE hogar_key IS NOT NULL "
           "GROUP BY hogar_key)")
HOGARES_DEPTO = ("SELECT d.codigo AS geo_codigo, d.nombre AS geo_nombre, ROUND(SUM(h.w)) AS hogares, "
                 "COUNT(*) AS n_crudo FROM (SELECT DEPARTAMENTO, hogar_key, MAX(W) AS w "
                 "FROM personas_2023 WHERE hogar_key IS NOT NULL GROUP BY DEPARTAMENTO, hogar_key) h "
                 "JOIN departamentos_2023 d ON h.DEPARTAMENTO = d.codigo GROUP BY d.codigo, d.nombre")
HOGARES_CTE = ("WITH h AS (SELECT hogar_key, MAX(W) AS w FROM personas_2023 "
               "WHERE hogar_key IS NOT NULL GROUP BY hogar_key) "
               "SELECT ROUND(SUM(w)) AS hogares, COUNT(*) AS n_crudo FROM h")
PERSONAS = "SELECT ROUND(SUM(W)) AS personas, COUNT(*) AS n_crudo FROM personas_2023 WHERE DEPARTAMENTO = '15'"
PERSONAS_CTE = ("WITH t AS (SELECT DEPARTAMENTO, SUM(W) AS p, COUNT(*) AS n FROM personas_2023 GROUP BY 1) "
                "SELECT DEPARTAMENTO, ROUND(100.0 * p / SUM(p) OVER (), 2) AS porcentaje, n AS n_crudo FROM t")
TAMANO = ("SELECT ROUND(SUM(personas) / SUM(w), 2) AS tamano_medio_hogar, COUNT(*) AS n_crudo "
          "FROM (SELECT hogar_key, MAX(W) AS w, SUM(W) AS personas FROM personas_2023 "
          "WHERE hogar_key IS NOT NULL GROUP BY hogar_key)")
VIVIENDAS = "SELECT COUNT(*) AS viviendas FROM viviendas_2023 WHERE VIVVO02 = 2"


def test_hogares_ponderados_son_hogares():
    for sql in (HOGARES, HOGARES_DEPTO, HOGARES_CTE):
        assert ponderacion.unidades(sql) == {"hogares"}, sql
        assert ponderacion.nota(sql).startswith("Cifras de hogares del Censo 2023")


def test_personas_siguen_con_la_nota_de_siempre():
    for sql in (PERSONAS, PERSONAS_CTE):
        assert ponderacion.unidades(sql) == {"personas"}, sql
        assert ponderacion.nota(sql) == main.PONDERACION_2023
    assert main.PONDERACION_2023.startswith("Cifras de personas del Censo 2023")


def test_el_tamano_medio_del_hogar_pondera_las_dos_unidades():
    assert ponderacion.unidades(TAMANO) == {"personas", "hogares"}
    assert "personas y de hogares" in ponderacion.nota(TAMANO)


def test_las_viviendas_no_llevan_nota():
    assert ponderacion.unidades(VIVIENDAS) == frozenset()
    assert ponderacion.nota(VIVIENDAS) is None


def test_un_sql_ilegible_cae_en_la_nota_de_personas():
    assert ponderacion.nota("SELECT SUM(W FROM (((") == main.PONDERACION_2023


def test_la_respuesta_publica_de_hogares_no_habla_de_personas():
    """El caso que reprodujo QA2, tal cual: SQL aprobado + ok=True por respuesta_publica."""
    texto = main.respuesta_publica("2023", {"ok": True, "sql": HOGARES,
                                            "respuesta": "En Uruguay hay 1.376.921 hogares."})
    assert "Cifras de hogares del Censo 2023" in texto
    assert "Cifras de personas" not in texto
    assert "Fuente: Censo 2023" in texto


def test_la_respuesta_publica_de_personas_y_de_otros_censos_no_cambia():
    per = main.respuesta_publica("2023", {"ok": True, "sql": PERSONAS, "respuesta": "x"})
    assert main.PONDERACION_2023 in per
    viv = main.respuesta_publica("2023", {"ok": True, "sql": VIVIENDAS, "respuesta": "x"})
    assert "ponderado" not in viv
    h11 = main.respuesta_publica("2011", {"ok": True, "sql": HOGARES, "respuesta": "x"})
    assert "ponderado" not in h11
