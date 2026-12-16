"""Presentación de nombres y etiquetas (comun/presentacion.py + app/static/presentacion.json).
Sin llamadas al proveedor ni a las bases: la tabla ya está generada."""
import json
import os
import re

from comun import presentacion as p

AQUI = os.path.dirname(os.path.abspath(__file__))
TABLA = json.load(open(os.path.join(AQUI, "..", "app", "static", "presentacion.json"), encoding="utf-8"))
CORR = json.load(open(os.path.join(AQUI, "..", "datos", "correcciones_presentacion.json"),
                      encoding="utf-8"))


def test_nombres_propios():
    assert p.texto("CERRO LARGO") == "Cerro Largo"
    assert p.texto("TREINTA Y TRES") == "Treinta y Tres"
    assert p.texto("PASO DE LOS TOROS") == "Paso de los Toros"
    assert p.texto("LA PAZ") == "La Paz"                       # el artículo inicial va con mayúscula
    assert p.texto("18 DE JULIO (PUEBLO NUEVO)") == "18 de Julio (Pueblo Nuevo)"
    assert p.texto("PTA. RIELES, BELLA ITALIA") == "Punta de Rieles, Bella Italia"    # corregido a mano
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
    assert p.texto("GUINEA-BISSAU") == "Guinea-Bisáu"                  # guion legítimo


def test_etiquetas():
    assert p.texto("NO TIENE") == "No tiene"
    assert p.texto("CASA") == "Casa"
    assert p.texto("MAMPOSTERIA").startswith("Mampostería (ladrillos")     # corregido a mano
    assert p.texto("FUERZAS ARMADAS") == "Fuerzas Armadas"                 # corregido a mano
    assert p.texto("DEPARTAMENTO IGNORADO") == "Departamento ignorado"
    assert p.texto("SI") == "Sí" and p.texto("NO") == "No"
    assert (p.texto("TRABAJADORES QUE NO PUEDEN SER CLASIFICADOS SEGUN LA OCUPACIÓN")
            == "Trabajadores que no pueden ser clasificados según la ocupación")


def test_lo_que_no_se_toca():
    for v in ("Empleada o criada doméstica", "INE", "NC", "B", "UYMO", "CAPI", "1000016", "", None, 64467, 12.5):
        assert p.texto(v) == v
    assert p.texto('BARRIO LA CORONILLA "ANCAP"').endswith('ANCAP')    # la sigla queda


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
            # la regla no cambia las letras: solo mayúsculas, tildes y eñes reparadas.
            # Lo que sí las cambia son las correcciones declaradas, una por una.
            if crudo not in CORR[clase]:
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


# --- correcciones declaradas (datos/correcciones_presentacion.json) ---------------

def test_las_correcciones_declaradas_estan_en_la_tabla():
    """La tabla publicada tiene que estar regenerada con el archivo de correcciones."""
    juntos = dict(TABLA["etiquetas"], **TABLA["nombres"])
    for clase in ("nombres", "etiquetas"):
        assert CORR[clase]
        for crudo, corregido in CORR[clase].items():
            assert juntos[crudo] == corregido, crudo
            assert p.texto(crudo) == corregido, crudo
    assert TABLA["por_variable"] == CORR["por_variable"]
    assert TABLA["denominaciones"] == CORR["denominaciones"]


def test_correcciones_por_texto():
    assert p.texto("HOLANDA") == "Países Bajos"
    assert p.texto("RURAL ARTIGAS") == "Zona rural de Artigas"
    assert p.texto("FRAYLE MUERTO") == "Fraile Muerto"
    assert p.texto("APTO") == "Apartamento"
    assert p.texto("NS/NC") == "No sabe o no contesta"
    assert p.texto("99=NS/NC") == "99=No sabe o no contesta"


def test_la_etiqueta_depende_de_la_variable():
    """'8 o más', 'Aquí' y 'OTRO' no dicen lo mismo en todas las variables: se corrigen
    por variable y código, nunca por su texto."""
    assert p.etiqueta_de_codigo("1996", "habdormir", "8") == "8 o más habitaciones para dormir"
    assert p.etiqueta_de_codigo("1996", "ultimo", 8) == "8 o más años aprobados en el nivel indicado"
    assert p.etiqueta_de_codigo("1996", "origenagua", "4") == "Otro origen, como un arroyo o un río"
    assert p.etiqueta_de_codigo("1996", "paredes", "5") is None          # ese OTRO no se corrigió
    assert p.etiqueta_de_codigo("1996", "TIPVIV", "2") == "Apartamento"  # '02' en la base
    assert p.etiqueta_de_codigo("1996", "tipviv", "02") == "Apartamento"
    assert p.etiqueta_de_codigo("2004", "tipviv", "02", "igual") == "igual"   # solo 1996
    assert p.texto("8 o más") == "8 o más" and p.texto("Aquí") == "Aquí"
    assert p.texto("OTRO") == "Otro"


def test_corregir_mapa_no_toca_lo_que_no_esta_corregido():
    mapa = {"tipviv": {"01": "CASA", "02": "APTO"}, "sexo": {"1": "Hombre"}}
    nuevo = p.corregir_mapa("1996", mapa)
    assert nuevo["tipviv"]["01"] == "CASA" and nuevo["tipviv"]["02"] == "Apartamento"
    assert nuevo["sexo"] == {"1": "Hombre"}
    # un código corregido que el esquema no enumera se agrega (nhogar: tope de la cantidad)
    assert nuevo["nhogar"] == {"10": "10 o más hogares"}
    assert p.codigos_que_faltan("1996", "tipviv", ["01", "2", "15"]).get("16")
    assert "02" not in p.codigos_que_faltan("1996", "tipviv", ["01", "2", "15"])
    assert mapa["tipviv"]["02"] == "APTO"                  # función pura
    assert p.corregir_mapa("2011", mapa) is mapa


def test_denominaciones_corregidas():
    assert p.denominacion("2023", "personas_2023", "PERED08") == "Sabe leer y escribir"
    assert p.denominacion("2011", "personas", "NBI_AGUA") == "NBI – acceso al agua potable"
    assert p.denominacion("2023", "personas_2023", "NO_EXISTE", "x") == "x"


def test_el_motor_de_1996_etiqueta_con_las_correcciones():
    import consultar_1996
    motor = consultar_1996._motor
    mapa = motor.mapa_codigos()
    assert mapa["tipviv"]["02"] == "Apartamento"
    assert mapa["tipviv"]["15"] == "Vivienda particular de tipo ignorado"
    assert mapa["habitaqui"]["1"] == "Vive habitualmente en esta localidad o paraje"
    assert mapa["paredes"]["5"] == "OTRO"                 # sin corrección: lo presenta texto()
    leyenda = motor.leyenda_codificaciones("SELECT tipviv, ultimo FROM personas_1996")
    assert "02=Apartamento" in leyenda and "01=Casa" in leyenda
    assert "8=8 o más años aprobados en el nivel indicado" in leyenda
    assert "APTO" not in leyenda and "IGNOPARTI" not in leyenda


def test_nhogar_10_o_mas():
    import consultar_1996
    from comun import codigos
    motor = consultar_1996._motor
    filas = codigos.etiquetar([{"nhogar": 9, "viviendas": 12}, {"nhogar": 10, "viviendas": 7}],
                              motor.mapa_codigos())
    assert [f["nhogar"] for f in filas] == [9, "10 o más hogares"]
    assert "10=10 o más hogares" in motor.leyenda_codificaciones("SELECT nhogar FROM viviendas_1996")


def test_enfermeria_en_minuscula_dentro_del_parentesis():
    for etq in CORR["etiquetas"].values():
        assert "de Enfermería" not in etq, etq
