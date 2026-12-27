"""Make every map the guide pages show, and the numbers that go on top of them.

For each place: a tile (street map in town, shaded hills in the country) with the way from the parking lot to the door.
For each hike: the trail on shaded terrain, its elevation profile and its named points.
For each list: one overview map, wide and narrow, with the ten pins spread out so that none covers another.

Reads content/guides/*.json and content/guides/coords.json (places.py). Writes assets/img/guides/*.webp and content/guides/maps.json.

Usage: python3 tools/guides/maps/make.py [tiles] [hikes] [regions] [drives] [--only <text in the key>] [--again]
Pictures that exist are kept unless --again is given.
"""
import argparse, json, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from draw import *
from hikes import H
G = ROOT + '/content/guides/'; OUT = ROOT + '/assets/img/guides/'
LISTS = ['casual-family-dining', 'fine-dining', 'coffee-breakfast', 'hikes-easy', 'hikes-medium', 'hikes-hard', 'arts-culture', 'family-fun', 'breweries-wineries', 'rainy-day', 'shopping', 'happy-hours', 'must-do', 'girls-weekend', 'guys-weekend']
TW, TH = 960, 720        # a place's tile
HW, HH = 1280, 960       # a trail map
def save(im, name): im.save(OUT + name + '.webp', quality=66 if name.startswith('map-') else 78, method=6)

def thin(q, tol):
    """Douglas-Peucker: the same line with fewer points."""
    if len(q) < 3: return q
    a, b = np.array(q[0]), np.array(q[-1]); d = b - a; L = np.hypot(*d); r = np.array(q[1:-1]) - a
    e = np.abs(d[0] * r[:, 1] - d[1] * r[:, 0]) / L if L > 1e-9 else np.hypot(*r.T); i = int(e.argmax())
    return thin(q[:i + 2], tol)[:-1] + thin(q[i + 1:], tol) if e[i] > tol else [q[0], q[-1]]
def path_d(q, dec=0): return 'M' + 'L'.join(f'{x:.{dec}f} {y:.{dec}f}' for x, y in q)

def walk(lot, pos):
    """The way on foot from the lot to the door: (points, meters, 'streets' | 'straight')."""
    direct = dist(lot, pos)
    if direct < 28: return [lot, pos], direct, 'door'
    m = .007; net = Net(min(lot[0], pos[0]) - m, min(lot[1], pos[1]) - m, max(lot[0], pos[0]) + m, max(lot[1], pos[1]) + m, cost=STREET); best = None
    A, Z = net.attach(lot), net.attach(pos)
    for a, da in A:
        for b, db in Z:
            try: ids, _ = net.leg(a, b)
            except SystemExit: continue
            line = [tuple(lot)] + [net.pos[i] for i in ids] + [tuple(pos)]; L = sum(dist(p, q) for p, q in zip(line, line[1:]))
            if best is None or L + .8 * (da + db) < best[0]: best = (L + .8 * (da + db), L, line)
    if best and (best[1] < 2.3 * direct or best[1] < direct + 90): return best[2], best[1], 'streets'
    if direct > 120:                      # no street way: try the trails
        try:
            line, _, off = Net(min(lot[0], pos[0]) - .02, min(lot[1], pos[1]) - .02, max(lot[0], pos[0]) + .02, max(lot[1], pos[1]) + .02).route([lot, pos]); L = sum(dist(p, q) for p, q in zip(line, line[1:]))
            if L < 3 * direct: return line, L, 'streets'
        except SystemExit: pass
    return [lot, pos], direct, 'straight'

def named(c, r):
    k = r / 111132; return len({t['name'] for i, t, ids, x in W if t.get('name') and RANK.get(t.get('highway'), 0) > 2 and inside(x, (c[0] - k * .75, c[1] - k * 1.2, c[0] + k * .75, c[1] + k * 1.2), 0)})
def around(c, r): dla = r * .75 / 111132; dlo = r / (111320 * math.cos(math.radians(c[0]))); return Frame([(c[0] - dla, c[1] - dlo), (c[0] + dla, c[1] + dlo)], W=TW, H=TH, pad=0, min_km=.05)

def tile_job(a):
    key, v, again = a; name = key.replace('/', '--'); f = OUT + name + '.webp'
    if v['mode'] == 'area':
        fr = around(v['pos'], 5200)
        if again or not os.path.exists(f):
            im = hike_map(fr, z=1.3, paths=False); street_names(im, fr, {r: v for r, v in road_list(fr).items() if r > 4}, 1.42, limit=5); save(im, name)
        return key, dict(area=True)
    pos, lot = tuple(v['pos']), tuple(v['lot']); line, m, how = walk(lot, pos); la = [p[0] for p in line]; lo = [p[1] for p in line]; c = ((min(la) + max(la)) / 2, (min(lo) + max(lo)) / 2)
    k = 700 / 111132; country = sum(1 for what, kind, x in B if what == 'building' and abs(x[0, 0] - c[0]) < k and abs(x[0, 1] - c[1]) < k * 1.25) < 45
    whole = max(dist((min(la), c[1]), (max(la), c[1])) * .98, dist((c[0], min(lo)), (c[0], max(lo))) * .74); r = max((1100 if how == 'door' else 430) if country else 245, whole)
    far = 900 if not country else 2200 if how == 'door' else 0      # a walk in the hills is shown close up, streets or not
    while named(c, r) < 4 and r < far: r *= 1.25
    if how != 'door': r = max(whole, min(r, max(245, 3 * dist(lot, pos))))          # P and pin stay apart
    fr = around(c, r); xy = lambda p: fr.xy(*p); px, py = xy(pos); qx, qy = xy(lot); q = thin([xy(p) for p in line], 1.3)
    if again or not os.path.exists(f):
        if country: im = hike_map(fr, z=1.5, thick=1 if r > 900 else 1.7); roads = road_list(fr)
        else: im, roads = street_map(fr, None if how == 'door' else lot, scale=1.25)
        street_names(im, fr, roads, 1.42, avoid=[(px, py - 52, 62), (qx, qy, 40)] + [(*xy(p), 9) for p in resample(line, max(12, m / 30))]); save(im, name)
    o = dict(pin=[round(px), round(py)], mpp=round(fr.mpp, 2))
    if how != 'door': o.update(lot=[round(qx), round(qy)], walk=path_d(q), how=how, meters=round(m), minutes=max(1, math.ceil(m / 80 - .25)))
    return key, o

def hike_job(a):
    key, hid, again, end = a; h = H[hid]; la = [p[0] for p in h['pts']]; lo = [p[1] for p in h['pts']]; box = (min(la) - .07, min(lo) - .07, max(la) + .07, max(lo) + .07)
    net = Net(*box, avoid=h.get('avoid', ())); line, names, off = net.route(h['pts']); line = list(h.get('lead', [])) + line; fr = Frame(line, W=HW, H=HH, pad=.15, min_km=h.get('min_km', 1.1), shift=h.get('shift', (0, 0))); name = key.replace('/', '--')
    if again or not os.path.exists(OUT + name + '.webp'): save(hike_map(fr), name)
    dem = Dem(*fr.box(), 14); pts, e = profile(line, dem); s = np.concatenate([[0], np.cumsum([dist(a, b) for a, b in zip(pts, pts[1:])])]); one = s[-1] / 1609.344; end = h.get('end') or end or one; end = end if .65 < end / one < 1.5 else one; k = end / s[-1]
    n = 90; u = np.linspace(0, s[-1], n); ev = np.interp(u, s, e) * 3.28084; la2 = np.interp(u, s, [p[0] for p in pts]); lo2 = np.interp(u, s, [p[1] for p in pts]); xy = [fr.xy(a, b) for a, b in zip(la2, lo2)]
    q = thin([fr.xy(*p) for p in line], 1.1); marks = []
    for m in h['marks']:
        x, y = fr.xy(m[0], m[1]); i = int(np.argmin([dist((m[0], m[1]), p) for p in pts])); marks.append(dict(name=m[2], x=round(x), y=round(y), mile=round(s[i] * k, 2), ft=round(float(e[i]) * 3.28084)))
    return key, dict(hike=hid, mode=h['mode'], d=path_d(q), end=round(end, 2), traced=round(one, 2), climb=round((climb(e) + (climb(e[::-1]) if h['mode'] == 'ob' else 0)) * 3.28084), low=round(float(e.min()) * 3.28084), high=round(float(e.max()) * 3.28084), ft=[round(float(v)) for v in ev], xy=[[round(x), round(y)] for x, y in xy], marks=marks, start=[round(v) for v in fr.xy(*line[0])], mpp=round(fr.mpp, 2))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('what', nargs='*'); ap.add_argument('--only', default=''); ap.add_argument('--again', action='store_true'); a = ap.parse_args(); what = a.what or ['tiles', 'hikes', 'regions', 'drives']
    os.makedirs(OUT, exist_ok=True); MF = G + 'maps.json'; M = json.load(open(MF)) if os.path.exists(MF) else dict(tiles={}, hikes={}, regions={}); C = json.load(open(G + 'coords.json')); jobs = []
    if 'tiles' in what: jobs += [(tile_job, (k, v, a.again)) for k, v in C.items() if v['mode'] in ('street', 'area') and a.only in k]
    L = {s: json.load(open(G + s + '.json', encoding='utf-8'))['places'] for s in LISTS if os.path.exists(G + s + '.json')}
    def last_mile(k):                    # where the entry says the walk ends, so the page and its map agree
        p = next(p for p in L[k.split('/')[0]] if p['id'] == k.split('/')[1]); m = [q['mile'] for q in p.get('steps') or [] if q.get('mile')]; return p['hike']['miles'] if H[p['id']]['mode'] == 'loop' else m and m[-1] or None
    if 'hikes' in what: jobs += [(hike_job, (k, k.split('/')[1], a.again, last_mile(k))) for k, v in C.items() if v['mode'] == 'trail' and a.only in k and k.split('/')[1] in H]
    with ProcessPoolExecutor(3) as ex:
        for f, (k, o) in zip([j[0] for j in jobs], ex.map(run, jobs)): M['hikes' if f is hike_job else 'tiles'][k] = o; print(k, {x: o[x] for x in o if x in ('minutes', 'how', 'end', 'traced', 'climb', 'area')}, flush=True)
    if 'regions' in what:
        import regions; M['regions'].update(regions.make(C, a.only, a.again, {s: [f"{s}/{p['id']}" for p in v] for s, v in L.items()}, OUT, save))
    if 'drives' in what: M['drives'] = __import__('regions').minutes({k: tuple(v.get('lot') or v['pos']) for k, v in C.items() if v.get('lot') or v.get('pos')})
    M['regions'] = {k: v for k, v in M['regions'].items() if k in L}; alive = set(C); M['tiles'] = {k: v for k, v in M['tiles'].items() if k in alive}; M['hikes'] = {k: v for k, v in M['hikes'].items() if k in alive}
    json.dump(M, open(MF, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print(os.path.getsize(MF) // 1024, 'KB maps.json')
def run(j): return j[0](j[1])
if __name__ == '__main__': main()
