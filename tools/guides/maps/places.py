"""Where each place is, and where you park for it.

Order of trust: a point given in the entry itself, a hand-placed point (FIX, each with its source), the place's name in OpenStreetMap,
its street address (OpenStreetMap address lookup, then the US Census address file). A lot without a point of its own is the parking area
OpenStreetMap shows next to the place. Lookups are kept in <work folder>/geo_cache.json and census_cache.json.

Usage: python3 tools/guides/maps/places.py            writes content/guides/coords.json and prints what still needs a hand-placed point
"""
import json, os, re, subprocess, sys, time, unicodedata, urllib.parse
import numpy as np
from terrain import HERE, ROOT, P, W, dist

G = ROOT + '/content/guides/'
LISTS = ['casual-family-dining', 'fine-dining', 'coffee-breakfast', 'hikes-easy', 'hikes-medium', 'hikes-hard', 'arts-culture', 'family-fun',
         'breweries-wineries', 'rainy-day', 'shopping', 'happy-hours', 'must-do', 'girls-weekend', 'guys-weekend']
UA = 'guide-map-builder/1.0'

# Hand-placed points. pos: the door. lot: where to park. area: no fixed address, the map shows the neighborhood only.
FIX = {
    'fine-dining/montgomery-sky-farm': dict(area=(35.6865, -82.7090), src='Turkey Creek Road, Leicester (road in OpenStreetMap). The farm sends its address after you book'),
    'fine-dining/the-dining-room-inn-on-biltmore': dict(pos='The Inn on Biltmore Estate', lot=(35.55877, -82.58224), src='osm w435580899, lot w830182893'),
    'fine-dining/bevs-steak': dict(lot=(35.61672, -82.32030), src='entry: the public lot behind the building, between Cherry Street and Broadway'),
    'coffee-breakfast/sunny-point-cafe': dict(lot=(35.57890, -82.58878), src='entry: directly across Haywood Road from the cafe'),
    'casual-family-dining/the-bush-farmhouse': dict(lot=(35.61700, -82.31725), src='osm Sutton Avenue w863207875 at South Ridgeway Avenue'),
    'arts-culture/river-arts-district': dict(pos=(35.58238, -82.56449), src='osm address, 342 Depot Street'),
    'girls-weekend/asheville-rooftop-bar-tours': dict(pos=(35.59578, -82.55384), lot=(35.59578, -82.55384), lot_only=True, src='osm Rankin Avenue garage w202105397. The guide sends the meeting point that morning'),
    'must-do/biltmore-house-titanic': dict(pos='Biltmore House', lot=(35.54221, -82.54913), src='osm Walking Lot B w320222862'),
    'must-do/blue-ridge-parkway-craggy-gardens': dict(pos=(35.70325, -82.37740), lot=(35.70425, -82.37363), src='osm Craggy Dome Overlook w97110816'),
    'must-do/mount-mitchell-summit': dict(pos=(35.76496, -82.26517), lot=(35.76690, -82.26484), src='osm summit tower, summit parking w125685526'),
    'must-do/chimney-rock-hickory-nut-falls': dict(pos=(35.43273, -82.25031), lot=(35.43270, -82.24965), src='osm Chimney Rock n891127575, end of Chimney Rock Park Road w75489501'),
    'must-do/mile-high-swinging-bridge': dict(pos=(36.09500, -81.83225), lot=(36.09595, -81.83159), src='osm bridge w131358196, Top Shop lot w131356824'),
    'must-do/dupont-forest-waterfalls': dict(pos=(35.20183, -82.62343), lot=(35.20297, -82.61917), src='osm Hooker Falls n551857993, lot w275490323'),
    'must-do/river-arts-district': dict(pos=(35.58605, -82.56590), src='osm North Carolina Glass Center'),
    'rainy-day/titanic-the-human-story': dict(pos=(35.55038, -82.55935), lot=(35.55095, -82.55974), src='osm Lioncrest w435580898, lot w435580892'),
    'breweries-wineries/biltmore-winery': dict(pos=(35.55565, -82.58295), lot=(35.55434, -82.58251), src='osm Antler Hill Village n4333123501, biltmore.com estate map'),
    'breweries-wineries/marked-tree-vineyard': dict(pos=(35.31358, -82.36428), src='US Census address file, 623 Deep Gap Rd'),
    'breweries-wineries/stone-ashe-vineyards': dict(pos=(35.41175, -82.39600), src='US Census address file, 736 Green Mountain Rd'),
    'family-fun/sliding-rock': dict(pos=(35.31108, -82.78663), lot=(35.31208, -82.78786), src='osm n2727786885, lot w267310952'),
    'family-fun/adventure-center-asheville': dict(pos=(35.59308, -82.58350), lot=(35.59310, -82.58332), src='osm lot w1303299097'),
    'family-fun/elijah-mountain-gem-mine': dict(pos=(35.32443, -82.50382), src='osm w1094391690'),
    'family-fun/black-bear-snow-tubing': dict(pos=(35.38593, -82.29567), src='US Census address file, 373 Kerr Rd'),
    'family-fun/great-smoky-mountains-railroad': dict(lot=(35.42937, -83.44789), src='osm railroad parking w272607902'),
    'family-fun/wnc-nature-center': dict(lot=(35.57991, -82.49380), src='osm lot w265696787'),
    'family-fun/zen-tubing': dict(pos=(35.49541, -82.59073), src='the tourism office listing, 1648 Brevard Road'),
    'happy-hours/tall-johns': dict(street=True, src='street parking on Montford Avenue'),
    'happy-hours/leos-house-of-thirst': dict(street=True, src='its own lot at the building, entered from Greenbriar Road w117355586'),
    'breweries-wineries/burial-forestry-camp': dict(pos=(35.56320, -82.53711), src='osm w987463585'),
    'hikes-medium/crabtree-falls': dict(lot=(35.81268, -82.14374), src='osm lot w267775045 beside the old visitor center'),
    'girls-weekend/drip-sauna': dict(pos=(35.62970, -82.60423), lot=(35.62961, -82.60330), src='osm n12468964238, foot of Flow State Vista w1347998091'),
    'girls-weekend/goat-yoga-asheville-wellness-tours': dict(pos=(35.56322, -82.68840), src='osm and US Census address, 984 Monte Vista Rd'),
    'girls-weekend/asheville-wine-tours': dict(home=True, src=''),
    'girls-weekend/blue-ghost-firefly-night-tour': dict(area=(35.3885, -82.6210), src='Mills River valley. The meeting point goes to ticket holders only'),
    'guys-weekend/french-broad-adventures-rafting': dict(pos=(35.84405, -82.72361), src='osm Good Adventures Lane w16655126'),
    'guys-weekend/adventure-mountain-off-road-tours': dict(pos=(35.74946, -82.46116), src='US Census address file, 369 Paint Fork Rd'),
    'guys-weekend/french-broad-adventures-canyoneering': dict(pos=(35.59805, -82.59933), src='US Census address file, 103 Westside Dr'),
    'guys-weekend/ride-kanuga-bike-park': dict(pos=(35.26765, -82.51406), src='US Census address file, 1249 Kanuga Lake Rd'),
    'guys-weekend/southern-appalachian-anglers': dict(home=True, src=''),
    'guys-weekend/damn-good-beer-bus': dict(home=True, src=''),
    'happy-hours/hell-or-high-water': dict(pos=(35.61639, -82.31981), lot=(35.61543, -82.31887), src='osm name, gravel lot on NC 9 just south of the tracks'),
    'shopping/haywood-road-vintage-crawl': dict(lot=(35.57748, -82.59222), src='osm address, 714 Haywood Road'),
    'shopping/downtown-black-mountain': dict(lot=(35.61863, -82.32018), src='osm Town Square lot w996730815'),
}

# Public garages and lots that several entries send people to. The street address in the entry decides, so every map pins the same spot.
SHARED = {
    '11 sears aly': (35.59356, -82.55473, 'osm w827504557, Sears Alley deck'),
    '45 federal aly': (35.58875, -82.55574, 'osm w1258399745, Ironwood garage'),
    '61 s lexington ave': (35.59277, -82.55163, 'osm w1390547953, Biltmore Avenue garage'),
    '45 wall st': (35.59471, -82.55633, 'osm w202110619, Wall Street garage'),
    '12 rankin ave': (35.59578, -82.55384, 'osm w202105397, Rankin Avenue garage'),
    '152 9': (35.61543, -82.31887, 'gravel public lot on NC 9, just south of the tracks'),
    '714 haywood rd': (35.57748, -82.59222, 'osm address, 714 Haywood Road'),
}
def shared(pk):
    m = re.match(r'\s*(\d+)\s+([^,]+)', pk.get('address') or ''); m = m or re.search(r'(\d+)\s+([^,]+)$', pk.get('name') or '')
    return SHARED.get(m.group(1) + ' ' + short(m.group(2)).replace('alley', 'aly')) if m else None

def norm(s): return re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFKD', s.lower().replace('&', ' and ').replace('’', "'")).encode('ascii', 'ignore').decode().replace("'", '')).strip()
NAMES, ADDR, LOTS, GARAGES = {}, {}, [], {}
def plain(s): return ' '.join(w for w in norm(s).split() if w not in ('public', 'parking', 'garage', 'deck', 'lot', 'county', 'city', 'the', 'at'))
AB = {'street': 'st', 'avenue': 'ave', 'road': 'rd', 'drive': 'dr', 'highway': 'hwy', 'boulevard': 'blvd', 'lane': 'ln', 'south': 's', 'north': 'n', 'east': 'e', 'west': 'w', 'court': 'ct', 'circle': 'cir', 'place': 'pl', 'us': '', 'nc': ''}
def short(s): return ' '.join(w for w in (AB.get(x, x) for x in norm(s).split()) if w)
for i, t, la, lo in P:
    if t.get('name'): NAMES.setdefault(norm(t['name']), []).append((la, lo, i))
    if t.get('addr:housenumber') and t.get('addr:street'): ADDR.setdefault((t['addr:housenumber'].strip(), short(t['addr:street'])), []).append((la, lo, i))
for i, t, ids, c in W:
    m = (float(c[:, 0].mean()), float(c[:, 1].mean()), i)
    if t.get('name') and not t.get('highway'): NAMES.setdefault(norm(t['name']), []).append(m)
    if t.get('addr:housenumber') and t.get('addr:street'): ADDR.setdefault((t['addr:housenumber'].strip(), short(t['addr:street'])), []).append(m)
    if t.get('amenity') == 'parking' and len(c) > 3:
        LOTS.append((i, t, c, m))
        if t.get('name'): GARAGES.setdefault(plain(t['name']), []).append(m)

def cached(name):
    f = f'{HERE}/{name}'; return f, json.load(open(f)) if os.path.exists(f) else {}
NF, NC = cached('geo_cache.json'); CF, CC = cached('census_cache.json')
def nominatim(q):
    if q in NC: return NC[q]
    time.sleep(1.3)
    r = subprocess.run(['curl', '-s', '-m', '30', '-A', UA, 'https://nominatim.openstreetmap.org/search?format=jsonv2&limit=3&countrycodes=us&addressdetails=1&q=' + urllib.parse.quote_plus(q)], capture_output=True, text=True).stdout
    try: d = json.loads(r)
    except Exception: return []
    NC[q] = [dict(lat=float(x['lat']), lon=float(x['lon']), name=x.get('display_name', '')[:140], kind=f"{x.get('category')}/{x.get('type')}", hn=(x.get('address') or {}).get('house_number')) for x in d]
    json.dump(NC, open(NF, 'w'), indent=0); return NC[q]
def census(a):
    if a in CC: return CC[a]
    r = subprocess.run(['curl', '-s', '-m', '40', '-A', UA, 'https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?benchmark=Public_AR_Current&format=json&address=' + urllib.parse.quote_plus(a)], capture_output=True, text=True).stdout
    time.sleep(.6)
    try: m = json.loads(r)['result']['addressMatches']
    except Exception: return []
    CC[a] = [(x['coordinates']['y'], x['coordinates']['x'], x['matchedAddress']) for x in m]; json.dump(CC, open(CF, 'w'), indent=0); return CC[a]
def split(a):
    a = re.sub(r'\(.*?\)', '', a or ''); m = re.search(r'\b(\d+)\s+([^,]+),(?:\s*(?:Suite|Unit|Floor|#|Ste)[^,]*,)?.*?\b([A-Z][A-Za-z .]+),?\s+(NC|SC|TN)\b(?:\s+(\d{5}))?', a)
    return m.groups() if m else None
def by_address(a):
    s = split(a)
    if not s: return None
    hn, st, city, state, z = s; st = re.sub(r'\s*#.*$', '', st).strip()
    r = nominatim(f'{hn} {st}, {city}, {state}' + (f' {z}' if z else '')); exact = [x for x in r if x['hn'] == hn]
    if exact: return (exact[0]['lat'], exact[0]['lon'], 'address')
    hit = ADDR.get((hn, short(st)))
    if hit: return (hit[0][0], hit[0][1], 'address ' + hit[0][2])
    c = [x for x in census(f'{hn} {st}, {city}, {state}' + (f' {z}' if z else '')) if x[2].startswith(hn + ' ')]
    if c and short(st).split()[0].upper()[:4] in c[0][2].upper(): return (c[0][0], c[0][1], 'census')
    return (r[0]['lat'], r[0]['lon'], 'street only') if r else None
def by_name(n, near=None, reach=400):
    for k in (norm(n), norm(re.split(r'[,:]| and ', n)[0])):
        best = [b for b in NAMES.get(k, []) if not near or dist(b[:2], near[:2]) < reach]
        if near and best: best.sort(key=lambda b: dist(b[:2], near[:2]))
        if best: return best[0]
def garage(names, near, reach=1300):
    """A parking area OpenStreetMap knows by the name the entry uses."""
    for n in names:
        best = sorted((dist(b[:2], near[:2]), b) for b in GARAGES.get(plain(n), []) if plain(n)) if n else []
        if best and best[0][0] < reach: return best[0][1]
def lot_near(p, reach=90):
    """The parking area whose edge is nearest to a point."""
    best = None
    for i, t, c, m in LOTS:
        if abs(m[0] - p[0]) > .004 or abs(m[1] - p[1]) > .005 or t.get('access') in ('private', 'no'): continue
        d = min(dist(p, q) for q in c)
        if d < reach and (best is None or d < best[0]): best = (d, m)
    return best and best[1]

def main():
    out, todo = {}, []
    for s in LISTS:
        f = G + s + '.json'
        if not os.path.exists(f): continue
        for p in json.load(open(f, encoding='utf-8'))['places']:
            k = f"{s}/{p['id']}"; fx = FIX.get(k, {}); pk = p.get('parking') or {}; row = {}
            if fx.get('home'): out[k] = dict(mode='home'); continue
            if fx.get('area'): out[k] = dict(mode='area', pos=fx['area'], src=fx['src']); continue
            if s.startswith('hikes'):
                if fx.get('lot'): out[k] = dict(mode='trail', lot=fx['lot'], src=fx['src'])
                elif pk.get('lat'): out[k] = dict(mode='trail', lot=(pk['lat'], pk['lng']), src=pk.get('coords_from') or 'entry')
                else: todo.append((k, 'hike without a lot'))
                continue
            a = None if isinstance(fx.get('pos'), tuple) else by_address(p.get('address') or '')
            if isinstance(fx.get('pos'), tuple): pos = (*fx['pos'], fx['src'])
            elif isinstance(fx.get('pos'), str): pos = by_name(fx['pos'])
            else:
                n = by_name(p['name'], a); pos = n or a
                if not pos or pos[2] == 'street only': todo.append((k, f"place: {p.get('address')} -> {pos}"))
            if not pos: continue
            same = split(pk.get('address') or '') and split(p.get('address') or '') and split(pk['address'])[:2] == split(p['address'])[:2]
            if fx.get('street'): lot = (*pos[:2], fx['src'])
            elif isinstance(fx.get('lot'), tuple): lot = (*fx['lot'], fx['src'])
            elif shared(pk): lot = shared(pk)
            elif pk.get('lat'): lot = (pk['lat'], pk['lng'], pk.get('coords_from') or 'entry')
            else:
                lot = garage((pk.get('near'), re.split(r'[,:]', pk.get('name') or '')[0]), pos)
                la = None if same or lot else by_address(pk.get('address') or '')
                if la: lot = by_name(pk.get('near') or '', la, 150) or by_name(pk.get('name') or '', la, 150); lot = lot or lot_near(la, 60) or la
                if not lot: lot = lot_near(pos)
                if not lot: todo.append((k, f"lot: {pk.get('name')} | {pk.get('near')} (using the door)")); lot = pos
            out[k] = dict(mode='street', pos=[round(pos[0], 5), round(pos[1], 5)], pos_from=str(pos[2]), lot=[round(lot[0], 5), round(lot[1], 5)], lot_from=str(lot[2]), **({'lot_only': True} if fx.get('lot_only') else {}))
    json.dump(out, open(G + 'coords.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(len(out), 'places'); [print('  LOOK AT', *t) for t in todo]
if __name__ == '__main__': main()
