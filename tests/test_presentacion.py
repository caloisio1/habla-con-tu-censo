"""Presentación de nombres y etiquetas (comun/presentacion.py + app/static/presentacion.json).
Sin llamadas al proveedor ni a las bases: la tabla ya está generada."""
import json
import os
import re

from comun import presentacion as p

AQUI = os.path.dirname(os.path.abspath(__file__))
TABLA = json.load(open(os.path.join(AQUI, "..", "app", "static", "presentacion.json"), encoding="utf-8"))


def test_nombres_propios():
    assert p.texto("CERRO LARGO") == "Cerro Largo"
    assert p.texto("TREINTA Y TRES") == "Treinta y Tres"
    assert p.texto("PASO DE LOS TOROS") == "Paso de los Toros"
    assert p.texto("LA PAZ") == "La Paz"                       # el artículo inicial va con mayúscula
    assert p.texto("18 DE JULIO (PUEBLO NUEVO)") == "18 de Julio (Pueblo Nuevo)"
    assert p.texto("PTA. RIELES, BELLA ITALIA") == "Pta. Rieles, Bella Italia"
    assert p.texto("MUNICIPIO B") == "Municipio B"
    assert p.texto("MUNICIPIO CH") == "Municipio CH"
    assert p.texto("ESTADOS UNIDOS") == "Estados Unidos"


def test_tildes():
    for crudo, prolijo in (("RIO NEGRO", "Río Negro"), ("PAYSANDU", "Paysandú"), ("SAN JOSE", "San José"),
                           ("TACUAREMBO", "Tacuarembó"), ("SARANDI DEL YI", "Sarandí del Yí"),
                           ("JOSE BATLLE Y ORDOÑEZ", "José Batlle y Ordóñez"),
                           ("COLON SURESTE, ABAYUBA", "Colón Sureste, Abayubá")):
        assert p.texto(crudo) == prolijo


def test_enies_rotas():
    assert p.texto("BA-ADOS DE CARRASCO") == "Bañados de Carrasco"
    assert p.texto("PASO DE LAS DURA-AS") == "Paso de las Duranas"      # ahí la letra rota era una N
    assert p.texto("GO\\I") == "Goñi"
    assert p.texto("EL ENSUE¥O") == "El Ensueño"
    assert p.texto("GUINEA-BISSAU") == "Guinea-Bissau"                  # guion legítimo


def test_etiquetas():
    assert p.texto("NO TIENE") == "No tiene"
    assert p.texto("CASA") == "Casa"
    assert p.texto("MAMPOSTERIA") == "Mampostería"
    assert p.texto("FUERZAS ARMADAS") == "Fuerzas armadas"
    assert p.texto("DEPARTAMENTO IGNORADO") == "Departamento ignorado"
    assert p.texto("SI") == "Sí" and p.texto("NO") == "No"
    assert (p.texto("TRABAJADORES QUE NO PUEDEN SER CLASIFICADOS SEGUN LA OCUPACIÓN")
            == "Trabajadores que no pueden ser clasificados según la ocupación")


def test_lo_que_no_se_toca():
    for v in ("Empleada o criada doméstica", "INE", "NC", "B", "UYMO", "CAPI", "1000016", "", None, 64467, 12.5):
        assert p.texto(v) == v
    assert p.texto('BARRIO LA CORONILLA "ANCAP"').endswith('"ANCAP"')    # la sigla queda


def test_filas_no_toca_la_clave_del_mapa_ni_los_numeros():
    antes = [{"geo_codigo": "MONTEVIDEO", "geo_nombre": "MONTEVIDEO", "personas": 5, "pct": 1.5, "x": None}]
    despues = p.filas(antes)
    assert despues == [{"geo_codigo": "MONTEVIDEO", "geo_nombre": "Montevideo", "personas": 5, "pct": 1.5, "x": None}]
    assert antes[0]["geo_nombre"] == "MONTEVIDEO"                      # función pura
    r = p.respuesta({"ok": True, "datos": antes, "mapa": {"datos": [{"clave": "MONTEVIDEO"}]}})
    assert r["datos"][0]["geo_nombre"] == "Montevideo" and r["mapa"]["datos"][0]["clave"] == "MONTEVIDEO"


def test_la_tabla_no_deja_mayusculas_sostenidas():
    siglas = {"CAINSA", "CALNU", "U.R.S.S.", "NS/NC"}
    for clase in ("nombres", "etiquetas"):
        assert len(TABLA[clase]) > 150
        for crudo, prolijo in TABLA[clase].items():
            assert prolijo in siglas or re.search(r"[a-záéíóúüñ]", prolijo), (crudo, prolijo)
            # presentar no cambia las letras: solo mayúsculas, tildes y eñes reparadas
            assert len(prolijo) == len(crudo), (crudo, prolijo)


def test_los_19_departamentos():
    esperado = {"Artigas", "Canelones", "Cerro Largo", "Colonia", "Durazno", "Flores", "Florida",
                "Lavalleja", "Maldonado", "Montevideo", "Paysandú", "Río Negro", "Rivera", "Rocha",
                "Salto", "San José", "Soriano", "Tacuarembó", "Treinta y Tres"}
    crudos = ["ARTIGAS", "CANELONES", "CERRO LARGO", "COLONIA", "DURAZNO", "FLORES", "FLORIDA",
              "LAVALLEJA", "MALDONADO", "MONTEVIDEO", "PAYSANDU", "RIO NEGRO", "RIVERA", "ROCHA",
              "SALTO", "SAN JOSE", "SORIANO", "TACUAREMBO", "TREINTA Y TRES"]
    assert {p.texto(c) for c in crudos} == esperado


def test_textos_compuestos():
    assert p.texto("9=IGNORADO") == "9=Ignorado"
    assert p.texto("Secc 08 (MALDONADO)") == "Secc 08 (Maldonado)"
    assert p.texto("Secc 02 (CERRO LARGO)") == "Secc 02 (Cerro Largo)"
    assert p.texto("Hogares (INE)") == "Hogares (INE)"
    assert p.texto("No corresponde (SIT_CALLE = 1)") == "No corresponde (SIT_CALLE = 1)"   # variable


def test_nombre_que_ya_viene_con_tilde():
    assert p.texto("PAYSANDÚ") == "Paysandú"
    assert p.texto("TACUAREMBÓ") == "Tacuarembó"
    assert p.texto("RÍO NEGRO") == "Río Negro"
