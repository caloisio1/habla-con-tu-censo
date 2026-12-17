"""datos/equivalencia_ciiu4.py — Sección de la CIIU Rev. 4 para cada rama del Censo 1996.

El Censo 1996 codificó la rama de actividad con la CIIU Rev. 3 adaptada a Uruguay
(personas_1996.ciur3, tabla ciiu3). Para poder hablar de sectores con la clasificación
vigente, a cada código de la Rev. 3 se le agrega la SECCIÓN de la CIIU Rev. 4 a la que va.

Fuentes (las dos del INE):
  · datos/fuentes/ciiu4_correspondencia_ine.txt = pdftotext -layout de la "Tabla de
    correspondencia CIIU Rev.4 adaptada a Uruguay con CIIU Rev.3" (sha256 del PDF
    ab98e90b…). Cada renglón da una clase de la
    Rev. 4 y UN código de la Rev. 3; acá se lee al revés.
  · Los nombres de las 21 secciones son los de "CIIU Rev. 4. Estructura y notas
    explicativas a cinco dígitos. Uruguay" (/root/Boleta96, sha256 bcf81cd8…).

Criterio (decisión de Carlos Aloisio, 17-dic-2026): SOLO a nivel de sección, y sin repartir.
  · única               todas las clases de la Rev. 4 que corresponden al código están en
                        una misma sección: se asigna esa sección.
  · varias              caen en más de una sección: NO se reparte. ciiu4_seccion queda NULL y
                        el nombre dice «Sin sección única en la CIIU Rev. 4»; las secciones
                        posibles quedan en ciiu4_metodo.
  · sin correspondencia el código no figura en la tabla del INE.
  · no especificada     ciur3 = '0000'.
Los códigos que el censo dejó a nivel de grupo (xxx0) o de división (xx00) y que no figuran
como tales en la tabla se resuelven con todas las clases de la Rev. 3 que empiezan igual.

Agrega tres columnas a datos/ciiu3.csv: ciiu4_seccion, ciiu4_seccion_nombre, ciiu4_metodo.
Es idempotente. Después hay que correr datos/cargar_ramas.py.
Uso: python3 datos/equivalencia_ciiu4.py
"""
import collections
import csv
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(AQUI, "ciiu3.csv")
FUENTE = os.path.join(AQUI, "fuentes", "ciiu4_correspondencia_ine.txt")
NUEVAS = ["ciiu4_seccion", "ciiu4_seccion_nombre", "ciiu4_metodo"]

# Divisiones de cada sección (estructura de la CIIU Rev. 4).
RANGOS = [("A", 1, 3), ("B", 5, 9), ("C", 10, 33), ("D", 35, 35), ("E", 36, 39), ("F", 41, 43),
          ("G", 45, 47), ("H", 49, 53), ("I", 55, 56), ("J", 58, 63), ("K", 64, 66),
          ("L", 68, 68), ("M", 69, 75), ("N", 77, 82), ("O", 84, 84), ("P", 85, 85),
          ("Q", 86, 88), ("R", 90, 93), ("S", 94, 96), ("T", 97, 98), ("U", 99, 99)]
# Nombres tal como figuran en las notas explicativas (sin el punto final).
SECCIONES = {
    "A": "Producción agropecuaria, forestación y pesca",
    "B": "Explotación de minas y canteras",
    "C": "Industrias Manufactureras",
    "D": "Suministro de electricidad, gas, vapor y aire acondicionado",
    "E": "Suministro de agua; alcantarillado, gestión de desechos y actividades de saneamiento",
    "F": "Construcción",
    "G": "Comercio al por mayor y al por menor; reparación de los vehículos de motor y de las motocicletas",
    "H": "Transporte y almacenamiento",
    "I": "Alojamiento y servicios de comida",
    "J": "Informática y comunicación",
    "K": "Actividades financieras y de seguros",
    "L": "Actividades inmobiliarias",
    "M": "Actividades profesionales, científicas y técnicas",
    "N": "Actividades administrativas y servicios de apoyo",
    "O": "Administración pública y defensa; planes de seguridad social de afiliación obligatoria",
    "P": "Enseñanza",
    "Q": "Servicios sociales y relacionados con la Salud humana",
    "R": "Artes, entretenimiento y recreación",
    "S": "Otras actividades de servicio",
    "T": ("Actividades de los hogares en calidad de empleadores, actividades indiferenciadas "
          "de producción de bienes y servicios de los hogares para uso propio"),
    "U": "Actividades de organizaciones y órganos extraterritoriales",
}
VARIAS = "Sin sección única en la CIIU Rev. 4"
SIN = "Sin correspondencia en la CIIU Rev. 4"
NO_ESP = "Actividades no bien especificadas"


def seccion(clase4):
    d = int(clase4[:2])
    return next(s for s, a, b in RANGOS if a <= d <= b)


def leer_tabla():
    de3 = collections.defaultdict(set)
    for l in open(FUENTE, encoding="utf-8"):
        m = re.match(r"^\s*(\d{4}),(\d)\s+(\S.*?)\s{2,}(\d{1,4})\s*$", l)
        if m:
            de3[m.group(4).zfill(4)].add(m.group(1))
    de3.pop("0000", None)           # en la tabla, 0000 = la clase de la Rev. 4 no tiene equivalente
    return de3


def destinos(codigo, de3):
    if codigo in de3:
        return de3[codigo]
    pref = codigo[:2] if codigo.endswith("00") else codigo[:3] if codigo.endswith("0") else None
    if pref:
        return set().union(*[v for k, v in de3.items() if k.startswith(pref)] or [set()])
    return set()


def asignar(codigo, de3):
    if codigo == "0000":
        return "", NO_ESP, "no especificada"
    secs = sorted({seccion(c) for c in destinos(codigo, de3)})
    if not secs:
        return "", SIN, "sin correspondencia"
    if len(secs) == 1:
        return secs[0], SECCIONES[secs[0]], "única"
    return "", VARIAS, "varias: " + ", ".join(secs)


def main():
    de3 = leer_tabla()
    with open(CSV, encoding="utf-8", newline="") as fh:
        lector = csv.DictReader(fh)
        campos = [c for c in lector.fieldnames if c not in NUEVAS]
        filas = list(lector)
    cuenta = collections.Counter()
    for f in filas:
        f["ciiu4_seccion"], f["ciiu4_seccion_nombre"], f["ciiu4_metodo"] = asignar(f["codigo"], de3)
        cuenta[f["ciiu4_metodo"].split(":")[0]] += 1
    with open(CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos + NUEVAS, lineterminator="\n")
        w.writeheader()
        w.writerows([{k: f[k] for k in campos + NUEVAS} for f in filas])
    print("ciiu3.csv: %d códigos | %s" % (len(filas), dict(cuenta)))


if __name__ == "__main__":
    main()
