"""The overview map of each list: where the ten places are, seen from Swannanoa. Used by make.py.
Pins that would cover each other are pushed apart, with a thin line back to the real spot. The house itself is never on the map:
the marker is the public junction of US 70 and Whitson Avenue in Swannanoa."""
import json, subprocess, time
from draw import *
HOME = (35.60193, -82.39779)
SHAPE = {'wide': dict(W=2000, H=1200, win=(.475, .955, .12, .88), D=70, text=1.0), 'narrow': dict(W=900, H=1000, win=(.11, .89, .10, .89), D=88, text=1.18)}

def frame(pts, W, H, win, min_km=9):
    """A Frame whose window (fractions of the picture) holds all the points."""
    f = Frame(pts, W, H, pad=0, min_km=.01); q = np.array([merc(a, b, f.Z) for a, b in pts]); x0, y0 = q.min(0); x1, y1 = q.max(0); one = f.mpp / f.s
    s = max((x1 - x0) / ((win[1] - win[0]) * W), (y1 - y0) / ((win[3] - win[2]) * H), min_km * 1000 / one / ((win[1] - win[0]) * W)); f.s = s; f.mpp = one * s
    f.x0 = (x0 + x1) / 2 - (win[0] + win[1]) / 2 * W * s; f.y0 = (y0 + y1) / 2 - (win[2] + win[3]) / 2 * H * s; return f

def spread(anchors, D, W, H, keep):
    """Positions for the pins: as near to their spots as they can be without touching. keep: circles to stay clear of."""
    a = np.array(anchors, float); n = len(a)
    def settle(p, pull):
        for it in range(900):
            m = np.zeros_like(p)
            for i in range(n):
                for j in range(i + 1, n):
                    v = p[i] - p[j]; d = np.hypot(*v)
                    if d < D: v = v / d if d > 1e-6 else np.array([math.cos(i * 2.4), math.sin(i * 2.4)]); m[i] += v * (D - d) / 2; m[j] -= v * (D - d) / 2
                for cx, cy, cr in keep:
                    v = p[i] - (cx, cy); d = np.hypot(*v)
                    if d < cr + D / 2: v = v / d if d > 1e-6 else np.array([0, -1.]); m[i] += v * (cr + D / 2 - d)
            p = p + m * .6 + (a - p) * (pull if it < 700 else 0); p[:, 0] = np.clip(p[:, 0], D * .7, W - D * .7); p[:, 1] = np.clip(p[:, 1], D * .7, H - D * .7)
        return p
    p = settle(a + [[math.cos(i * 2.4) * 3, math.sin(i * 2.4) * 3] for i in range(n)], .03)
    for _ in range(6):                      # two pins change places when that shortens or uncrosses their lines
        done = True
        for i in range(n):
            for j in range(i + 1, n):
                now = np.hypot(*(p[i] - a[i])) ** 1.3 + np.hypot(*(p[j] - a[j])) ** 1.3; new = np.hypot(*(p[j] - a[i])) ** 1.3 + np.hypot(*(p[i] - a[j])) ** 1.3
                if new < now - 1: p[[i, j]] = p[[j, i]]; done = False
        if done: break
    return settle(p, .02)

# Places whose short way goes over a road that is still closed or restricted after Hurricane Helene (US 74A through Gerton): the drive is measured by way of these points
US64 = [(35.3388, -82.4352)]
AROUND = {'hikes-medium/bearwallow-mountain': [(35.4392, -82.4518), (35.4496, -82.4077)], 'must-do/chimney-rock-hickory-nut-falls': US64, 'family-fun/lake-lure-beach-water-park': US64}
# OSRM rates the last miles of these forest roads at walking pace. Here the time is Valhalla's plus 10 minutes for the gravel. Valhalla in turn has no road up to the Chimney Rock lot, so that one is OSRM's
GRAVEL = {'hikes-easy/wisemans-view', 'hikes-medium/hawksbill-mountain', 'hikes-hard/table-rock-chimneys', 'hikes-hard/babel-tower'}
OSRM_ONLY = {'must-do/chimney-rock-hickory-nut-falls'}
LONG = 38      # minutes: a longer drive is the middle of two route planners, because OSRM alone is slow on highways and very slow on gravel

def ask(url, *more):
    for wait in (2, 8, 20, 0):
        r = subprocess.run(['curl', '-s', '-m', '60', '-A', 'guide-map-builder/1.0', *more, url], capture_output=True, text=True).stdout
        try: return json.loads(r)
        except ValueError: time.sleep(wait)
    raise SystemExit('no answer from ' + url[:60])

def by_osrm(pts):
    r = ask('https://router.project-osrm.org/route/v1/driving/' + ';'.join(f'{lo:.5f},{la:.5f}' for la, lo in pts) + '?overview=false')['routes'][0]
    return r['duration'] / 60, r['distance'] / 1609.344

def by_valhalla(pts):
    q = {'locations': [{'lat': la, 'lon': lo, 'type': 'through' if 0 < i < len(pts) - 1 else 'break'} for i, (la, lo) in enumerate(pts)], 'costing': 'auto', 'units': 'miles'}
    r = ask('https://valhalla1.openstreetmap.de/route', '--get', '--data-urlencode', 'json=' + json.dumps(q, separators=(',', ':')))['trip']['summary']
    return r['time'] / 60, r['length']

def minutes(points):
    """Driving minutes and miles from the junction. Short drives come from OSRM. Longer ones, and the ones around a closed road, are the middle of OSRM and Valhalla."""
    out = {}
    keys = list(points)
    for a in range(0, len(keys), 60):
        part = keys[a:a + 60]; q = ';'.join(f'{lo:.5f},{la:.5f}' for la, lo in [HOME] + [points[k] for k in part])
        r = ask(f'https://router.project-osrm.org/table/v1/driving/{q}?sources=0&annotations=duration,distance')
        for k, t, d in zip(part, r['durations'][0][1:], r['distances'][0][1:]): out[k] = [round(t / 60, 1), round(d / 1609.344, 1)]
    for k in keys:
        if out[k][0] <= LONG and k not in AROUND: continue
        pts = [HOME] + AROUND.get(k, []) + [points[k]]; a, b = by_osrm(pts), by_valhalla(pts); time.sleep(1.2)
        out[k] = [round(v, 1) for v in ((b[0] + 10, b[1]) if k in GRAVEL else a if k in OSRM_ONLY else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))]; print(f'{k}: OSRM {a[0]:.0f} min {a[1]:.0f} mi, Valhalla {b[0]:.0f} min {b[1]:.0f} mi', flush=True)
    return out

def make(C, only, again, lists, out, save):
    R = {}
    for slug, keys in lists.items():
        if only not in slug: continue
        pts = [tuple(C[k].get('lot') or C[k].get('pos') or (None, None)) if k in C else (None, None) for k in keys]; real = [i for i, p in enumerate(pts) if p[0] is not None]; R[slug] = {}
        for shape, o in SHAPE.items():
            fr = frame([pts[i] for i in real] + [HOME], o['W'], o['H'], o['win']); hx, hy = fr.xy(*HOME); a = [fr.xy(*pts[i]) for i in real]; name = f'map-{slug}-{shape}'; t = o['text']
            keep = [(hx, hy, 20 * t)] + [(hx + u * t, hy, 15 * t) for u in (36, 66, 96, 126, 150)]; p = spread(a, o['D'], o['W'], o['H'], keep)
            if again or not os.path.exists(out + name + '.webp'):
                lines = [(x + (ax - x) * f, y + (ay - y) * f, 9) for (x, y), (ax, ay) in zip(p, a) for f in (.4, .6, .8, 1) if math.hypot(ax - x, ay - y) > o['D'] * .6]
                save(region_map(fr, avoid=[(x, y, o['D'] * .52) for x, y in p] + keep + lines, text=t), name)
            pin = [None] * len(keys)
            for i, (x, y), (ax, ay) in zip(real, p, a): pin[i] = [round(float(v), 1) for v in (x, y, ax, ay)]
            R[slug][shape] = dict(home=[round(hx, 1), round(hy, 1)], pins=pin, mpp=round(fr.mpp, 1))
        print(slug, 'overview', [R[slug][s]['mpp'] for s in SHAPE], flush=True)
    return R
