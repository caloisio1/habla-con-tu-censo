"""comun/nacidos_exterior.py — Qué se cuenta cuando se pregunta por nacidos en el exterior.

El Censo 1996 fue un censo de HECHO: registró a todos los presentes, incluidas personas
de paso. Nacidos en el exterior en la base: 95.443. De ellos 92.378 tenían residencia
habitual en Uruguay (la cifra que publica el INE: 42.703 hombres y 49.675 mujeres) y
3.065 residían habitualmente en el exterior.

Criterio (16-dic-2026), tres lecturas y siempre se declara cuál se usó:
  · por defecto, RESIDENTES HABITUALES en Uruguay (92.378);
  · si piden a todas las personas censadas, incluidos los no residentes: TODAS (95.443);
  · si piden exclusivamente a los no residentes: NO RESIDENTES (3.065). El formulario
    registra la residencia habitual, no el motivo de la estancia: no se afirma que
    estuvieran «de paso».
Porcentajes: numerador y denominador con el MISMO criterio de residencia, y el denominador
es toda la población de ese universo (2,93 % entre residentes; el INE publica 2,9 % sobre
la población total). Solo si la pregunta pide excluir los lugares de nacimiento ignorados
se los saca del denominador (3,00 %).

Mismo patrón que comun/edad.py: se lee de la pregunta, se le impone al generador de SQL
y se DECLARA en la respuesta.
"""
import os
import re

from comun.texto import normalizar

CENSOS = ("1996",)
RESIDENTES, TODOS, NO_RESIDENTES = "residentes", "todos", "no_residentes"

_RX_EXTERIOR = re.compile(
    r"\bEXTRANJER\w+|\bINMIGRA\w+|"
    r"\b(?:ARGENTIN|BRASILE.|BRASILER|ITALIAN|CHILEN|PARAGUAY|PERUAN|POLAC|RUS|EUROPE)[AO]S?\b|"
    r"\b(?:ESPA.OL|ALEMAN|PORTUGUES|FRANCES|LIBANES)(?:A|AS|ES)?\b|"
    r"\b(?:NACI\w+|NACIMIENTO|ORIGEN)\b.*\b(?:EXTERIOR|PAIS|PAISES|CONTINENTES?)\b|"
    r"\bNACI\w+ FUERA\b|"
    r"\b(?:PAIS|PAISES|CONTINENTES?) (?:DE|DONDE) (?:NACIMIENTO|ORIGEN|NACI\w+)\b")
_RX_GENTILICIO = re.compile(
    r"\bEXTRANJER\w+|"
    r"\b(?:ARGENTIN|BRASILE.|BRASILER|ITALIAN|CHILEN|PARAGUAY|PERUAN|POLAC|RUS|EUROPE)[AO]S?\b|"
    r"\b(?:ESPA.OL|ALEMAN|PORTUGUES|FRANCES|LIBANES)(?:A|AS|ES)?\b")
_RX_NACER = re.compile(r"\bNACI\w+|\bNACIMIENTO\b|\bORIUND\w+")
_LUGARES = ("AMERICA", "EUROPA", "ASIA", "AFRICA", "OCEANIA", "CARIBE")
_RX_NO_RESIDENTES = re.compile(
    r"\bNO (?:ERAN |SON )?RESID\w+|\bDE PASO\b|\bVISITANTES?\b|\bTURISTAS?\b|"
    r"\b(?:RESID\w+|VIVIAN?|VIVE[N]?) (?:HABITUAL\w* )?(?:EN EL EXTERIOR|EN OTRO PAIS|"
    r"FUERA DE(?:L)? (?:PAIS|URUGUAY))\b|"
    r"\bRESIDENCIA HABITUAL (?:EN EL EXTERIOR|EN OTRO PAIS|FUERA)\b")
_RX_INCLUSIVO = re.compile(
    r"\bINCLU\w+|\bSIN IMPORTAR\b|\bCUALQUIERA SEA\b|\bTANTO\b|"
    r"\bRESIDENTES [YO] NO RESIDENTES\b|\bTODAS LAS PERSONAS CENSADAS\b")
_RX_CENSADOS = re.compile(r"\bCENSAD[AO]S?\b|\bPRESENTES\b|\bEMPADRONAD[AO]S?\b")
_RX_RESIDENTES = re.compile(
    r"\bRESID\w+ (?:HABITUAL\w* )?EN (?:EL )?(?:URUGUAY|PAIS)\b|\bRESIDENTES HABITUALES\b")
_RX_PORCENTAJE = re.compile(r"%|\bPORCENTAJE|\bPORCIENTO|\bPOR CIENTO|\bPROPORCION|\bPESO RELATIVO")
_RX_SIN_IGNORADOS = re.compile(
    r"\b(?:SIN|EXCLU\w+|DESCONTA\w+|SACA\w+) (?:\w+ ){0,9}?(?:IGNORAD\w+|NO DECLARAD\w+|"
    r"DESCONOCID\w+|SIN DATO)|\bNACIMIENTO (?:CONOCIDO|DECLARADO)\b|"
    r"\bSOBRE (?:\w+ ){0,4}?(?:CONOCIDO|DECLARADO)S?\b")


def _paises():
    """Nombres de país del esquema de 1996 (lista PAÍSES), normalizados; sin URUGUAY."""
    ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "esquema_llm_1996.txt")
    try:
        with open(ruta, encoding="utf-8") as fh:
            linea = next((l for l in fh if l.startswith("PAÍSES (")), "")
    except OSError:
        return ()
    cuerpo = linea.split(":", 1)[1] if ":" in linea else ""
    nombres = set()
    for trozo in cuerpo.split(";"):
        n = normalizar(re.sub(r"\(.*?\)", "", trozo).split(",")[0]).strip()
        if len(n) >= 4 and n != "URUGUAY":
            nombres.add(n)
    return tuple(sorted(nombres, key=len, reverse=True))


_PAISES = _paises()


def detectar(pregunta, censo="1996"):
    """RESIDENTES, TODOS, NO_RESIDENTES, o None si no trata de nacidos en el exterior."""
    if not pregunta or censo not in CENSOS:
        return None
    t = normalizar(pregunta)
    exterior = bool(_RX_EXTERIOR.search(t))
    if not exterior and _RX_NACER.search(t):
        exterior = any(re.search(r"\b%s\b" % re.escape(p), t) for p in _PAISES + _LUGARES)
    if not exterior:
        return None
    no_res = bool(_RX_NO_RESIDENTES.search(t))
    if no_res and not _RX_INCLUSIVO.search(t):
        return NO_RESIDENTES
    if no_res or _RX_INCLUSIVO.search(t) and _RX_CENSADOS.search(t):
        return TODOS
    if _RX_RESIDENTES.search(t):
        return RESIDENTES
    return TODOS if _RX_CENSADOS.search(t) else RESIDENTES


def pide_porcentaje(pregunta):
    return bool(_RX_PORCENTAJE.search(normalizar(pregunta or "")) or "%" in (pregunta or ""))


def excluye_ignorados(pregunta):
    return bool(_RX_SIN_IGNORADOS.search(normalizar(pregunta or "")))


# Origen conocido (criterio del 16-dic-2026): los 74 con nacioaqui = '1' y nacdepc = '99'
# nacieron en Uruguay; el único nacdepc = '00' queda indeterminado. Residentes: 3.077.017.
ORIGEN_CONOCIDO = "((nacdepc <> '99' AND nacdepc <> '00') OR nacioaqui = '1')"

_BASE = ("NACIDOS EN EL EXTERIOR: son nacdepc >= '30' AND nacdepc <> '99' (el '99' es lugar "
         "de nacimiento ignorado, no exterior). Por CONTINENTE usá nacdepc y no el catálogo "
         "de países (que deja fuera a quienes tienen un país sin catalogar): América = "
         "nacdepc IN ('30','31','32','35'); Europa = nacdepc = '40'. ")
_FILTRO = {
    RESIDENTES: ("El censo de 1996 registró también a personas con residencia habitual en "
                 "el exterior. Contá SOLO a quienes tienen residencia habitual en Uruguay: "
                 "agregá SIEMPRE habdepc < '30'. ", "habdepc < '30'"),
    TODOS: ("La pregunta pide a TODAS las personas censadas, residan donde residan: NO "
            "filtres por residencia habitual (habdepc). ", None),
    NO_RESIDENTES: ("La pregunta pide EXCLUSIVAMENTE a quienes tenían residencia habitual "
                    "en el exterior: agregá SIEMPRE habdepc >= '30'. El censo no registra "
                    "el motivo de la estancia. ", "habdepc >= '30'"),
}


def instruccion(pregunta, censo="1996"):
    modo = detectar(pregunta, censo)
    if modo is None:
        return ""
    texto, filtro = _FILTRO[modo]
    universo = ("las personas con %s" % filtro) if filtro else "todas las personas censadas"
    if excluye_ignorados(pregunta):
        denominador = ("En un PORCENTAJE el denominador son %s, y como la pregunta lo pide, "
                       "solo las de ORIGEN CONOCIDO: agregá al denominador exactamente "
                       "%s (quien «nació aquí», nacioaqui = '1', nació en Uruguay aunque "
                       "su departamento esté ignorado; el código '00' no acredita origen)."
                       % (universo, ORIGEN_CONOCIDO))
    else:
        denominador = ("En un PORCENTAJE el denominador son %s, TODAS: en este caso NO "
                       "excluyas nacdepc = '99' del denominador (así lo publica el INE; es "
                       "una excepción a la regla general de perdidos)." % universo)
    return (_BASE + texto + denominador + " Devolvé el porcentaje ya redondeado a DOS "
            "decimales: ROUND(..., 2).")


def para_el_redactor(pregunta, censo="1996"):
    """Con un decimal, 3,00 % y 3,02 % se leen igual: acá el porcentaje va con dos."""
    if detectar(pregunta, censo) is None or not pide_porcentaje(pregunta):
        return ""
    return ("\nEn esta respuesta escribí el porcentaje con DOS decimales, tal como viene en "
            "los datos (por ejemplo 2,93 %); es una excepción a la regla de un decimal.")


def declaraciones(pregunta, censo="1996"):
    modo = detectar(pregunta, censo)
    if modo is None:
        return []
    salida = [{
        RESIDENTES: "se cuentan personas con residencia habitual en Uruguay; no incluye a "
                    "quienes fueron censados en el país y residían habitualmente en el exterior",
        TODOS: "se cuentan todas las personas censadas, incluidas las que residían "
               "habitualmente en el exterior",
        NO_RESIDENTES: "se cuentan solo las personas censadas en el país que residían "
                       "habitualmente en el exterior; el censo registra la residencia "
                       "habitual, no el motivo de la estancia",
    }[modo]]
    if _RX_GENTILICIO.search(normalizar(pregunta)):
        salida.append("el censo registra el lugar de nacimiento, no la nacionalidad: se "
                      "cuentan las personas nacidas en ese lugar, cualquiera sea su "
                      "nacionalidad")
    if pide_porcentaje(pregunta):
        salida.append("el porcentaje se calcula solo sobre las personas con origen "
                      "conocido; no incluye en su base a quienes tienen lugar de "
                      "nacimiento ignorado" if excluye_ignorados(pregunta) else
                      "el porcentaje se calcula sobre toda la población de ese mismo "
                      "universo, incluidas las personas con lugar de nacimiento ignorado")
    return salida
