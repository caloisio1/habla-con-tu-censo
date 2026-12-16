"""Descarga en Excel (app/static/excel.js). El libro se arma en el navegador; acá se
genera con node a partir de respuestas de ejemplo y se abre con la biblioteca estándar
(un .xlsx es un ZIP con XML). Sin llamadas al proveedor."""
import io
import json
import os
import shutil
import subprocess
import zipfile
import xml.etree.ElementTree as ET

import pytest

AQUI = os.path.dirname(os.path.abspath(__file__))
JS = os.path.join(AQUI, "..", "app", "static", "excel.js")
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node no está instalado")

GENERAR = """
const X = require(process.argv[1]);
const {j, opciones} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
opciones.fecha = new Date(2026, 11, 15, 18, 30);
X.libroExcel(j, opciones).then(async b => {
  process.stdout.write(Buffer.from(await b.arrayBuffer()));
});
"""

DOMESTICAS = {
    "ok": True,
    "sql": "SELECT k.ciuo08_grupo_primario_nombre AS grupo_ciuo08 FROM personas_1996 WHERE a < 1 AND b > 2",
    "respuesta": ("Había **93.921 personas**.\n\n| Grupo CIUO-08 | Personas |\n|---|---:|\n| x | 1 |\n\n"
                  "_Grupos de ocupación según la CIUO-08. No es una clasificación oficial del INE._\n\n"
                  "_Fuente: Censo 1996, INE Uruguay._"),
    "datos": [
        {"grupo_ciuo08": "Limpiadores y asistentes domésticos",
         "ocupacion_1996": "Empleada o criada doméstica", "personas": 64467},
        {"grupo_ciuo08": "Limpiadores y asistentes domésticos",
         "ocupacion_1996": "Mucama doméstica o limpiadora en hogares", "personas": 27339},
        {"grupo_ciuo08": "Limpiadores y asistentes domésticos",
         "ocupacion_1996": "Cocinera doméstica o sirviente de cocina", "personas": 2115},
    ],
}


def libro(j, pregunta="¿Cuántas empleadas domésticas había?", censo="1996"):
    r = subprocess.run(["node", "-e", GENERAR, os.path.abspath(JS)],
                       input=json.dumps({"j": j, "opciones": {"pregunta": pregunta, "censo": censo}}).encode(),
                       capture_output=True, check=True, timeout=60)
    z = zipfile.ZipFile(io.BytesIO(r.stdout))
    assert z.testzip() is None                       # CRC de todas las partes
    return z


def celdas(z, hoja):
    """{'A1': (valor, tipo, estilo)} de una hoja."""
    raiz = ET.fromstring(z.read("xl/worksheets/sheet%d.xml" % hoja))
    out = {}
    for c in raiz.iterfind(".//m:c", NS):
        if c.get("t") == "inlineStr":
            valor = "".join(t.text or "" for t in c.iterfind(".//m:t", NS))
        else:
            valor = c.find("m:v", NS).text
        out[c.get("r")] = (valor, c.get("t"), c.get("s"))
    return out


def test_partes_y_xml_bien_formado():
    z = libro(DOMESTICAS)
    assert set(z.namelist()) == {
        "[Content_Types].xml", "_rels/.rels", "xl/workbook.xml", "xl/_rels/workbook.xml.rels",
        "xl/styles.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"}
    for nombre in z.namelist():
        ET.fromstring(z.read(nombre))
    hojas = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).iterfind(".//m:sheet", NS)]
    assert hojas == ["Datos", "Consulta"]


def test_datos_cada_celda_en_su_lugar():
    c = celdas(libro(DOMESTICAS), 1)
    # encabezados: las DOS clasificaciones y la medida, con la sigla bien escrita
    assert [c[r][0] for r in ("A1", "B1", "C1")] == ["Grupo CIUO-08", "Ocupación 1996", "Personas"]
    assert c["A2"][0] == c["A3"][0] == c["A4"][0] == "Limpiadores y asistentes domésticos"
    assert c["B2"][0] == "Empleada o criada doméstica"
    assert c["B4"][0] == "Cocinera doméstica o sirviente de cocina"
    # las cifras son NÚMEROS, sin separador escrito, y cada una en su fila
    assert [c[r][0] for r in ("C2", "C3", "C4")] == ["64467", "27339", "2115"]
    assert all(c[r][1] is None and c[r][2] == "2" for r in ("C2", "C3", "C4"))
    # sin fila de total: la fila 5 queda en blanco y siguen las notas
    assert not any(ref.endswith("5") for ref in c)
    assert c["A6"][0].startswith("Grupos de ocupación según la CIUO-08")
    assert c["A7"][0] == "Fuente: Censo 1996, INE Uruguay."


def test_hoja_consulta():
    c = celdas(libro(DOMESTICAS), 2)
    ficha = {c[r][0]: c["B" + r[1:]][0] for r in c if r.startswith("A") and ("B" + r[1:]) in c}
    assert ficha["Pregunta"] == "¿Cuántas empleadas domésticas había?"
    assert ficha["Censo"] == "Censo 1996, INE Uruguay"
    assert ficha["Descargado"] == "15/12/2026 18:30"
    assert ficha["Filas"] == "3"
    assert ficha["Consulta SQL"] == DOMESTICAS["sql"]          # con < y > intactos
    assert "Fuente: Censo 1996, INE Uruguay." in [v[0] for v in c.values()]


def test_tipos_codigos_nulos_y_caracteres_raros():
    j = {"ok": True, "sql": "SELECT 1", "celdas_suprimidas": 2,
         "respuesta": "Texto.\n\n_Fuente: Censo 2023, INE Uruguay._",
         "datos": [
             {"seccion": 1203, "geo_nombre": "A & B <c> | \"x\"\x0bfin", "personas": 1234567,
              "porcentaje": 12.3456, "extra": None},
             {"seccion": 99, "geo_nombre": "Río Negro\ncon salto", "personas": 5,
              "porcentaje": 0.5, "extra": True, "solo_aca": "z"},
         ]}
    c = celdas(libro(j, "¿Población por sección?", "2023"), 1)
    assert c["A1"][0] == "Sección"
    assert c["A2"] == ("1203", None, None)                 # código: número sin separador de miles
    assert c["B2"][0] == 'A & B <c> | "x"fin'              # escapado; el \x0b no llega al XML
    assert c["C2"] == ("1234567", None, "2")
    assert c["D2"] == ("12.3456", None, "3")               # decimal: valor completo, 2 decimales a la vista
    assert "E2" not in c                                   # nulo = celda vacía
    assert c["E3"][0] == "Sí" and c["F3"][0] == "z" and c["F1"][0] == "Solo aca"
    assert c["B3"][0] == "Río Negro\ncon salto"
    # el aviso de supresión va primero entre las notas
    assert c["A5"][0] == "2 celdas con menos de 5 casos no se incluyen (confidencialidad estadística)."
    assert c["A6"][0] == "Fuente: Censo 2023, INE Uruguay."


def test_muchas_filas_y_nombre_de_archivo():
    j = {"ok": True, "respuesta": "", "datos": [{"segmento": i, "personas": i * 7} for i in range(50000)]}
    z = libro(j)
    c = celdas(z, 1)
    assert c["B50001"][0] == str(49999 * 7)
    assert z.getinfo("xl/worksheets/sheet1.xml").compress_type == zipfile.ZIP_DEFLATED
    r = subprocess.run(["node", "-e",
                        "const X=require(process.argv[1]);"
                        "console.log(X.nombreArchivo('¿Cuántas empleadas domésticas había?','1996'));"
                        "console.log(X.hayDatos({datos:[]}), X.hayDatos({datos:[{a:1}]}), X.hayDatos({}))",
                        os.path.abspath(JS)], capture_output=True, text=True, check=True)
    assert r.stdout.split() == ["censo_1996_cuantas_empleadas_domesticas_habia.xlsx", "false", "true", "false"]


def test_el_criterio_metodologico_va_en_las_notas_del_excel():
    """La advertencia metodológica acompaña a la tabla descargada."""
    j = {"datos": [{"componente": "Declararon haberlo finalizado", "personas": 45101},
                   {"componente": "Cursaron universidad", "personas": 203100}],
         "respuesta": "Texto.\n\n_Fuente: Censo 1996, INE Uruguay._",
         "criterio": "Criterio: es una estimación: incluye a quienes cursaron estudios posteriores."}
    r = subprocess.run(
        ["node", "-e",
         "const E=require(process.argv[1]);const p=E.partesLibro(JSON.parse(process.argv[2]),"
         "{pregunta:'x',censo:'1996'});console.log(JSON.stringify(p))",
         os.path.abspath(JS), json.dumps(j)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    todo = r.stdout
    assert "es una estimaci" in todo and todo.index("es una estimaci") < todo.index("Fuente: Censo 1996")


def test_un_porcentaje_entero_lleva_dos_decimales():
    """3,00 % no se muestra como 3: el formato depende del indicador, no del valor."""
    j = {"datos": [{"porcentaje": 3.0, "personas": 3}], "respuesta": "x"}
    r = subprocess.run(
        ["node", "-e",
         "const E=require(process.argv[1]);const p=E.partesLibro(JSON.parse(process.argv[2]),"
         "{pregunta:'x',censo:'1996'});console.log(JSON.stringify(p))",
         os.path.abspath(JS), json.dumps(j)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    import re
    hoja = next(p["datos"] for p in json.loads(r.stdout) if p["nombre"].endswith("sheet1.xml"))
    celdas = dict(re.findall(r'<c r="([AB]2)" s="(\d)"', hoja))
    assert celdas == {"A2": "3", "B2": "2"}
