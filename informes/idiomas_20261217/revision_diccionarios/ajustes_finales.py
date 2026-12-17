"""Pasada de coherencia ENTRE tramos, después de aplicar las correcciones de los nueve
revisores (cada uno vio un tercio). Decisiones tomadas leyendo sus informes y las 93 dudas:
 - los valores literales guardados en la base ('Hombres', 'Si', 'Afro o Negra') no se traducen;
 - las instituciones uruguayas quedan con su nombre (Centro Comunal Zonal, Suprema Corte de
   Justicia…), como en la documentación del sitio;
 - una sola sigla por idioma para «no clasificado bajo otros epígrafes»;
 - portugués: «Posição na ocupação» (término del IBGE); «casas de saúde» para sanatorios;
 - «Pae espiritual» sin glosa entre paréntesis (la regla es no agregar notas)."""
import json, re, sys
sys.path.insert(0, '/root/censo_a11y_candidato/datos'); import i18n_diccionarios as m
T = {l: m.cargar_comun(l) for l in m.IDIOMAS}
def clave(pref):
    k = [x for x in T['en'] if x.startswith(pref)]; assert len(k) == 1, (pref, len(k)); return k[0]
def poner(pref, en=None, fr=None, pt=None):
    k = clave(pref)
    for l, v in (('en', en), ('fr', fr), ('pt', pt)):
        if v is not None:
            d = m.defecto(k, v); assert d is None, (k, v, d); T[l][k] = v

poner("'Hombres' | 'Mujeres' (derivada",
      en="'Hombres' | 'Mujeres' (derived from PERPH02).", fr="'Hombres' | 'Mujeres' (dérivée de PERPH02).", pt="'Hombres' | 'Mujeres' (derivada de PERPH02).")
k = clave("'Si' | 'No' | NULL (derivada de PERER01_1)")
T['en'][k] = T['en'][k].replace("'Yes' | 'No' | NULL", "'Si' | 'No' | NULL"); T['fr'][k] = T['fr'][k].replace("'Oui' | 'Non' | NULL", "'Si' | 'No' | NULL"); T['pt'][k] = T['pt'][k].replace("'Sim' | 'Não' | NULL", "'Si' | 'No' | NULL")
k = clave("'Afro o Negra', 'Asiática o Amarilla'")
LIT = "'Afro o Negra', 'Asiática o Amarilla', 'Blanca', 'Indígena', 'Otra', 'Ninguna'"
T['en'][k] = T['en'][k].replace("'Afro or Black', 'Asian or Yellow', 'White', 'Indigenous', 'Other', 'None'", LIT).replace("'None' means", "'Ninguna' means")
T['fr'][k] = T['fr'][k].replace("'Afro ou Noire', 'Asiatique ou Jaune', 'Blanche', 'Autochtone', 'Autre', 'Aucune'", LIT).replace("'Aucune' signifie", "'Ninguna' signifie")
T['pt'][k] = T['pt'][k].replace("'Afro ou Negra', 'Asiática ou Amarela', 'Branca', 'Indígena', 'Outra', 'Nenhuma'", LIT).replace("'Nenhuma' significa", "'Ninguna' significa")
for l in m.IDIOMAS: assert LIT in T[l][k] and "'Ninguna' s" in T[l][k] or "'Ninguna' m" in T[l][k], l

poner("Ministro de Suprema Corte de Justicia",
      en="Justice of the Suprema Corte de Justicia, the Tribunal de lo Contencioso Administrativo or a Tribunal de Apelaciones")
poner("Miembros de Corte Electoral",
      en="Members of the Corte Electoral or of Juntas Electorales, or members of the Tribunal de Cuentas")
poner("Pae espiritual", en="Spiritual pae", fr="Pae spirituel")
poner("Hospitales, sanatorios y clínicas médicas", pt="Hospitais, casas de saúde e clínicas médicas")
poner("Categoría de la ocupación", pt="Posição na ocupação")
poner("Categoría en la ocupación", pt="Posição na ocupação")
poner("De las siguientes, ¿cuál es (era) su categoría en la ocupación", pt="Das seguintes, qual é (era) a sua posição na ocupação que indicou?")
n = 0
for k in T['fr']:                         # institución uruguaya: con su nombre, como en en y pt
    v = re.sub(r"[Cc]entres? communa(l|ux) (zonal|zonaux|de zone)", "Centro Comunal Zonal", T['fr'][k])
    if v != T['fr'][k]: T['fr'][k] = v; n += 1
print('fr CCZ', n)
n = 0
for k in T['pt']:                         # una sola sigla
    v = re.sub(r"n\.c\.b\.o\.e\.?|n\.c\.o\.e\.?|n\.c\.b\.e\.?|n\.c\.o\.p\.?(?!\w)", "n.c.o.p.", T['pt'][k])
    if v != T['pt'][k]: T['pt'][k] = v; n += 1
print('pt sigla', n)
for l, rx, s in (('en', r"n\.e\.c\.?(?!\w)", "n.e.c."), ('fr', r"n\.c\.a\.?(?!\w)", "n.c.a.")):
    n = 0
    for k in T[l]:
        v = re.sub(rx, s, T[l][k])
        if v != T[l][k]: T[l][k] = v; n += 1
    print(l, 'sigla', n)
for l in m.IDIOMAS:
    mal = [(k, v, m.defecto(k, v)) for k, v in T[l].items() if m.defecto(k, v)]
    assert not mal, mal[:3]
    m.guardar_comun(l, T[l]); m.publicar(l)
print('guardado y publicado')
