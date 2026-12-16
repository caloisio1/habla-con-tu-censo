"""comun/nbi_personas.py — Personas y NBI en el Censo 1996: siempre hogares particulares.

Los indicadores de NBI (cant_nbi, vivnbi, hacinbi, agponbi, evacnbi, enernbi) son de
HOGARES PARTICULARES. Las 52.815 personas en hogares colectivos traen 0 en todos, y ese
0 no significa "sin carencias": contadas sin excluirlas, las personas "sin NBI" pasan de
2.497.840 a 2.550.655, que no es una cifra válida.

Cuando la pregunta cuenta PERSONAS por NBI, se le impone al generador excluir los
colectivos y se declara en la respuesta. Mismo patrón que comun/edad.py.
"""
import re

from comun.texto import normalizar

CENSOS = ("1996",)

_RX_NBI = re.compile(r"\bNBI\b|\bNECESIDAD(?:ES)? BASICAS?\b|\bCARENCIAS?\b|\bHACINA\w+")
_RX_PERSONAS = re.compile(r"\bPERSONAS?\b|\bGENTE\b|\bHABITANTES\b|\bPOBLACION\b|\bMUJERES\b|"
                          r"\bHOMBRES\b|\bVARONES\b|\bNINOS\b|\bNINAS\b|\bJOVENES\b|\bADULTOS\b")

DECLARACION = ("se cuentan personas en hogares particulares; quienes viven en hogares "
               "colectivos no tienen este dato")


def aplica(pregunta, censo="1996"):
    if not pregunta or censo not in CENSOS:
        return False
    t = normalizar(pregunta)
    return bool(_RX_NBI.search(t) and _RX_PERSONAS.search(t))


def instruccion(pregunta, censo="1996"):
    if not aplica(pregunta, censo):
        return ""
    return ("NBI Y PERSONAS: estas variables son de hogares particulares. Las personas en "
            "hogares colectivos traen 0 y ese 0 NO es 'sin carencias'. Al contar PERSONAS "
            "agregá SIEMPRE hogarviv <> '00', también en el denominador de un porcentaje y "
            "al contar a quienes no tienen carencias. Si la pregunta pide la DISTRIBUCIÓN "
            "completa (personas según la cantidad de NBI o según un indicador), incluí "
            "también la fila del ignorado (código '9') con su etiqueta 'IGNORADO': no la "
            "filtres. En conteos puntuales y en porcentajes el ignorado queda fuera.")


def declaraciones(pregunta, censo="1996"):
    return [DECLARACION] if aplica(pregunta, censo) else []
