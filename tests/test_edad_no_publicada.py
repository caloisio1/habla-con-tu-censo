"""Censo 2011: las 53 personas sin edad publicada se avisan, no se imputan."""
import pytest

from comun import edad_no_publicada as enp
from comun import pipeline


@pytest.mark.parametrize("pregunta, aplica, distribucion", [
    ("¿Cuántos menores de 15 años hay?", True, False),
    ("¿Cuántas personas de 65 años o más hay?", True, False),
    ("¿Cuántos niños hay en Montevideo?", True, False),
    ("¿Cuántas personas hay por edad?", True, True),
    ("Población por grupos de edad", True, True),
    ("¿Cuántas personas hay en Salto?", False, False),
    ("¿Cuál es la tasa de desempleo?", False, False),
])
def test_detectar(pregunta, aplica, distribucion):
    assert enp.aplica(pregunta, "2011") is aplica
    assert (enp.es_distribucion(pregunta) if aplica else False) is distribucion


def test_solo_2011():
    for censo in ("1996", "2004", "2023"):
        assert enp.declaraciones("¿Cuántos menores de 15 años hay?", censo) == []


def test_la_distribucion_pide_la_fila_propia_y_el_conteo_no():
    assert "'Edad no publicada'" in enp.instruccion("Población por grupos de edad", "2011")
    assert "'Edad no publicada'" not in enp.instruccion("¿Cuántos menores de 15 años hay?", "2011")


def test_el_aviso_no_depende_del_modelo():
    _, contexto = pipeline.antes("¿Cuántos menores de 15 años hay?", "2011")
    texto = pipeline.asegurar_declaracion("Hay 714.952 personas menores de 15 años.", (), contexto)
    assert "53 personas sin edad publicada" in texto and "total nacional" in texto
