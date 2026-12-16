"""Con celdas suprimidas, la suma de lo publicado no se presenta como el total."""
from comun import pipeline

FILAS = [{"pais": "Argentina", "personas": 26256}, {"pais": "España", "personas": 21594}]


def test_sin_supresion_es_un_total():
    t = pipeline.totales_para_redactor(FILAS, ["personas"])
    assert "TOTALES ya calculados" in t and "personas=47850" in t


def test_con_supresion_es_suma_de_lo_publicado():
    t = pipeline.totales_para_redactor(FILAS, ["personas"], 12)
    assert "personas=47850" in t and "12 celda(s) suprimida(s)" in t
    assert "NO es el total del universo" in t and "TOTALES ya calculados" not in t
