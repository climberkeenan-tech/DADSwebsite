"""Terrain, trail graph and routing for the guide maps, all from local copies of open data.

Work folder: the environment variable GUIDE_MAPS_WORK, or .mapwork/ in the repository (not committed). It holds osm.pkl, made by
load.py from the OpenStreetMap extracts, and dem/, terrain tiles fetched once each and kept."""
import heapq, math, os, pickle, subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
HERE = os.environ.get('GUIDE_MAPS_WORK') or ROOT + '/.mapwork'
D = pickle.load(open(HERE + '/osm.pkl', 'rb')); P, W = D['points'], D['ways']

def merc(lat, lon, z):
    n = 256 * 2 ** z; s = math.sin(math.radians(lat))
    return (lon + 180) / 360 * n, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n

def tile(z, x, y):
    f = f'{HERE}/dem/{z}-{x}-{y}.png'
    if not os.path.exists(f):
        os.makedirs(HERE + '/dem', exist_ok=True)
        subprocess.run(['curl', '-s', '-f', '-m', '40', '--retry', '3', '-A', 'guide-map-builder/1.0', '-o', f, f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'], check=True)
    a = np.asarray(Image.open(f).convert('RGB'), dtype='float64')
    return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768

class Dem:
    """Elevation in meters for a box, on the Web Mercator pixel grid of zoom z."""
    def __init__(self, s, w, n, e, z):
        self.z = z; x0, y0 = merc(n, w, z); x1, y1 = merc(s, e, z)
        self.tx0, self.ty0, tx1, ty1 = int(x0 // 256), int(y0 // 256), int(x1 // 256), int(y1 // 256)
        jobs = [(x, y) for y in range(self.ty0, ty1 + 1) for x in range(self.tx0, tx1 + 1)]
        with ThreadPoolExecutor(8) as ex: got = dict(zip(jobs, ex.map(lambda j: tile(z, *j), jobs)))
        self.a = np.vstack([np.hstack([got[x, y] for x in range(self.tx0, tx1 + 1)]) for y in range(self.ty0, ty1 + 1)])
    def at(self, lat, lon):
        x, y = merc(lat, lon, self.z); x -= self.tx0 * 256 + .5; y -= self.ty0 * 256 + .5
        x = min(max(x, 0), self.a.shape[1] - 1.001); y = min(max(y, 0), self.a.shape[0] - 1.001); i, j = int(y), int(x); u, v = x - j, y - i; a = self.a
        return a[i, j] * (1 - u) * (1 - v) + a[i, j + 1] * u * (1 - v) + a[i + 1, j] * (1 - u) * v + a[i + 1, j + 1] * u * v

def dist(a, b):
    la = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 111132, (a[1] - b[1]) * 111320 * math.cos(la))

FOOT = {'path': 1, 'footway': 1, 'steps': 1, 'track': 1.15, 'bridleway': 1.05, 'cycleway': 1.1, 'pedestrian': 1, 'service': 2, 'unclassified': 2.5, 'residential': 2.5, 'tertiary': 3, 'living_street': 2.5, 'secondary': 6, 'primary': 8, 'trunk': 10}
# in town: every street has a sidewalk or a shoulder you would use, only the fastest roads are left out
STREET = {'path': 1, 'footway': 1, 'steps': 1, 'track': 1.1, 'cycleway': 1, 'pedestrian': 1, 'service': 1.08, 'unclassified': 1, 'residential': 1, 'living_street': 1, 'tertiary': 1, 'secondary': 1.05, 'primary': 1.15, 'corridor': 1.2}
class Net:
    def __init__(self, s, w, n, e, avoid=(), cost=FOOT):
        self.pos, self.adj, self.names = {}, {}, {}
        for i, t, ids, c in W:
            h = t.get('highway'); f = cost.get((h or '').split(';')[0])
            if not f or i in avoid or c[0, 0] < s - .02 or c[0, 0] > n + .02 or c[0, 1] < w - .02 or c[0, 1] > e + .02: continue
            if 'waste' in t.get('trail_visibility', ''): f = 3
            for k, (a, b) in enumerate(zip(ids, ids[1:])):
                pa, pb = tuple(c[k]), tuple(c[k + 1]); self.pos[a] = pa; self.pos[b] = pb; d = dist(pa, pb)
                self.adj.setdefault(a, []).append((b, d, f, i, t.get('name', ''))); self.adj.setdefault(b, []).append((a, d, f, i, t.get('name', '')))
        self.ids = list(self.pos); self.arr = np.array([self.pos[i] for i in self.ids])
    def parts(self):
        if hasattr(self, 'part'): return self.part
        self.part = {}; n = 0
        for i in self.pos:
            if i in self.part: continue
            n += 1; stack = [i]; self.part[i] = n
            while stack:
                for m, *_ in self.adj.get(stack.pop(), ()):
                    if m not in self.part: self.part[m] = n; stack.append(m)
        return self.part
    def snap(self, p, part=None):
        d = np.hypot((self.arr[:, 0] - p[0]) * 111132, (self.arr[:, 1] - p[1]) * 90500)
        if part is not None: d = np.where(self.parr == part, d, 1e9)
        k = int(d.argmin()); return self.ids[k], float(d[k])
    def best_part(self, pts):
        """The connected piece that lies closest to all the points together."""
        pr = self.parts(); self.parr = np.array([pr[i] for i in self.ids]); score = {}
        for p in pts:
            d = np.hypot((self.arr[:, 0] - p[0]) * 111132, (self.arr[:, 1] - p[1]) * 90500); near = {}
            for k in np.where(d < 400)[0]: q = self.parr[k]; near[q] = min(near.get(q, 1e9), d[k])
            for q in set(score) | set(near): score[q] = score.get(q, 0) + near.get(q, 1e6)
            for q in list(score):
                if q not in near: score[q] += 1e6
        return min(score, key=score.get)
    def attach(self, p, reach=170, more=22, most=4):
        """Join a point that is off the network (a door, the middle of a parking lot) to the streets and paths beside it.
        Returns up to `most` (node, meters away) choices, nearest first."""
        if not hasattr(self, 'seg'):
            k = [(a, b, f, w) for a in self.adj for b, d, f, w, nm in self.adj[a] if a < b]; A = np.array([self.pos[a] for a, *_ in k]); B = np.array([self.pos[b] for _, b, *_ in k]); self.seg = (k, A, B); self.cuts = {}; self.made = 0
        k, A, B = self.seg; sx = 111320 * math.cos(math.radians(p[0])); ax, ay = (A[:, 1] - p[1]) * sx, (A[:, 0] - p[0]) * 111132; dx, dy = (B[:, 1] - A[:, 1]) * sx, (B[:, 0] - A[:, 0]) * 111132
        t = np.clip(-(ax * dx + ay * dy) / np.maximum(dx * dx + dy * dy, 1e-9), 0, 1); d = np.hypot(ax + t * dx, ay + t * dy); f = np.array([q[2] for q in k])
        pr = self.parts(); sizes = {}
        for v in pr.values(): sizes[v] = sizes.get(v, 0) + 1
        big = np.array([sizes[pr[q[0]]] for q in k]); score = d * (1 + (f - 1) * 3) + np.where(big < 40, 400, 0); order = np.argsort(score); first = d[order[0]]; out = []
        for i in order[:60]:
            if d[i] > min(reach, first + more) or len(out) == most: break
            q = (A[i, 0] + t[i] * (B[i, 0] - A[i, 0]), A[i, 1] + t[i] * (B[i, 1] - A[i, 1]))
            if any(dist(q, self.pos[n]) < 7 for n, _ in out): continue
            a, b, f_, w = k[i]; self.made -= 1; n = self.made; self.pos[n] = q; self.adj[n] = []; pr[n] = pr[a]
            for m in [a, b] + self.cuts.get((a, b), []): e = dist(q, self.pos[m]); self.adj[n].append((m, e, f_, w, '')); self.adj[m] = self.adj[m] + [(n, e, f_, w, '')]
            self.cuts.setdefault((a, b), []).append(n); out.append((n, float(d[i])))
        return out
    def leg(self, a, b):
        best, prev, q = {a: 0}, {}, [(0, a)]
        while q:
            c, n = heapq.heappop(q)
            if n == b: break
            if c > best[n]: continue
            for m, d, f, w, nm in self.adj.get(n, ()):
                x = c + d * f
                if x < best.get(m, 1e18): best[m] = x; prev[m] = (n, d, w, nm); heapq.heappush(q, (x, m))
        if b not in prev and a != b: raise SystemExit(f'no way between {self.pos[a]} and {self.pos[b]}')
        out = [b]; used = []
        while out[-1] != a: n, d, w, nm = prev[out[-1]]; used.append((d, w, nm)); out.append(n)
        return out[::-1], used[::-1]
    def route(self, pts):
        ids = []; used = []; off = []; part = self.best_part(pts)
        for p in pts: n, d = self.snap(p, part); ids.append(n); off.append(round(d))
        path = [ids[0]]
        for a, b in zip(ids, ids[1:]):
            o, u = self.leg(a, b); path += o[1:]; used += u
        names = {}
        for d, w, nm in used: names[nm or w] = names.get(nm or w, 0) + d
        return [self.pos[i] for i in path], names, off

def resample(line, step):
    out = [line[0]]; carry = 0
    for a, b in zip(line, line[1:]):
        d = dist(a, b)
        if d == 0: continue
        t = step - carry
        while t <= d: out.append((a[0] + (b[0] - a[0]) * t / d, a[1] + (b[1] - a[1]) * t / d)); t += step
        carry = d - (t - step)
    if dist(out[-1], line[-1]) > 1: out.append(line[-1])
    return out

def profile(line, dem, step=20, smooth=3):
    pts = resample(line, step); e = np.array([dem.at(*p) for p in pts])
    k = np.ones(2 * smooth + 1) / (2 * smooth + 1); es = np.convolve(np.pad(e, smooth, mode='edge'), k, mode='valid')
    return pts, es

def climb(e, dead=3):
    """Total ascent with a small dead band, so terrain noise is not counted."""
    up = 0; ref = e[0]
    for v in e:
        if v > ref + dead: up += v - ref; ref = v
        elif v < ref - dead: ref = v
    return up
