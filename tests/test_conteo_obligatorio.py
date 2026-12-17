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
