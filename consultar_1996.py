"""consultar_1996.py — Motor de consultas del Censo 1996 (INE Uruguay).

Interfaz `preguntar(texto)`, la misma que consultar_2023, para que el servicio
unificado despache según el selector de censo. La lógica vive en
motor_historico.py, compartida con 2004.
"""
import json
import sys

from motor_historico import Motor
from sql_guard_historicos import GUARD_1996

REGLAS = """Reglas propias del Censo 1996:
- PERSONAS: COUNT(*) sobre personas_1996. Es censo completo, sin ponderador: NO hay
  columna W ni nada que sumar; el conteo ES la cifra publicada.
- HOGARES: COUNT(DISTINCT hogar_key) sobre personas_1996. NUNCA rearmes la clave desde
  dpto/secc/segm/loc/vivienda/hogarviv: usá hogar_key, ya materializada.
- VIVIENDAS: COUNT(*) sobre viviendas_1996. Para viviendas ocupadas, WHERE condocup='1'.
- PROHIBIDO unir personas_1996 con viviendas_1996. Las variables de vivienda y de hogar
  (tipviv, tenencia, higienico, calefaccio, los artefactos, NBI) ya están copiadas dentro
  de personas_1996: usalas de ahí.
- Las variables de la sección C de vivienda están informadas SOLO en viviendas particulares
  ocupadas con moradores presentes: al calcular porcentajes, el denominador son esas.
- edad=99 es el TOPE ('99 y más'), no un perdido: no lo excluyas de los conteos de edad.
- aestudio son años de estudio y su código 99 es NS/NC: excluilo SIEMPRE de promedios.
- TIPO DE HOGAR (tipohogar): está informado SOLO en la fila del jefe o jefa de cada hogar
  particular (parentesco='01'); en las demás filas es NULL. Por eso COUNT(*) agrupado por
  tipohogar cuenta HOGARES, no personas: decilo así. Nuclear = tipohogar IN ('2','3','4');
  extendido = IN ('5','6','7','8'); unipersonal = '1'; compuesto = '9'. Usá tipohogar
  (criterio de 1996) salvo que la pregunta pida el criterio de 1985 (tipo85); con tipo85 los
  hogares con servicio doméstico pasan a compuesto, por eso sus cifras difieren.
- CARENCIAS / NBI (totnbi; el INE dice "con carencias" y "sin carencias", sin calificarlas:
  no escribas "críticas"): vale SOLO en la fila del jefe o jefa. Usala SIEMPRE con
  parentesco = '01' y contá HOGARES (0 = sin carencias, 1 = con carencias, 9 = ignorado,
  que se excluye). Sin ese filtro el resultado es FALSO: las filas que no son del jefe
  traen 0 aunque el hogar tenga carencias. Para contar PERSONAS que viven en hogares con
  carencias NO uses totnbi: usá cant_nbi BETWEEN 1 AND 5 (cant_nbi sí está en todas las
  filas del hogar; 0 = ninguna; 9 = ignorado, se excluye; nunca cant_nbi > 0, que mete el 9).
- Los CINCO indicadores NBI (vivnbi vivienda, hacinbi hacinamiento, agponbi agua potable,
  evacnbi evacuación, enernbi energía eléctrica; 0 = sin carencias, 1 = con carencias) y
  cant_nbi se repiten en TODAS las filas del hogar: para PERSONAS contá filas (p. ej.
  hacinbi = '1'); para HOGARES agregá parentesco = '01'. En vivnbi y agponbi el 9 es
  ignorado y se excluye. Son de HOGARES PARTICULARES: las personas en hogares colectivos
  traen 0 en los cinco indicadores y en cant_nbi, y ese 0 NO significa "sin carencias".
  Al contar PERSONAS por cualquiera de estas variables agregá SIEMPRE hogarviv <> '00',
  en conteos, distribuciones y porcentajes (también al contar los "sin carencias" o
  "sin NBI": cant_nbi = '0' AND hogarviv <> '00'), y decí que son personas en hogares
  particulares. Al contar hogares con parentesco = '01' ya quedan fuera.
- CONDICIÓN DE ACTIVIDAD (tipoacti, personas de 12 años o más): 1 ocupado; 2 desocupado
  propiamente dicho; 3 busca trabajo por primera vez; 4 estudiante; 5 estudiante que también
  es jubilado o pensionista (sin casos); 6 jubilado o pensionista; 7 otro; 8 inactivo sin
  dato; 9 sin dato de actividad. Población económicamente ACTIVA = tipoacti IN ('1','2','3');
  ocupados = '1'; desocupados = IN ('2','3'); INACTIVOS = IN ('4','5','6','7','8') (el 8 es
  inactivo, aunque no se sepa de qué tipo). El 9 NO es activo NI inactivo: queda fuera de
  los dos grupos y de los denominadores de tasas y porcentajes. Pero al LISTAR la
  distribución (personas según condición de actividad) NO lo filtres: el 9 va como fila
  propia, 'SIN DATO DE ACTIVIDAD', para que la tabla sume el total de 12 años o más. El 7 NO es "tareas del
  hogar": llamalo "otro". Para contar jubilados o pensionistas en general usá jubopen = '1'
  (pregunta 4), no tipoacti = '6', que son solo los jubilados o pensionistas inactivos.
  JUBILADOS O PENSIONISTAS QUE ESTUDIAN: cruzá jubopen = '1' con finalizo IN ('1','2','5').
  NUNCA uses tipoacti = '5' para eso: no tiene casos (los que estudian están en el 6 y en
  los demás códigos) y daría cero, que es falso.
- ASISTENCIA (finalizo, pregunta 13: situación en el nivel declarado en `nivel`; universo:
  personas de 3 años o más que asistieron alguna vez). ASISTEN actualmente: finalizo IN
  ('1','2','5'); el 5 asiste sin que se sepa si es público o privado y SIEMPRE cuenta como
  asistente. NO asisten: finalizo IN ('3','4','6'); el 6 no asiste sin que se sepa si
  abandonó o finalizó. Público = '1' y privado = '2': al separar por tipo de
  establecimiento el 5 va aparte ("sin especificar"), nunca repartido ni omitido. Abandonó =
  '3' y finalizó = '4', con el 6 aparte. El 9 es perdido. Quien nunca asistió (nivel='1')
  tiene finalizo NULL. NO agregues condiciones sobre `nivel` (nada de nivel <> '9' ni
  nivel IS NOT NULL) al contar por finalizo, salvo que la pregunta nombre un nivel concreto:
  quien tiene el nivel ignorado igual asiste, abandonó o finalizó, y la cifra lo incluye.
- TERMINAR UN NIVEL (primaria, ciclo básico, secundaria…): `nivel` es el nivel MÁS ALTO al
  que asistió la persona y `finalizo` habla SOLO de ese nivel. Quien asistió a un nivel
  posterior ya terminó el anterior, así que "terminaron X" NO es nivel = X AND finalizo =
  '4' (eso son los que tienen X como nivel más alto y lo finalizaron). Cuando la pregunta
  trate de esto vas a recibir una instrucción "NIVEL TERMINADO" con la condición exacta:
  seguila. Los códigos de `nivel` NO son una escala: universidad ('6'), formación docente
  ('7') y carrera militar o policial ('8') son trayectorias paralelas y '9' es ignorado.
  NUNCA compares nivel con >, >=, < ni BETWEEN: usá listas IN explícitas. Quien tiene
  finalizo '6' o '9', o nivel '9', es INDETERMINADO: no lo cuentes como "no terminó".
- Para narrar con nombres de departamento o localidad, unir al nomenclátor:
    JOIN cod_departamentos d ON personas_1996.dpto = d.dpto            (d.nombre)
    JOIN cod_localidades_1963_2023 c ON c.dpto = personas_1996.dpto AND c.cod_1996 = personas_1996.loc  (c.nom_1996)
  Los nombres del nomenclátor están en MAYÚSCULAS y SIN tildes.
- Para narrar ocupaciones (ciuo88), unir cnuo96(codigo, descripcion, gran_grupo, ...): ver (h).
- Para la rama de actividad (ciur3), unir ciiu3(codigo, denominacion, ciiu4_seccion, ciiu4_seccion_nombre, ...): ver (k).
  cota70 solo si la pregunta nombra la COTA-70: unir cota70(codigo, descripcion).
- Para narrar estudios cursados (carrerc, tecnsc), unir cned95(codigo, descripcion): ver (i)."""

_motor = Motor(
    censo="1996",
    db_env="CENSO1996_DB",
    db_default="censo1996.db",
    esquema="esquema_llm_1996.txt",
    guard=GUARD_1996,
    reglas=REGLAS,
    fuente="Censo 1996, INE Uruguay",
)


def preguntar(texto, verbose=False, avisar=None):
    return _motor.preguntar(texto, avisar=avisar)


if __name__ == "__main__":
    pregunta = " ".join(sys.argv[1:]) or "¿Cuántas personas había en Uruguay en 1996?"
    res = preguntar(pregunta)
    print("PREGUNTA :", pregunta)
    print("SQL      :", res.get("sql"))
    print("VEREDICTO:", res.get("veredicto"))
    print("SUPRIMIDAS:", res.get("celdas_suprimidas", 0))
    if res.get("datos") is not None:
        print("DATOS    :", json.dumps(res["datos"][:12], ensure_ascii=False, default=str))
    print("RESPUESTA:", res.get("respuesta"))
