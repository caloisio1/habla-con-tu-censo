"""DISC_TIENE del Censo 2011: columna derivada de PERDI01, PERDI02, PERDI04 y PERDI05.

Criterio del cuadro publicado por el INE (Anuario Estadístico 2014, cuadro 2.1.8,
«Población con alguna discapacidad permanente»): tiene discapacidad quien declara al
menos «alguna dificultad» (códigos 2, 3 o 4) para ver, oír, caminar o subir escalones
(2 años y más) o entender y/o aprender (6 años y más).

  1    = tiene (al menos una dificultad permanente, de cualquier grado)
  0    = no tiene (ninguna dificultad y al menos una respuesta válida)
  9    = no relevado o ignorado. El INE lo CUENTA en el total de su cuadro.
  NULL = fuera del cuadro del INE: personas de viviendas particulares con moradores
         ausentes (no hay cuestionario) y los 53 registros con secreto estadístico.

Con esa codificación, DISC_TIENE = 1 sobre DISC_TIENE IS NOT NULL da el porcentaje
publicado: 517.770 / 3.251.603 = 15,92 % (INE: 517.771 / 3.251.654 = 15,9 %).
NO es el criterio de DISC_TIENE de 2023 («mucha dificultad» o «no puede», 6 dominios,
5 años y más): los dos porcentajes no son comparables.

Uso: python datos/derivar_disc_tiene_2011.py RUTA.duckdb [--aplicar]
Sin --aplicar solo mide. Se detiene si la distribución no es la esperada.
"""
import sys

import duckdb

DOM = ["PERDI01", "PERDI02", "PERDI04", "PERDI05"]
_ALGUNA = " OR ".join("%s IN (2,3,4)" % v for v in DOM)
_VALIDA = " OR ".join("%s IN (1,2,3,4)" % v for v in DOM)
EXPR = """CASE WHEN PERDI01 = 5555 THEN NULL
               WHEN TIPO_VIVIENDA = 1 AND VIVVO03 = 2 THEN NULL
               WHEN %s THEN 1
               WHEN %s THEN 0
               ELSE 9 END""" % (_ALGUNA, _VALIDA)
ESPERADO = {0: 2652023, 1: 517770, 9: 81810, None: 34274}
TOTAL = 3285877


def main(ruta, aplicar):
    c = duckdb.connect(ruta, read_only=not aplicar)
    total = c.execute("SELECT count(*) FROM personas").fetchone()[0]
    dist = dict(c.execute("SELECT %s d, count(*) FROM personas GROUP BY 1" % EXPR).fetchall())
    print("total", total, "| distribución", dist)
    assert total == TOTAL and dist == ESPERADO, "la distribución no es la esperada"
    # Nadie con moradores ausentes ni secreto estadístico tiene una respuesta válida.
    perdidas = c.execute("SELECT count(*) FROM personas WHERE (%s) IS NULL AND (%s)"
                         % (EXPR, _VALIDA)).fetchone()[0]
    assert perdidas == 0, "hay respuestas válidas que quedarían en NULL: %d" % perdidas
    print("prevalencia como el INE: %d / %d = %.2f %%"
          % (dist[1], total - dist[None], 100.0 * dist[1] / (total - dist[None])))
    if not aplicar:
        return
    cols = [r[0].upper() for r in c.execute("DESCRIBE personas").fetchall()]
    c.execute("BEGIN")
    if "DISC_TIENE" in cols:
        c.execute("ALTER TABLE personas DROP COLUMN DISC_TIENE")
    c.execute("ALTER TABLE personas ADD COLUMN DISC_TIENE BIGINT")
    c.execute("UPDATE personas SET DISC_TIENE = %s" % EXPR)
    post = dict(c.execute("SELECT DISC_TIENE, count(*) FROM personas GROUP BY 1").fetchall())
    assert post == ESPERADO, post
    c.execute("COMMIT")
    c.execute("CHECKPOINT")
    print("APLICADO:", post, "| columnas:", len(c.execute("DESCRIBE personas").fetchall()))


if __name__ == "__main__":
    main(sys.argv[1], "--aplicar" in sys.argv)
