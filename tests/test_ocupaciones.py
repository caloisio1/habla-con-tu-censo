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


# 15-dic-2026 · equivalencia CNUO-95 -> gran grupo CIUO-08 (datos/equivalencia_ciuo08.py)

SIN_EQUIVALENCIA = {"12371"}      # único código del manual, fuera del gran grupo X, que el libro no trae


def test_equivalencia_ciuo08_cubre_el_manual_y_usa_los_nombres_de_2023():
    import sys
    sys.path.insert(0, os.path.join(RAIZ, "datos"))
    import equivalencia_ciuo08 as eq
    for r in _catalogo():
        if r["en_clasificador"] == "Sí" and r["gran_grupo"] != "X" and r["codigo"] not in SIN_EQUIVALENCIA:
            assert r["ciuo08_gran_grupo"] in GRANDES_GRUPOS_CIUO08, r["codigo"]
            assert r["ciuo08_gran_grupo_nombre"] == GRANDES_GRUPOS_CIUO08[r["ciuo08_gran_grupo"]]
            assert r["ciuo08_metodo"] in eq.CRITERIOS
        else:
            assert r["ciuo08_gran_grupo"] == r["ciuo08_gran_grupo_nombre"] == r["ciuo08_metodo"] == ""
            assert r["ciuo08_subgrupo_principal"] == r["ciuo08_subgrupo"] == ""


def test_equivalencia_ciuo08_es_la_del_libro_sin_tocar():
    """Las columnas del catálogo son las de la hoja CNUO_5 de la propuesta: nadie las tocó a mano."""
    import sys
    sys.path.insert(0, os.path.join(RAIZ, "datos"))
    import equivalencia_ciuo08 as eq
    prop = eq.propuesta()
    assert len(prop) == 1694
    por = {r["codigo"]: r for r in _catalogo()}
    assert set(prop) <= set(por)
    for cod, r in por.items():
        p = prop.get(cod)
        if p:
            assert (r["ciuo08_gran_grupo"], r["ciuo08_subgrupo_principal"], r["ciuo08_subgrupo"],
                    r["ciuo08_subgrupo_nombre"], r["ciuo08_metodo"]) == (
                p["ciuo08_1"], p["ciuo08_2"], p["ciuo08_3"], p["ciuo08_3_nombre"], p["criterio_3"]), cod
            assert (r["ciuo08_grupo_primario"], r["ciuo08_grupo_primario_nombre"],
                    r["ciuo08_metodo_grupo_primario"]) == (
                p["ciuo08_4"], p["ciuo08_4_nombre"], p["criterio_4"]), cod
        else:
            assert r["ciuo08_gran_grupo"] == "", cod
    assert "ciuo08_metodo_subgrupo" not in por["71221"]


def test_equivalencia_ciuo08_casos():
    por = {r["codigo"]: r for r in _catalogo()}
    assert por["71221"]["ciuo08_subgrupo"] == "711"      # albañil: obra gruesa
    assert por["52211"]["ciuo08_subgrupo"] == "522"      # vendedor en mostrador
    assert por["13101"]["ciuo08_subgrupo"] == "522"      # dueño de pequeña empresa: comerciantes
    assert por["34155"]["ciuo08_subgrupo"] == "332"      # distribuidor: agentes comerciales
    assert por["82739"]["ciuo08_gran_grupo"] == "8"      # molinero: operadores de máquinas
    assert por["91527"]["ciuo08_subgrupo"] == "541"      # sereno: servicios de protección
    assert por["71221"]["ciuo08_grupo_primario"] == "7112"   # albañil
    assert por["91319"]["ciuo08_grupo_primario_nombre"] == "Limpiadores y asistentes domésticos"


def test_guard_y_esquema_conocen_el_gran_grupo_ciuo08():
    GUARD_1996.validar(
        "SELECT k.ciuo08_gran_grupo, k.ciuo08_gran_grupo_nombre, COUNT(*) AS personas, "
        "COUNT(*) AS n_crudo FROM personas_1996 p JOIN cnuo96 k ON p.ciuo88 = k.codigo "
        "WHERE k.en_clasificador = 'Sí' GROUP BY k.ciuo08_gran_grupo, k.ciuo08_gran_grupo_nombre")
    esquema = open(os.path.join(RAIZ, "esquema_llm_1996.txt"), encoding="utf-8").read()
    assert "SIEMPRE el gran grupo de la CIUO-08" in esquema
    for nombre in GRANDES_GRUPOS_CIUO08.values():
        assert nombre in esquema
    assert "LIKE no está permitido" in esquema and "ILIKE" not in esquema


def test_la_respuesta_dice_que_es_una_equivalencia():
    from app import main
    r = {"ok": True, "respuesta": "tabla", "sql": "SELECT k.ciuo08_gran_grupo_nombre FROM cnuo96 k"}
    assert main.EQUIVALENCIA_CIUO08_1996 in main.respuesta_publica("1996", r)
    r2 = {"ok": True, "respuesta": "tabla", "sql": "SELECT k.descripcion FROM cnuo96 k"}
    assert main.EQUIVALENCIA_CIUO08_1996 not in main.respuesta_publica("1996", r2)
    assert main.respuesta_publica("1996", r).lower().count("fuente:") == 1


def test_niveles_ciuo08_son_coherentes_y_tienen_nombre():
    """2 y 3 dígitos cuelgan del gran grupo, y están siempre que hay gran grupo."""
    for r in _catalogo():
        sp, sg = r["ciuo08_subgrupo_principal"], r["ciuo08_subgrupo"]
        assert bool(sp) == bool(sg) == bool(r["ciuo08_gran_grupo"]), r["codigo"]
        if sg:
            assert len(sp) == 2 and len(sg) == 3
            assert sg.startswith(sp) and sp.startswith(r["ciuo08_gran_grupo"]), r["codigo"]
            assert r["ciuo08_subgrupo_principal_nombre"] and r["ciuo08_subgrupo_nombre"]
            gp = r["ciuo08_grupo_primario"]
            assert len(gp) == 4 and gp.startswith(sg) and r["ciuo08_grupo_primario_nombre"], r["codigo"]
            assert r["ciuo08_metodo_grupo_primario"]
        else:
            assert r["ciuo08_grupo_primario"] == r["ciuo08_grupo_primario_nombre"] == ""


def test_personal_domestico_va_al_911():
    por = {r["codigo"]: r for r in _catalogo()}
    for cod in ("91311", "91312", "91319"):
        assert por[cod]["ciuo08_subgrupo"] == "911" and por[cod]["ciuo08_metodo"] == "Listado único"
    assert por["91319"]["ciuo08_subgrupo_nombre"] == (
        "Limpiadores y asistentes domésticos de hoteles y oficinas")


def test_guard_y_nota_con_los_subgrupos_ciuo08():
    from app import main
    GUARD_1996.validar(
        "SELECT k.ciuo08_subgrupo, COALESCE(k.ciuo08_subgrupo_nombre, 'Sin equivalencia') "
        "AS subgrupo, COUNT(*) AS personas, COUNT(*) AS n_crudo FROM personas_1996 p "
        "JOIN cnuo96 k ON p.ciuo88 = k.codigo WHERE k.ciuo08_gran_grupo = '9' "
        "GROUP BY k.ciuo08_subgrupo, k.ciuo08_subgrupo_nombre")
    r = {"ok": True, "respuesta": "t", "sql": "SELECT k.ciuo08_subgrupo_nombre FROM cnuo96 k"}
    assert main.EQUIVALENCIA_CIUO08_1996 in main.respuesta_publica("1996", r)
    assert main.EQUIVALENCIA_CIUO08_1996 not in main.respuesta_publica("2023", r)


def test_ocupacion_concreta_muestra_las_dos_clasificaciones():
    esquema = open(os.path.join(RAIZ, "esquema_llm_1996.txt"), encoding="utf-8").read()
    assert "SIEMPRE LAS DOS clasificaciones" in esquema
    assert "k.ciuo08_grupo_primario_nombre AS grupo_ciuo08, k.descripcion AS ocupacion_1996" in esquema
    GUARD_1996.validar(
        "SELECT k.ciuo08_grupo_primario_nombre AS grupo_ciuo08, k.descripcion AS ocupacion_1996, "
        "COUNT(*) AS personas, COUNT(*) AS n_crudo FROM personas_1996 p "
        "JOIN cnuo96 k ON p.ciuo88 = k.codigo WHERE k.ciuo08_subgrupo = '911' GROUP BY 1, 2")
