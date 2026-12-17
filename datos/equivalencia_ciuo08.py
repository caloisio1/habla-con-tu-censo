"""datos/equivalencia_ciuo08.py — Pasa cada ocupación de la CNUO-95 (Censo 1996) a la CIUO-08.

Agrega a datos/cnuo95.csv diez columnas, que datos/cargar_ocupaciones.py lleva a la
tabla cnuo96:

  ciuo08_gran_grupo, ciuo08_gran_grupo_nombre                    (1 dígito)
  ciuo08_subgrupo_principal, ciuo08_subgrupo_principal_nombre    (2 dígitos)
  ciuo08_subgrupo, ciuo08_subgrupo_nombre                        (3 dígitos)
  ciuo08_grupo_primario, ciuo08_grupo_primario_nombre            (4 dígitos)
  ciuo08_metodo      criterio con que se eligió el subgrupo (ver abajo)
  ciuo08_metodo_grupo_primario   criterio con que se eligió el grupo primario dentro
                     del subgrupo (los de abajo, más "Único en subgrupo" y "Cruce del
                     listado")

FUENTE: datos/equivalencia_cnuo95_ciuo08.csv, que es la hoja CNUO_5 del libro
"Uruguay_Equivalencias_CNUO95_COTA70_CIUO08.xlsx" (sha256 634040aa…ea638e), copiada sin
cambios: una fila por ocupación de 5 cifras, con un destino único en cada nivel. El
informe metodológico que la acompaña explica la construcción: listado nacional de
denominaciones de ocupaciones del INE + la ECH 2011, donde el INE codificó el mismo
trabajo con las dos clasificaciones. NO es una equivalencia oficial del INE.

Criterios (columna ciuo08_metodo, tal como vienen en el libro):
  Listado único      todas las denominaciones del grupo llevan al mismo subgrupo
  Texto coincidente  la denominación figura en el listado con un único subgrupo
  Moda compatible    entre las opciones del listado, la de mayor peso en la ECH 2011
  Por función        decidido por la tarea que describe la ocupación
  Imputación         decidido por la tarea, con un supuesto declarado en el libro

Quedan sin equivalencia (columnas vacías) los códigos que el libro no trae: el gran
grupo X de la CNUO-95, el código 12371 y los que la base usa y el manual no tiene.

Los nombres de los diez grandes grupos son los del Censo 2023 (PERAL06) y se controla
que el libro traiga los mismos. No se usa la hoja COTA_70 del libro: el censo tiene el
código de 5 cifras para todas las personas con ocupación.

Reemplaza al método anterior (parecido de denominaciones), que queda archivado en
informes/ocupacion_ciuo08_20261215/equivalencia_ciuo08_metodo_anterior.py.

Uso:  python3 datos/equivalencia_ciuo08.py
"""
import collections
import csv
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
FUENTE = os.path.join(AQUI, "equivalencia_cnuo95_ciuo08.csv")
CSV = os.path.join(AQUI, "cnuo95.csv")
COLUMNAS = ["ciuo08_gran_grupo", "ciuo08_gran_grupo_nombre", "ciuo08_metodo",
            "ciuo08_subgrupo_principal", "ciuo08_subgrupo_principal_nombre",
            "ciuo08_subgrupo", "ciuo08_subgrupo_nombre",
            "ciuo08_grupo_primario", "ciuo08_grupo_primario_nombre",
            "ciuo08_metodo_grupo_primario"]
# Columnas de versiones anteriores del script, que se quitan si están.
_VIEJAS = ["ciuo08_metodo_subgrupo"]
CRITERIOS = ("Listado único", "Texto coincidente", "Moda compatible", "Por función", "Imputación")
CRITERIOS_4 = CRITERIOS + ("Único en subgrupo", "Cruce del listado")

# Los diez grandes grupos de la CIUO-08 con las denominaciones del Censo 2023 (PERAL06).
GRANDES_GRUPOS = {
    "0": "Ocupaciones militares",
    "1": "Directores y gerentes",
    "2": "Profesionales científicos e intelectuales",
    "3": "Técnicos y profesionales de nivel medio",
    "4": "Personal de apoyo administrativo",
    "5": "Trabajadores de los servicios y vendedores de comercios y mercados",
    "6": "Agricultores y trabajadores calificados agropecuarios, forestales y pesqueros",
    "7": "Oficiales, operarios y artesanos de artes mecánicas y de otros oficios",
    "8": "Operadores de instalaciones y máquinas y ensambladores",
    "9": "Ocupaciones elementales",
}


def propuesta():
    """{código CNUO-95 de 5 cifras: fila del libro}, con los controles de coherencia."""
    with open(FUENTE, encoding="utf-8", newline="") as fh:
        filas = list(csv.DictReader(fh))
    por = {r["codigo"]: r for r in filas}
    if len(por) != len(filas):
        raise SystemExit("equivalencia: códigos de origen repetidos")
    for r in filas:
        g, sp, sg = r["ciuo08_1"], r["ciuo08_2"], r["ciuo08_3"]
        if not (len(sg) == 3 and sg.startswith(sp) and len(sp) == 2 and sp.startswith(g)):
            raise SystemExit("%s: niveles incoherentes (%s, %s, %s)" % (r["codigo"], g, sp, sg))
        if GRANDES_GRUPOS.get(g) != r["ciuo08_1_nombre"]:
            raise SystemExit("%s: el gran grupo %s no se llama como en el Censo 2023" % (r["codigo"], g))
        gp = r["ciuo08_4"]
        if not (len(gp) == 4 and gp.startswith(sg) and r["ciuo08_4_nombre"]
                and r["criterio_4"] in CRITERIOS_4):
            raise SystemExit("%s: grupo primario incoherente o sin nombre (%s)" % (r["codigo"], gp))
        if r["criterio_3"] not in CRITERIOS or not r["ciuo08_2_nombre"] or not r["ciuo08_3_nombre"]:
            raise SystemExit("%s: criterio desconocido o nivel sin nombre" % r["codigo"])
    return por


def main():
    prop = propuesta()
    with open(CSV, encoding="utf-8", newline="") as fh:
        lector = csv.DictReader(fh)
        campos = [c for c in lector.fieldnames if c not in COLUMNAS + _VIEJAS]
        filas = list(lector)
    cuenta = collections.Counter()
    for r in filas:
        for c in _VIEJAS:
            r.pop(c, None)
        p = prop.get(r["codigo"])
        if p:
            r.update(ciuo08_gran_grupo=p["ciuo08_1"], ciuo08_gran_grupo_nombre=p["ciuo08_1_nombre"],
                     ciuo08_metodo=p["criterio_3"], ciuo08_subgrupo_principal=p["ciuo08_2"],
                     ciuo08_subgrupo_principal_nombre=p["ciuo08_2_nombre"],
                     ciuo08_subgrupo=p["ciuo08_3"], ciuo08_subgrupo_nombre=p["ciuo08_3_nombre"],
                     ciuo08_grupo_primario=p["ciuo08_4"],
                     ciuo08_grupo_primario_nombre=p["ciuo08_4_nombre"],
                     ciuo08_metodo_grupo_primario=p["criterio_4"])
        else:
            r.update({c: "" for c in COLUMNAS})
        cuenta[r["ciuo08_metodo"] or "sin equivalencia"] += 1
    fuera = sorted(set(prop) - {r["codigo"] for r in filas})
    with open(CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos + COLUMNAS, lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    print("datos/cnuo95.csv: %d códigos; por criterio: %s; claves del libro que el catálogo "
          "no tiene: %s" % (len(filas), dict(sorted(cuenta.items())), fuera or "ninguna"))


if __name__ == "__main__":
    main()
