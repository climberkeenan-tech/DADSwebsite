"""The overview map of each list: where the ten places are, seen from Swannanoa. Used by make.py.
Pins that would cover each other are pushed apart, with a thin line back to the real spot. The house itself is never on the map:
the marker is the public junction of US 70 and Whitson Avenue in Swannanoa."""
import json, subprocess
from draw import *
HOME = (35.60193, -82.39779)
SHAPE = {'wide': dict(W=2000, H=1000, win=(.47, .955, .13, .87), D=70, text=1.0), 'narrow': dict(W=900, H=1000, win=(.11, .89, .10, .89), D=88, text=1.18)}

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

def minutes(points):
    """Driving minutes and miles from the junction, by the open routing service OSRM."""
    out = {}
    keys = list(points)
    for a in range(0, len(keys), 60):
        part = keys[a:a + 60]; q = ';'.join(f'{lo:.5f},{la:.5f}' for la, lo in [HOME] + [points[k] for k in part])
        r = json.loads(subprocess.run(['curl', '-s', '-m', '60', '--retry', '3', '-A', 'guide-map-builder/1.0', f'https://router.project-osrm.org/table/v1/driving/{q}?sources=0&annotations=duration,distance'], capture_output=True, text=True).stdout)
        for k, t, d in zip(part, r['durations'][0][1:], r['distances'][0][1:]): out[k] = [round(t / 60, 1), round(d / 1609.344, 1)]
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
