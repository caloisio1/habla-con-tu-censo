"""
aplicar_codigos_2011.py — Aplica a datos/diccionario.json las denominaciones y los
códigos revisados del Censo 2011 (datos/codigos_2011.json).

Por qué existe: datos/diccionario.json sale del .sav del INE (generar_diccionario.py),
y ese archivo no declara varios códigos que la base sí trae (0 = no corresponde,
8 = no relevado, 5555 = secreto estadístico, los 88 de las variables de cantidad) y
trae alguna codificación que la base desmiente (PERMI06). La tabla revisada se cotejó
código por código contra la base; el cotejo está en informes/codigos_2011_20261214.

Después de regenerar el diccionario desde el .sav hay que volver a correr esto y
luego datos/generar_diccionarios.py (ficha pública).

Uso:  python datos/aplicar_codigos_2011.py            (muestra qué cambiaría)
      python datos/aplicar_codigos_2011.py --aplicar
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).parent
DICC = AQUI / "diccionario.json"
CODIGOS = AQUI / "codigos_2011.json"


def main():
    dicc = json.loads(DICC.read_text(encoding="utf-8"))
    nuevos = json.loads(CODIGOS.read_text(encoding="utf-8"))["variables"]
    nombres = [v["nombre"] for v in dicc["variables"]]
    if set(nombres) != set(nuevos):
        sys.exit("Las variables no coinciden: %s / %s"
                 % (sorted(set(nombres) - set(nuevos)), sorted(set(nuevos) - set(nombres))))
    den = cod = 0
    for v in dicc["variables"]:
        n = nuevos[v["nombre"]]
        if (v.get("etiqueta") or "") != n["etiqueta"]:
            den += 1
        if (v.get("value_labels") or {}) != n["value_labels"]:
            cod += 1
        v["etiqueta"] = n["etiqueta"]
        v["value_labels"] = dict(n["value_labels"])
    print("%d variables: %d denominaciones y %d tablas de códigos distintas"
          % (len(nombres), den, cod))
    if "--aplicar" in sys.argv:
        DICC.write_text(json.dumps(dicc, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Escrito %s" % DICC)
    else:
        print("Ensayo: no se escribió nada (usar --aplicar).")


if __name__ == "__main__":
    main()
