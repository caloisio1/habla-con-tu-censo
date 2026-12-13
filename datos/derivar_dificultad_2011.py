"""DIFICULTAD del Censo 2011: columna derivada que reproduce la variable DIFICULTAD del
Censo 2023 («Grado de dificultad») con las preguntas de 2011.

Regla de 2023 (Documento para uso de microdatos, noviembre 2026, sección 8.1): el MAYOR
grado de dificultad declarado en el conjunto de los dominios, en la población de 5 años
y más. Medido sobre la base 2023: coincide registro por registro con el máximo de las
respuestas válidas (1 a 4) de los seis dominios.

En 2011 los dominios son CUATRO y no seis: ver (PERDI01), oír (PERDI02), caminar o subir
escalones (PERDI04) y entender y/o aprender (PERDI05, que se preguntó desde los 6 años).
No se relevaron comunicación ni cuidado personal.

  0    = menor de 5 años
  1    = no tiene (ninguna dificultad y al menos una respuesta válida)
  2    = leve      (mayor grado declarado: «alguna dificultad»)
  3    = moderada  (mayor grado declarado: «mucha dificultad»)
  4    = severa    (mayor grado declarado: «no puede hacerlo»)
  5    = NR, no relevado (código 8 de las PERDI, sin ninguna respuesta válida)
  6    = IG, ignorado    (código 9 de las PERDI, sin ninguna respuesta válida)
  NULL = igual que DISC_TIENE de 2011: personas de viviendas particulares con moradores
         ausentes (no hay cuestionario) y los 53 registros con secreto estadístico.

Uso: python derivar_dificultad_2011.py RUTA.duckdb [--aplicar]
Sin --aplicar solo mide. Se detiene si la distribución no es la esperada.
"""
import sys

import duckdb

DOM = ["PERDI01", "PERDI02", "PERDI04", "PERDI05"]
_MAX = "GREATEST(%s)" % ", ".join(
    "CASE WHEN %s IN (1,2,3,4) THEN %s END" % (v, v) for v in DOM)
_IGNORADO = " OR ".join("%s = 9" % v for v in DOM)
EXPR = """CASE WHEN PERDI01 = 5555 THEN NULL
               WHEN TIPO_VIVIENDA = 1 AND VIVVO03 = 2 THEN NULL
               WHEN PERNA01 < 5 THEN 0
               WHEN %s IS NOT NULL THEN %s
               WHEN %s THEN 6
               ELSE 5 END""" % (_MAX, _MAX, _IGNORADO)
TOTAL = 3285877
ESPERADO = {0: 218561, 1: 2441454, 2: 363843, 3: 128361, 4: 23151, 5: 76002, 6: 231,
            None: 34274}


def main(ruta, aplicar):
    c = duckdb.connect(ruta, read_only=not aplicar)
    total = c.execute("SELECT count(*) FROM personas").fetchone()[0]
    dist = dict(c.execute("SELECT %s d, count(*) FROM personas GROUP BY 1" % EXPR).fetchall())
    print("total", total, "| distribución", dict(sorted(dist.items(), key=lambda x: (x[0] is None, x[0]))))
    assert total == TOTAL and sum(dist.values()) == TOTAL
    if ESPERADO is not None:
        assert dist == ESPERADO, "la distribución no es la esperada"
    if not aplicar:
        return
    cols = [r[0].upper() for r in c.execute("DESCRIBE personas").fetchall()]
    c.execute("BEGIN")
    if "DIFICULTAD" in cols:
        c.execute("ALTER TABLE personas DROP COLUMN DIFICULTAD")
    c.execute("ALTER TABLE personas ADD COLUMN DIFICULTAD BIGINT")
    c.execute("UPDATE personas SET DIFICULTAD = %s" % EXPR)
    post = dict(c.execute("SELECT DIFICULTAD, count(*) FROM personas GROUP BY 1").fetchall())
    assert post == dist, post
    c.execute("COMMIT")
    c.execute("CHECKPOINT")
    print("APLICADO:", post, "| columnas:", len(c.execute("DESCRIBE personas").fetchall()))


if __name__ == "__main__":
    main(sys.argv[1], "--aplicar" in sys.argv)
