"""El separador de miles lo garantiza el código aunque el redactor lo corra."""
from comun.formato import aplicar_formato_miles as f

D = [{"hogares": 64608, "n_crudo": 64608}]


def test_separador_corrido_se_corrige():
    assert f("646.08 hogares tenían carencias.", D) == "64.608 hogares tenían carencias."
    assert f("Había 64,608 hogares.", D) == "Había 64.608 hogares."
    assert f("Había 64 608 hogares.", D) == "Había 64.608 hogares."
    assert f("Había 64608 hogares.", D) == "Había 64.608 hogares."


def test_lo_bien_escrito_no_cambia():
    for t in ("Había 64.608 hogares en 1996.", "Había **64.608 hogares**, el 6,7% de 970.037.",
              "| Montevideo | 64.608 | 15,7% |", "El 64,608 % de algo.", "En 1996 y 2011 hubo 64.608."):
        assert f(t, D) == t


def test_no_une_dos_numeros_ni_toca_codigos():
    d = [{"geo_codigo": 1020, "personas": 1020}, {"geo_codigo": 5, "personas": 31250}]
    assert f("Sección 10.20 con 1020 y 3.12.50 personas", d) == "Sección 10.20 con 1020 y 31.250 personas"
    assert f("En 1996, 12 y 345 personas", [{"personas": 12345}]) == "En 1996, 12 y 345 personas"



def test_un_promedio_volcado_con_todos_los_decimales_queda_con_dos():
    d = [{"promedio_anios_estudio": 6.777109473416571}]
    assert f("El promedio de años de estudio es 6,777109473416571 años.", d) == \
        "El promedio de años de estudio es 6,78 años."
    assert f("El promedio es 6.777109473416571 años.", d) == "El promedio es 6,78 años."
    assert f("El promedio es 6,7771 años.", d) == "El promedio es 6,78 años."


def test_no_toca_decimales_cortos_ni_numeros_que_no_vienen_del_resultado():
    d = [{"promedio_anios_estudio": 6.777109473416571, "personas": 12345}]
    assert f("El promedio es 6,8 años.", d) == "El promedio es 6,8 años."
    assert f("El promedio es 6,78 años.", d) == "El promedio es 6,78 años."
    assert f("Son 12.345 personas y la razón es 3,14159.", d) == "Son 12.345 personas y la razón es 3,14159."
