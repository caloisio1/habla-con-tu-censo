"""Nacidos en el exterior en 1996: residentes habituales por defecto, y se declara."""
import pytest

from comun import nacidos_exterior as ne
from comun import pipeline


@pytest.mark.parametrize("pregunta, esperado", [
    ("¿Cuántas personas nacieron en el exterior?", ne.RESIDENTES),
    ("¿Cuántos extranjeros había?", ne.RESIDENTES),
    ("¿Cuántas mujeres nacieron en España?", ne.RESIDENTES),
    ("¿Cuántas personas nacieron en Argentina?", ne.RESIDENTES),
    ("¿Qué porcentaje de la población nació en el exterior?", ne.RESIDENTES),
    ("Personas por país de nacimiento", ne.RESIDENTES),
    ("¿Cuántas personas nacieron fuera del país?", ne.RESIDENTES),
    ("¿Cuántas personas censadas nacieron en el exterior?", ne.TODOS),
    ("¿Cuántos nacidos en el exterior había, incluyendo a los no residentes?", ne.TODOS),
    ("Nacidos en el exterior, residentes y no residentes", ne.TODOS),
    ("¿Cuántos nacidos en el exterior no eran residentes habituales?", ne.NO_RESIDENTES),
    ("¿Cuántos nacidos en el exterior residían habitualmente en el exterior?", ne.NO_RESIDENTES),
    ("¿Cuántos nacidos en el exterior estaban de paso?", ne.NO_RESIDENTES),
    ("¿Cuántos residentes habituales en Uruguay nacieron en el exterior?", ne.RESIDENTES),
    ("¿Cuántas personas nacieron en Europa?", ne.RESIDENTES),
    ("¿Cuántos italianos viven en Uruguay?", ne.RESIDENTES),
    ("¿Cuántos españoles había?", ne.RESIDENTES),
    ("¿Cuántas personas hablan de política?", None),
    ("¿Cuántas personas nacieron en Montevideo?", None),
    ("¿Cuántas personas nacieron en Uruguay?", None),
    ("¿Cuántas personas vivían en Salto?", None),
    ("¿Cuántos hogares tenían hacinamiento?", None),
])
def test_detectar(pregunta, esperado):
    assert ne.detectar(pregunta, "1996") == esperado


def test_solo_1996():
    for censo in ("2004", "2011", "2023"):
        assert ne.detectar("¿Cuántas personas nacieron en el exterior?", censo) is None
        assert ne.instruccion("¿Cuántas personas nacieron en el exterior?", censo) == ""


def test_tres_lecturas_de_residencia():
    r = ne.instruccion("¿Cuántas personas nacieron en el exterior?", "1996")
    t = ne.instruccion("¿Cuántas personas censadas nacieron en el exterior?", "1996")
    n = ne.instruccion("¿Cuántos nacidos en el exterior no eran residentes?", "1996")
    assert "habdepc < '30'" in r and "habdepc >= '30'" not in r
    assert "NO filtres por residencia" in t
    assert "habdepc >= '30'" in n and "habdepc < '30'" not in n


def test_el_porcentaje_usa_toda_la_poblacion_del_mismo_universo():
    """2,93 %: mismo criterio de residencia y sin excluir el nacimiento ignorado."""
    q = "¿Qué porcentaje de la población nació en el exterior?"
    i = ne.instruccion(q, "1996")
    assert "habdepc < '30'" in i and "NO excluyas nacdepc = '99'" in i
    assert any("incluidas las personas con lugar de nacimiento ignorado" in d
               for d in ne.declaraciones(q, "1996"))


def test_el_porcentaje_sin_ignorados_solo_si_se_pide():
    q = "¿Qué porcentaje nació en el exterior, excluyendo los lugares de nacimiento ignorados?"
    i = ne.instruccion(q, "1996")
    assert ne.ORIGEN_CONOCIDO in i and "NO excluyas" not in i
    assert any("no incluye en su base" in d for d in ne.declaraciones(q, "1996"))


def test_no_residentes_no_afirma_el_motivo_de_la_estancia():
    d = " ".join(ne.declaraciones("¿Cuántos nacidos en el exterior estaban de paso?", "1996"))
    assert "no el motivo de la estancia" in d and "de paso" not in d


def test_continente_por_codigo_y_no_por_catalogo():
    i = ne.instruccion("¿Cuántas personas nacieron en América?", "1996")
    assert "nacdepc IN ('30','31','32','35')" in i


def test_la_declaracion_no_depende_del_modelo():
    """Aunque el redactor no lo diga, la respuesta declara el criterio de residencia."""
    for pregunta, frase in (
            ("¿Cuántas personas nacieron en el exterior?", "residencia habitual en Uruguay"),
            ("¿Cuántas personas censadas nacieron en el exterior?", "todas las personas censadas")):
        _, contexto = pipeline.antes(pregunta, "1996")
        texto = pipeline.asegurar_declaracion("Son 92.378 personas.", (), contexto)
        assert frase in texto



def test_el_porcentaje_va_con_dos_decimales():
    q = "¿Qué porcentaje de la población nació en el exterior?"
    assert "ROUND(..., 2)" in ne.instruccion(q, "1996")
    _, contexto = pipeline.antes(q, "1996")
    assert "DOS decimales" in pipeline.instruccion_redactor((), contexto)
    _, otro = pipeline.antes("¿Cuántas personas nacieron en el exterior?", "1996")
    assert "DOS decimales" not in pipeline.instruccion_redactor((), otro)


def test_un_gentilicio_aclara_que_es_lugar_de_nacimiento():
    d = " ".join(ne.declaraciones("¿Cuántos italianos vivían en Uruguay?", "1996"))
    assert "no la nacionalidad" in d
    assert "nacionalidad" not in " ".join(ne.declaraciones("¿Cuántas personas nacieron en Italia?", "1996"))
