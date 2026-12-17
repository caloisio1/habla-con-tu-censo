"""Arma app/static/segmentos_2011.geojson (WGS84) desde ine_seg_11 (INE, mapas vectoriales
2011, UTM 21S): un polígono por segmento censal, con la clave 'codseg' = codsec*1000 + segmento
(codsec = departamento*100 + sección), que es como el motor arma la clave del mapa.

Mismo método que construir_localidades_2011.py (inversa de UTM por series de Krüger, sin
pyproj; verificada allí contra la capa de la IDE). La simplificación la hace mapshaper.

Uso, desde la raíz:  python3 -I datos/construir_segmentos_2011.py
"""
import json, math, os, struct, subprocess, sys

A, F = 6378137.0, 1 / 298.257223563
K0, LON0, FE, FN = 0.9996, math.radians(-57.0), 500000.0, 10000000.0
N = F / (2 - F)
RA = A / (1 + N) * (1 + N**2 / 4 + N**4 / 64)
B1, B2, B3 = N / 2 - 2 * N**2 / 3 + 37 * N**3 / 96, N**2 / 48 + N**3 / 15, 17 * N**3 / 480
D1, D2, D3 = 2 * N - 2 * N**2 / 3 - 2 * N**3, 7 * N**2 / 3 - 8 * N**3 / 5, 56 * N**3 / 15


def utm21s(x, y):
    xi, eta = (y - FN) / (K0 * RA), (x - FE) / (K0 * RA)
    xi2 = xi - sum(b * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, b in ((1, B1), (2, B2), (3, B3)))
    eta2 = eta - sum(b * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, b in ((1, B1), (2, B2), (3, B3)))
    chi = math.asin(math.sin(xi2) / math.cosh(eta2))
    lat = chi + sum(d * math.sin(2 * j * chi) for j, d in ((1, D1), (2, D2), (3, D3)))
    lon = LON0 + math.atan2(math.sinh(eta2), math.cos(xi2))
    return math.degrees(lon), math.degrees(lat)


def leer_dbf(ruta):
    b = open(ruta, 'rb').read(); n, hl, rl = struct.unpack('<IHH', b[4:12]); campos = []; p = 32
    while b[p] != 0x0D:
        campos.append((b[p:p + 11].split(b'\0')[0].decode(), b[p + 16])); p += 32
    out = []
    for i in range(n):
        r = b[hl + i * rl: hl + (i + 1) * rl]; o = 1; d = {}
        for nom, lon in campos:
            d[nom.upper()] = r[o:o + lon].decode('latin-1').strip(); o += lon
        out.append(d)
    return out


def leer_shp(ruta):
    b = open(ruta, 'rb').read(); p = 100; out = []
    while p < len(b):
        _, largo = struct.unpack('>ii', b[p:p + 8]); rec = b[p + 8: p + 8 + largo * 2]; p += 8 + largo * 2
        assert struct.unpack('<i', rec[:4])[0] == 5
        nparts, npts = struct.unpack('<ii', rec[36:44])
        parts = list(struct.unpack('<%di' % nparts, rec[44:44 + 4 * nparts])) + [npts]
        pts = struct.unpack('<%dd' % (2 * npts), rec[44 + 4 * nparts: 44 + 4 * nparts + 16 * npts])
        out.append([[(pts[2 * i], pts[2 * i + 1]) for i in range(parts[k], parts[k + 1])] for k in range(nparts)])
    return out


def area(an):  # con signo; en shapefile el exterior va en sentido horario (negativa)
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(an, an[1:])) / 2


def main():
    from shapely.geometry import Polygon, Point
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    S = '/root/mapas_vectoriales_ine_2011/shp/ine_seg_11'
    dbf, shp = leer_dbf(S + '.dbf'), leer_shp(S + '.shp'); assert len(dbf) == len(shp)
    por_clave = {}
    for d, anillos in zip(dbf, shp):
        ext = [a for a in anillos if area(a) < 0]; hue = [a for a in anillos if area(a) > 0]
        pol = []
        for e in ext:
            pe = Polygon(e); mios = [h for h in hue if pe.contains(Point(h[0]))]
            pol.append([[list(map(lambda v: round(v, 6), utm21s(*pt))) for pt in an] for an in [e] + mios])
        clave = int(d['CODSEG'])
        assert clave == int(d['CODSEC']) * 1000 + int(d['SEGMENTO']), d
        f = por_clave.setdefault(clave, {'type': 'Feature', 'properties': {
            'codseg': clave, 'secc': int(d['SECCION']), 'segm': int(d['SEGMENTO']), 'depto': d['NOMBDEPTO']},
            'geometry': {'type': 'MultiPolygon', 'coordinates': []}})
        f['geometry']['coordinates'] += pol      # un segmento en varias piezas = un solo MultiPolygon
    feats = list(por_clave.values())
    completo = '/tmp/segmentos_2011_completo.geojson' if len(sys.argv) < 2 else sys.argv[1]
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(completo, 'w'), ensure_ascii=False)
    print('polígonos del INE:', len(dbf), '| segmentos (claves distintas):', len(feats))
    salida = os.path.join(raiz, 'app', 'static', 'segmentos_2011.geojson')
    subprocess.run(['mapshaper', completo, '-simplify', 'dp', '12%', 'keep-shapes', '-o', 'precision=0.00001', 'force', salida], check=True)
    g = json.load(open(salida))
    assert len(g['features']) == len(feats) and all(f['geometry'] for f in g['features'])
    print('salida:', salida, '%.2f MB' % (os.path.getsize(salida) / 1e6))


main()
