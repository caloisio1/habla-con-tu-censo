"""Censo 2004: el nombre del catálogo se traduce al valor que guarda la tabla.

censo2004.nom_barrio y nom_loc traen la Ñ rota y otra redacción que el catálogo en 17
barrios y 48 localidades. Preguntar por «Bañados de Carrasco» devolvía cero filas.
Usa la base real en modo lectura; si no está, se saltea.
"""
import os
import sys

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ.setdefault("OPENAI_API_KEY", "sk-test-dummy")

from comun import ejecutor, nomenclator as nom              # noqa: E402
from comun.sql_entidades import resolver_en_sql             # noqa: E402

BASE = nom.BASES["2004"]
pytestmark = pytest.mark.skipif(
    not os.path.exists(os.path.splitext(BASE)[0] + ".duckdb"), reason="sin base 2004")


@pytest.mark.parametrize("columna, escrito, guardado, personas", [
    ("nom_barrio", "BAÑADOS DE CARRASCO", "BA-ADOS DE CARRASCO", 7057),
    ("nom_barrio", "PEÑAROL, LAVALLEJA", "PE-AROL, LAVALLEJA", 33732),
    ("nom_barrio", "PQUE. BATLLE, V. DOLORES", "PARQUE BATLLE, VILLA DOLORES", None),
    ("nom_loc", "JOSE BATLLE Y ORDOÑEZ", "JOSE BATLLE Y ORDO-EZ", 2424),
    ("nom_loc", "PASO CARRASCO", "PASO DE CARRASCO", None),
])
def test_el_nombre_del_catalogo_llega_a_la_tabla_como_esta_guardado(columna, escrito, guardado, personas):
    sql, _i, _a = resolver_en_sql(
        "SELECT COUNT(*) FROM censo2004 WHERE per = 1 AND %s = '%s'" % (columna, escrito), "2004")
    assert "'%s'" % guardado in sql
    n = ejecutor.escalar(BASE, sql)
    assert n > 0 and (personas is None or n == personas)


def test_contra_el_catalogo_el_nombre_no_se_toca():
    sql, _i, _a = resolver_en_sql(
        "SELECT COUNT(*) FROM censo2004 c JOIN cod_barrios_mvd b ON CAST(b.barrio AS INTEGER) = "
        "c.barrio WHERE c.per = 1 AND b.nombre = 'BAÑADOS DE CARRASCO'", "2004")
    assert "BA-ADOS" not in sql and ejecutor.escalar(BASE, sql) == 7057


def test_los_62_barrios_dan_lo_mismo_por_nombre_que_por_codigo():
    for e in nom.catalogo("2004", nom.BARRIO):
        sql, _i, _a = resolver_en_sql(
            "SELECT COUNT(*) FROM censo2004 WHERE per = 1 AND nom_barrio = '%s'"
            % e.nombre.replace("'", "''"), "2004")
        por_codigo = ejecutor.escalar(BASE, "SELECT COUNT(*) FROM censo2004 WHERE per = 1 AND "
                                            "CAST(barrio AS INTEGER) = %d" % int(e.codigo))
        assert ejecutor.escalar(BASE, sql) == por_codigo > 0, e.nombre


def test_las_etiquetas_de_2004_no_incluyen_nombres_ni_geografia():
    variables = {e.variable for e in nom.catalogo("2004", nom.ETIQUETA)}
    assert "tipviv_p" in variables and "sexo" in variables
    assert not variables & {"nom_loc", "nom_barrio", "secc", "loc", "edad", "nhogar", "barrio"}


# ── barrio nombrado por una de sus partes (vale para los cuatro censos) ──────
from comun.resolver import NO_ENCONTRADO, UNICO, resolver      # noqa: E402


@pytest.mark.parametrize("escrito, barrio", [
    ("PENAROL", "PEÑAROL, LAVALLEJA"), ("Peñarol", "PEÑAROL, LAVALLEJA"),
    ("PARQUE BATLLE", "PQUE. BATLLE, V. DOLORES"), ("VILLA DOLORES", "PQUE. BATLLE, V. DOLORES"),
    ("PUNTA DE RIELES", "PTA. RIELES, BELLA ITALIA"), ("MAROÑAS", "MAROÑAS, PARQUE GUARANI"),
    ("PEREZ CASTELLANOS", "CASTRO, P. CASTELLANOS"), ("MANGA RURAL", "VILLA GARCIA, MANGA RUR."),
    ("MANGA", "MANGA"), ("CARRASCO", "CARRASCO"), ("CENTRO", "CENTRO"),
])
def test_un_barrio_se_puede_nombrar_por_una_de_sus_partes(escrito, barrio):
    r = resolver(escrito, nom.BARRIO, "2004")
    assert r.estado == UNICO and r.entidad.nombre == barrio


def test_la_parte_de_un_barrio_no_contamina_la_busqueda_general():
    # «Lavalleja» sin tipo fijado sigue siendo el departamento; «Peñarol» suelto no se adivina.
    assert resolver("LAVALLEJA", nom.DEPARTAMENTO, "2004").entidad.nombre == "LAVALLEJA"
    assert resolver("LAVALLEJA", None, "2004").entidad.tipo == nom.DEPARTAMENTO
    assert resolver("COLON", nom.BARRIO, "2004").estado == NO_ENCONTRADO   # dos barrios Colón


def test_penarol_en_2004_llega_al_valor_guardado():
    sql, interp, _a = resolver_en_sql(
        "SELECT COUNT(*) FROM censo2004 WHERE per = 1 AND nom_barrio = 'PENAROL'", "2004")
    assert "'PE-AROL, LAVALLEJA'" in sql and ejecutor.escalar(BASE, sql) == 33732
    assert any("Lavalleja" in i for i in interp)       # se declara el barrio entero


# ── nombres buscados con LIKE o con funciones (los cuatro censos) ─────────────
from comun.sql_entidades import EntidadNoResuelta      # noqa: E402


@pytest.mark.parametrize("condicion, cifra", [
    ("nom_barrio LIKE '%PEÑAROL%'", 33732),
    ("nom_barrio LIKE 'PENAROL%'", 33732),
    ("UPPER(nom_barrio) = 'PARQUE BATLLE'", 32292),
    ("REPLACE(nom_loc, 'Ñ', 'N') = 'JOSE BATLLE Y ORDONEZ'", 2424),
    ("UPPER(TRIM(nom_barrio)) IN ('BAÑADOS DE CARRASCO')", 7057),
    ("nom_barrio ILIKE '%bañados de carrasco%'", 7057),
])
def test_un_nombre_buscado_con_like_o_funciones_se_resuelve_igual(condicion, cifra):
    sql, _i, _a = resolver_en_sql(
        "SELECT COUNT(*) FROM censo2004 WHERE per = 1 AND " + condicion, "2004")
    for prohibido in ("LIKE", "UPPER", "REPLACE", "TRIM"):
        assert prohibido not in sql.upper()
    assert ejecutor.escalar(BASE, sql) == cifra


def test_like_en_2023_con_join_al_catalogo():
    sql, interp, _a = resolver_en_sql(
        "SELECT ROUND(SUM(p.W)) AS personas, COUNT(*) AS n_crudo FROM personas_2023 AS p "
        "JOIN barrios_mvd_2023 AS b ON p.BARRIO85 = b.nombre WHERE b.nombre LIKE '%PEÑAROL%'",
        "2023")
    assert "LIKE" not in sql.upper() and "b.nombre = 'PEÑAROL, LAVALLEJA'" in sql
    assert any("Lavalleja" in i for i in interp)


def test_like_que_no_nombra_un_lugar_no_se_toca():
    for condicion in ("nom_barrio NOT LIKE '%CARRASCO%'", "NOT nom_barrio LIKE '%CARRASCO%'",
                      "NOT (nom_barrio LIKE '%CARRASCO%')", "nom_barrio LIKE 'A%O'",
                      "sexo LIKE '%1%'"):
        sql = "SELECT COUNT(*) FROM censo2004 WHERE per = 1 AND " + condicion
        assert resolver_en_sql(sql, "2004")[0] == sql


def test_like_con_un_nombre_que_no_existe_pregunta_en_vez_de_fallar():
    with pytest.raises(EntidadNoResuelta):
        resolver_en_sql("SELECT COUNT(*) FROM censo2004 WHERE per = 1 AND "
                        "nom_barrio LIKE '%XYZW%'", "2004")
