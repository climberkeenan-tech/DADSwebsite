"""Read the two regional OpenStreetMap extracts once and keep what the maps need in one file, osm.pkl.

Get the extracts first, into <work folder>/pbf (see terrain.py for the work folder):
  https://download.openstreetmap.fr/extracts/north-america/us-south/north-carolina/western.osm.pbf
  https://download.openstreetmap.fr/extracts/north-america/us-south/north-carolina/northwest.osm.pbf
and, for the roads across the state line on the overview maps, the US Census road files (public domain) into <work folder>/tiger:
  https://www2.census.gov/geo/tiger/TIGER2025/PRISECROADS/tl_2025_{45,47,13}_prisecroads.zip   main roads of South Carolina, Tennessee, Georgia
  https://www2.census.gov/geo/tiger/TIGER2025/ROADS/tl_2025_45083_roads.zip                     every road of Spartanburg County, SC (the BMW track)
Needs: pip install osmium numpy pillow"""
import os, osmium, pickle, struct, time, zipfile
import numpy as np
HERE = os.environ.get('GUIDE_MAPS_WORK') or os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))) + '/.mapwork'
KEEP_POI = ('amenity', 'shop', 'tourism', 'leisure', 'craft', 'natural', 'waterway', 'highway', 'place', 'office', 'historic', 'man_made', 'building', 'information', 'railway', 'aerialway', 'sport')
t0 = time.time()
points, ways, seen = [], [], set()
class H(osmium.SimpleHandler):
    def node(self, n):
        if ('n', n.id) in seen or len(n.tags) == 0: return
        t = dict(n.tags)
        if 'name' in t and any(k in t for k in KEEP_POI) or t.get('natural') == 'peak' or t.get('highway') == 'trailhead' or t.get('waterway') == 'waterfall' or t.get('barrier') == 'gate':
            seen.add(('n', n.id)); points.append(('n%d' % n.id, t, n.location.lat, n.location.lon))
    def way(self, w):
        if ('w', w.id) in seen: return
        t = dict(w.tags)
        hw = t.get('highway'); ok = False
        if hw and hw not in ('proposed', 'construction'): ok = True
        elif t.get('waterway') in ('river', 'stream', 'waterfall', 'riverbank'): ok = True
        elif t.get('natural') in ('water', 'cliff', 'bare_rock', 'scrub', 'grassland', 'heath'): ok = True
        elif t.get('railway') in ('rail',): ok = True
        elif t.get('amenity') == 'parking': ok = True
        elif 'name' in t and any(k in t for k in KEEP_POI): ok = True
        elif 'building' in t: ok = 'b'
        if not ok: return
        try: pts = [(n.ref, n.lat, n.lon) for n in w.nodes if n.location.valid()]
        except osmium.InvalidLocationError: return
        if len(pts) < 2: return
        if ok == 'b':
            la, lo = pts[0][1], pts[0][2]
            # building outlines only where a street map is drawn: downtown Asheville and its edges, Black Mountain, Swannanoa
            if not (35.565 < la < 35.625 and -82.60 < lo < -82.525 or 35.595 < la < 35.64 and -82.42 < lo < -82.30): return
        seen.add(('w', w.id))
        ways.append(('w%d' % w.id, t, [p[0] for p in pts], np.array([(p[1], p[2]) for p in pts], dtype='float64')))
for r in ('western', 'northwest'):
    h = H(); h.apply_file(f'{HERE}/pbf/{r}.osm.pbf', locations=True, idx='flex_mem'); print(r, len(points), len(ways), round(time.time() - t0), 's', flush=True)
def tiger(name, keep, box):
    """Lines of a Census road file as ways with OpenStreetMap road classes. keep: {feature class: road class}."""
    z = zipfile.ZipFile(f'{HERE}/tiger/{name}.zip'); dbf, shp = z.read(name + '.dbf'), z.read(name + '.shp'); n, head, size = struct.unpack('<IHH', dbf[4:12]); fields, at, off = {}, 32, 1
    while dbf[at] != 13: fields[dbf[at:at + 11].split(b'\0')[0].decode()] = (off, dbf[at + 16]); off += dbf[at + 16]; at += 32
    val = lambda i, f: dbf[head + i * size + fields[f][0]:head + i * size + sum(fields[f])].decode('latin-1').strip(); p, i, got = 100, 0, 0
    while p < len(shp):
        length = struct.unpack('>I', shp[p + 4:p + 8])[0] * 2; r = shp[p + 8:p + 8 + length]; p += 8 + length; cls = keep.get(val(i, 'MTFCC')); i += 1
        if not cls or struct.unpack('<i', r[:4])[0] != 3: continue
        w, s, e, nn = struct.unpack('<4d', r[4:36])
        if e < box[1] or w > box[3] or nn < box[0] or s > box[2]: continue
        parts, pts = struct.unpack('<2i', r[36:44]); starts = list(struct.unpack(f'<{parts}i', r[44:44 + 4 * parts])) + [pts]; xy = np.frombuffer(r, '<f8', 2 * pts, 44 + 4 * parts).reshape(-1, 2)[:, ::-1]
        for a, b in zip(starts, starts[1:]): ways.append((f't{name[8:]}-{i}-{a}', {'highway': cls, 'name': val(i - 1, 'FULLNAME')}, [], xy[a:b].copy())); got += 1
    print(name, got)
for st in ('45', '47', '13'): tiger(f'tl_2025_{st}_prisecroads', {'S1100': 'motorway', 'S1200': 'trunk'}, (34.2, -84.9, 36.9, -80.6))
tiger('tl_2025_45083_roads', {'S1400': 'residential', 'S1630': 'motorway_link', 'S1640': 'service'}, (34.85, -82.25, 34.96, -82.10))
pickle.dump({'points': points, 'ways': ways}, open(HERE + '/osm.pkl', 'wb'), protocol=5)
la = [p[2] for p in points]; lo = [p[3] for p in points]
print('box', min(la), min(lo), max(la), max(lo))
