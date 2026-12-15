"""Clasificadores de ocupación: el catálogo de 1996 (CNUO-95, tabla cnuo96) y las diez
etiquetas del gran grupo de la CIUO-08 en 2023 (PERAL06 e I_PERAL06). Run: pytest tests

No abre las bases: controla los artefactos versionados (el CSV, el esquema del modelo,
el diccionario del guard) y que el guard acepte las columnas nuevas del catálogo.
"""
import csv
import json
import os
import re

from sql_guard_historicos import GUARD_1996

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _catalogo():
    with open(os.path.join(RAIZ, "datos", "cnuo95.csv"), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_un_codigo_una_fila():
    """El 31199 venía repetido y, al unir, duplicaba a sus 725 personas."""
    cods = [r["codigo"] for r in _catalogo()]
    assert len(cods) == len(set(cods)) == 1718
    assert all(len(c) == 5 for c in cods)


def test_denominaciones_completas():
    """La tabla anterior cortaba la denominación a 40 caracteres."""
    por = {r["codigo"]: r["descripcion"] for r in _catalogo()}
    assert por["11111"] == "Miembro del Poder Ejecutivo nacional o departamental"
    assert por["31199"].endswith("de la ingeniería n.c.b.o.e.")
    assert max(len(d) for d in por.values()) > 40
    assert not [c for c, d in por.items() if not d.strip()]


def test_jerarquia_solo_para_el_manual():
    """Fuera del manual no se asigna grupo por el prefijo: el 99999 (no declara
    ocupación) NO es del gran grupo 9."""
    for r in _catalogo():
        if r["en_clasificador"] == "Sí":
            assert r["gran_grupo"] == r["codigo"][:1]
            assert r["subgrupo_principal"] == r["codigo"][:2]
            assert r["subgrupo"] == r["codigo"][:3]
            assert r["grupo_primario"] == r["codigo"][:4]
            assert r["gran_grupo_nombre"] and r["subgrupo_nombre"] and r["grupo_primario_nombre"]
        else:
            assert not r["gran_grupo"] and not r["grupo_primario"]
    por = {r["codigo"]: r for r in _catalogo()}
    assert por["99999"]["descripcion"] == "No declara ocupación"
    assert por["99999"]["en_clasificador"] == "No"
    assert sum(1 for r in por.values() if r["en_clasificador"] == "No") == 20


def test_erratas_del_manual():
    por = {r["codigo"]: r for r in _catalogo()}
    assert por["51521"]["grupo_primario_nombre"] == "Adivinadores, quirománticos y afines"
    assert por["12371"]["descripcion"] == "Gerente de departamento en investigación y desarrollo"
    assert "sin título" in por["82851"]["grupo_primario_nombre"]


def test_guard_acepta_la_jerarquia():
    GUARD_1996.validar(
        "SELECT k.gran_grupo, k.gran_grupo_nombre, COUNT(*) AS personas, COUNT(*) AS n_crudo "
        "FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
        "WHERE k.en_clasificador = 'Sí' GROUP BY k.gran_grupo, k.gran_grupo_nombre")
    GUARD_1996.validar(
        "SELECT k.descripcion, COUNT(*) AS personas, COUNT(*) AS n_crudo "
        "FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
        "WHERE k.subgrupo = '712' GROUP BY k.descripcion")


GRANDES_GRUPOS_CIUO08 = {
    "0": "Ocupaciones militares", "1": "Directores y gerentes",
    "2": "Profesionales científicos e intelectuales",
    "3": "Técnicos y profesionales de nivel medio",
    "4": "Personal de apoyo administrativo",
    "5": "Trabajadores de los servicios y vendedores de comercios y mercados",
    "6": "Agricultores y trabajadores calificados agropecuarios, forestales y pesqueros",
    "7": "Oficiales, operarios y artesanos de artes mecánicas y de otros oficios",
    "8": "Operadores de instalaciones y máquinas y ensambladores",
    "9": "Ocupaciones elementales",
}


def _variables_2023():
    with open(os.path.join(RAIZ, "diccionario_llm_2023.json"), encoding="utf-8") as fh:
        dicc = json.load(fh)
    hallados = {}

    def recorrer(o):
        if isinstance(o, dict):
            if o.get("nombre") in ("PERAL06", "I_PERAL06") and "value_labels" in o:
                hallados[o["nombre"]] = o
            for x in o.values():
                recorrer(x)
        elif isinstance(o, list):
            for x in o:
                recorrer(x)
    recorrer(dicc)
    return hallados


def test_2023_las_dos_variables_tienen_las_diez_etiquetas():
    v = _variables_2023()
    assert v["PERAL06"]["value_labels"] == GRANDES_GRUPOS_CIUO08
    assert v["I_PERAL06"]["value_labels"] == GRANDES_GRUPOS_CIUO08
    assert not v["PERAL06"]["descripcion"].endswith("|")


def test_2023_esquema_con_tres_campos():
    """Un '|' de más en la línea de PERAL06 dejaba a la variable SIN códigos en el
    diccionario público, que se genera partiendo la línea por '|'."""
    with open(os.path.join(RAIZ, "esquema_llm_2023.txt"), encoding="utf-8") as fh:
        lineas = [l for l in fh.read().split("\n") if re.match(r"^- (I_)?PERAL06 \|", l)]
    assert len(lineas) == 2
    for l in lineas:
        partes = l.split("|")
        assert len(partes) == 3
        for cod, nombre in GRANDES_GRUPOS_CIUO08.items():
            assert "%s=%s" % (cod, nombre) in partes[2]


def test_el_prompt_no_sugiere_buscar_por_texto():
    """El ejecutor rechaza LIKE. Una versión de la regla (h) sugería ILIKE y el modelo lo
    llevó, como LIKE, a una pregunta de educación que antes respondía bien."""
    with open(os.path.join(RAIZ, "esquema_llm_1996.txt"), encoding="utf-8") as fh:
        esquema = fh.read()
    assert "ILIKE" not in esquema
    assert "LIKE no está permitido" in esquema
