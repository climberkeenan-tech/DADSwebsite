"""The Top 10 pages: one page per list, the page that leads to them, and the row of cards on the homepage.
build_site.py calls this file. The data is in content/guides/:

  index.json    the 13 lists in order, the words on each cover, the roads-after-the-storm block, how the lists were made
  <list>.json   ten places, three more, and the questions (hikes: one file per level)
  coords.json   where each place and its parking are           maps.json    pins, walks and trails for the maps
  photos.json   the photos with their credits                  icons.json   the icon of each place

The pages load css/guides.css and js/guides.js. Without the script every word is still on the page: all three hike levels,
every fact and every map. The script adds the level switch, the moving lines and the dot that runs along the trail."""
import html
import json
import math
import re
from pathlib import Path
from urllib.parse import quote

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / 'content' / 'guides'


def load(name):
    return json.loads((DATA / f'{name}.json').read_text(encoding='utf-8'))


X = load('index')
ICON, MAPS, SPOTS, PHOTO = load('icons'), load('maps'), load('coords'), load('photos')
LISTS = X['lists']
for li in LISTS:
    li['parts'] = [{**load(lv['file']), 'level': lv, 'key': lv['file']} for lv in li['levels']] if 'levels' in li else [{**load(li['slug']), 'level': None, 'key': li['slug']}]
    for part in li['parts']:
        assert len(part['places']) == 10, part['key']

FACTS = {'hours': ('Hours', 'clock'), 'price': ('Price', 'currency-dollar'), 'fee': ('Fee', 'ticket'), 'booking': ('Booking', 'calendar-check'), 'time_needed': ('Time needed', 'hourglass-medium'),
         'best_time': ('Best time', 'star'), 'season': ('Season', 'calendar-dots'), 'kids': ('Kids', 'baby'), 'dogs': ('Dogs', 'dog'), 'food': ('Food', 'fork-knife'), 'weather': ('If it rains', 'cloud-sun'),
         'winter': ('In winter', 'snowflake'), 'limits': ('Limits', 'info'), 'safety': ('Safety', 'warning'), 'wear': ('What to wear', 'boot'), 'toilets': ('Toilets', 'toilet'), 'signal': ('Phone signal', 'cell-signal-medium')}
TOP_FACTS = ('hours', 'price', 'fee', 'booking', 'time_needed')
PICKS_ICON = {'Order this': 'fork-knife', 'Do this': 'flag', 'See this': 'star', 'Shop for': 'ticket', 'Drink this': 'fork-knife', 'Play this': 'flag'}
KIND = {'casual-family-dining': 'Restaurant', 'fine-dining': 'Restaurant', 'coffee-breakfast': 'CafeOrCoffeeShop', 'shopping': 'Store', 'happy-hours': 'BarOrPub', 'breweries-wineries': 'Brewery'}
TYPE = {'point-lookout-vineyards': 'Winery', 'marked-tree-vineyard': 'Winery', 'stone-ashe-vineyards': 'Winery', 'biltmore-winery': 'Winery', 'grove-arcade': 'ShoppingCenter', 'downtown-black-mountain': 'TouristAttraction', 'tall-johns': 'Restaurant', 'bears-smokehouse-bbq': 'Restaurant'}      # not what its list says
OSM = 'https://www.openstreetmap.org/copyright'
NAME = json.loads((REPO / 'content' / 'content.json').read_text(encoding='utf-8'))['property']['name']
PARKWAY = 'https://www.nps.gov/blri/planyourvisit/roadclosures.htm'


def esc(s):
    """Text for the page: curly quotes, and the characters HTML needs escaped. Addresses go through it too and hold no quotes."""
    s = re.sub(r"(?<=\w)'|'(?=\d0s\b)", '\u2019', str(s)); s = re.sub(r"(?<=\s)'(?=\w)|^'(?=\w)", '\u2018', s).replace("'", '\u2019')
    s = re.sub(r'(^|[\s(\[/])"', '\\1\u201c', s).replace('"', '\u201d')
    return html.escape(s, quote=True)


def txt(s):
    """Running text: esc(), with phone numbers to tap and email addresses that Cloudflare leaves readable (its email_off marks)."""
    s = re.sub(r'\((\d{3})\) (\d{3})-(\d{4})', r'<a class="tel" href="tel:+1\1\2\3">\g<0></a>', esc(s))
    return re.sub(r'[\w.+-]+@[\w-]+\.[\w.-]*\w', r'<!--email_off--><a class="tel mail" href="mailto:\g<0>">\g<0></a><!--/email_off-->', s)


def out(href, label, cls=''):
    """A link to another site: new tab, with the notice for screen readers on the shared note at the foot of the page."""
    return f'<a{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} href="{esc(href)}" target="_blank" rel="noopener" aria-describedby="new-tab">{label}</a>'


# ---------------------------------------------------------------- icons
class Sprite:
    """Each page carries only the icons it uses, once, at the very end of the page."""
    def __init__(self): self.used = []

    def __call__(self, name, cls=''):
        assert name in ICON['svg'], f'no icon called {name}'
        if name not in self.used: self.used.append(name)
        return f'<svg class="i{" " + cls if cls else ""}" viewBox="0 0 256 256" aria-hidden="true" focusable="false"><use href="#i-{name}"/></svg>'

    def html(self):
        return ('  <!-- Phosphor Icons, https://phosphoricons.com, MIT License, Copyright (c) 2023 Phosphor Icons -->\n  <svg class="sprite" aria-hidden="true" focusable="false">'
                + ''.join(f'<symbol id="i-{n}" viewBox="0 0 256 256">{ICON["svg"][n]}</symbol>' for n in sorted(self.used)) + '</svg>\n')


def peaks(n):
    """One, two or three mountain tops for the three levels."""
    shape = {1: 'M4 40 22 14 40 40', 2: 'M2 40 17 18 27 32M20 40 37 8 58 40', 3: 'M2 40 14 22 23 33M16 40 34 6 48 30M40 40 53 17 70 40'}[n]
    w = {1: 44, 2: 60, 3: 72}[n]
    return f'<svg class="peaks" viewBox="0 0 {w} 46" width="{w}" height="46" aria-hidden="true" focusable="false"><path d="{shape}" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'


# ---------------------------------------------------------------- driving times
def minutes(key):
    """Minutes from the house by car, or None where somebody comes to the house or a guide sets the meeting point."""
    d = MAPS['drives'].get(key)
    if key in X['drive_set']: return X['drive_set'][key]
    return None if not d or key in X['no_map'] else max(5, round((d[0] + X['house_extra_minutes']) / 5) * 5)


def short(n):
    h, m = divmod(n, 60)
    return f'{m} min' if not h else f'{h} hr' + (f' {m} min' if m else '')


def words(n):
    h, m = divmod(n, 60)
    return f'about {m} minutes' if not h else f"about {h} hour{'s' if h > 1 else ''}" + (f' {m} minutes' if m else '')


# ---------------------------------------------------------------- photos
def img(name, up, sizes, cls='', eager=False, alt=None):
    p = PHOTO['photos'][name]; base = f'{up}assets/img/guides/photo-{name}-'
    return (f'<img{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} src="{base}{p["sizes"][0]}.webp" srcset="{", ".join(f"{base}{s}.webp {s}w" for s in p["sizes"])}" sizes="{sizes}" '
            f'width="{p["w"]}" height="{p["h"]}" alt="{esc(p["alt"] if alt is None else alt)}" style="object-position:{p["focus"]};background-color:{p["color"]}" '
            + ('fetchpriority="high" decoding="async">' if eager else 'loading="lazy" decoding="async">'))


def credit(name):
    p = PHOTO['photos'][name]
    lic = '' if not p.get('license') else f', {out(p["license_url"], esc(p["license"]))}' if p.get('license_url') else f', {esc(p["license"])}'
    return f'{esc(p["caption"])}. Photo: {out(p["url"], esc(p["credit"]))}{lic}'


def cover(li):
    return li['photo']


# ---------------------------------------------------------------- the cards that lead to the lists
def top_names(li):
    if 'levels' in li: return 'Ten easy, ten medium, ten hard, with trail maps and parking'
    n = [short_name(p) for p in li['parts'][0]['places'][:3]]
    return f'{n[0]}, {n[1]}, {n[2]} and 7 more'


def short_name(p):
    return X['short_names'].get(p['name'], p['name'])


def card(li, folder, up, ic, sizes, tag='li', cls=''):
    levels = '' if 'levels' not in li else '<span class="tt-card__levels" aria-hidden="true">' + ''.join(f'<span>{peaks(n)}</span>' for n in (1, 2, 3)) + '</span>'
    return (f'<{tag} class="tt-card{" " + cls if cls else ""}"><a href="{folder}{li["slug"]}/">{img(cover(li), up, sizes, alt="")}'
            f'<span class="tt-card__icon">{ic(li["icon"])}</span>{levels} <span class="tt-card__body"><span class="tt-card__title"><span class="tt-card__ten">Top 10</span> {esc(li["name"])}</span> '
            f'<span class="tt-card__text">{esc(top_names(li))}</span></span></a></{tag}>')


def arrows(ic):
    """Two round buttons for a mouse. The script shows them."""
    return f'<p class="tt-arrows" hidden><button type="button" data-rail="-1" aria-label="Lists to the left">{ic("arrow-right")}</button><button type="button" data-rail="1" aria-label="Lists to the right">{ic("arrow-right")}</button></p>'


def home_block():
    """The row of cards on the homepage. It brings its own few icons."""
    ic = Sprite(); sizes = '(min-width: 62em) 20rem, 70vw'
    cards = '\n          '.join(card(li, 'guides/', '', ic, sizes) for li in LISTS)
    return f'''
      <div class="tt-home reveal">
        <div class="wrap tt-home__head">
          <h3 class="tt-home__title"><span class="tt-home__ten">Top 10</span> lists for your stay</h3>
          <p class="tt-home__lead">{esc(X['teaser'])}</p>
          {arrows(ic)}
        </div>
        <ul class="tt-rail" data-rail-row tabindex="0" aria-label="The Top 10 lists">
          {cards}
        </ul>
        <p class="wrap tt-home__all"><a class="text-link" href="guides/">All Top 10 lists</a></p>
        <details class="wrap credits" data-ed-ignore><summary>Photo credits</summary> <ul>{shot_credits(cover(li) for li in LISTS)}</ul></details>
{ic.html()}      </div>
      '''


# ---------------------------------------------------------------- maps
def pct(v, whole):
    return f'{100 * v / whole:.2f}%'


def arc(a, b):
    """A thin curve from Swannanoa to a pin, bent upward."""
    dx, dy = b[0] - a[0], b[1] - a[1]; lift = min(150, .22 * math.hypot(dx, dy)); mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - lift
    return f'M{a[0]:.0f} {a[1]:.0f}Q{mx:.0f} {my:.0f} {b[0]:.0f} {b[1]:.0f}'


HOME_SIDE = {'hikes-hard': ('r', 'r'), 'hikes-medium': ('r', 'r'), 'casual-family-dining': (None, 'l'), 'breweries-wineries': (None, 't'),
             'girls-weekend': (None, 'b'), 'shopping': (None, 'b')}      # (wide map, narrow map), set by eye: the sum in home_side() does not know where the town names are


def home_side(home, pins, scale, width, pin):
    """Which side of the blue dot the word Swannanoa goes on: inside the map, and not under a bubble. Sizes in pixels on the smallest screen that shows this map."""
    x, y = home[0] * scale, home[1] * scale; best = None
    for side, b in (('r', (x + 12, y - 10, x + 80, y + 10)), ('l', (x - 80, y - 10, x - 12, y + 10)), ('b', (x - 34, y + 13, x + 34, y + 33)), ('t', (x - 34, y - 33, x + 34, y - 13))):
        cost = 60 * (max(0, 6 - b[0]) + max(0, b[2] - width + 6))
        for q in pins:
            if q: cost += max(0, min(b[2], q[0] * scale + pin / 2) - max(b[0], q[0] * scale - pin / 2)) * max(0, min(b[3], q[1] * scale + pin / 2) - max(b[1], q[1] * scale - pin / 2))
        if best is None or cost < best[0] - 1: best = (cost, side)
    return best[1]


def board_map(part, up, ic):
    """The overview map with ten bubbles. Links here repeat the list beside it, so this block is hidden from screen readers and from the Tab key."""
    r = MAPS['regions'][part['key']]; W = {'wide': (2000, 1200), 'narrow': (900, 1000)}; pins, lines = [], {'wide': [], 'narrow': []}
    for n, p in enumerate(part['places'], 1):
        a, b = r['wide']['pins'][n - 1], r['narrow']['pins'][n - 1]
        if not a or not b: continue
        key = f'{part["key"]}/{p["id"]}'
        for k, q in (('wide', a), ('narrow', b)):
            if math.hypot(q[0] - q[2], q[1] - q[3]) > 6: lines[k].append(f'<path class="lead" d="M{q[2]:.0f} {q[3]:.0f}L{q[0]:.0f} {q[1]:.0f}"/><circle class="spot" cx="{q[2]:.0f}" cy="{q[3]:.0f}" r="6"/>')
            lines[k].append(f'<path class="arc" pathLength="1" style="--n:{n}" d="{arc(r[k]["home"], q)}"/>')
        style = f'--wx:{pct(a[0], 2000)};--wy:{pct(a[1], 1200)};--nx:{pct(b[0], 900)};--ny:{pct(b[1], 1000)};--n:{n}'
        pins.append(f'<a class="pin" href="#{p["id"]}" tabindex="-1" data-for="{p["id"]}" style="{style}">{f"<strong>{n}</strong>" if part["level"] else f"{ic(icon_of(part, p))}<b>{n}</b>"}</a>')
    layer = ''.join(f'<svg class="board__lines board__lines--{k}" viewBox="0 0 {W[k][0]} {W[k][1]}" focusable="false">{"".join(lines[k])}</svg>' for k in lines)
    h = f'--wx:{pct(r["wide"]["home"][0], 2000)};--wy:{pct(r["wide"]["home"][1], 1200)};--nx:{pct(r["narrow"]["home"][0], 900)};--ny:{pct(r["narrow"]["home"][1], 1000)}'
    m = f'{up}assets/img/guides/map-{part["key"]}'; sides = HOME_SIDE.get(part['key'], (None, None))
    return f'''<div class="board__map" aria-hidden="true" data-ed-ignore>
          <picture><source media="(min-width: 78em)" srcset="{m}-wide.webp" width="2000" height="1200"><img src="{m}-narrow.webp" width="900" height="1000" alt="" loading="lazy" decoding="async"></picture>
          {layer}
          <span class="home home--w{sides[0] or home_side(r["wide"]["home"], r["wide"]["pins"], 1120 / 2000, 1120, 42)} home--n{sides[1] or home_side(r["narrow"]["home"], r["narrow"]["pins"], 280 / 900, 280, 26)}" style="{h}"><i></i><b>Swannanoa</b></span>
          {''.join(pins)}
        </div>'''


def spark(ft, w=120, h=30):
    """A small elevation line for the list of hikes."""
    lo, hi = min(ft), max(ft); span = max(hi - lo, 1); q = ft[::3]
    return f'<svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path d="M' + 'L'.join(f'{i * w / (len(q) - 1):.0f} {h - 2 - (v - lo) / span * (h - 5):.1f}' for i, v in enumerate(q)) + '"/></svg>'


def icon_of(part, p):
    return 'mountains' if part['level'] else ICON['places'][part['key']][p['id']]


def where_from(key):
    n = minutes(key)
    return X['no_map'][key] if key in X['no_map'] else f'{words(n)[0].upper() + words(n)[1:]} from the house'


def board(part, up, ic, title, intro=''):
    rows = []
    for n, p in enumerate(part['places'], 1):
        key = f'{part["key"]}/{p["id"]}'; m = minutes(key); drive = f'<span class="row__min">{short(m)} <span class="row__by">drive</span></span>' if m else f'<span class="row__min row__min--none">{esc(X["no_map"][key])}</span>'
        if part['level']:
            h = p['hike']; t = h['time'][0].lower() + h['time'][1:]
            mid = f'<span class="row__kind"><span class="row__walk">{t} on foot</span> <span class="nowrap">{h["miles"]:g} mi, {h["gain_ft"]:,} ft up</span></span>'; pic = spark(MAPS['hikes'][key]['ft'])
        else:
            mid = f'<span class="row__kind">{esc(p["kind"])}</span>'; pic = ''
        rows.append(f'<li><a class="row" href="#{p["id"]}" data-for="{p["id"]}"><span class="row__num" data-ed-fixed>{n}</span> <span class="row__name">{esc(short_name(p))}</span> {mid}{pic} {drive}</a></li>')
    return f'''      <section class="board on-dark" aria-labelledby="{part['key']}-board">
        {board_map(part, up, ic)}
        <div class="board__list">
          <h2 class="board__title" id="{part['key']}-board">{title}</h2>
{intro}          <ol class="rows">
            {(chr(10) + '            ').join(rows)}
          </ol>
          <p class="board__note">{"Time on foot is the whole hike for an ordinary walker, breaks included. " if part['level'] else ""}Drive times start at the house, {NAME}.</p>
        </div>
        <p class="board__osm" data-ed-ignore>{out(OSM, '&copy; OpenStreetMap')}</p>
      </section>'''


def tile(part, p, up, ic):
    """The street map of one place, with a gold P where to park and a dotted walk to the door."""
    key = f'{part["key"]}/{p["id"]}'; t = MAPS['tiles'].get(key)
    if not t:
        return f'<div class="tile tile--home" aria-hidden="true" data-ed-ignore><span class="tile__big">{ic(icon_of(part, p))}</span><span class="tile__say">{esc(X["no_map"][key])}</span></div>'
    x, y = t.get('pin') or (480, 360); at = lambda q: f'--x:{pct(q[0], 960)};--y:{pct(q[1], 720)}'
    walk = ''
    if t.get('walk') and t.get('lot'):
        i = f'w-{p["id"]}'
        walk = (f'<svg class="tile__walk" viewBox="0 0 960 720" focusable="false"><mask id="{i}" maskUnits="userSpaceOnUse" x="0" y="0" width="960" height="720"><path class="draw" pathLength="1" d="{t["walk"]}"/></mask>'
                f'<g mask="url(#{i})"><path class="under" d="{t["walk"]}"/><path class="dots" d="{t["walk"]}"/></g></svg>')
    lot = '' if not t.get('lot') else f'<span class="tile__p" style="{at(t["lot"])}">P</span>'
    glow = ' tile--area' if t.get('area') else ''
    return (f'<div class="tile{glow}" aria-hidden="true" data-ed-ignore><img src="{up}assets/img/guides/{part["key"]}--{p["id"]}.webp" width="960" height="720" alt="" loading="lazy" decoding="async">'
            f'{walk}{lot}<span class="tile__pin" style="{at((x, y))}">{ic(icon_of(part, p))}</span></div>')


def place_labels(marks, start, W=1280, H=960):
    """Which side of its dot each name goes on, so names do not cover each other, the P or the edge. Two sizes: a phone and a wide screen.
    A name that has no free side on a phone is left out there. Its dot stays."""
    res = [{'wide': None, 'slim': None} for _ in marks]
    for size, scale, fs in (('wide', 420 / W, 13.5), ('slim', 318 / W, 12)):
        boxes = [(start[0] * scale - 15, start[1] * scale - 15, start[0] * scale + 15, start[1] * scale + 15)] + [(m['x'] * scale - 6, m['y'] * scale - 6, m['x'] * scale + 6, m['y'] * scale + 6) for m in marks]
        order = sorted(range(len(marks)), key=lambda i: (not marks[i].get('goal'), -marks[i]['ft']))
        for i in order:
            m = marks[i]; w = len(m['name']) * fs * .56 + 14; h = fs * 1.9; x, y = m['x'] * scale, m['y'] * scale; best = None
            for side, b in (('r', (x + 9, y - h / 2, x + 9 + w, y + h / 2)), ('l', (x - 9 - w, y - h / 2, x - 9, y + h / 2)), ('t', (x - w / 2, y - 9 - h, x + w / 2, y - 9)), ('b', (x - w / 2, y + 9, x + w / 2, y + 9 + h))):
                off = max(0, 4 - b[0]) + max(0, b[2] - W * scale + 4) + max(0, 4 - b[1]) + max(0, b[3] - H * scale + 4)
                hit = sum(max(0, min(b[2], c[2]) - max(b[0], c[0])) * max(0, min(b[3], c[3]) - max(b[1], c[1])) for k, c in enumerate(boxes) if k != i + 1)
                cost = off * 60 + hit
                if best is None or cost < best[0] - 1: best = (cost, side, b)
            if size == 'slim' and best[0] > 90 and i != order[0]: continue
            res[i][size] = best[1]; boxes.append(best[2])
    return res


def trail(part, p, up):
    """The trail map with the line that draws itself, and the climb under it."""
    key = f'{part["key"]}/{p["id"]}'; t = MAPS['hikes'][key]; h = p['hike']; W, H = 1280, 960; ft = t['ft']; lo, hi = min(ft), max(ft); span = max(hi - lo, 60)
    marks = [dict(m) for m in t['marks']]
    if marks: max(marks, key=lambda m: m['mile'])['goal'] = 1
    sides = place_labels(marks, t['start'])
    dots = ''.join(f'<span class="mark mark--{s["wide"]}{" mark--s" + s["slim"] if s["slim"] else " mark--quiet"}{" mark--goal" if m.get("goal") else ""}" style="--x:{pct(m["x"], W)};--y:{pct(m["y"], H)}"><i></i><b>{esc(m["name"])}</b></span>' for m, s in zip(marks, sides))
    top = 8; tall = 100; pts = [(i * 1000 / (len(ft) - 1), top + (1 - (v - lo) / span) * (tall - top)) for i, v in enumerate(ft)]; line = 'L'.join(f'{x:.0f} {y:.1f}' for x, y in pts)
    end = f'{t["end"]:g} mi'; way = 'one way' if t['mode'] == 'ob' else 'around the loop'
    return f'''<div class="trail" data-trail="{p['id']}" data-ed-ignore>
          <div class="trail__map" aria-hidden="true">
            <img src="{up}assets/img/guides/{part['key']}--{p['id']}.webp" width="{W}" height="{H}" alt="" loading="lazy" decoding="async">
            <svg viewBox="0 0 {W} {H}" focusable="false"><path class="case" d="{t['d']}"/><path class="line" pathLength="1" d="{t['d']}"/></svg>
            {dots}<span class="trail__p" style="--x:{pct(t['start'][0], W)};--y:{pct(t['start'][1], H)}">P</span><span class="trail__dot" hidden></span>
          </div>
          <div class="trail__climb" aria-hidden="true">
            <svg viewBox="0 0 1000 116" preserveAspectRatio="none" focusable="false"><path class="fill" d="M0 116L{line}L1000 116Z"/><path class="edge" d="M{line}"/></svg>
            <span class="trail__hi">High {hi:,} ft</span><span class="trail__lo">Low {lo:,} ft</span><span class="trail__from">Parking</span><span class="trail__to">{end} {way}</span><span class="trail__say" hidden></span>
          </div>
        </div>'''


# ---------------------------------------------------------------- one place
def directions(key, p):
    s = SPOTS[key]; at = s.get('lot') or s.get('pos')
    return '' if key in X['no_map'] or s['mode'] in ('home', 'area') or not at else f'https://www.google.com/maps/dir/?api=1&destination={at[0]:.5f},{at[1]:.5f}'


def facts_html(p, ic):
    f = p['facts']; rows = [k for k in FACTS if f.get(k)]
    assert not set(f) - set(FACTS), (p['id'], set(f) - set(FACTS))
    top = [k for k in rows if k in TOP_FACTS][:3]
    one = lambda k: f'<div{"" if k in top else " class=" + chr(34) + "more" + chr(34)}><dt>{ic(FACTS[k][1])}{FACTS[k][0]}</dt><dd>{txt(f[k])}</dd></div>'
    rest = [k for k in rows if k not in top]; where = ''
    if p.get('address'): where = f'<div class="more"><dt>{ic("map-pin")}Address</dt><dd><address>{esc(p["address"])}</address></dd></div>'
    names = [FACTS[k][0].lower() for k in rest][:3]
    return f'<div class="facts"><dl>{"".join(one(k) for k in top + rest)}{where}</dl><button type="button" class="facts__more" hidden data-ed-ignore><span>More: {esc(", ".join(names))}{" and address" if len(rest) <= 3 else " and more"}</span></button></div>'


GROUP = {'Yes': ('Yes', 'yes'), 'Call first': ('Call first', 'call'), 'Split up': ('Split up', 'split')}


def entry(part, p, n, up, ic):
    key = f'{part["key"]}/{p["id"]}'; pid = p['id']; hike = p.get('hike'); photo = PHOTO['places'].get(key); level = part['level']
    m = minutes(key); drive = f'{words(m)[0].upper() + words(m)[1:]} from the house' if m else X['no_map'][key]
    head = f'''<header class="entry__head">
            <span class="entry__num" data-ed-fixed>{n}</span>
            <h{3 if level else 2} class="entry__name" id="{pid}-name">{esc(p['name'])}</h{3 if level else 2}>
            <div class="entry__line"><p class="entry__kind">{esc(p['kind'])}</p><p class="entry__where"><span>{esc(p['area'])}</span> <span>{esc(drive)}</span></p></div>
          </header>
          <p class="entry__hook">{esc(p['hook'])}</p>'''
    stats = ''; park = '' if key not in X['parkway'] else f'<p class="warn">{ic("snowflake")}<span>This one needs the Blue Ridge Parkway, which closes in snow and ice. {out(PARKWAY, "Check the road first")}.</span></p>'
    if hike:
        rate = f'<span class="at__rate"><span class="at__stars">{ic("star-fill")}{hike["rating"]:.1f}</span> {hike["reviews"]:,} reviews</span>' if hike.get('rating') else ''
        stats = f'''
          <ul class="stats">
            <li>{ic('ruler')}<b>{hike['miles']:g} mi</b> <span>{esc(hike['route'])}</span></li>
            <li>{ic('trend-up')}<b>{hike['gain_ft']:,} ft</b> <span>Climb</span></li>
            <li>{ic('clock')}<b>{esc(hike['time'])}</b> <span>On foot, with breaks</span></li>
            <li>{peaks({'Easy': 1, 'Moderate': 2, 'Hard': 3}[hike['alltrails_label']])}<b>{esc(hike['alltrails_label'])}</b> <span>AllTrails says</span></li>
          </ul>
          <p class="at">{out(hike['alltrails_url'], f'<span class="at__say"><b>Open on AllTrails</b> {rate}</span>{ic("arrow-up-right")}', 'at__link')}</p>{park}'''
    story = ''.join(f'<p>{txt(s)}</p>' for s in p['story'])
    picks = ''.join(f'<li><b>{esc(k["name"])}</b> <span>{txt(k["why"])}</span></li>' for k in p['picks'])
    word, tone = GROUP[p['whole_house']['answer']]
    steps = '' if not p.get('steps') else ('<div class="steps"><h4 class="label">On the trail</h4><ol>' + ''.join(
        f'<li><span class="steps__mile" data-ed-fixed>{"Start" if s["mile"] == 0 else str(s["mile"]) + " mi" if s["mile"] is not None else ""}</span> <span>{txt(s["what"])}</span></li>' for s in p['steps']) + '</ol></div>')
    go = directions(key, p); pk = p['parking']; H = 4 if level else 3
    picture = '' if not photo else f'<figure class="shot">{img(photo, up, "(min-width: 62em) 34rem, 92vw")}<figcaption data-ed-ignore>{credit(photo)}</figcaption></figure>'
    book = '' if not p.get('book') else out(p['book']['url'], f'{ic("calendar-check")}{esc(p["book"]["label"])}', 'chip chip--gold')
    call = '' if not p.get('phone') else f'<a class="chip" href="tel:{tel(p["phone"])}">{ic("phone")}{esc(p["phone"])}</a>'
    site = '' if not p.get('url') else out(p['url'], f'{ic("globe-simple")}{esc(host(p["url"]))}', 'chip')
    proof = ''.join(f'<li>{ic("seal-check")}<span>{out(q["url"], esc(q["text"]))}</span></li>' for q in p['proof'])
    tags = ''.join(f'<li>{esc(t)}</li>' for t in p['best_for'])
    return f'''        <section class="entry entry--{'hike' if hike else 'place'}{' entry--first' if n == 1 else ''}{' entry--photo' if photo else ''}" id="{pid}" aria-labelledby="{pid}-name">
          <div class="entry__a">
          <div class="entry__say">
          {head}{stats}
          <div class="entry__story">{story}</div>{'' if hike else park}
          {steps if photo else ''}</div>
          <div class="picks"><h{H} class="label">{ic(PICKS_ICON.get(p['picks_label'], 'star'))}{esc(p['picks_label'])}</h{H}><ul>{picks}</ul></div>
          </div>
          <div class="entry__b">
          <div class="entry__map">{trail(part, p, up) if hike else tile(part, p, up, ic)}</div>
          {picture}{'' if photo else steps}
          <div class="park"><h{H} class="park__title"><span class="label">Where to park</span> <span class="park__name">{esc(pk['name'])}</span></h{H}><p>{txt(pk['text'])}</p>{f'<p class="park__go">{out(go, ic("navigation-arrow") + "Directions to the parking" if SPOTS[key].get("lot") or hike else ic("navigation-arrow") + "Directions", "btn btn--gold btn--sm")}</p>' if go else ''}</div>
          <div class="tip">{ic('lightbulb-filament')}<p>{txt(p['tip'])}</p></div>
          <div class="group group--{tone}"><h{H} class="group__q">{ic('users-three')}Can all 19 of you come? <strong>{word}</strong></h{H}><p>{txt(p['whole_house']['how'])}</p></div>
          </div>
          {facts_html(p, ic)}
          <div class="act"><p class="act__row">{book}{call}{site}<button type="button" class="chip chip--share" hidden data-ed-ignore data-share="{pid}" data-title="{esc(p['name'])}">{ic('share-network')}<span>Send to the group</span></button></p>
          <ul class="tags" aria-label="Good for">{tags}</ul></div>
          <div class="proof"><h{H} class="label">What others say</h{H}><ul>{proof}</ul></div>
        </section>'''


def host(url):
    return re.sub(r'^www\.', '', re.sub(r'^https?://', '', url).split('/')[0])


def tel(phone):
    digits = re.sub(r'\D', '', re.split(r'\b(?:ext|x)\b', phone, flags=re.I)[0])
    return '+1' + digits[-10:]


def bench(part, level):
    H = 4 if level else 3
    cards = ''.join(f'<li><h{H} class="bench__name">{out(b["url"], esc(b["name"]))}</h{H}><p class="bench__area">{esc(b["area"])}</p><p>{txt(b["why"])}</p></li>' for b in part['bench'])
    return f'''      <section class="bench" aria-labelledby="{part['key']}-bench">
        <h{3 if level else 2} class="h2" id="{part['key']}-bench">Three more if you have time</h{3 if level else 2}>
        <ul>{cards}</ul>
      </section>'''


def questions(part, level, start=''):
    """start: the summary of the house. The first block of a page says where its drive times start, because people land on a list
    from a search, and reader views and text tools drop the panel about the house. It is not in the question data: it is the same on every list."""
    H = 4 if level else 3; first = '' if not start else f'<div><h{H}>Where do the drive times start?</h{H}><p>At the house. {esc(start)}</p></div>'
    return f'''      <section class="asked" aria-labelledby="{part['key']}-asked">
        <h{3 if level else 2} class="h2" id="{part['key']}-asked">Good to know before you go</h{3 if level else 2}>
        <div>{first}{''.join(f'<div><h{H}>{esc(q["q"])}</h{H}><p>{txt(q["a"])}</p></div>' for q in part['qa'])}</div>
      </section>'''


# ---------------------------------------------------------------- parts every page shares
def cover_html(up, photo, h1, lead, crumbs, extra='', cls=''):
    lead = ''.join(f'<p>{esc(x)}</p>' for x in ([lead] if isinstance(lead, str) else lead))
    return f'''  <header class="cover on-dark{" " + cls if cls else ""}">
    <div class="cover__photo">{img(photo, up, '100vw', eager=True)}</div>
    <div class="wrap cover__in">
{crumbs}
      {h1}
      <div class="cover__lead">{lead}</div>
{extra}    </div>
    <p class="cover__credit wrap" data-ed-ignore>{credit(photo)}</p>
  </header>'''


def big_title(name, where):
    return f'<h1 class="ten"><span class="ten__top">Top</span> <span class="ten__num" data-count data-ed-ignore>10</span> <span class="ten__name">{esc(name)}</span> <span class="ten__where">{esc(where)}</span></h1>'


def house(li, up, prop, summ, links, new_tab):
    h = li['house']; base = f'{up}assets/img/photos/{h["photo"]}-'
    return f'''    <aside class="home-panel on-dark" aria-labelledby="home-panel-title">
      <picture><source type="image/avif" srcset="{base}800.avif 800w, {base}1200.avif 1200w, {base}1600.avif 1600w" sizes="(min-width: 62em) 40rem, 100vw"><img src="{base}800.jpg" srcset="{base}800.jpg 800w, {base}1600.jpg 1600w" sizes="(min-width: 62em) 40rem, 100vw" width="1600" height="1067" alt="{esc(h['alt'])}" loading="lazy" decoding="async"></picture>
      <div class="home-panel__text">
        <p class="eyebrow">Back at the house</p>
        <h2 class="h2" id="home-panel-title">{esc(h['title'])}</h2>
        <p>{esc(h['text']).replace('8-person', '<span class="nowrap">8-person</span>')}</p>
        <p class="home-panel__small">{esc(summ['text'])}</p>
        <p class="home-panel__links"><a class="btn btn--gold" href="{up}">See the house</a> <a class="text-link" href="{esc(links['book_direct'])}" target="_blank" rel="noopener">Book direct{new_tab}</a></p>
      </div>
    </aside>'''


def shot_credits(names):
    """One line for every photo a page shows, the ones on its cards too."""
    seen = list(dict.fromkeys(names)); shots = ' '.join(f'<li>{credit(n)}</li>' for n in seen)
    if any(PHOTO['photos'][n].get('license') for n in seen): shots += ' <li>Photos are cropped to fit. Our crops and share pictures of the BY-SA photos carry the same license.</li>'
    return shots


def credits(names):
    shots = shot_credits(names)
    return f'''<details class="credits"><summary>Photo and map credits</summary>
          <ul>{shots} <li>Maps: {out(OSM, '&copy; OpenStreetMap contributors')}. Roads across the state line: U.S. Census Bureau. Terrain: 3DEP, SRTM and GMTED2010 data courtesy of the U.S. Geological Survey, via Terrain Tiles on AWS.</li> <li>Icons: {out('https://phosphoricons.com', 'Phosphor Icons')}, MIT License.</li></ul></details>'''


def how(li, names):
    ck = X['checked']
    return f'''    <section class="wrap how" id="method" aria-labelledby="how-title">
      <h2 class="h2" id="how-title">How we picked</h2>
      <div class="how__text">{''.join(f'<p>{esc(x)}</p>' for x in X['how'] + (X['how_hikes'] if li and 'levels' in li else []))}
        <p>{esc(X['drive_note'])} Checked <time datetime="{ck['date']}">{esc(ck['shown'])}</time>.</p>
        {credits(names)}
      </div>
    </section>'''


def dock(part):
    return f'''    <nav class="dock" aria-label="Jump to a place" data-ed-ignore data-dock="{part['key']}"><ol>''' + ''.join(f'<li><a href="#{p["id"]}" aria-label="{n}. {esc(p["name"])}" data-for="{p["id"]}">{n}</a></li>' for n, p in enumerate(part['places'], 1)) + '</ol></nav>'


# ---------------------------------------------------------------- structured data
def item_ld(li, part, p):
    kind = TYPE.get(p['id']) or KIND.get(li['slug'], 'TouristAttraction')
    d = {'@type': kind, 'name': p['name'], 'description': f"{p['kind']}, {p['area']}"}
    if p.get('address') and re.search(r'NC \d{5}', p['address']): d['address'] = p['address']
    if p.get('phone'): d['telephone'] = '+1-' + re.sub(r'^\((\d{3})\) ', r'\1-', p['phone'].split(' ext')[0])
    if p.get('url'): d['url'] = p['url']
    return d


def list_ld(li, url):
    pages, n = [], 0
    for part in li['parts']:
        items = [{'@type': 'ListItem', 'position': k, 'url': f'{url}#{p["id"]}', 'item': item_ld(li, part, p)} for k, p in enumerate(part['places'], 1)]
        name = f'Top 10 {(part["level"]["name"] if part["level"] else li["name"]).lower()} {"near Asheville" if part["level"] else li["where"]}'
        pages.append({'@type': 'ItemList', '@id': f'{url}#{part["level"]["id"] if part["level"] else "list"}', 'name': name, 'numberOfItems': 10, 'itemListElement': items})
    qa = [q for part in li['parts'] for q in part['qa']]
    return pages + [{'@type': 'FAQPage', '@id': url + '#questions', 'mainEntity': [{'@type': 'Question', 'name': q['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': q['a']}} for q in qa]}]


# ---------------------------------------------------------------- the pages
def list_page(li, H):
    """H: helpers from build_site.py (crumbs, prop, summ, links, new_tab)."""
    up = '../../'; ic = Sprite(); photos = [cover(li)]; body = []
    trail_ = [('Home', up), ('Top 10 lists', '../'), (li['name'], '')]
    if 'levels' not in li:
        part = li['parts'][0]
        top = cover_html(up, cover(li), big_title(li['name'], li['where']), part['intro'], H['crumbs'](trail_))
        body.append(f'    <div class="wrap wrap--board">\n{board(part, up, ic, "The ten at a glance")}\n    </div>')
        body.append(dock(part))
        body.append('    <div class="wrap entries">\n' + '\n\n'.join(entry(part, p, n, up, ic) for n, p in enumerate(part['places'], 1)) + f'\n{bench(part, None)}\n{questions(part, None, H["summ"]["text"])}\n    </div>')
        photos += [PHOTO['places'][k] for k in (f'{part["key"]}/{p["id"]}' for p in part['places']) if k in PHOTO['places']]
    else:
        def span(part):
            m = [p['hike']['miles'] for p in part['places']]; return f'{min(m):g} to {max(m):g} miles'
        tabs = ''.join(f'<a class="switch__tab" href="#{part["level"]["id"]}" data-level="{part["level"]["id"]}">{peaks(k)}<span class="switch__name">{esc(part["level"]["label"])}</span> <span class="switch__sub">{span(part)}</span></a>' for k, part in enumerate(li['parts'], 1))
        top = cover_html(up, cover(li), big_title(li['name'], li['where']), li['intro'], H['crumbs'](trail_), cls='cover--hikes')
        body.append(f'    <nav class="switch on-dark" aria-label="Choose how hard" data-ed-ignore><div class="switch__box"><span class="switch__thumb" aria-hidden="true"></span>{tabs}</div></nav>')
        for part in li['parts']:
            lv = part['level']
            intro = f'          <p class="board__intro">{esc(part["intro"])}</p>\n'
            body.append(f'''    <section class="level" id="{lv['id']}" aria-labelledby="{part['key']}-board">
    <div class="wrap wrap--board">
{board(part, up, ic, f'Ten {lv["name"].lower()}', intro)}
    </div>
{dock(part)}
    <div class="wrap entries">
''' + '\n\n'.join(entry(part, p, n, up, ic) for n, p in enumerate(part['places'], 1)) + f'\n{bench(part, lv)}\n{questions(part, lv, H["summ"]["text"] if part is li["parts"][0] else "")}\n    </div>\n    </section>')
            photos += [PHOTO['places'][k] for k in (f'{part["key"]}/{p["id"]}' for p in part['places']) if k in PHOTO['places']]
    others = [o for o in LISTS if o is not li]
    data = ''
    if 'levels' in li:
        d = {p['id']: dict(ft=t['ft'], xy=t['xy'], end=t['end']) for part in li['parts'] for p in part['places'] for t in [MAPS['hikes'][f'{part["key"]}/{p["id"]}']]}
        data = f'  <script type="application/json" id="trails">{json.dumps(d, separators=(",", ":"))}</script>\n'
    return f'''
  <main class="tt" id="main">
{top}
{chr(10).join(body)}
{house(li, up, H['prop'], H['summ'], H['links'], H['new_tab'])}
    <section class="more-lists" aria-labelledby="more-title">
      <div class="wrap more-lists__head"><h2 class="h2" id="more-title">More Top 10 lists</h2>{arrows(ic)}</div>
      <ul class="tt-rail" data-rail-row tabindex="0" aria-label="More Top 10 lists">{''.join(card(o, '../', up, ic, '(min-width: 62em) 20rem, 70vw') for o in others)}</ul>
    </section>
{how(li, photos + [cover(o) for o in others])}
  </main>
''', ic.html() + data


def index_body(H, status):
    up = '../'; ic = Sprite()
    top = cover_html(up, X['photo'], f'<h1 class="ten"><span class="ten__top">Top</span> <span class="ten__num" data-count data-ed-ignore>10</span> <span class="ten__name">lists</span> <span class="ten__where">{esc(X["where"])}</span></h1>', X['intro'], H['crumbs']([('Home', up), ('Top 10 lists', '')]), cls='cover--index')
    big = {'hikes': 'tt-card--big'}
    cards = '\n        '.join(card(li, '', up, ic, '(min-width: 62em) 38rem, 92vw' if li['slug'] in big else '(min-width: 62em) 20rem, 46vw', cls=big.get(li['slug'], '')) for li in LISTS)
    return f'''
  <main class="tt" id="main">
{top}
    <div class="wrap bento-wrap">
      <ul class="bento" aria-label="The 13 lists">
        {cards}
      </ul>
    </div>
{status}
{how(None, [X['photo']] + [cover(li) for li in LISTS])}
{house(dict(house=X['house']), up, H['prop'], H['summ'], H['links'], H['new_tab'])}
  </main>
''', ic.html()
