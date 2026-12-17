"""Respuestas en otros idiomas: el español es el eje y las cifras no las toca el modelo.

Sin red: el modelo se reemplaza por una función. Lo que se controla acá es el código que
rodea a la traducción —la verificación de cifras, el formato de los números, la caída a
español—, que es lo que garantiza que una cifra traducida sea la cifra del censo.

Run: pytest tests/test_idiomas.py -q
"""
import json
import os
import sys

import pytest

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)

from comun import cache, idiomas, llm          # noqa: E402

ES = ("En Paso de los Toros viven **13.709 personas**, el 21,79 % del total.\n\n"
      "| Sexo | Personas |\n|---|---|\n| Mujer | 7.100 |\n\n"
      "_Fuente: Censo 2023, INE Uruguay._")
EN = ("**13.709 people** live in Paso de los Toros, 21,79 % of the total.\n\n"
      "| Sex | People |\n|---|---|\n| Female | 7.100 |\n\n"
      "_Source: 2023 Census, INE Uruguay._")


@pytest.fixture(autouse=True)
def sin_cache(monkeypatch):
    monkeypatch.setattr(cache, "HABILITADA", False)
    cache.vaciar()


def _modelo(monkeypatch, salida):
    llamadas = []

    def completar(**kw):
        llamadas.append(kw)
        return llm.Respuesta(texto=salida(kw) if callable(salida) else salida)
    monkeypatch.setattr(llm, "completar", completar)
    return llamadas


def test_idioma_desconocido_es_espanol():
    assert [idiomas.normalizar(x) for x in ("en", "EN-us", "fr", "pt-BR", "de", "", None)] == \
        ["en", "en", "fr", "pt", "es", "es", "es"]


def test_la_traduccion_fiel_pasa_y_los_numeros_los_formatea_el_codigo(monkeypatch):
    _modelo(monkeypatch, json.dumps([EN]))
    [en] = idiomas.traducir_textos([ES], "en", "2023")
    assert "**13,709 people**" in en and "21.79 %" in en and "| Female | 7,100 |" in en
    assert "2023 Census" in en                 # un año no es un número con separadores


@pytest.mark.parametrize("mala, por_que", [
    (EN.replace("13.709", "13.790"), "cifra cambiada"),
    (EN.replace("13.709", "13,709"), "formato convertido por el modelo"),
    (EN.replace("21,79 % of the total", "of the total"), "cifra quitada"),
    (EN.replace("live in", "live in the 3 districts of"), "cifra agregada"),
    (EN.replace("| Female | 7.100 |\n", ""), "fila de tabla quitada"),
    (EN.replace("INE Uruguay._", "INE Uruguay."), "cursiva sin cerrar"),
])
def test_la_traduccion_que_toca_las_cifras_no_se_entrega(monkeypatch, mala, por_que):
    _modelo(monkeypatch, json.dumps([mala]))
    with pytest.raises(idiomas.TraduccionNoVerificada):
        idiomas.traducir_textos([ES], "en", "2023")


@pytest.mark.parametrize("salida", ["no es json", json.dumps([EN, "de más"]), json.dumps({"a": 1})])
def test_la_salida_mal_formada_no_se_entrega(monkeypatch, salida):
    _modelo(monkeypatch, salida)
    with pytest.raises(idiomas.TraduccionNoVerificada):
        idiomas.traducir_textos([ES], "en", "2023")


@pytest.mark.parametrize("idioma, es, esperado", [
    ("en", "3.499.451 personas y 1.376.921 hogares", "3,499,451 personas y 1,376,921 hogares"),
    ("en", "el 9,35 % y el 60,85 %", "el 9.35 % y el 60.85 %"),
    ("en", "1.234,5 por mil", "1,234.5 por mil"),
    ("en", "los códigos 2,3,4 de 1996, 2004 y 2011", "los códigos 2,3,4 de 1996, 2004 y 2011"),
    ("fr", "13.709 personnes, soit 21,79 %", "13\u202f709 personnes, soit 21,79 %"),
    ("pt", "13.709 pessoas, 21,79 %", "13.709 pessoas, 21,79 %"),
    ("en", "de 9:00 a 17:00, tel. 2902 7303", "de 9:00 a 17:00, tel. 2902 7303"),
])
def test_formato_de_los_numeros_por_idioma(idioma, es, esperado):
    assert idiomas.localizar_numeros(es, idioma) == esperado


def test_si_no_se_verifica_la_respuesta_va_en_espanol_con_aviso(monkeypatch):
    _modelo(monkeypatch, json.dumps([EN.replace("13.709", "14.000")]))
    r = {"ok": True, "respuesta": ES}
    idiomas.traducir_respuesta(r, "en", "2023")
    assert r["idioma"] == "es" and r["respuesta"].endswith(ES)
    assert r["respuesta"].startswith(idiomas.SIN_TRADUCCION["en"])


def test_si_el_proveedor_falla_la_respuesta_va_en_espanol(monkeypatch):
    def completar(**kw):
        raise RuntimeError("sin servicio")
    monkeypatch.setattr(llm, "completar", completar)
    r = {"ok": True, "respuesta": ES}
    idiomas.traducir_respuesta(r, "fr", "2023")
    assert r["idioma"] == "es" and ES in r["respuesta"]


def test_se_traducen_respuesta_opciones_y_sugerencias_en_una_llamada(monkeypatch):
    def salida(kw):
        return json.dumps(["[en] " + t for t in json.loads(kw["usuario"])])
    llamadas = _modelo(monkeypatch, salida)
    r = {"ok": True, "respuesta": "Hay 5 casos.", "datos": [{"personas": 5}], "sql": "SELECT 1",
         "opciones": [{"texto": "la ciudad de Salto", "detalle": "112.527 personas",
                       "pregunta": "¿Cuánta gente vive en la ciudad de Salto?"}],
         "sugerencias": ["por departamento"]}
    idiomas.traducir_respuesta(r, "en", "2023")
    # una llamada para la prosa y otra, aparte, para los rótulos de los datos
    assert len(llamadas) == 2 and r["idioma"] == "en"
    assert json.loads(llamadas[0]["usuario"]) == ["Hay 5 casos.", "la ciudad de Salto", "112.527 personas", "por departamento"]
    assert json.loads(llamadas[1]["usuario"]) == ["personas"] and r["columnas"] == {"personas": "[en] personas"}
    assert r["respuesta"] == "[en] Hay 5 casos."
    assert r["opciones"][0]["detalle"] == "[en] 112,527 personas"
    # lo que se reenvía al servidor sigue en español; los datos y el SQL no se tocan
    assert r["opciones"][0]["pregunta"] == "¿Cuánta gente vive en la ciudad de Salto?"
    assert r["opciones"][0]["texto_es"] == "la ciudad de Salto"
    assert r["sugerencias_es"] == ["por departamento"] and r["sugerencias"] == ["[en] por departamento"]
    assert r["datos"] == [{"personas": 5}] and r["sql"] == "SELECT 1"


def test_en_espanol_no_se_llama_a_nadie(monkeypatch):
    llamadas = _modelo(monkeypatch, "[]")
    r = {"ok": True, "respuesta": ES}
    assert idiomas.traducir_respuesta(r, "es", "2023") is r and not llamadas and r["respuesta"] == ES


# ── el punto único de entrada ──────────────────────────────────────────────
def test_el_circuito_corre_en_espanol_y_la_respuesta_vuelve_traducida(monkeypatch):
    from app import main
    vistos = {}

    def completar(**kw):
        if "traducida" in kw["sistema"] or "ÚNICAMENTE esa misma" in kw["sistema"]:
            return llm.Respuesta(texto="¿Cuánta gente vive en Salto?")
        return llm.Respuesta(texto=json.dumps(["[en] " + t for t in json.loads(kw["usuario"])]))
    monkeypatch.setattr(llm, "completar", completar)

    def despachar(p, avisar=None):
        vistos["texto"] = p.texto
        if avisar:
            avisar("delta", "En Salto")
        return {"ok": True, "respuesta": "En Salto viven 136.195 personas.", "veredicto": "OK",
                "sql": "SELECT ROUND(SUM(W)) AS personas FROM personas_2023", "datos": [{"personas": 136195}]}
    monkeypatch.setattr(main, "_despachar", despachar)
    eventos = []
    r = main._responder(main.Pregunta(texto="How many people live in Salto?", censo="2023", idioma="en"),
                        avisar=lambda t, d: eventos.append((t, d)))
    assert vistos["texto"] == "¿Cuánta gente vive en Salto?"           # el circuito vio español
    assert r["idioma"] == "en" and r["pregunta_es"] == "¿Cuánta gente vive en Salto?"
    assert r["respuesta"].startswith("[en] En Salto viven 136,195 personas.")
    assert "veredicto" not in r and r["datos"] == [{"personas": 136195}]
    assert ("etapa", "traduciendo") in eventos and not [e for e in eventos if e[0] == "delta"]


def test_en_espanol_el_punto_de_entrada_no_cambia(monkeypatch):
    from app import main

    def completar(**kw):
        raise AssertionError("en español no se llama al traductor")
    monkeypatch.setattr(llm, "completar", completar)
    monkeypatch.setattr(main, "_despachar", lambda p, avisar=None: {
        "ok": True, "respuesta": "En Salto viven 136.195 personas.", "veredicto": "OK",
        "sql": "SELECT COUNT(*) AS personas FROM personas", "datos": []})
    eventos = []
    r = main._responder(main.Pregunta(texto="¿Cuánta gente vive en Salto?", censo="2011"),
                        avisar=lambda t, d: eventos.append((t, d)))
    assert r["respuesta"].startswith("En Salto viven 136.195 personas.")
    assert "idioma" not in r and "pregunta_es" not in r


def test_una_repregunta_que_ya_esta_en_espanol_no_se_traduce(monkeypatch):
    from app import main
    llamadas = []

    def completar(**kw):
        llamadas.append(kw["sistema"][:30])
        return llm.Respuesta(texto=json.dumps(["[fr] " + t for t in json.loads(kw["usuario"])]))
    monkeypatch.setattr(llm, "completar", completar)
    vistos = {}

    def despachar(p, avisar=None):
        vistos["texto"] = p.texto
        return {"ok": True, "respuesta": "Son 5.", "veredicto": "OK", "sql": "", "datos": []}
    monkeypatch.setattr(main, "_despachar", despachar)
    main._responder(main.Pregunta(texto="¿Cuánta gente vive en la ciudad de Salto?", censo="2023",
                                  idioma="fr", origen="es"))
    assert vistos["texto"] == "¿Cuánta gente vive en la ciudad de Salto?" and len(llamadas) == 1


# ── las notas fijas ────────────────────────────────────────────────────────
@pytest.mark.parametrize("idioma, fuente, pond", [
    ("en", "_Source: 2023 Census, INE Uruguay._", "_Figures for households from the 2023 Census: estimates based on INE's weighted census._"),
    ("fr", "_Source : Recensement de 2023, INE Uruguay._", "_Chiffres de ménages du Recensement de 2023 : estimations fondées sur le recensement pondéré de l'INE._"),
    ("pt", "_Fonte: Censo de 2023, INE Uruguay._", "_Números de agregados familiares do Censo de 2023: estimativas baseadas no censo ponderado do INE._"),
])
def test_la_fuente_y_la_ponderacion_se_traducen_por_tabla(monkeypatch, idioma, fuente, pond):
    """No van al modelo: en la prueba real la fuente volvió sin traducir y en otro idioma."""
    def salida(kw):
        enviados = json.loads(kw["usuario"])
        assert "Fuente:" not in enviados[0] and "ponderado" not in enviados[0]
        return json.dumps(["[x] " + t for t in enviados])
    _modelo(monkeypatch, salida)
    r = {"ok": True, "respuesta": "En Uruguay hay 1.376.921 hogares.\n\n"
         "_Cifras de hogares del Censo 2023: estimaciones basadas en el censo ponderado del INE._\n\n"
         "_Fuente: Censo 2023, INE Uruguay._"}
    idiomas.traducir_respuesta(r, idioma, "2023")
    cuerpo, p, f = r["respuesta"].split("\n\n")
    assert cuerpo.startswith("[x] En Uruguay hay") and (p, f) == (pond, fuente)


def test_todas_las_notas_que_escribe_el_codigo_tienen_traduccion():
    from app import main
    from comun import ponderacion
    for idioma in ("en", "fr", "pt"):
        for censo in main.CENSOS:
            assert idiomas.nota_fija(main.linea_fuente(censo), idioma), (censo, idioma)
        for nota in ponderacion.NOTA.values():
            assert idiomas.nota_fija(nota, idioma), (nota, idioma)


def test_un_departamento_con_el_nombre_cambiado_no_se_entrega(monkeypatch):
    _modelo(monkeypatch, json.dumps(["Em Treinta y Três vivem 49.318 pessoas."]))
    with pytest.raises(idiomas.TraduccionNoVerificada, match="Treinta y Tres"):
        idiomas.traducir_textos(["En Treinta y Tres viven 49.318 personas."], "pt", "2004")


def test_la_traduccion_que_no_verifica_se_pide_una_vez_mas(monkeypatch):
    salidas = [json.dumps(["Em Treinta y Três vivem 49.318 pessoas."]),
               json.dumps(["Em Treinta y Tres vivem 49.318 pessoas."])]
    llamadas = _modelo(monkeypatch, lambda kw: salidas[len(llamadas) - 1])
    [pt] = idiomas.traducir_textos(["En Treinta y Tres viven 49.318 personas."], "pt", "2004")
    assert pt == "Em Treinta y Tres vivem 49.318 pessoas." and len(llamadas) == 2


def test_cada_idioma_ve_solo_sus_ejemplos():
    """Con los tres idiomas en una misma instrucción el modelo mezcló inglés en un texto en
    francés."""
    fr, pt, en = (idiomas._sistema_respuesta(i) for i in ("fr", "pt", "en"))
    assert "persons" not in fr and "pessoas" not in fr and "household" not in fr
    assert "persons" not in pt and "personnes" not in pt
    assert "personnes" not in en and "pessoas" not in en


# ---- interfaz (app/static/i18n.js): se prueba en navegador con
# informes/idiomas_20261217/verificar_interfaz.js; acá solo que esté enganchada.
def test_la_pagina_carga_el_traductor_de_interfaz_y_lo_activa():
    html = open("app/static/index.html", encoding="utf-8").read()
    assert '<script src="/static/i18n.js?v=__V__"></script>' in html
    assert "CensoI18n.fijar(idiomaSel());" in html and "CensoI18n.fijar(idiomaActual);" in html
    # el selector: una pestaña que despliega los cuatro idiomas, cada uno con su lang
    for l in ("es", "en", "fr", "pt"):
        assert '<button type="button" lang="%s" aria-pressed=' % l in html


def test_el_traductor_de_interfaz_cambia_la_version_de_los_estaticos():
    """Si i18n.js no entra en el ?v=, el navegador se queda con la tabla vieja."""
    assert '"app/static/i18n.js"' in open("app/main.py", encoding="utf-8").read()


def test_los_mensajes_de_error_del_servidor_tienen_traduccion():
    """Los arma app/main.py en español y los traduce la interfaz por coincidencia exacta:
    si se cambia la redacción allá y no acá, vuelven a salir en español."""
    import re
    fuente = open("app/main.py", encoding="utf-8").read()
    cuerpo = fuente[fuente.index("def _error_publico"):]
    cuerpo = cuerpo[:cuerpo.index("# En el registro")]
    mensajes = []
    for trozo in cuerpo.split("texto = (")[1:]:
        lineas = []
        for linea in trozo.splitlines():
            if not linea.strip().startswith('"'):
                break
            lineas.append(re.match(r'\s*"(.*)"\)?$', linea).group(1))
        mensajes.append("".join(lineas))
    assert len(mensajes) == 4
    tabla = open("app/static/i18n.js", encoding="utf-8").read()
    for m in mensajes:
        assert "'%s'" % m in tabla, m


def test_cada_texto_de_la_documentacion_tiene_traduccion():
    """La documentación de cada censo se genera en español y se traduce por coincidencia
    exacta: si se regenera con otro texto y no se traduce, vuelve a salir en español."""
    import importlib.util, json
    spec = importlib.util.spec_from_file_location("i18n_doc", "datos/i18n_documentacion.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert m.faltantes() == []
    tabla = open("app/static/i18n.js", encoding="utf-8").read()
    for t in m.textos_mostrados():
        assert "  %s: " % json.dumps(t, ensure_ascii=False) in tabla, t


# ---- rótulos de los datos: encabezados de columna y categorías
def _r_datos():
    return {"respuesta": "Hola.", "datos": [
        {"geo_codigo": "1", "geo_nombre": "Ciudad Vieja", "nivel_educativo": "Primaria", "porcentaje_afrodescendientes": 10.5},
        {"geo_codigo": "2", "geo_nombre": "Centro", "nivel_educativo": "Sin instrucción", "porcentaje_afrodescendientes": 9.1}]}


def test_columnas_y_categorias_se_traducen_y_los_datos_no_se_tocan(monkeypatch):
    def salida(kw):
        entrada = json.loads(kw["usuario"])
        tabla = {"Hola.": "Hello.", "nivel educativo": "educational level",
                 "porcentaje afrodescendientes": "percentage of Afro-descendants",
                 "Primaria": "Primary", "Sin instrucción": "No schooling"}
        return json.dumps([tabla[t] for t in entrada])
    llamadas = _modelo(monkeypatch, salida)
    r = _r_datos()
    antes = json.dumps(r["datos"])
    idiomas.traducir_respuesta(r, "en", "2023")
    assert json.dumps(r["datos"]) == antes                       # los datos, intactos
    assert r["columnas"] == {"geo_codigo": "Code", "geo_nombre": "Name", "nivel_educativo": "Educational level",
                             "porcentaje_afrodescendientes": "Percentage of Afro-descendants"}
    assert r["valores"] == {"Primaria": "Primary", "Sin instrucción": "No schooling"}
    # los nombres de lugares no se mandaron al modelo
    assert all("Ciudad Vieja" not in k["usuario"] for k in llamadas)


def test_si_los_rotulos_fallan_la_respuesta_traducida_se_entrega_igual(monkeypatch):
    def salida(kw):
        entrada = json.loads(kw["usuario"])
        return json.dumps(["Hello."]) if entrada == ["Hola."] else "esto no es un arreglo"
    _modelo(monkeypatch, salida)
    r = idiomas.traducir_respuesta(_r_datos(), "en", "2023")
    assert r["respuesta"] == "Hello." and r["idioma"] == "en" and "columnas" not in r


def test_una_lista_larga_de_valores_no_se_traduce():
    r = {"datos": [{"ocupacion": "Oficio %d bis" % i, "personas": i} for i in range(idiomas.MAX_VALORES + 1)]}
    assert idiomas._rotulos(r) == (["ocupacion", "personas"], [])


# ---- 2011 y 2023 dibujan los mismos mapas (17-dic-2026): segmento en 2011, CCZ en 2023
def test_mapa_por_segmento_2011_arma_la_clave_con_seccion_y_segmento():
    from app import main
    sql = "SELECT codsec, SEGM, COUNT(*) AS personas FROM personas GROUP BY codsec, SEGM"
    filas = [{"codsec": 1501, "SEGM": "003", "personas": 749}, {"codsec": 1503, "SEGM": "001", "personas": 712}]
    assert main.construir_mapa(sql, filas) == {"nivel": "segmento_2011", "datos": [
        {"clave": 1501003, "valor": 749}, {"clave": 1503001, "valor": 712}]}
    # sin la sección el número de segmento no identifica un polígono: no hay mapa
    assert main.construir_mapa("SELECT SEGM, COUNT(*) AS personas FROM personas GROUP BY SEGM",
                               [{"SEGM": "003", "personas": 9}]) is None
    # un cruce repite la clave: tampoco
    cruce = [dict(f, sexo=s) for f in filas for s in (1, 2)]
    assert main.construir_mapa("SELECT codsec, SEGM, sexo, COUNT(*) personas FROM personas GROUP BY codsec, SEGM, sexo", cruce) is None


def test_mapa_por_ccz_2023_no_se_confunde_con_el_departamental():
    import consultar_2023
    filas = [{"geo_codigo": "07", "geo_nombre": "CCZ 7", "personas": 50602.0}, {"geo_codigo": "18", "geo_nombre": "CCZ 18", "personas": 44717.0}]
    ccz = consultar_2023.construir_mapa_2023(filas, ["n_crudo"], 0, "SELECT CCZ AS geo_codigo, 1 FROM personas_2023 GROUP BY CCZ")
    assert ccz["nivel"] == "ccz_2023" and ccz["datos"][0] == {"clave": "07", "valor": 50602.0}
    depto = consultar_2023.construir_mapa_2023(filas, ["n_crudo"], 0, "SELECT d.codigo AS geo_codigo FROM personas_2023 JOIN departamentos_2023 d ON 1=1")
    assert depto["nivel"] == "depto_2023"


def test_cada_capa_de_mapa_que_manda_el_servidor_existe_en_la_pagina():
    html = open("app/static/index.html", encoding="utf-8").read()
    for nivel in ("segmento_2011", "ccz_2023", "localidad_2011", "barrio_2023"):
        assert "  %s:" % nivel in html, nivel
    import json, os
    seg = json.load(open("app/static/segmentos_2011.geojson", encoding="utf-8"))["features"]
    assert len(seg) == 4302 and all(f["properties"]["codseg"] for f in seg)
    assert os.path.exists("app/static/geo_2023/geo_2023_ccz_mvd.json")


# ── el diccionario de variables en otro idioma ──────────────────────────────
from pathlib import Path          # noqa: E402
RAIZ = Path(AQUI)


def _dicc_i18n():
    import importlib.util
    spec = importlib.util.spec_from_file_location("i18n_diccionarios", RAIZ / "datos" / "i18n_diccionarios.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_el_diccionario_junta_sus_textos_sin_nombres_tecnicos():
    m = _dicc_i18n()
    for censo in m.CENSOS:
        textos = m.textos_de(censo)
        assert len(textos) == len(set(textos)) > 50
    t23 = m.textos_de("2023")
    assert "Personas" in t23 and "Ignorado" in t23
    assert "PERNA01" not in t23          # el nombre de la variable no se traduce


def test_la_traduccion_del_diccionario_se_verifica_por_codigo():
    m = _dicc_i18n()
    assert m.defecto("De 15 a 19 años", "15 to 19 years") is None
    assert m.defecto("De 15 a 19 años", "15 to 20 years") == "cambian los números"
    assert m.defecto("Ignorado", "  ") == "vacía"
    assert m.defecto("Sí", "Yes\nNote: affirmative") == "agrega saltos de línea"


def test_las_tablas_de_traduccion_del_diccionario_que_existan_son_validas():
    """Cada tabla publicada solo tiene textos vigentes del diccionario y traducciones que
    pasan la verificación. Si todavía no se generó ninguna, no hay nada que controlar."""
    m = _dicc_i18n()
    for censo in m.CENSOS:
        vigentes = set(m.textos_de(censo))
        for idioma in m.IDIOMAS:
            tabla = m.cargar(censo, idioma)
            for es, tr in tabla.items():
                assert es in vigentes, (censo, idioma, es)
                assert m.defecto(es, tr) is None, (censo, idioma, es, tr)


def test_la_pagina_muestra_el_diccionario_traducido_y_cae_al_espanol():
    html = (RAIZ / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assert "/static/dicc/i18n/dicc_${k}.json" in html
    assert "(tabla && s && tabla[String(s).trim()]) || s" in html      # sin traducción: español
    assert "v._b.includes(x) || (tabla && v._bt.includes(x))" in html   # se busca en los dos idiomas


def test_favicon_ico_sirve_el_icono():
    from fastapi.testclient import TestClient
    from app import main
    r = TestClient(main.app).get("/favicon.ico")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.content[:4] == bytes([0x89]) + b"PNG"


def test_al_cambiar_de_idioma_las_respuestas_en_pantalla_se_vuelven_a_pedir():
    html = (RAIZ / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assert "retraducir(idiomaActual);" in html
    # se pide con la pregunta EN ESPAÑOL (la que está en caché) y se avisa que ya lo está
    assert "{texto: re.es, censo: re.censo, idioma: l, origen: 'es'}" in html
    assert "c._re.lang !== l" in html                 # solo las que están en otro idioma


def test_una_pregunta_ya_en_espanol_no_se_vuelve_a_traducir(monkeypatch):
    """Lo que pide la página al cambiar de idioma: origen 'es' no pasa por el traductor de preguntas."""
    from app import main
    llamado = []
    monkeypatch.setattr(idiomas, "pregunta_a_espanol", lambda *a, **k: llamado.append(a) or "x")
    monkeypatch.setattr(main, "_despachar", lambda p, avisar=None: {"ok": True, "respuesta": "Hola.", "sql": None, "datos": []})
    monkeypatch.setattr(main, "respuesta_publica", lambda censo, r: r["respuesta"])
    monkeypatch.setattr(idiomas, "traducir_respuesta", lambda r, idioma, censo, avisar=None: r.update(idioma=idioma))
    r = main._responder(main.Pregunta(texto="¿Cuántas personas viven en Salto?", censo="2023", idioma="en", origen="es"))
    assert not llamado and r["pregunta_es"] == "¿Cuántas personas viven en Salto?" and r["idioma"] == "en"


def test_un_mismo_texto_del_diccionario_tiene_una_sola_traduccion_en_los_cuatro_censos():
    """Las tablas de la página salen de una tabla común por idioma: no puede haber «Mujer»
    traducido de una forma en un censo y de otra en otro."""
    m = _dicc_i18n()
    for idioma in m.IDIOMAS:
        comun = m.cargar_comun(idioma)
        for censo in m.CENSOS:
            for es, tr in m.cargar(censo, idioma).items():
                assert comun.get(es) == tr, (idioma, censo, es, tr, comun.get(es))


def test_el_diccionario_traducido_esta_completo_y_con_el_vocabulario_fijo():
    import re
    m = _dicc_i18n()
    for idioma in m.IDIOMAS:
        assert m.faltantes(idioma) == [], (idioma, m.faltantes(idioma)[:5])
    en, pt = m.cargar_comun("en"), m.cargar_comun("pt")
    assert en["Personas"] == "Persons" and en["Mujer"] == "Female" and en["Hombre"] == "Male"
    assert not [v for v in en.values() if re.search(r"\bpeople\b", v, re.I)]
    assert pt["Asiste"] != "Assiste"            # falso amigo corregido en la revisión


def test_el_diccionario_traducido_no_traduce_nombres_tecnicos_ni_valores_guardados():
    """Lo que en español es un nombre de tabla, de columna o un valor guardado en la base tiene
    que estar idéntico en la traducción: es lo que aparece en la consulta."""
    import re
    m = _dicc_i18n()
    tec = re.compile(r"\b[A-Za-z]+_[A-Za-z0-9_]+\b|\b[A-Z]{2,}[0-9][A-Z0-9_]*\b|SUM\(W\)|COUNT\(\*\)")
    for idioma in m.IDIOMAS:
        tabla = m.cargar_comun(idioma)
        mal = [(k, v) for k, v in tabla.items() if any(t not in v for t in tec.findall(k))]
        assert not mal, (idioma, mal[:3])
        k = next(x for x in tabla if x.startswith("'Hombres' | 'Mujeres'"))
        assert "'Hombres' | 'Mujeres'" in tabla[k]
        # y cada traducción pasa el control de siempre (no vacía, mismos números)
        assert not [(k, v) for k, v in tabla.items() if m.defecto(k, v)]
