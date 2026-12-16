"""datos/cargar_paises_1996.py — Catálogo de países del Censo 1996, un país por código.

En 1996 el país de nacimiento, de residencia habitual y de residencia cinco años
antes es la unión de dos columnas: nacdepc || naclocc, habdepc || hablocc y
hac5depc || hac5loc (dos dígitos de continente + tres de país). El catálogo del INE
(cod_localidad_1996, filas con cod_continente) trae 21 códigos con más de un nombre
('BIRMANIA (HOY MYANMAR)' y 'MYANMAR (EX BIRMANIA)'; 'REINO UNIDO' con 'GALES',
'INGLATERRA'...), y unirlo tal cual multiplica personas.

Esta tabla deja UNA fila por código: `nombre` es la denominación principal y
`otros_nombres` guarda las demás, tal como las escribe el INE. No se tocan los
microdatos ni cod_localidad_1996. Es idempotente; hay que volver a correrlo si la
base se reconstruye.

Uso:  venv/bin/python datos/cargar_paises_1996.py [--dir DIRECTORIO_DE_LA_BASE]
"""
import argparse
import os

import duckdb

AQUI = os.path.dirname(os.path.abspath(__file__))

# Denominación principal cuando el código tiene más de una y ninguna dice "(EX ...)".
PRINCIPAL = {
    "40573": "PAISES BAJOS (HOLANDA)", "40275": "FRANCIA", "40628": "REINO UNIDO",
    "90450": "MADAGASCAR (RPCA. MALGACHE)", "80165": "COCOS (KEELING), ISLA",
    "31088": "BELICE (HONDURAS BRITANICAS)", "40375": "IRLANDA (EIRE)",
    "40155": "CANAL (ISLAS NORMANDAS)", "60897": "PALESTINA (ZONA NEUTRAL)",
    "30337": "GUYANA (GUAYANA BRITANICA)",
}
CONTINENTE = {"30": "América del Sur", "31": "Caribe y otras islas de América",
              "32": "América Central", "35": "América del Norte", "40": "Europa",
              "60": "Asia occidental", "70": "Asia", "80": "Oceanía", "90": "África",
              "99": "No declarado"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=AQUI)
    a = ap.parse_args()
    con = duckdb.connect(os.path.join(a.dir, "censo1996.duckdb"))
    grupos = {}
    for cod, nombre, cont in con.execute(
            "SELECT cod_loc, nombre, cod_continente FROM cod_localidad_1996 "
            "WHERE cod_continente <> '' ORDER BY cod_loc, nombre").fetchall():
        grupos.setdefault((cod, cont), []).append(nombre)
    filas = []
    for (cod, cont), nombres in sorted(grupos.items()):
        nombres = list(dict.fromkeys(nombres))
        if len(nombres) == 1:
            principal = nombres[0]
        elif cod in PRINCIPAL:
            principal = PRINCIPAL[cod]
        else:
            con_ex = [n for n in nombres if "(EX " in n]
            if len(con_ex) != 1:
                raise SystemExit("código %s con varios nombres y sin principal: %s" % (cod, nombres))
            principal = con_ex[0]
        if principal not in nombres:
            raise SystemExit("principal de %s no está en el catálogo: %s" % (cod, principal))
        otros = "; ".join(n for n in nombres if n != principal) or None
        filas.append((cod, principal, otros, cont, CONTINENTE[cont]))
    # Códigos de país que aparecen en los microdatos y NO están en el catálogo del INE
    # (31027: 142 personas en nacimiento). No se les inventa un nombre: se agregan con su
    # código y su continente, que sí se conoce, para que una distribución por país no
    # pierda personas. No se tocan los microdatos.
    catalogados = {f[0] for f in filas}
    sueltos = set()
    for dep, loc in (("nacdepc", "naclocc"), ("habdepc", "hablocc"), ("hac5depc", "hac5loc")):
        for (cod,) in con.execute(
                "SELECT DISTINCT %s || %s FROM personas_1996 WHERE %s >= '30' AND %s <> '99' "
                "AND %s IS NOT NULL" % (dep, loc, dep, dep, loc)).fetchall():
            if cod not in catalogados:
                sueltos.add(cod)
    for cod in sorted(sueltos):
        filas.append((cod, "PAÍS SIN CATALOGAR (CÓDIGO %s)" % cod, None, cod[:2],
                      CONTINENTE[cod[:2]]))
    print("códigos sin correspondencia en el catálogo, agregados:", sorted(sueltos))
    con.execute("CREATE OR REPLACE TABLE paises_1996 (codigo VARCHAR, nombre VARCHAR, "
                "otros_nombres VARCHAR, continente VARCHAR, continente_nombre VARCHAR)")
    con.executemany("INSERT INTO paises_1996 VALUES (?, ?, ?, ?, ?)", filas)
    n, d, m = con.execute("SELECT COUNT(*), COUNT(DISTINCT codigo), COUNT(DISTINCT nombre) "
                          "FROM paises_1996").fetchone()
    if not (n == d == m):
        raise SystemExit("paises_1996: códigos o nombres repetidos (%d, %d, %d)" % (n, d, m))
    print("paises_1996: %d países" % n)
    for dep, loc in (("nacdepc", "naclocc"), ("habdepc", "hablocc"), ("hac5depc", "hac5loc")):
        tot, ok = con.execute(
            "SELECT COUNT(*), COUNT(k.codigo) FROM personas_1996 p LEFT JOIN paises_1996 k "
            "ON p.%s || p.%s = k.codigo WHERE p.%s >= '30'" % (dep, loc, dep)).fetchone()
        print("   %s || %s: %d personas con código de 30 o más, %d con país en el catálogo"
              % (dep, loc, tot, ok))
    con.execute("CHECKPOINT")
    con.close()


if __name__ == "__main__":
    main()
