"""Lee el manual CIIU Rev. 3 adaptada a Uruguay (INE) y escribe datos/ciiu3.csv.

El manual tiene dos partes: la estructura a 3 dígitos y, desde "DIVISION 00", la de 4.
Se lee la segunda, que repite secciones, divisiones y grupos y agrega las clases.
Los microdatos de 1996 (ciur3) usan 4 caracteres: la clase; el grupo seguido de 0 cuando
no se llegó a la clase; la división seguida de 00. El CSV trae una fila por cada forma.

denominacion = primera oración del manual; descripcion = el texto completo del manual.
Fuente: datos/fuentes/ciiu3_manual.txt = pdftotext -layout del "Manual guía para la
codificación de actividades económicas. CIIU Revisión 3 (adaptada a Uruguay)", INE
(sha256 del PDF 92e5b13e63b93869c86bbad1040f82af0edca5a1fc44dd5bbb64666ddaf238a0).
Uso: python3 datos/construir_ciiu3.py
"""
import csv, os, re
D = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(D, "..")
lineas = open(os.path.join(D, "fuentes", "ciiu3_manual.txt"), encoding="utf-8").read().splitlines()
ini = next(i for i, l in enumerate(lineas) if re.match(r"\s*DIVISION 00\b", l))
# las secciones de la segunda parte empiezan después de DIVISION 00; la A se toma de la primera
secciones, divisiones, grupos, clases = {}, {}, {}, {}
sec = None; actual = None        # actual = (dict, clave) al que se le agregan renglones
def nuevo(d, k, texto):
    global actual
    d[k] = texto.strip(); actual = (d, k)
sec_de_div = {}
for l in lineas[ini:]:
    if not l.strip() or re.fullmatch(r"\s*\d{1,2}\s*", l):       # vacío o número de página
        actual = None if not l.strip() else actual; continue
    m = re.match(r"^([A-Q])\s{3,}(\S.*)$", l)
    if m: sec = m.group(1); nuevo(secciones, sec, m.group(2)); continue
    m = re.match(r"^\s*DIVISION\s+(\d{2})\s*(.*)$", l)
    if m:
        if m.group(1) == "00":                       # renglón resumen del final del manual
            divisiones.setdefault("00", ""); actual = None; continue
        if m.group(1) == "01" and sec is None: sec = "A"
        nuevo(divisiones, m.group(1), m.group(2)); sec_de_div[m.group(1)] = sec; continue
    m = re.match(r"^\s*(\d{3})\s+(\d{4})\s+(\S.*)$", l)
    if m: nuevo(grupos, m.group(1), m.group(3)); clases[m.group(2)] = m.group(3).strip(); actual = (None, (m.group(1), m.group(2))); continue
    m = re.match(r"^\s+(\d{4})\s+(\S.*)$", l)
    if m: nuevo(clases, m.group(1), m.group(2)); continue
    m = re.match(r"^\s+(\d{3})\s+(\S.*)$", l)
    if m: nuevo(grupos, m.group(1), m.group(2)); continue
    if actual:                                                   # renglón de continuación
        if actual[0] is None:
            g, c = actual[1]; grupos[g] += " " + l.strip(); clases[c] += " " + l.strip()
        else: actual[0][actual[1]] += " " + l.strip()
sec_de_div["00"] = ""
sec_a = next(l for l in lineas if re.match(r"^A\s{3,}", l)); secciones.setdefault("A", re.sub(r"^A\s+", "", sec_a).strip())
for k in list(sec_de_div):
    if k != "00" and int(k) <= 2: sec_de_div[k] = "A"
def limpio(s): return re.sub(r"\s+", " ", s).strip()
def corta(s):
    s = limpio(s)
    m = re.match(r"^(.*?[^.\s]{3})\.(\s|$)", s)                   # primera oración (no corta en 'N.C.P.')
    t = (m.group(1) if m else s).split(" (")[0].strip()
    return t.rstrip(".")
filas = {}
def fila(cod, nivel, texto):
    d = cod[:2]; s = sec_de_div.get(d, "")
    filas[cod] = {"codigo": cod, "nivel": nivel, "denominacion": corta(texto), "descripcion": limpio(texto),
                  "division": d, "division_nombre": limpio(divisiones.get(d, "")).rstrip(".") or ("Actividades no bien especificadas" if d == "00" else ""),
                  "seccion": s, "seccion_nombre": limpio(secciones.get(s, "")).rstrip(".")}
for d, t in divisiones.items(): fila(d + "00", "división", t or grupos.get(d + "0", ""))
for g, t in grupos.items(): fila(g + "0", "grupo", t)
for c_, t in clases.items(): fila(c_, "clase", t)
with open(os.path.join(R, "datos", "ciiu3.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(next(iter(filas.values()))), lineterminator="\n"); w.writeheader()
    w.writerows(filas[k] for k in sorted(filas))
print("secciones %d, divisiones %d, grupos %d, clases %d -> datos/ciiu3.csv con %d códigos" % (len(secciones), len(divisiones), len(grupos), len(clases), len(filas)))
