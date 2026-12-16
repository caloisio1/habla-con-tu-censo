"""Diccionario del Censo 2004, Fase 1 (datos/cargar_codigos_2004.py). No toca ninguna base."""
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "datos"))

import cargar_codigos_2004 as c   # noqa: E402

FUENTE = json.load(open(c.FUENTE, encoding="utf-8"))


def test_el_libro_trae_las_36_variables_y_los_38_recuentos():
    assert len(FUENTE["variables"]) == 36
    assert len(FUENTE["valores_especiales"]) == 38


def test_perdido_es_lo_que_el_libro_nunca_trata_como_valido():
    p = c.perdidos(FUENTE)
    assert ("tipviv_p", "9") in p and ("tipviv_p", "0") in p and ("sexo", "0") in p
    assert ("tipohogar", "En blanco") in p and ("secpol", "0") in p
    # el mismo código es un valor válido en otro universo: no se marca
    assert ("edad", "0") not in p and ("nhogarp", "0") not in p and ("hog_homb", "0") not in p
    # el 9 de vivienda colectiva es una categoría (cuartel), y el 88 el hogar colectivo
    assert ("tipviv_c", "9") not in p and ("nhogar", "88") not in p
    assert len(p) == 16


def test_intervalos():
    assert c._rangos("01 a 25, 27 y 37") == ([(1, 25)], {27, 37})
    assert c._rangos("1 a 1.279.741") == ([(1, 1279741)], set())


def test_las_filas_conservan_el_orden_y_la_etiqueta_del_libro():
    filas = [f for f in c.filas_del_diccionario(FUENTE) if f[0] == "tipviv_p"]
    assert [(f[1], f[2], f[4]) for f in filas] == [
        ("1", "Casa", 0), ("2", "Apartamento", 0),
        ("3", "En un local no destinado a vivienda", 0),
        ("4", "Otro tipo de vivienda particular", 0),
        ("0", "No corresponde en viviendas colectivas", 1),
        ("9", "Posible dato perdido. Código sin etiqueta en el diccionario", 1)]
