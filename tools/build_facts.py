#!/usr/bin/env python3
"""Write facts.html from content/content.json.

One plain page that states every verified fact about the house as text, so a person
or a search or AI crawler can read it without running any script.

Usage: python3 tools/build_facts.py
"""
import html
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
kit = json.loads((REPO / 'content' / 'content.json').read_text())
esc = lambda s: html.escape(str(s), quote=True)
UPDATED = 'December 2026'
SITE = 'https://www.ashevilleviews.com/'

prop = kit['property']
addr = prop['address']
links = kit['links']
key = {f['label']: f['value'] for f in kit['key_facts']}
ARROW = ('<svg class="btn__arrow" viewBox="0 0 20 20" aria-hidden="true" focusable="false"><path d="M6 14 14 6M7.5 6H14v6.5" '
         'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>')
NEW_TAB = '<span class="visually-hidden"> (opens in a new tab)</span>'


def rows(pairs):
    return '\n'.join(f'            <div><dt>{esc(k)}</dt><dd>{v}</dd></div>' for k, v in pairs)


def bullets(items):
    return '\n'.join(f'              <li>{esc(i)}</li>' for i in items)


glance = [
    ('Name', esc(prop['name'])),
    ('What it is', esc(prop['kind'])),
    ('Address', f"{esc(addr['street'])}, {esc(addr['city'])}, {esc(addr['state'])} {esc(addr['zip'])}"),
    ('Where', esc(prop['where_line'])),
    ('Sleeps', f"{esc(key['Sleeps'])} guests"),
    ('Bedrooms', esc(key['Bedrooms'])),
    ('Beds', f"{esc(key['Beds'])}: six kings, three queens and a day bed"),
    ('Bathrooms', esc(key['Bathrooms'])),
    ('Full kitchens', esc(key['Full kitchens'])),
    ('Size', f"{esc(key['Square feet'])} square feet on three levels"),
    ('Built', esc(prop['built'])),
    ('Lot', esc(prop['lot'].capitalize())),
    ('Pets', 'Welcome. A pet fee and a limit on the number of pets apply.'),
    ('Check-in', esc(kit['check_in_out']['check_in'].capitalize())),
    ('Check-out', esc(kit['check_in_out']['check_out'].capitalize())),
    ('Parking', 'For 4 cars'),
    ('Managed by', esc(prop['manager'])),
    ('Guest rating', f"{esc(kit['rating']['text'])} Rating as of {esc(kit['rating']['as_of'])}."),
]
drives = [(d['place'], esc(d['time'].capitalize())) for d in kit['drive_times']]

levels = []
for lvl in kit['bedrooms']:
    rooms = []
    for r in lvl['rooms']:
        note = f". {esc(r['notes'])}" if r.get('notes') else ''
        rooms.append(f"              <li><strong>{esc(r['name'])}:</strong> {esc(r['beds'])}{note}</li>")
    levels.append(f"            <h3 class=\"facts__sub\">{esc(lvl['level'])}</h3>\n            <ul>\n" + '\n'.join(rooms) + '\n            </ul>')

AMEN = [('Play', 'play'), ('Unwind', 'unwind'), ('Gather', 'gather'), ('Practical', 'practical')]
amen = '\n'.join(f"            <h3 class=\"facts__sub\">{label}</h3>\n            <ul>\n{bullets(kit['amenities'][k])}\n            </ul>" for label, k in AMEN)
know = [(g['topic'], esc(g['text'])) for g in kit['good_to_know']]

title = f"Facts about {prop['name']} | Sleeps 19 near Asheville"
desc = ('Every fact about Swannanoa Sanctuary at Hope Views in plain text: bedrooms, beds, bathrooms, amenities, '
        'drive times, house rules and how to book.')

page = f'''<!doctype html>
<html lang="en-US">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <link rel="canonical" href="{SITE}facts.html">
  <meta name="theme-color" content="#0B1626">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{esc(prop['name'])}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:url" content="{SITE}facts.html">
  <meta property="og:image" content="{SITE}assets/img/photos/front-twilight-1600.jpg">
  <link rel="icon" href="favicon.svg" type="image/svg+xml">
  <link rel="preload" href="fonts/libre-caslon-display-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="fonts/figtree-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="css/site.css">
</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>
  <header class="site-header on-dark">
    <div class="wrap site-header__bar">
      <a class="brand" href="./">
        <span class="brand__name">Swannanoa Sanctuary</span>
        <span class="brand__sub">at Hope Views</span>
      </a>
      <a class="btn btn--gold btn--sm site-header__book" href="{esc(links['book_direct'])}" target="_blank" rel="noopener"><span class="site-header__word">Book</span> <span class="site-header__word site-header__more">direct</span>{ARROW}{NEW_TAB}</a>
    </div>
  </header>

  <main class="page-main" id="main">
    <div class="wrap factsheet">
      <header class="page-head">
        <p class="eyebrow">The facts</p>
        <h1 class="page-title">Facts about {esc(prop['name'])}</h1>
        <span class="gold-rule" aria-hidden="true"></span>
        <p class="lead">{esc(prop['name'])} is a seven-bedroom vacation rental at {esc(addr['street'])} in {esc(addr['city'])}, North Carolina, between Asheville and Black Mountain. {esc(kit['seo']['plain_sentence'])}</p>
        <p class="facts__updated">Last updated {UPDATED}. <a href="./">See the photos and the video tour</a>.</p>
      </header>

      <section class="facts__block" aria-labelledby="f-glance">
        <h2 class="h2" id="f-glance">At a glance</h2>
        <dl class="fact-list">
{rows(glance)}
        </dl>
      </section>

      <section class="facts__block" aria-labelledby="f-drive">
        <h2 class="h2" id="f-drive">Drive times</h2>
        <dl class="fact-list">
{rows(drives)}
        </dl>
        <p class="facts__note">You will want a car. Rideshare is scarce in the area.</p>
      </section>

      <section class="facts__block" aria-labelledby="f-beds">
        <h2 class="h2" id="f-beds">Bedrooms and beds</h2>
        <div class="facts__text">
            <p>{esc(kit['bedrooms_summary']['text'])}</p>
{chr(10).join(levels)}
        </div>
      </section>

      <section class="facts__block" aria-labelledby="f-amen">
        <h2 class="h2" id="f-amen">What is in the house</h2>
        <div class="facts__text facts__cols">
{amen}
        </div>
      </section>

      <section class="facts__block" aria-labelledby="f-know">
        <h2 class="h2" id="f-know">Good to know</h2>
        <dl class="fact-list">
{rows(know)}
        </dl>
      </section>

      <section class="facts__block" aria-labelledby="f-book">
        <h2 class="h2" id="f-book">Booking and contact</h2>
        <div class="facts__text">
            <p>Reservations are handled by {esc(prop['manager'])}, the team that manages the house. Choose your dates and book on their site.</p>
            <p><a class="btn btn--gold" href="{esc(links['book_direct'])}" target="_blank" rel="noopener">Book direct{ARROW}{NEW_TAB}</a></p>
            <ul>
              <li>Email: <a href="mailto:{esc(prop['email'])}">{esc(prop['email'])}</a></li>
              <li>The same house on Airbnb: <a href="{esc(links['airbnb'])}" target="_blank" rel="noopener">airbnb.com/rooms/1359742922987854130{NEW_TAB}</a></li>
              <li>The same house on Vrbo: <a href="{esc(links['vrbo'])}" target="_blank" rel="noopener">vrbo.com/4444457{NEW_TAB}</a></li>
            </ul>
        </div>
      </section>
    </div>
  </main>

  <footer class="site-footer on-dark">
    <div class="wrap">
      <div class="site-footer__base">
        <p>&copy; 2026 {esc(prop['name'])}. {esc(addr['street'])}, {esc(addr['city'])}, {esc(addr['state'])} {esc(addr['zip'])}.</p>
        <p><a href="./">Back to the house</a></p>
      </div>
    </div>
  </footer>
</body>
</html>
'''
assert '—' not in page and '[' not in page.split('<body>')[1], 'placeholder or em dash on the page'
(REPO / 'facts.html').write_text(page)
print('facts.html', len(page), 'bytes')
