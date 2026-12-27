"""Second pass over the OpenStreetMap extracts: building outlines, parks and golf holes near the places in coords.json, for the street maps.

Usage: python3 tools/guides/maps/buildings.py        writes <work folder>/buildings.pkl (run again when places are added)
"""
import json, pickle, time
import numpy as np, osmium
from terrain import HERE, ROOT
R = .0085   # about 900 m
C = [q for v in json.load(open(ROOT + '/content/guides/coords.json')).values() for q in (v.get('pos'), v.get('lot')) if q and v['mode'] == 'street']
G = {}
for la, lo in C:
    for a in range(int((la - R) * 100), int((la + R) * 100) + 1):
        for b in range(int((lo - R * 1.25) * 100) - 1, int((lo + R * 1.25) * 100) + 2): G.setdefault((a, b), []).append((la, lo))
def close(la, lo): return any(abs(la - a) < R and abs(lo - b) < R * 1.25 for a, b in G.get((int(la * 100), int(lo * 100)), ())) or any(abs(la - a) < R and abs(lo - b) < R * 1.25 for a, b in G.get((int(la * 100), int(lo * 100) - 1), ()))
out, seen, t0 = [], set(), time.time()
class H(osmium.SimpleHandler):
    def way(self, w):
        t = w.tags
        kind = 'building' if 'building' in t else 'green' if t.get('leisure') in ('park', 'garden', 'golf_course', 'pitch', 'playground', 'nature_reserve') or t.get('landuse') in ('grass', 'forest', 'vineyard', 'orchard', 'cemetery', 'recreation_ground', 'village_green') or t.get('natural') == 'wood' else None
        if not kind or w.id in seen: return
        try: n0 = w.nodes[0]; la, lo = n0.lat, n0.lon
        except Exception: return
        if not close(la, lo): return
        try: c = np.array([(n.lat, n.lon) for n in w.nodes if n.location.valid()])
        except osmium.InvalidLocationError: return
        if len(c) > 3: seen.add(w.id); out.append((kind, t.get('leisure') or t.get('landuse') or t.get('natural') or '', c))
for r in ('western', 'northwest'):
    H().apply_file(f'{HERE}/pbf/{r}.osm.pbf', locations=True, idx='flex_mem'); print(r, len(out), round(time.time() - t0), 's', flush=True)
pickle.dump(out, open(HERE + '/buildings.pkl', 'wb'), protocol=5)
