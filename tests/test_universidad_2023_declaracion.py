"""Censo 2023: la respuesta sobre universidad declara qué mide y sobre qué base."""
from comun import nivel_universitario as nu


def test_2023_declara_maximo_nivel_y_la_base_del_porcentaje():
    d = " ".join(nu.declaraciones("¿Qué porcentaje de la población tiene universidad?", "2023"))
    assert "completos e incompletos" in d
    assert "4 años o más con nivel educativo válido" in d
    assert "posgrado integran esa base" in d


def test_sin_porcentaje_no_habla_de_la_base():
    d = " ".join(nu.declaraciones("¿Cuántas personas tienen universidad?", "2023"))
    assert "completos e incompletos" in d and "4 años o más" not in d


def test_2011_no_cambia():
    d = " ".join(nu.declaraciones("¿Cuántas personas tienen universidad?", "2011"))
    assert "completos e incompletos" not in d
