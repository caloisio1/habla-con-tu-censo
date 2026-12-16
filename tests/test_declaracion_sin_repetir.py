"""Las declaraciones no se repiten y «Criterio:» se escribe una sola vez."""
from comun import pipeline


def test_solo_se_antepone_lo_que_falta():
    contexto = {"declaraciones_nivel": ["criterio uno", "criterio dos"]}
    texto = pipeline.asegurar_declaracion("Criterio: criterio uno. Son 10.", (), contexto)
    assert texto.count("criterio uno") == 1 and texto.lower().count("criterio dos") == 1
    assert texto.count("Criterio:") == 1


def test_si_no_falta_nada_no_cambia():
    contexto = {"declaraciones_nivel": ["criterio uno"]}
    assert pipeline.asegurar_declaracion("Con criterio uno, son 10.", (), contexto) == \
        "Con criterio uno, son 10."


def test_si_falta_todo_va_todo_con_un_solo_rotulo():
    contexto = {"declaraciones_nivel": ["criterio uno", "criterio dos", "criterio tres"]}
    texto = pipeline.asegurar_declaracion("Son 10.", ("lectura x",), contexto)
    assert texto == ("Se interpretó como lectura x. Criterio: criterio uno. Criterio dos. "
                     "Criterio tres. Son 10.")
    assert pipeline.nota_final((), contexto).count("Criterio:") == 1
