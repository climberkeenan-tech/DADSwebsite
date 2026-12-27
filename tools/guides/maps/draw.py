"""Draws the three kinds of map the guide pages use, all in the same moonlit style:
  hike_map    shaded terrain with contour lines, streams, paths, roads and parking lots
  street_map  blocks, buildings, streets with their names, and the parking lot in gold
  region_map  the whole area for the top of a page: terrain, main roads, the Blue Ridge Parkway, town names
Pins, routes and place names are not in the picture, the page draws those on top (see make.py for the numbers it hands over)."""
import math, os, pickle, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from terrain import *

def hexc(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype='float64')
NIGHT, DEEP, SLATE, MOON, INK = hexc('#0B1626'), hexc('#060D18'), hexc('#27405F'), hexc('#A9C4E4'), hexc('#C8D8EC')

class Frame:
    """A web-mercator window of W x H pixels around a box, with padding."""
    def __init__(self, pts, W=1280, H=960, pad=.16, min_km=1.5, box=None, shift=(0, 0)):
        self.W, self.H = W, H; Z = 20
        q = np.array([merc(a, b, Z) for a, b in pts]); x0, y0 = q.min(0); x1, y1 = q.max(0); lat = float(np.mean([p[0] for p in pts]))
        mpp = 156543.034 / 2 ** Z * math.cos(math.radians(lat)); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        need = max((x1 - x0) / (W * (1 - 2 * pad)), (y1 - y0) / (H * (1 - 2 * pad)), min_km * 1000 / mpp / W)
        self.s = need; self.x0 = cx - W * need / 2 + shift[0] * W * need; self.y0 = cy - H * need / 2 + shift[1] * H * need; self.Z = Z; self.mpp = mpp * need; self.lat = lat
    def xy(self, lat, lon): x, y = merc(lat, lon, self.Z); return (x - self.x0) / self.s, (y - self.y0) / self.s
    def ll(self, px, py):
        n = 256 * 2 ** self.Z; x = self.x0 + px * self.s; y = self.y0 + py * self.s
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n)))), x / n * 360 - 180
    def box(self): n, w = self.ll(0, 0); s, e = self.ll(self.W, self.H); return s, w, n, e

def elevation(fr, up=1):
    s, w, n, e = fr.box(); z = 14
    while z > 8 and 156543.034 / 2 ** z * math.cos(math.radians(fr.lat)) < fr.mpp * .8: z -= 1
    dem = Dem(s, w, n, e, z); k = 2 ** (fr.Z - z)
    jx = (fr.x0 + (np.arange(fr.W) + .5) * fr.s) / k - dem.tx0 * 256 - .5; iy = (fr.y0 + (np.arange(fr.H) + .5) * fr.s) / k - dem.ty0 * 256 - .5
    a = dem.a
    # smooth the source a little, then sample it with a cubic filter
    g = np.array([1, 4, 6, 4, 1]) / 16.
    for ax in (0, 1): a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 2, mode='edge'), g, 'valid'), ax, a)
    def cubic(a, t, ax):
        i = np.floor(t).astype(int); f = t - i; out = 0
        for d, wt in ((-1, -.5 * f + f ** 2 - .5 * f ** 3), (0, 1 - 2.5 * f ** 2 + 1.5 * f ** 3), (1, .5 * f + 2 * f ** 2 - 1.5 * f ** 3), (2, -.5 * f ** 2 + .5 * f ** 3)):
            idx = np.clip(i + d, 0, a.shape[ax] - 1); out = out + np.take(a, idx, ax) * (wt[:, None] if ax == 0 else wt[None, :])
        return out
    return cubic(cubic(a, iy, 0), jx, 1)

def blur(a, r):
    if r <= 0: return a
    x = np.arange(-int(3 * r), int(3 * r) + 1); g = np.exp(-x ** 2 / (2 * r * r)); g /= g.sum(); p = len(x) // 2
    for ax in (0, 1): a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, p, mode='edge'), g, 'valid'), ax, a)
    return a

def relief(E, mpp, z=1.6, step=None):
    gy, gx = np.gradient(E, mpp); gx *= z; gy *= z
    def light(az, alt):
        az, alt = math.radians(az), math.radians(alt); lx, ly, lz = math.sin(az) * math.cos(alt), -math.cos(az) * math.cos(alt), math.sin(alt)
        return (-gx * lx - gy * ly + lz) / np.sqrt(gx * gx + gy * gy + 1)
    sh = .72 * light(315, 42) + .28 * light(20, 55); flat = .72 * math.sin(math.radians(42)) + .28 * math.sin(math.radians(55)); d = sh - flat
    lo, hi = np.percentile(E, 1), np.percentile(E, 99); t = np.clip((E - lo) / max(hi - lo, 60), 0, 1)[..., None]
    # ridges stand proud and valleys sink: height above the surroundings, at two sizes
    small = np.asarray(Image.fromarray(E.astype('float32')).resize((E.shape[1] // 8, E.shape[0] // 8), Image.BOX), dtype='float64')
    def wide(r): return np.asarray(Image.fromarray(blur(small, r / 8).astype('float32')).resize((E.shape[1], E.shape[0]), Image.BICUBIC), dtype='float64')
    prom = .6 * (E - wide(48)) + .4 * (E - wide(150)); prom = np.clip(prom / (np.percentile(np.abs(prom), 97) + 1e-6), -1, 1)[..., None]
    img = NIGHT * (1 - t) + SLATE * t
    img = img * (1 - .5 * np.clip(-prom, 0, 1)) + DEEP * .5 * np.clip(-prom, 0, 1)
    dark = np.clip(-d * 1.7, 0, 1)[..., None] ** .85; bright = np.clip(d * 1.7, 0, 1)[..., None] ** 1.25
    img = img * (1 - .86 * dark) + DEEP * .86 * dark; img = img * (1 - .74 * bright) + MOON * .74 * bright
    glow = np.clip(prom, 0, 1) * (.25 + .75 * np.clip(d + .35, 0, 1)[..., None]); img = img * (1 - .3 * glow) + MOON * .3 * glow
    # contour lines, drawn straight from the elevation field so they stay smooth
    grad = np.hypot(gx, gy) / z * mpp + 1e-6; span = hi - lo
    minor = step or (10 if span < 420 else 20 if span < 1100 else 50); major = minor * 5
    for gap, width, al in ((minor, .9, .13), (major, 1.5, .26)):
        dist_px = np.abs((E + gap / 2) % gap - gap / 2) / grad; a = np.clip(width / 2 + .55 - dist_px, 0, 1) * al
        a *= np.clip(gap / (grad * 5), 0, 1) if gap == minor else 1      # fade where lines would run together
        a *= np.clip(grad / .05, 0, 1)                                    # and on dead flat ground, where they would blot
        img = img * (1 - a[..., None]) + INK * a[..., None]
    return img

class Lines:
    """Anti-aliased line work on a supersampled mask."""
    def __init__(self, fr, k=3): self.fr, self.k = fr, k
    def mask(self, lines, width, dash=None, fill=False):
        k = self.k; m = Image.new('L', (self.fr.W * k, self.fr.H * k), 0); d = ImageDraw.Draw(m)
        for c in lines:
            q = [(x * k, y * k) for x, y in (self.fr.xy(a, b) for a, b in c)]
            if fill: d.polygon(q, fill=255); continue
            w = max(1, round(width * k))
            if dash:
                on, off = dash[0] * k, dash[1] * k; pos = 0
                for (ax, ay), (bx, by) in zip(q, q[1:]):
                    L = math.hypot(bx - ax, by - ay); t = 0
                    while t < L:
                        ph = pos % (on + off); run = max(.05, min((on - ph) if ph < on else (on + off - ph), L - t))
                        if ph < on: d.line([(ax + (bx - ax) * t / L, ay + (by - ay) * t / L), (ax + (bx - ax) * (t + run) / L, ay + (by - ay) * (t + run) / L)], fill=255, width=w)
                        t += run; pos += run
            else:
                d.line(q, fill=255, width=w, joint='curve')
        return np.asarray(m.resize((self.fr.W, self.fr.H), Image.BOX), dtype='float64') / 255

def inside(c, b, m=.02): return c[:, 0].max() > b[0] - m and c[:, 0].min() < b[2] + m and c[:, 1].max() > b[1] - m and c[:, 1].min() < b[3] + m

def over(img, mask, color, al): a = (mask * al)[..., None]; return img * (1 - a) + hexc(color) * a

def road_list(fr):
    """The roads in a frame by rank, for their names."""
    out = {}
    for i, t, ids, c in W:
        r = RANK.get(t.get('highway'))
        if r and inside(c, fr.box(), .002): out.setdefault(r, []).append((t, c))
    return out

def hike_map(fr, z=1.6, paths=True, thick=1):
    E = elevation(fr); img = relief(E, fr.mpp, z); b = fr.box(); L = Lines(fr); near = [(t, c) for i, t, ids, c in W if inside(c, b, .003)]
    water = [c for t, c in near if t.get('natural') == 'water']; streams = [c for t, c in near if t.get('waterway') == 'stream']; rivers = [c for t, c in near if t.get('waterway') == 'river']
    img = over(img, L.mask(streams, 1.3 * thick), '#4F86B8', .55); img = over(img, L.mask(rivers, 3.2 * thick), '#4F86B8', .7)
    if water: img = over(img, L.mask(water, 0, fill=True), '#3B6E9E', .8)
    small_roads = paths; paths = [c for t, c in near if paths and t.get('highway') in ('path', 'footway', 'steps', 'bridleway', 'cycleway')]; tracks = [c for t, c in near if t.get('highway') in ('track',)]
    img = over(img, L.mask(paths, 1.5 * thick, dash=(7 * thick, 6 * thick)), '#DCE7F5', .5); img = over(img, L.mask(tracks, 1.6 * thick, dash=(12 * thick, 5 * thick)), '#DCE7F5', .4)
    small = [c for t, c in near if t.get('highway') in ('residential', 'unclassified', 'service', 'tertiary', 'living_street') and (small_roads or t['highway'] == 'tertiary')]; big = [c for t, c in near if t.get('highway') in ('primary', 'secondary', 'trunk', 'motorway', 'primary_link', 'trunk_link', 'motorway_link', 'secondary_link')]
    for g, w in ((small, 3.2 * thick), (big, 5.5 * thick)):
        if g: img = over(img, L.mask(g, w + 3), '#060D18', .75); img = over(img, L.mask(g, w), '#93A9C4', .9)
    lots = [c for t, c in near if t.get('amenity') == 'parking']
    if lots: img = over(img, L.mask(lots, 0, fill=True), '#93A9C4', .9)
    # soft vignette so the card edge falls into the page
    yy, xx = np.mgrid[0:fr.H, 0:fr.W]; r = np.hypot((xx - fr.W / 2) / (fr.W / 2), (yy - fr.H / 2) / (fr.H / 2)); v = np.clip((r - .75) / .75, 0, 1)[..., None] * .55
    img = img * (1 - v) + NIGHT * v
    return Image.fromarray(np.clip(img, 0, 255).round().astype('uint8'))


# --- letters ---
FONT = HERE + '/fonts/figtree-latin-wght-normal.ttf'
def font(size, wght=600):
    """The site's own typeface, unpacked from fonts/ into the work folder once."""
    if not os.path.exists(FONT):
        from fontTools.ttLib import TTFont
        os.makedirs(HERE + '/fonts', exist_ok=True); t = TTFont(ROOT + '/fonts/figtree-latin-wght-normal.woff2'); t.flavor = None; t.save(FONT)
    f = ImageFont.truetype(FONT, int(round(size))); f.set_variation_by_axes([wght]); return f

# --- street maps ---
B = pickle.load(open(HERE + '/buildings.pkl', 'rb')) if os.path.exists(HERE + '/buildings.pkl') else []
RANK = {'motorway': 9, 'trunk': 8, 'primary': 7, 'secondary': 6, 'tertiary': 5, 'unclassified': 4, 'residential': 4, 'living_street': 4, 'pedestrian': 3, 'motorway_link': 5, 'trunk_link': 5, 'primary_link': 5, 'secondary_link': 5, 'tertiary_link': 4, 'service': 2}
LOOK = {9: ('#C9D6E8', 11), 8: ('#B7C7DD', 10), 7: ('#A5B7D0', 9), 6: ('#93A7C3', 8), 5: ('#7E94B3', 7), 4: ('#5F7799', 5.5), 3: ('#54708F', 4.5), 2: ('#40587A', 2.6)}

def street_map(fr, lot=None, k=2, scale=1.0):
    """lot: (lat, lon) of the parking area to pick out in gold. scale: how heavy lines and letters are."""
    b = fr.box(); near = [(i, t, c) for i, t, ids, c in W if inside(c, b, .004)]; L = Lines(fr, k)
    E = elevation(fr); gy, gx = np.gradient(blur(E, 2), fr.mpp); d = np.clip((gx + gy) * .7071 * .9, -1, 1)[..., None]
    lo, hi = np.percentile(E, 2), np.percentile(E, 98); img = (np.zeros((fr.H, fr.W, 3)) + hexc('#0E1B2F')) * (1 + .5 * d) + hexc('#0C1626') * np.clip((E - lo) / max(hi - lo, 40), 0, 1)[..., None] * .55
    def layer(cs, color, al, width=0, fill=False, dash=None):
        nonlocal img
        if cs: img = over(img, L.mask(cs, width * scale, dash=dash, fill=fill), color, al)
    green = [(kind, c) for what, kind, c in B if what == 'green' and inside(c, b, .002)]
    layer([c for kind, c in green if kind in ('forest', 'wood')], '#123047', .5, fill=True)
    layer([c for kind, c in green if kind not in ('forest', 'wood')], '#17384C', .8, fill=True)
    layer([c for i, t, c in near if t.get('natural') == 'water' or t.get('waterway') == 'riverbank'], '#28527C', .95, fill=True)
    layer([c for i, t, c in near if t.get('waterway') == 'river'], '#28527C', .95, 14); layer([c for i, t, c in near if t.get('waterway') == 'stream'], '#28527C', .8, 2)
    layer([c for i, t, c in near if t.get('amenity') == 'parking' and len(c) > 3], '#22385A', 1, fill=True)
    bl = [c for what, kind, c in B if what == 'building' and inside(c, b, .001)]; layer(bl, '#1D3253', 1, fill=True); layer(bl, '#3A5782', .85, 1)
    layer([c for i, t, c in near if t.get('railway') == 'rail'], '#5F7799', .55, 1.6, dash=(9, 6))
    layer([c for i, t, c in near if t.get('highway') in ('footway', 'path', 'steps', 'cycleway')], '#7E94B3', .4, 1.3, dash=(5, 5))
    roads = {}
    for i, t, c in near:
        r = RANK.get(t.get('highway'))
        if r: roads.setdefault(r, []).append((t, c))
    for r in sorted(roads):
        if r > 2: layer([c for t, c in roads[r]], '#0A1424', .8, LOOK[r][1] + 4)
    for r in sorted(roads): layer([c for t, c in roads[r]], LOOK[r][0], 1 if r > 2 else .8, LOOK[r][1])
    if lot:
        best = None; q = fr.xy(*lot)
        for i, t, c in near:
            if t.get('amenity') == 'parking' and len(c) > 3:
                x = np.array([fr.xy(*p) for p in c]); ins = False
                for (x1, y1), (x2, y2) in zip(x, x[1:]):
                    if (y1 > q[1]) != (y2 > q[1]) and q[0] < (x2 - x1) * (q[1] - y1) / (y2 - y1) + x1: ins = not ins
                away = 0 if ins else np.hypot(*(x - q).T).min()
                if away < 22 and (best is None or away < best[0]): best = (away, c)
        if best: layer([best[1]], '#C8A45C', .5, fill=True); layer([best[1]], '#F0C865', .95, 2.2)
    yy, xx = np.mgrid[0:fr.H, 0:fr.W]; rr = np.hypot((xx - fr.W / 2) / (fr.W / 2), (yy - fr.H / 2) / (fr.H / 2)); v = np.clip((rr - .7) / .8, 0, 1)[..., None] * .6
    img = img * (1 - v) + hexc('#081120') * v
    return Image.fromarray(np.clip(img, 0, 255).round().astype('uint8')), roads

def tidy(n):
    """Street names the way the pages write them, short enough for a small map."""
    n = re.sub(r"\s+", " ", re.sub(r"[^\x20-\x7e\u00c0-\u017f\u2019]", "", n.split(";")[0])).strip()
    for a, b in (('Avenue', 'Ave'), ('Street', 'St'), ('Road', 'Rd'), ('Drive', 'Dr'), ('Boulevard', 'Blvd'), ('Highway', 'Hwy'), ('South ', 'S '), ('North ', 'N '), ('East ', 'E '), ('West ', 'W ')): n = re.sub(r'\b' + a.strip() + (r'\b' if not a.endswith(' ') else r' (?=[A-Z])'), b, n)
    return n

def street_names(im, fr, roads, scale, avoid=(), limit=9):
    """Each street's name once, along its straightest visible stretch, never on top of another or of a pin. avoid: (x, y, radius)."""
    by = {}
    for r in roads:
        if r < 3: continue
        for t, c in roads[r]:
            n = tidy(t.get('name') or (t.get('ref') if r >= 7 else '') or '')
            if n: by.setdefault(n, []).append((r, np.array([fr.xy(*p) for p in c])))
    placed = []; order = sorted(by.items(), key=lambda kv: (-max(r for r, _ in kv[1]), -sum(np.hypot(*np.diff(x, axis=0).T).sum() for _, x in kv[1]))); count = 0
    for n, parts in order:
        r = max(q for q, _ in parts); size = int(round((21 if r >= 7 else 19 if r >= 5 else 17) * scale)); f = font(size, 650 if r >= 5 else 550); w = f.getlength(n); cand = []
        for q, x in parts:
            if len(x) < 2: continue
            seg = np.hypot(*np.diff(x, axis=0).T); s = np.concatenate([[0], np.cumsum(seg)]); T = s[-1]
            if T < w * .8: continue
            for a in np.arange(0, max(T - w, 1), 14):
                pt = lambda u: np.array([np.interp(u, s, x[:, 0]), np.interp(u, s, x[:, 1])]); p0, p1, pm = pt(a), pt(min(a + w, T)), pt(min(a + w / 2, T)); ch = np.hypot(*(p1 - p0))
                bend = np.hypot(*((p0 + p1) / 2 - pm)); mx, my = (p0 + p1) / 2
                if ch < w * .9 or bend > size * .35: continue
                if min(p0[0], p1[0]) < 16 + size * .6 or max(p0[0], p1[0]) > fr.W - 16 - size * .6 or min(p0[1], p1[1]) < 16 + size * .6 or max(p0[1], p1[1]) > fr.H - 16 - size * .6: continue
                cand.append((bend + .012 * np.hypot(mx - fr.W / 2, my - fr.H / 2), (mx, my), math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0])), w))
        cand.sort(key=lambda z: z[0]); used = 0
        for sc, (mx, my), ang, w in cand:
            if ang > 90: ang -= 180
            if ang < -90: ang += 180
            ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang)); dots = [(mx + ca * u, my + sa * u) for u in np.linspace(-w / 2 - 8, w / 2 + 8, 9)]
            if any(math.hypot(px - qx, py - qy) < size * 1.35 + rad for px, py in dots for qx, qy, rad in placed): continue
            if any(math.hypot(px - qx, py - qy) < rad + size * .7 for px, py in dots for qx, qy, rad in avoid): continue
            pad = 10; tile_ = Image.new('RGBA', (int(w) + 2 * pad, size * 2 + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(tile_)
            d.text((pad + w / 2, pad + size), n, font=f, fill=(233, 238, 246, 255), anchor='mm', stroke_width=max(3, int(3.2 * scale)), stroke_fill=(9, 18, 33, 235))
            rot = tile_.rotate(-ang, resample=Image.BICUBIC, expand=True); im.paste(rot, (int(mx - rot.width / 2), int(my - rot.height / 2)), rot)
            placed += [(px, py, 0) for px, py in dots]; used += 1; count += 1
            break
        if count >= limit: break
    return count

# --- the overview map at the top of a list ---
FAR = [('Greenville', 34.8526, -82.3940, 3), ('Spartanburg', 34.9496, -81.9320, 3), ('Johnson City', 36.3134, -82.3535, 3), ('Gatlinburg', 35.7143, -83.5102, 2), ('Greeneville', 36.1632, -82.8310, 2), ('Newport', 35.9670, -83.1877, 1), ('Erwin', 36.1451, -82.4168, 1), ('Elizabethton', 36.3487, -82.2107, 2), ('Sevierville', 35.8681, -83.5618, 1), ('Clayton', 34.8782, -83.4010, 1)]
WEIGHT = {'Asheville': 9, 'Hendersonville': 6, 'Black Mountain': 6, 'Brevard': 5, 'Waynesville': 5, 'Boone': 5, 'Marion': 4, 'Morganton': 4, 'Burnsville': 4, 'Marshall': 4, 'Bryson City': 4, 'Sylva': 4, 'Cherokee': 4, 'Banner Elk': 4, 'Weaverville': 3, 'Lake Lure': 4, 'Saluda': 3, 'Old Fort': 4, 'Spruce Pine': 4, 'Hot Springs': 4, 'Mars Hill': 3, 'Canton': 4, 'Fletcher': 3, 'Mills River': 3, 'Cashiers': 3, 'Highlands': 3, 'Lenoir': 3, 'Rutherfordton': 3, 'Tryon': 3, 'Linville': 3, 'Montreat': 2, 'Arden': 2, 'Fairview': 2, 'Leicester': 2, 'Biltmore Forest': 1, 'Woodfin': 2, 'Candler': 2, 'Barnardsville': 2, 'Flat Rock': 2}
def towns():
    out = {n: (la, lo, w) for n, la, lo, w in FAR}
    for i, t, la, lo in P:
        if t.get('place') in ('city', 'town', 'village', 'hamlet') and t.get('name') in WEIGHT and t['name'] not in out: out[t['name']] = (la, lo, WEIGHT[t['name']])
    return sorted(((n, *v) for n, v in out.items()), key=lambda q: -q[3])

def region_map(fr, avoid=(), text=1.0, k=2):
    """avoid: circles (x, y, radius) the town names must keep clear of."""
    b = fr.box(); E = elevation(fr); img = relief(E, fr.mpp, z=1.5 * (fr.mpp / 14) ** .42, step=1e9); L = Lines(fr, k); lat = sum(b[::2]) / 2
    img = img * .92
    big = {'motorway': 5, 'trunk': 4, 'primary': 3, 'secondary': 2, 'tertiary': 1, 'motorway_link': 0}; sets = {}; pk = []; riv = []; lakes = []; span = (b[2] - b[0]) * 111
    for i, t, ids, c in W:
        h = t.get('highway'); r = big.get(h)
        if r is None and t.get('waterway') != 'river' and t.get('natural') != 'water': continue
        if c[-1, 0] < b[0] - .05 or c[0, 0] > b[2] + .05 or c[-1, 1] < b[1] - .05 or c[0, 1] > b[3] + .05: continue
        if t.get('waterway') == 'river': riv.append(c)
        elif t.get('natural') == 'water':
            if np.ptp(c[:, 0]) * 111000 > fr.mpp * 4: lakes.append(c)
        elif t.get('name') == 'Blue Ridge Parkway': pk.append(c)
        elif r and not (span > 60 and r < 2) and not (span > 110 and r < 3): sets.setdefault(r, []).append(c)
    def layer(cs, color, al, width=0, fill=False, dash=None):
        nonlocal img
        if cs: img = over(img, L.mask(cs, width, dash=dash, fill=fill), color, al)
    layer(riv, '#3B6A9C', .6, 1.6 * text); layer(lakes, '#3B6A9C', .75, fill=True)
    for r, col, al, w in ((1, '#6F87A8', .35, 1), (2, '#7C94B4', .45, 1.2), (3, '#8FA6C4', .6, 1.7), (4, '#A9BDD8', .75, 2.4), (5, '#D3DFEE', .9, 3.4)): layer(sets.get(r), col, al, w * text)
    layer(pk, '#0A1424', .5, 5 * text); layer(pk, '#E2C27A', .8, 2.1 * text)
    im = Image.fromarray(np.clip(img, 0, 255).round().astype('uint8')); d = ImageDraw.Draw(im); boxes = []
    for n, la, lo, w in towns():
        x, y = fr.xy(la, lo); size = (30 if w >= 9 else 23 if w >= 5 else 20 if w >= 3 else 18) * text
        if not (20 < x < fr.W - 20 and 20 < y < fr.H - 20): continue
        f = font(size, 650 if w >= 5 else 550); wd = f.getlength(n)
        spots = [(x + 12 * text, y - size * .5), (x - 12 * text - wd, y - size * .5), (x - wd / 2, y + 9 * text), (x - wd / 2, y - size - 10 * text)]
        if w >= 5: spots += [(x - wd / 2 + math.cos(u * math.pi / 8) * (far + wd / 2), y - size / 2 + math.sin(u * math.pi / 8) * far) for far in range(30, 190, 14) for u in (4, 5, 3, 6, 2, 12, 11, 13, 10, 14, 7, 1, 9, 15, 0, 8)]     # a big town may stand a little off its dot when pins crowd it
        for ax, ay in spots:
            q = (ax - 7, ay - 5, ax + wd + 7, ay + size + 5)
            if q[0] < 8 or q[2] > fr.W - 8 or q[1] < 8 or q[3] > fr.H - 8: continue
            if any(q[0] < z[2] and q[2] > z[0] and q[1] < z[3] and q[3] > z[1] for z in boxes): continue
            if any(max(q[0] - cx, 0, cx - q[2]) ** 2 + max(q[1] - cy, 0, cy - q[3]) ** 2 < cr * cr for cx, cy, cr in avoid): continue
            if not any(math.hypot(x - cx, y - cy) < cr * .8 for cx, cy, cr in avoid): d.ellipse([x - 3.4 * text, y - 3.4 * text, x + 3.4 * text, y + 3.4 * text], fill=(214, 224, 238), outline=(9, 18, 33), width=1)
            d.text((ax, ay + size * .5), n, font=f, fill=(222, 230, 241), anchor='lm', stroke_width=max(2, int(3 * text)), stroke_fill=(9, 18, 33)); boxes.append(q); break
    return im
