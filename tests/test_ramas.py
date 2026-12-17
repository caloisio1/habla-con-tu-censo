"""Clasificador de ramas de actividad del Censo 1996 (CIIU Rev. 3 adaptada a Uruguay,
tabla ciiu3). Cifras medidas en informes/rama_ciiu3_20261215/medicion_ramas.txt."""
import csv
import json
import os

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def catalogo():
    with open(os.path.join(RAIZ, "datos", "ciiu3.csv"), encoding="utf-8") as fh:
        return {r["codigo"]: r for r in csv.DictReader(fh)}


def test_catalogo_un_codigo_por_fila_y_cuatro_caracteres(catalogo):
    with open(os.path.join(RAIZ, "datos", "ciiu3.csv"), encoding="utf-8") as fh:
        assert len(list(csv.DictReader(fh))) == len(catalogo) == 311
    assert all(len(c) == 4 and c.isdigit() for c in catalogo)
    assert all(r["denominacion"] and r["division"] == c[:2] for c, r in catalogo.items())


def test_toda_fila_tiene_seccion_salvo_la_no_especificada(catalogo):
    sin = [c for c, r in catalogo.items() if not r["seccion"]]
    assert sin == ["0000"]
    assert len({r["seccion"] for r in catalogo.values() if r["seccion"]}) == 17


def test_denominaciones_del_manual(catalogo):
    assert catalogo["4523"]["denominacion"] == "Obras de arquitectura"
    assert catalogo["4523"]["seccion"] == "F" and catalogo["4523"]["division_nombre"] == "CONSTRUCCION"
    assert catalogo["9500"]["denominacion"] == "Hogares privados con servicio doméstico"
    assert catalogo["7520"]["nivel"] == "clase" and catalogo["4520"]["nivel"] == "grupo"
    assert catalogo["4500"]["nivel"] == "división"


def test_guard_acepta_la_tabla_de_ramas():
    # Las cifras contra la base (1.414.005 unidas sin multiplicar, 85.795 en construcción)
    # las controla la batería A; acá, que el guard deje unir la tabla.
    from sql_guard_historicos import GUARD_1996
    GUARD_1996.validar(
        "SELECT k.seccion_nombre AS rama, COUNT(*) AS personas, COUNT(*) AS n_crudo "
        "FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
        "WHERE k.seccion IS NOT NULL GROUP BY k.seccion_nombre")
    GUARD_1996.validar(
        "SELECT k.denominacion, COUNT(*) AS personas, COUNT(*) AS n_crudo "
        "FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo "
        "WHERE k.division = '45' GROUP BY k.denominacion")


def test_el_esquema_explica_rama_y_ocupacion():
    with open(os.path.join(RAIZ, "esquema_llm_1996.txt"), encoding="utf-8") as fh:
        e = fh.read()
    assert "(k) RAMA DE ACTIVIDAD" in e and "JOIN ciiu3 ON personas_1996.ciur3 = ciiu3.codigo" in e
    assert "LIKE '" not in e.split("(k) RAMA DE ACTIVIDAD")[1]
    with open(os.path.join(RAIZ, "cols_1996.json"), encoding="utf-8") as fh:
        assert "ciiu3" in json.load(fh)


def test_diccionario_publico_nombra_las_ramas():
    with open(os.path.join(RAIZ, "app", "static", "dicc", "dicc_1996.json"), encoding="utf-8") as fh:
        d = json.load(fh)
    v = [v for t in d["tablas"] if t["tabla"] != "nomenclátor" for v in t["variables"] if v["nombre"] == "ciur3"][0]
    cod = {c["codigo"]: c for c in v["codigos"]}
    assert len(cod) == 298 and cod["4523"]["etiqueta"] == "Obras de arquitectura"
    assert cod["0000"]["perdido"] is True


# ── 17-dic-2026: sección de la CIIU Rev. 4 y nombres de la CIIU Rev. 2 ──────────────
def test_cada_rama_tiene_su_situacion_en_la_rev4(catalogo):
    import collections
    cuenta = collections.Counter(r["ciiu4_metodo"].split(":")[0] for r in catalogo.values())
    assert cuenta == {"única": 273, "varias": 27, "sin correspondencia": 10, "no especificada": 1}
    for r in catalogo.values():
        if r["ciiu4_metodo"] == "única":
            assert len(r["ciiu4_seccion"]) == 1 and r["ciiu4_seccion_nombre"]
        else:                       # nunca se reparte ni se inventa una sección
            assert r["ciiu4_seccion"] == ""
    assert len({r["ciiu4_seccion"] for r in catalogo.values() if r["ciiu4_seccion"]}) == 21


def test_rev4_casos_conocidos(catalogo):
    assert catalogo["4523"]["ciiu4_seccion"] == "F"
    assert catalogo["4523"]["ciiu4_seccion_nombre"] == "Construcción"
    assert catalogo["9500"]["ciiu4_seccion"] == "T"
    # administración del Estado: en la Rev. 4 va a M y a O; no se reparte
    assert catalogo["7510"]["ciiu4_metodo"] == "varias: M, O"
    assert catalogo["7510"]["ciiu4_seccion_nombre"] == "Sin sección única en la CIIU Rev. 4"
    assert catalogo["0000"]["ciiu4_seccion_nombre"] == "Actividades no bien especificadas"


def test_la_asignacion_de_la_rev4_es_reproducible(catalogo):
    import sys
    sys.path.insert(0, os.path.join(RAIZ, "datos"))
    import equivalencia_ciiu4 as eq
    de3 = eq.leer_tabla()
    for c, r in catalogo.items():
        assert eq.asignar(c, de3) == (r["ciiu4_seccion"], r["ciiu4_seccion_nombre"], r["ciiu4_metodo"])


def test_ciiu2_solo_gran_division_y_division():
    with open(os.path.join(RAIZ, "datos", "ciiu2_nnuu.csv"), encoding="utf-8") as fh:
        filas = list(csv.DictReader(fh))
    por = {n: {f["codigo"]: f["titulo"] for f in filas if f["nivel"] == n}
           for n in ("gran_division", "division", "agrupacion")}
    assert (len(por["gran_division"]), len(por["division"]), len(por["agrupacion"])) == (10, 34, 73)
    assert por["gran_division"]["5"] == "Construcción" and por["division"]["50"] == "Construcción"
    assert "55" not in por["division"]          # la construcción uruguaya (55, 57) no está
    assert all(a[:2] in por["division"] and a[:1] in por["gran_division"] for a in por["agrupacion"])


def test_guard_acepta_rev4_y_ciiu2():
    from sql_guard_historicos import GUARD_1996
    GUARD_1996.validar(
        "SELECT k.ciiu4_seccion_nombre AS sector, COUNT(*) AS personas, COUNT(*) AS n_crudo "
        "FROM personas_1996 p JOIN ciiu3 k ON p.ciur3 = k.codigo GROUP BY k.ciiu4_seccion_nombre")
    GUARD_1996.validar(
        "SELECT k.division_nombre, COUNT(*) AS personas, COUNT(*) AS n_crudo "
        "FROM personas_1996 p JOIN ciiu2 k ON p.ciur2 = k.codigo GROUP BY k.division_nombre")


def test_notas_al_pie_de_rama():
    from app import main
    base = {"ok": True, "respuesta": "x"}
    con4 = main.respuesta_publica("1996", {**base, "sql": "SELECT k.ciiu4_seccion_nombre FROM ciiu3 k"})
    assert main.EQUIVALENCIA_CIIU4_1996 in con4 and main.NOMBRES_CIIU2_1996 not in con4
    con2 = main.respuesta_publica("1996", {**base, "sql": "SELECT 1 FROM personas_1996 p JOIN ciiu2 k ON 1=1"})
    assert main.NOMBRES_CIIU2_1996 in con2 and main.EQUIVALENCIA_CIIU4_1996 not in con2
    sin = main.respuesta_publica("1996", {**base, "sql": "SELECT k.seccion_nombre FROM ciiu3 k"})
    assert main.EQUIVALENCIA_CIIU4_1996 not in sin and main.NOMBRES_CIIU2_1996 not in sin


def test_el_esquema_manda_a_la_rev4():
    with open(os.path.join(RAIZ, "esquema_llm_1996.txt"), encoding="utf-8") as fh:
        k = fh.read().split("(k) RAMA DE ACTIVIDAD")[1]
    assert "ciiu3.ciiu4_seccion_nombre" in k and "JOIN ciiu2 ON personas_1996.ciur2 = ciiu2.codigo" in k
    assert "Sin sección única en la CIIU Rev. 4" in k and "LIKE '" not in k
    with open(os.path.join(RAIZ, "cols_1996.json"), encoding="utf-8") as fh:
        cols = json.load(fh)
    assert "ciiu2" in cols and {"ciiu4_seccion", "ciiu4_seccion_nombre"} <= set(cols["ciiu3"])
