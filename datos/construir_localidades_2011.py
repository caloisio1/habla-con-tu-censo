"""Arma localidades_2011.geojson (WGS84) desde ine_loc11_pg (INE, mapas vectoriales 2011,
UTM 21S). Sin pyproj: inversa de UTM por series de Krüger; se VERIFICA contra la capa 2023
de la IDE, que está bajada en las dos proyecciones. Uso: python3 -I construir_localidades_2011.py"""
import json, math, struct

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


def verificar():
    u = json.load(open('/root/localidades_censales_ine_2023/localidades_censales_ine_utm21s.geojson'))['features']
    g = {f['properties']['codloc']: f for f in json.load(open('/root/localidades_censales_ine_2023/localidades_censales_ine.geojson'))['features']}
    peor = 0.0; n = 0
    for f in u:
        a = f['geometry']['coordinates'][0][0]; b = g[f['properties']['codloc']]['geometry']['coordinates'][0][0]
        for (x, y), (lo, la) in zip(a[::25], b[::25]):
            l2, a2 = utm21s(x, y); n += 1
            peor = max(peor, math.hypot((l2 - lo) * 111320 * math.cos(math.radians(la)), (a2 - la) * 110540))
    print('verificación de la inversa UTM contra la capa IDE: %d puntos, error máximo %.4f m' % (n, peor))
    assert peor < 0.01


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
    verificar()
    S = '/root/mapas_vectoriales_ine_2011/shp/ine_loc11_pg'
    dbf, shp = leer_dbf(S + '.dbf'), leer_shp(S + '.shp'); assert len(dbf) == len(shp)
    from shapely.geometry import Polygon, Point
    feats = []
    for d, anillos in zip(dbf, shp):
        ext = [a for a in anillos if area(a) < 0]; hue = [a for a in anillos if area(a) > 0]
        pol = []
        for e in ext:
            pe = Polygon(e); mios = [h for h in hue if pe.contains(Point(h[0]))]
            pol.append([[list(map(lambda v: round(v, 6), utm21s(*pt))) for pt in an] for an in [e] + mios])
        assert sum(len(p) - 1 for p in pol) == len(hue), (d['CODLOC'], 'huecos sin asignar')
        feats.append({'type': 'Feature',
                      'properties': {'codloc': int(d['CODLOC']), 'nombre': d['NOMBLOC'], 'depto': d['NOMBDEPTO']},
                      'geometry': {'type': 'MultiPolygon', 'coordinates': pol}})
    json.dump({'type': 'FeatureCollection', 'features': feats}, open('localidades_2011_completo.geojson', 'w'), ensure_ascii=False)
    print('polígonos:', len(feats), '| códigos distintos:', len({f['properties']['codloc'] for f in feats}),
          '| vértices:', sum(len(a) for f in feats for p in f['geometry']['coordinates'] for a in p))
    xs = [pt for f in feats for p in f['geometry']['coordinates'] for a in p for pt in a]
    print('extensión lon %.3f a %.3f | lat %.3f a %.3f' % (min(x[0] for x in xs), max(x[0] for x in xs), min(x[1] for x in xs), max(x[1] for x in xs)))
    m = next(f for f in feats if f['properties']['codloc'] == 1020); c = m['geometry']['coordinates'][0][0][0]
    print('Montevideo, primer vértice:', c)


main()
