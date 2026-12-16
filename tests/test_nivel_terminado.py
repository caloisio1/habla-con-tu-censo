"""«Terminaron X» no es nivel = X AND finalizo = 4: la convención se lee de la pregunta."""
import pytest

from comun import nivel_terminado as nt, pipeline


@pytest.mark.parametrize("pregunta,esperado", [
    ("¿Cuántas personas finalizaron primaria?", ("primaria", nt.TERMINARON)),
    ("¿Cuántas personas terminaron la escuela?", ("primaria", nt.TERMINARON)),
    ("¿Cuántos completaron el ciclo básico?", ("ciclo_basico", nt.TERMINARON)),
    ("¿Cuántas personas terminaron la secundaria?", ("secundaria", nt.TERMINARON)),
    ("¿Qué porcentaje terminó bachillerato?", ("secundaria", nt.TERMINARON)),
    ("¿Cuántas personas terminaron solo primaria?", ("primaria", nt.MAXIMO)),
    ("¿Cuántos tienen primaria completa como máximo nivel?", ("primaria", nt.MAXIMO)),
    ("¿Cuántas personas terminaron la universidad?", ("universidad", nt.MAXIMO)),
    ("¿Cuántos no terminaron primaria?", ("primaria", nt.NO_TERMINARON)),
    ("¿Cuántos tienen primaria incompleta?", ("primaria", nt.NO_TERMINARON)),
    ("¿Cuántas personas finalizaron el nivel educativo que declararon?", None),
    ("¿Cuántas personas asistían a la universidad?", None),
    ("¿Cuántas personas abandonaron los estudios?", None),
    ("¿Cuántos hogares nucleares había?", None),
])
def test_detectar(pregunta, esperado):
    assert nt.detectar(pregunta, "1996") == esperado


def test_solo_1996():
    for censo in ("2004", "2011", "2023"):
        assert nt.detectar("¿Cuántas personas terminaron primaria?", censo) is None
        assert nt.instruccion("¿Cuántas personas terminaron primaria?", censo) == ""


def test_condicion_sin_jerarquia_numerica():
    assert nt.condicion("primaria") == \
        "((nivel = '3' AND finalizo = '4') OR nivel IN ('4', '5', '6', '7', '8'))"
    assert nt.condicion("secundaria") == \
        "((nivel = '5' AND finalizo = '4') OR nivel IN ('6', '7', '8'))"
    assert nt.condicion("universidad") == "(nivel = '6' AND finalizo = '4')"
    for n in nt.NIVELES:
        assert "'9'" not in nt.condicion(n) and ">" not in nt.condicion(n)


def test_secundaria_declara_el_supuesto_y_separa_los_tres_caminos():
    q = "¿Cuántas personas terminaron la secundaria?"
    i = nt.instruccion(q)
    for trozo in ("CURSARON UNIVERSIDAD", "CURSARON FORMACIÓN DOCENTE",
                  "CURSARON CARRERA MILITAR O POLICIAL", "DECLARARON HABERLO FINALIZADO",
                  "NUNCA compares nivel con >"):
        assert trozo in i
    d = nt.declaraciones(q)[0]
    assert "estimación" in d and "suponiendo" in d and "formación docente" in d


def test_la_declaracion_no_depende_del_modelo():
    q = "¿Cuántas personas terminaron la secundaria?"
    _, ctx = pipeline.antes(q, "1996")
    assert "NIVEL TERMINADO" in pipeline.mensaje_usuario(q, ctx)
    texto = pipeline.asegurar_declaracion("325.480 personas terminaron secundaria.", (), ctx)
    assert "es una estimación" in texto and "suponiendo" in texto
    ya = "Criterio: %s. Son 325.480." % nt.declaraciones(q)[0]
    assert pipeline.asegurar_declaracion(ya, (), ctx) == ya


def test_no_terminaron_separa_indeterminados():
    i = nt.instruccion("¿Cuántos no terminaron primaria?")
    assert "NO SE PUEDE DETERMINAR" in i and "finalizo IN ('6','9')" in i
    assert "aparte" in nt.declaraciones("¿Cuántos no terminaron primaria?")[0]


def test_instruccion_pide_un_solo_select():
    for q in ("¿Cuántas personas terminaron primaria?", "¿Cuántos no terminaron primaria?",
              "¿Cuántas personas terminaron la secundaria?"):
        i = nt.instruccion(q)
        assert "NO uses UNION" in i and "%s" not in i and "NUNCA compares nivel" in i


def test_el_total_no_suma_a_los_indeterminados():
    filas = [{"situacion": "No llegaron a ese nivel", "personas": 228498},
             {"situacion": "Lo cursan actualmente", "personas": 233049},
             {"situacion": "Lo abandonaron", "personas": 371836},
             {"situacion": "No se puede determinar", "personas": 248640}]
    t = pipeline.totales_para_redactor(filas, ["personas"])
    assert "personas=833383" in t and "1082023" not in t and "va aparte" in t
    # sin fila indeterminada, todo igual que antes
    assert "personas=3" in pipeline.totales_para_redactor(
        [{"a": "x", "personas": 1}, {"a": "y", "personas": 2}], ["personas"])


def test_nbi_personas_excluye_colectivos_y_lo_declara():
    from comun import nbi_personas as nb
    q = "¿Cuántas personas vivían en hogares sin necesidades básicas insatisfechas?"
    assert "hogarviv <> '00'" in nb.instruccion(q)
    _, ctx = pipeline.antes(q, "1996")
    assert "hogares particulares" in pipeline.asegurar_declaracion("Eran 2.497.840.", (), ctx)
    assert nb.instruccion("¿Cuántos hogares tenían hacinamiento?") == ""
    assert nb.instruccion(q, "2023") == ""
