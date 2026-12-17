"""Preguntas sobre el diccionario (señal DICCIONARIO:) y la regla de nombrar la ocupación
de 1996 con la CNUO-95. Run: pytest tests

Sin llamadas al proveedor: se simula lo que devuelve el generador de SQL.
"""
import json
import os

import consultar_1996
import consultar_2023
from app import main
from comun import diccionario, no_respondible, pipeline

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_reconoce_la_senal_y_no_la_confunde():
    assert diccionario.es("DICCIONARIO: PERAL06")
    assert diccionario.es("  diccionario:PERAL06, I_PERAL06\n")
    assert diccionario.es("DICCIONARIO")
    assert not diccionario.es("SELECT COUNT(*) FROM personas_2023")
    assert not diccionario.es("NO_RESPONDIBLE: la orientación sexual")
    assert not diccionario.es("DICCIONARIO_X: algo")
    assert not no_respondible.es("DICCIONARIO: PERAL06")


def test_columnas_pedidas():
    assert diccionario.columnas_pedidas("DICCIONARIO: PERAL06, I_PERAL06") == ["PERAL06", "I_PERAL06"]
    assert diccionario.columnas_pedidas("DICCIONARIO: personas_2023.PERAL06; `peral06`.") == ["PERAL06"]
    assert diccionario.columnas_pedidas("DICCIONARIO:") == []


def test_ocupacion_2023_dice_que_es_un_digito():
    """El caso de origen: quien pregunta tiene que enterarse de que PERAL06 tiene un dígito."""
    r = diccionario.responder("DICCIONARIO: peral06", "2023")
    assert r["ok"] and r["sql"] is None and r["datos"] == []
    assert r["veredicto"] == "DICCIONARIO" and r["variables"] == ["PERAL06"]
    assert "10 categorías, con códigos de 1 dígito" in r["respuesta"]
    assert "| 9 | Ocupaciones elementales |" in r["respuesta"]
    assert "7777 = No corresponde" in r["respuesta"]          # los perdidos van aparte, no en la tabla
    assert "| 7777 |" not in r["respuesta"]


def test_lista_larga_se_recorta_y_lo_dice():
    r = diccionario.responder("DICCIONARIO: ciuo88", "1996")
    filas = [ln for ln in r["respuesta"].splitlines() if ln.startswith("| 0")]
    assert len(filas) == diccionario.MUESTRA_LARGA
    assert "Se muestran las primeras %d de" % diccionario.MUESTRA_LARGA in r["respuesta"]
    assert diccionario.BOTON in r["respuesta"]


def test_cota70_avisa_el_corte():
    r = diccionario.responder("DICCIONARIO: cota70", "1996")
    assert "cortadas a 40 caracteres" in r["respuesta"]
    assert "ciuo88" in r["respuesta"]


def test_columna_desconocida_manda_al_diccionario():
    for salida in ("DICCIONARIO: no_existe", "DICCIONARIO:"):
        r = diccionario.responder(salida, "2011")
        assert r["ok"] and r["variables"] == []
        assert diccionario.BOTON in r["respuesta"]


def test_los_cuatro_censos_tienen_diccionario_legible():
    for censo in ("1996", "2004", "2011", "2023"):
        ind = diccionario._indice(censo)
        assert len(ind) > 30
        nombre = next(iter(ind))
        assert diccionario.responder("DICCIONARIO: " + nombre, censo)["variables"]


def test_la_instruccion_esta_en_los_cuatro_prompts_una_vez():
    from consultar_2004 import _motor as m2004
    prompts = [consultar_2023.PROMPT_SQL, consultar_1996._motor.prompt_sql,
               m2004.prompt_sql, main.PROMPT_SQL]
    for p in prompts:
        assert p.count(diccionario.INSTRUCCION_PROMPT) == 1
        assert "LIKE" not in diccionario.INSTRUCCION_PROMPT


def _sin_modelo(monkeypatch, modulo_o_motor, salida):
    monkeypatch.setattr(pipeline, "sql_cacheado", lambda *a, **k: None)
    monkeypatch.setattr(pipeline, "recordar_sql", lambda *a, **k: None)
    monkeypatch.setattr(modulo_o_motor, "generar_sql", lambda *a, **k: salida)


def test_motor_2023_responde_sin_sql_ni_redactor(monkeypatch):
    _sin_modelo(monkeypatch, consultar_2023, "DICCIONARIO: PERAL06")
    monkeypatch.setattr(consultar_2023, "redactar",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("redactor")),
                        raising=False)
    r = consultar_2023.preguntar("¿Qué categorías tiene la ocupación?")
    assert r["veredicto"] == "DICCIONARIO" and r["variables"] == ["PERAL06"]


def test_motor_1996_y_2011_responden_desde_el_diccionario(monkeypatch):
    _sin_modelo(monkeypatch, consultar_1996._motor, "DICCIONARIO: ciuo88")
    r = consultar_1996.preguntar("¿Qué ocupaciones hay?")
    assert r["veredicto"] == "DICCIONARIO" and r["variables"] == ["ciuo88"]
    ind = diccionario._indice("2011")
    nombre = ind[next(iter(ind))][0]["nombre"]
    _sin_modelo(monkeypatch, main, "DICCIONARIO: " + nombre)
    r = main.responder_2011("¿Qué significa esa variable?")
    assert r["veredicto"] == "DICCIONARIO" and r["variables"] == [nombre]


def test_respuesta_publica_y_telemetria():
    r = diccionario.responder("DICCIONARIO: PERAL06", "2023")
    texto = main.respuesta_publica("2023", r)
    assert texto.lower().count("fuente:") == 1
    assert main.PONDERACION_2023 not in texto      # no hay cifra ponderada que aclarar
    assert main._clasificar(r) == "diccionario"


def test_la_senal_se_cachea_como_cualquier_traduccion(monkeypatch):
    guardado = []
    monkeypatch.setattr(pipeline.cache, "guardar", lambda *a: guardado.append(a))
    pipeline.recordar_sql("¿qué categorías tiene la ocupación?", "2023", {}, "DICCIONARIO: PERAL06")
    assert guardado


def test_regla_1996_nombra_con_cnuo_y_reserva_cota70():
    esquema = open(os.path.join(RAIZ, "esquema_llm_1996.txt"), encoding="utf-8").read()
    assert "se responde SIEMPRE con ciuo88 y cnuo96" in esquema
    assert "SOLO si\n      la pregunta nombra expresamente la COTA-70" in esquema
    assert "nombra la COTA-70" in consultar_1996.REGLAS


def test_diccionario_publico_1996_avisa_el_corte_de_cota70():
    with open(os.path.join(RAIZ, "app", "static", "dicc", "dicc_1996.json"), encoding="utf-8") as fh:
        d = json.load(fh)
    v = [v for t in d["tablas"] for v in t["variables"] if v["nombre"] == "cota70"][0]
    assert "192 de 408" in v["descripcion"]
