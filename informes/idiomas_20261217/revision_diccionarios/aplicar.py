"""Arma la tabla común por idioma a partir de las tablas por censo y aplica las correcciones
de la revisión (correcciones_<idioma>_<n>.tsv). Cada corrección pasa el mismo control que una
traducción nueva (no vacía, mismos números); las que no pasan se listan y no se aplican."""
import json, re, sys, glob
sys.path.insert(0, '/root/censo_a11y_candidato/datos'); import i18n_diccionarios as m
ids = json.load(open('/root/revision_diccionarios/ids.json'))
resumen = {}
for l in m.IDIOMAS:
    tabla = {}
    for c in ('2023', '2011', '2004', '1996'):          # el mismo orden con que se armó la revisión
        for k, v in m.cargar(c, l).items(): tabla.setdefault(k, v)
    ap = rech = dudas = 0; rechazadas = []
    for f in sorted(glob.glob('/root/revision_diccionarios/correcciones_%s_*.tsv' % l)):
        for n, linea in enumerate(open(f, encoding='utf-8'), 1):
            linea = linea.rstrip('\n')
            if not linea.strip(): continue
            p = linea.split('\t')
            if len(p) < 2 or not p[0].strip().isdigit(): rechazadas.append((f[-9:], n, 'formato', linea[:80])); rech += 1; continue
            es = ids[int(p[0])]; nueva = p[1].strip(); motivo = p[2] if len(p) > 2 else ''
            d = m.defecto(es, nueva)
            if d: rechazadas.append((f[-9:], p[0], d, es[:50] + ' → ' + nueva[:50])); rech += 1; continue
            if motivo.startswith('DUDA'): dudas += 1
            if tabla.get(es) != nueva: tabla[es] = nueva; ap += 1
    if l == 'fr':
        # tipografía uniforme: apóstrofo tipográfico
        tabla = {k: re.sub(r"(?<=\w)'(?=\w)", "\u2019", v) for k, v in tabla.items()}
    m.guardar_comun(l, tabla); m.publicar(l)
    falt = m.faltantes(l)
    print(l, 'tabla común', len(tabla), '| correcciones aplicadas', ap, '| dudas', dudas, '| rechazadas', rech, '| faltan', len(falt))
    for r in rechazadas[:15]: print('    rechazada', r)
