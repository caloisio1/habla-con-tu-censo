"""El conteo de control es obligatorio: sin él no se publica nada.

17-dic-2026. Un porcentaje sin columna de conteo pasaba el validador de 1996, 2004 y 2011
y la supresión, al no tener qué mirar, lo daba por publicable: salía el 33,3 % de las 3
personas de 106 años (2004) y el 0,0 % de las 2 de 108 (2011). Dos barreras, independientes:
los cuatro validadores exigen la columna y comun/supresion.py rechaza el resultado sin ella.

Run: pytest tests/test_conteo_obligatorio.py -q
"""
import os
import sys
from decimal import Decimal

import pytest

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)

from comun import pipeline, rechazos, supresion          # noqa: E402
from app import sql_guard as g2011                         # noqa: E402
import sql_guard_2023 as g2023                             # noqa: E402
from sql_guard_historicos import GUARD_1996, GUARD_2004, SQLNoSeguro as NoSeguroHist  # noqa: E402


# ── segunda barrera: el módulo común ──────────────────────────────────────
def test_sin_columnas_de_conteo_no_se_publica():
    with pytest.raises(supresion.ConteoAusente):
        supresion.suprimir_celdas_chicas([{"porcentaje": 33.3}], [])


@pytest.mark.parametrize("valor", [None, "12", -1, 2.5, True])
def test_conteo_invalido_no_se_publica(valor):
    with pytest.raises(supresion.ConteoAusente):
        supresion.suprimir_celdas_chicas([{"porcentaje": 33.3, "n_crudo": valor}], ["n_crudo"])


def test_fila_sin_su_conteo_no_se_publica():
    with pytest.raises(supresion.ConteoAusente):
        supresion.suprimir_celdas_chicas([{"porcentaje": 33.3}], ["n_crudo"])


def test_la_regla_de_siempre_no_cambia():
    filas = [{"g": "a", "n_crudo": 0}, {"g": "b", "n_crudo": 3}, {"g": "c", "n_crudo": 5},
             {"g": "d", "n_crudo": 12.0}, {"g": "e", "n_crudo": Decimal("40")}]
    pub, suprimidas, vacias = supresion.suprimir_celdas_chicas(filas, ["n_crudo"])
    assert [f["g"] for f in pub] == ["c", "d", "e"] and (suprimidas, vacias) == (1, 1)


def test_el_rechazo_por_falta_de_conteo_no_habla_de_confidencialidad():
    filas, sup, vac, rechazo = pipeline.sobre_filas([{"porcentaje": 33.3}], [])
    assert filas == [] and rechazo is not None
    assert rechazo.codigo == rechazos.PROCESAMIENTO
    assert "confidencial" not in rechazo.mensaje.lower()


def test_la_supresion_real_ofrece_ampliar_el_grupo():
    _, _, _, rechazo = pipeline.sobre_filas([{"personas": 3}], ["personas"])
    assert rechazo.codigo == rechazos.SUPRESION
    assert "ampliar el grupo de edad" in rechazo.mensaje and "ámbito geográfico mayor" in rechazo.mensaje


# ── primera barrera: los cuatro validadores ───────────────────────────────
PCT = {
    "1996": (GUARD_1996.validar, NoSeguroHist,
             "SELECT ROUND(100.0*SUM(CASE WHEN sexo='1' THEN 1 ELSE 0 END)/COUNT(*),1) AS porcentaje%s "
             "FROM personas_1996 WHERE edad = 98", ", COUNT(*) AS n_crudo"),
    "2004": (GUARD_2004.validar, NoSeguroHist,
             "SELECT ROUND(100.0*SUM(CASE WHEN sexo=1 THEN 1 ELSE 0 END)/COUNT(*),1) AS porcentaje%s "
             "FROM censo2004 WHERE per=1 AND edad = 106", ", COUNT(*) AS n_crudo"),
    "2011": (g2011.validar, g2011.SQLNoSeguro,
             "SELECT ROUND(100.0*SUM(CASE WHEN sexo='Mujer' THEN 1 ELSE 0 END)/COUNT(*),1) AS porcentaje%s "
             "FROM personas WHERE edad = 108", ", COUNT(*) AS n_validos"),
    "2023": (g2023.validar, g2023.SQLNoSeguro,
             "SELECT ROUND(100.0*SUM(CASE WHEN PERPH02='2' THEN W ELSE 0 END)/SUM(W) + 0*COUNT(*),1) "
             "AS porcentaje%s FROM personas_2023 WHERE PERNA01 = 109", ", COUNT(*) AS n_crudo"),
}


@pytest.mark.parametrize("censo", sorted(PCT))
def test_porcentaje_sin_columna_de_conteo_se_rechaza(censo):
    validar, NoSeguro, sql, _ = PCT[censo]
    with pytest.raises(NoSeguro, match="conteo de control"):
        validar(sql % "")


@pytest.mark.parametrize("censo", sorted(PCT))
def test_porcentaje_con_su_conteo_pasa_y_queda_identificado(censo):
    validar, _, sql, conteo = PCT[censo]
    _, columnas = validar(sql % conteo)
    assert columnas == [conteo.split(" AS ")[1]]


def test_la_subconsulta_que_cuenta_es_un_conteo():
    """Dos conteos lado a lado en subconsultas escalares: antes no se identificaban como
    conteos y un 1 a 4 ahí adentro se publicaba."""
    _, columnas = GUARD_1996.validar(
        "SELECT (SELECT COUNT(DISTINCT hogar_key) FROM personas_1996) AS hogares, "
        "(SELECT COUNT(*) FROM viviendas_1996 WHERE condocup <> '1') AS desocupadas")
    assert columnas == ["hogares", "desocupadas"]


# ── numerador y complemento de una proporción ─────────────────────────────
from comun import ejecutor, razones                        # noqa: E402
import consultar_2004, consultar_2023                      # noqa: E402
from app import main                                       # noqa: E402


def test_el_validador_agrega_los_controles_de_la_proporcion():
    sql, conteos = GUARD_2004.validar(
        "SELECT ROUND(100.0*SUM(CASE WHEN sexo=1 THEN 1 ELSE 0 END)/COUNT(*),1) AS porcentaje, "
        "COUNT(*) AS n_crudo FROM censo2004 WHERE per=1")
    assert "control_numerador_1" in sql and "control_denominador_1" in sql
    assert conteos == ["n_crudo"]          # los controles no son la columna de conteo


def test_un_promedio_no_lleva_control_de_numerador():
    sql, _ = g2011.validar("SELECT ROUND(1.0*SUM(edad)/COUNT(*),1) AS promedio, "
                           "COUNT(*) AS n_validos FROM personas")
    assert "control_numerador" not in sql


@pytest.mark.parametrize("num, den, se_suprime", [
    (2, 1000, True),      # «0,2 % de 1.000» revela un numerador de 2
    (998, 1000, True),    # «99,8 %» revela lo mismo por el complemento
    (0, 1000, False),     # nadie: el cero no es una celda chica
    (1000, 1000, False),  # todos: complemento cero
    (5, 1000, False), (995, 1000, False), (400, 1000, False),
])
def test_numerador_y_complemento_chicos_se_suprimen(num, den, se_suprime):
    fila = {"porcentaje": round(100.0 * num / den, 1), "n_crudo": den,
            "control_numerador_1": num, "control_denominador_1": den}
    pub, suprimidas, _ = supresion.suprimir_celdas_chicas([fila], ["n_crudo"])
    assert (suprimidas == 1) is se_suprime and (pub == []) is se_suprime


def test_los_controles_no_llegan_a_la_salida():
    fila = {"porcentaje": 40.0, "n_crudo": 1000,
            "control_numerador_1": 400, "control_denominador_1": 1000}
    filas, _, _, rechazo = pipeline.sobre_filas([fila], ["n_crudo"])
    assert rechazo is None and filas == [{"porcentaje": 40.0, "n_crudo": 1000}]


def test_control_ilegible_no_se_publica():
    fila = {"porcentaje": 40.0, "n_crudo": 1000, "control_numerador_1": None}
    with pytest.raises(supresion.ConteoAusente):
        supresion.suprimir_celdas_chicas([fila], ["n_crudo"])


def _publicado(validar, base, sql):
    seguro, conteos = validar(sql)
    return pipeline.sobre_filas(ejecutor.filas(base, seguro), conteos)


def test_contra_la_base_el_numerador_chico_se_suprime_y_el_grande_no():
    """2004: mujeres de 100 años y más sobre TODAS las personas (numerador de cientos) se
    publica; personas de 106 años sobre todas (numerador de 3) se suprime, aunque el
    denominador sea de millones."""
    base = consultar_2004._motor.db
    f = ("SELECT ROUND(100.0*SUM(CASE WHEN %s THEN 1 ELSE 0 END)/COUNT(*),6) AS porcentaje, "
         "COUNT(*) AS n_crudo FROM censo2004 WHERE per=1")
    filas, sup, _, rechazo = _publicado(GUARD_2004.validar, base, f % "edad >= 100 AND sexo = 2")
    assert rechazo is None and sup == 0 and list(filas[0]) == ["porcentaje", "n_crudo"]
    filas, sup, _, rechazo = _publicado(GUARD_2004.validar, base, f % "edad = 106")
    assert filas == [] and sup == 1 and rechazo.codigo == rechazos.SUPRESION


def test_contra_la_base_2023_el_control_es_sin_ponderar():
    """La cifra sale de los pesos; el resguardo, de los casos sin ponderar."""
    seguro, conteos = g2023.validar(
        "SELECT ROUND(100.0*SUM(CASE WHEN PERNA01 = 109 THEN W ELSE 0 END)/SUM(W),6) AS porcentaje, "
        "COUNT(*) AS n_crudo FROM personas_2023")
    assert "THEN 1 ELSE 0 END) AS control_numerador_1" in seguro
    filas, sup, _, rechazo = pipeline.sobre_filas(ejecutor.filas(consultar_2023.DB, seguro), conteos)
    assert filas == [] and sup == 1 and rechazo.codigo == rechazos.SUPRESION
