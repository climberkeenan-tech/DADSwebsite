#!/usr/bin/env python3
"""Write every generated part of the site from content/content.json.

One fact file feeds everything, so the questions, the fact sheet and the
structured data can never disagree with each other:

  index.html          the marked blocks only (structured data, the questions, 'Last updated')
  facts/index.html    the fact sheet, a plain page with every fact as text
  404.html            the page for an address that does not exist
  sitemap.xml         both pages with the date the facts last changed
  content/faq-jsonld.json   a copy of the question data, for reference

Usage: python3 tools/build_site.py      (then: python3 tools/check_site.py)
"""
import html
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
kit = json.loads((REPO / 'content' / 'content.json').read_text(encoding='utf-8'))
rental = json.loads((REPO / 'content' / 'jsonld.json').read_text(encoding='utf-8'))

SITE = 'https://www.ashevilleviews.com/'
FACTS_URL = SITE + 'facts/'
prop, addr, links, seo = kit['property'], kit['property']['address'], kit['links'], kit['seo']
NAME = prop['name']
UPDATED, UPDATED_SHOWN = kit['updated']['date'], kit['updated']['shown']
UPDATED_TIME = kit['updated']['time']      # date, time and offset: Bing asks for the time in the sitemap
assert UPDATED_TIME.startswith(UPDATED + 'T') and UPDATED_TIME.endswith('+00:00'), 'updated.time must be on updated.date, in UTC'
key = {f['label']: f['value'] for f in kit['key_facts']}

ARROW = ('<svg class="btn__arrow" viewBox="0 0 20 20" aria-hidden="true" focusable="false"><path d="M6 14 14 6M7.5 6H14v6.5" '
         'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>')
NEW_TAB = '<span class="visually-hidden"> (opens in a new tab)</span>'


def esc(s):
    return html.escape(str(s), quote=True)


def text(s):
    """Visible text: escaped, with a few hyphenated words kept on one line."""
    out = esc(s)
    for word in ('Pack-n-Play', 'Wi-Fi', '8-person', 'walk-in', 'check-out?'):
        out = out.replace(word, f'<span class="nowrap">{word}</span>')
    return out


def ext(href, label):
    """A link inside a sentence. The new-tab notice is a described-by note, so the sentence reads clean in the raw HTML."""
    return f'<a href="{esc(href)}" target="_blank" rel="noopener" aria-describedby="new-tab">{label}</a>'


def answer(item, indent_links=True):
    """An answer as HTML. 'link' wraps the first match of its text with the named link."""
    out = text(item['a'])
    link = item.get('link')
    if link:
        needle = text(link['text'])
        assert needle in out, f"link text not in answer: {link['text']}"
        out = out.replace(needle, ext(links[link['to']], needle), 1)
    return out


def ld(obj, pad='  '):
    body = json.dumps(obj, indent=2, ensure_ascii=False).replace('</', '<\\/')
    body = '\n'.join(pad + line for line in body.split('\n'))
    return f'{pad}<script type="application/ld+json">\n{body}\n{pad}</script>'


def fill(page, name, body):
    """Replace what stands between <!-- build:name ... --> and <!-- /build:name -->."""
    pat = re.compile(r'(<!-- build:' + name + r'\b[^>]*-->)(.*?)(<!-- /build:' + name + r' -->)', re.S)
    assert len(pat.findall(page)) == 1, f'marker build:{name} not found exactly once'
    return pat.sub(lambda m: m.group(1) + body + m.group(3), page)


# ---------------------------------------------------------------- structured data
faq_ld = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    '@id': SITE + '#questions',
    'isPartOf': {'@id': SITE + '#webpage'},
    'about': {'@id': SITE + '#rental'},
    'mainEntity': [
        {'@type': 'Question', 'name': i['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': i['a']}}
        for i in kit['faq']['items']
    ],
}
site_ld = {
    '@context': 'https://schema.org',
    '@graph': [
        {
            '@type': 'WebSite',
            '@id': SITE + '#website',
            'url': SITE,
            'name': NAME,
            'alternateName': ['Swannanoa Sanctuary', prop['short_name']],
            'description': 'The official website of ' + NAME + ', a seven-bedroom vacation rental house in Swannanoa, North Carolina.',
            'inLanguage': 'en-US',
        },
        {
            '@type': 'WebPage',
            '@id': SITE + '#webpage',
            'url': SITE,
            'name': seo['title'],
            'description': seo['description'],
            'isPartOf': {'@id': SITE + '#website'},
            'about': {'@id': SITE + '#rental'},
            'mainEntity': {'@id': SITE + '#rental'},
            'primaryImageOfPage': {'@type': 'ImageObject', 'url': SITE + 'assets/img/photos/front-twilight-1600.jpg'},
            'dateModified': UPDATED_TIME,
            'inLanguage': 'en-US',
        },
    ],
}
facts_ld = {
    '@context': 'https://schema.org',
    '@graph': [
        {
            '@type': 'WebPage',
            '@id': FACTS_URL + '#webpage',
            'url': FACTS_URL,
            'name': seo['facts_title'],
            'description': seo['facts_description'],
            'isPartOf': {'@id': SITE + '#website'},
            'about': {'@id': SITE + '#rental', 'name': NAME, 'url': SITE},
            'breadcrumb': {'@id': FACTS_URL + '#breadcrumb'},
            'dateModified': UPDATED_TIME,
            'inLanguage': 'en-US',
        },
        {
            '@type': 'BreadcrumbList',
            '@id': FACTS_URL + '#breadcrumb',
            'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': SITE},
                {'@type': 'ListItem', 'position': 2, 'name': 'Fact sheet', 'item': FACTS_URL},
            ],
        },
    ],
}

# ---------------------------------------------------------------- homepage blocks
faq_rows = '\n'.join(
    f'''          <details class="faq__item fold">
            <summary class="fold__summary"><h3 class="faq__q">{text(i['q'])}</h3><span class="fold__icon" aria-hidden="true"></span></summary>
            <p>{answer(i)}</p>
          </details>''' for i in kit['faq']['items'])

home_path = REPO / 'index.html'
home = home_path.read_text(encoding='utf-8')
home = fill(home, 'jsonld', '\n' + '\n'.join([ld(rental), ld(site_ld), ld(faq_ld)]) + '\n  ')
home = fill(home, 'faq', '\n' + faq_rows + '\n          ')
home = fill(home, 'updated', f'<p>Last updated <time datetime="{UPDATED}">{esc(UPDATED_SHOWN)}</time></p>')
home_path.write_text(home, encoding='utf-8')
(REPO / 'content' / 'faq-jsonld.json').write_text(json.dumps(faq_ld, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

# ---------------------------------------------------------------- the fact sheet
def rows(pairs):
    return '\n'.join(f'            <div><dt>{esc(k)}</dt><dd>{v}</dd></div>' for k, v in pairs)


def bullets(items):
    return '\n'.join(f'              <li>{text(i)}</li>' for i in items)


full_address = f"{addr['street']}, {addr['city']}, {addr['state']} {addr['zip']}"
glance = [
    ('Name', esc(NAME)),
    ('Also listed as', esc(prop['also_listed_as']['text'])),
    ('What it is', esc(prop['kind'])),
    ('Address', esc(full_address)),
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
    ('Parking', 'Free, for 4 cars'),
    ('Price', esc(kit['pricing']['short'])),
    ('Managed by', esc(prop['manager'])),
    ('Guest rating', f"{esc(kit['rating']['text'])} Rating as of {esc(kit['rating']['as_of'])}."),
]
drives = [(d['place'], esc(d['time'].capitalize()) + ' by car') for d in kit['drive_times']]

levels = []
for lvl in kit['bedrooms']:
    rooms = []
    for r in lvl['rooms']:
        note = f". {text(r['notes'])}" if r.get('notes') else ''
        rooms.append(f"              <li><strong>{esc(r['name'])}:</strong> {esc(r['beds'])}{note}</li>")
    levels.append(f"            <h3 class=\"facts__sub\">{esc(lvl['level'])}</h3>\n            <ul>\n" + '\n'.join(rooms) + '\n            </ul>')

AMEN = [('Play', 'play'), ('Unwind', 'unwind'), ('Gather', 'gather'), ('Practical', 'practical')]
amen = '\n'.join(f"            <div class=\"facts__group\">\n            <h3 class=\"facts__sub\">{label}</h3>\n            <ul>\n{bullets(kit['amenities'][k])}\n            </ul>\n            </div>" for label, k in AMEN)
know = [(g['topic'], text(g['text'])) for g in kit['good_to_know']]
qa = '\n'.join(f"            <div>\n              <h3>{text(i['q'])}</h3>\n              <p>{answer(i)}</p>\n            </div>" for i in kit['faq']['items'])
summ = kit['summary']
HEAD_COMMON = f'''  <meta name="theme-color" content="#0B1626">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{esc(NAME)}">'''
OG_IMAGE = f'''  <meta property="og:image" content="{SITE}assets/img/photos/front-twilight-1600.jpg">
  <meta property="og:image:width" content="1600">
  <meta property="og:image:height" content="1066">
  <meta property="og:image:alt" content="{esc(NAME)} at dusk, seen from above: a barn-red lodge with white trim and a lit front porch, with fog in the valley and mountains behind.">
  <meta property="og:locale" content="en_US">'''


def header(home_href, root):
    return f'''  <a class="skip-link" href="#main">Skip to content</a>
  <header class="site-header on-dark">
    <div class="wrap site-header__bar">
      <a class="brand" href="{home_href}">
        <span class="brand__name">Swannanoa Sanctuary</span>
        <span class="brand__sub">at Hope Views</span>
      </a>
      <a class="btn btn--gold btn--sm site-header__book" href="{esc(links['book_direct'])}" target="_blank" rel="noopener"><span class="site-header__word">Book</span> <span class="site-header__word site-header__more">direct</span>{ARROW}{NEW_TAB}</a>
    </div>
  </header>'''


facts = f'''<!doctype html>
<html lang="en-US">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{esc(seo['facts_title'])}</title>
  <meta name="description" content="{esc(seo['facts_description'])}">
  <link rel="canonical" href="{FACTS_URL}">
{HEAD_COMMON}
  <meta property="og:title" content="{esc(seo['facts_title'])}">
  <meta property="og:description" content="{esc(seo['facts_description'])}">
  <meta property="og:url" content="{FACTS_URL}">
{OG_IMAGE}
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(seo['facts_title'])}">
  <meta name="twitter:description" content="{esc(seo['facts_description'])}">
  <meta name="twitter:image" content="{SITE}assets/img/photos/front-twilight-1600.jpg">
  <link rel="icon" href="../favicon.svg" type="image/svg+xml">
  <link rel="preload" href="../fonts/libre-caslon-display-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="../fonts/figtree-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="../css/site.css">
{ld(facts_ld)}
</head>
<body>
{header('../', '../')}

  <main class="page-main" id="main">
    <div class="wrap factsheet">
      <header class="page-head">
        <nav class="crumbs" aria-label="Breadcrumb">
          <ol>
            <li><a href="../">Home</a></li>
            <li aria-current="page">Fact sheet</li>
          </ol>
        </nav>
        <h1 class="page-title">Fact sheet: {esc(NAME)}</h1>
        <span class="gold-rule" aria-hidden="true"></span>
        <p class="lead">{text(summ['text'])} {text(summ['amenities_sentence'])} {text(summ['drive_sentence'])} Pets are welcome.</p>
        <p class="lead">{text(summ['who_sentence'])} You book direct with {esc(prop['manager'])}, the company that manages the house.</p>
        <p class="facts__updated">Last updated <time datetime="{UPDATED}">{esc(UPDATED_SHOWN)}</time>. <a href="../#highlights">See photos of the movie theater, arcade, sauna and hot tub</a>.</p>
        <ul class="facts__jump" aria-label="On this page">
          <li><a href="#price">Price and booking</a></li>
          <li><a href="#glance">At a glance</a></li>
          <li><a href="#drive">Drive times</a></li>
          <li><a href="#beds">Bedrooms and beds</a></li>
          <li><a href="#amenities">Amenities</a></li>
          <li><a href="#know">House rules</a></li>
          <li><a href="#questions">Questions</a></li>
          <li><a href="#tour">Video tour</a></li>
          <li><a href="#rating">Guest rating</a></li>
        </ul>
      </header>

      <section class="facts__block" id="price" aria-labelledby="f-price">
        <h2 class="h2" id="f-price">Price and booking</h2>
        <div class="facts__text">
            <p>{text(kit['pricing']['text'])}</p>
            <p>{esc(prop['official']['sentence'])} Reservations are handled by {esc(prop['manager'])}, the company that manages the house.</p>
            <p><a class="btn btn--gold" href="{esc(links['book_direct'])}" target="_blank" rel="noopener">Book direct{ARROW}{NEW_TAB}</a></p>
            <ul>
              <li>Email: <!--email_off--><a href="mailto:{esc(prop['email'])}">{esc(prop['email'])}</a><!--/email_off--></li>
              <li>The same house on Airbnb: {ext(links['airbnb'], 'airbnb.com/rooms/1359742922987854130')}</li>
              <li>The same house on Vrbo: {ext(links['vrbo'], 'vrbo.com/4444457')}</li>
            </ul>
            <p>{esc(prop['also_listed_as']['sentence'])}</p>
        </div>
      </section>

      <section class="facts__block" id="glance" aria-labelledby="f-glance">
        <h2 class="h2" id="f-glance">At a glance</h2>
        <dl class="fact-list">
{rows(glance)}
        </dl>
      </section>

      <section class="facts__block" id="drive" aria-labelledby="f-drive">
        <h2 class="h2" id="f-drive">Drive times from the house</h2>
        <dl class="fact-list">
{rows(drives)}
        </dl>
        <p class="facts__note">You will want a car. Rideshare is scarce in the area. <a href="../#location">See the view from the house</a>.</p>
      </section>

      <section class="facts__block" id="beds" aria-labelledby="f-beds">
        <h2 class="h2" id="f-beds">Bedrooms and beds</h2>
        <div class="facts__text">
            <p>{esc(kit['bedrooms_summary']['text'])} <a href="../#bedrooms">See the bedrooms on the homepage</a>.</p>
{chr(10).join(levels)}
        </div>
      </section>

      <section class="facts__block" id="amenities" aria-labelledby="f-amen">
        <h2 class="h2" id="f-amen">Amenities: what is in the house</h2>
        <div class="facts__text facts__cols">
{amen}
        </div>
      </section>

      <section class="facts__block" id="know" aria-labelledby="f-know">
        <h2 class="h2" id="f-know">House rules and good to know</h2>
        <dl class="fact-list">
{rows(know)}
        </dl>
      </section>

      <section class="facts__block" id="questions" aria-labelledby="f-qa">
        <h2 class="h2" id="f-qa">Questions and answers</h2>
        <div class="facts__qa">
{qa}
        </div>
      </section>

      <section class="facts__block" id="tour" aria-labelledby="f-tour">
        <h2 class="h2" id="f-tour">What the video tour shows</h2>
        <div class="facts__text">
            <p>{esc(kit['media']['tour_video']['text_equivalent'])}</p>
            <p><a href="../">Watch the tour at the top of the homepage</a>.</p>
        </div>
      </section>

      <section class="facts__block" id="rating" aria-labelledby="f-rating">
        <h2 class="h2" id="f-rating">Guest rating</h2>
        <div class="facts__text">
            <p>{esc(NAME)} is rated 4.94 out of 5 from 48 reviews on Airbnb, where it is a Guest favorite. Rating as of {esc(kit['rating']['as_of'])}.</p>
            <p><a href="../#reviews">Read ten guest reviews on the homepage</a> or {ext(kit['rating']['link'], 'read all 48 reviews on Airbnb')}.</p>
        </div>
      </section>
    </div>
  </main>

  <footer class="site-footer on-dark">
    <div class="wrap">
      <div class="site-footer__base">
        <p>&copy; 2026 {esc(NAME)}. {esc(full_address)}.</p>
        <p><a href="../">Back to the house</a></p>
      </div>
    </div>
  </footer>
  <p id="new-tab" hidden>Opens in a new tab</p>
</body>
</html>
'''
rating_line = f"{NAME} is rated 4.94 out of 5 from 48 reviews on Airbnb"
assert kit['rating']['text'].startswith('Rated 4.94 out of 5 from 48 reviews on Airbnb'), 'the rating changed: update the rating sentences in this script and in index.html'
(REPO / 'facts').mkdir(exist_ok=True)
(REPO / 'facts' / 'index.html').write_text(facts, encoding='utf-8')

# ---------------------------------------------------------------- 404
lost = f'''<!doctype html>
<html lang="en-US">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>Page not found | {esc(NAME)}</title>
  <meta name="robots" content="noindex">
  <meta name="theme-color" content="#0B1626">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/css/site.css">
</head>
<body>
{header('/', '/')}

  <main class="page-main" id="main">
    <div class="wrap lost">
      <h1 class="page-title">This page does not exist</h1>
      <span class="gold-rule" aria-hidden="true"></span>
      <p class="lead">The address may be old or mistyped. {esc(NAME)} is a seven-bedroom vacation rental house in Swannanoa, North Carolina, between Asheville and Black Mountain.</p>
      <div class="lost__links">
        <a class="btn btn--gold" href="/">See the house</a>
        <a class="text-link" href="/facts/">Fact sheet</a>
        <a class="text-link" href="{esc(links['book_direct'])}" target="_blank" rel="noopener">Book direct{NEW_TAB}</a>
      </div>
    </div>
  </main>
</body>
</html>
'''
(REPO / '404.html').write_text(lost, encoding='utf-8')

# ---------------------------------------------------------------- sitemap
sitemap = f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>{SITE}</loc><lastmod>{UPDATED_TIME}</lastmod></url>
  <url><loc>{FACTS_URL}</loc><lastmod>{UPDATED_TIME}</lastmod></url>
</urlset>
'''
(REPO / 'sitemap.xml').write_text(sitemap, encoding='utf-8')

for name in ('index.html', 'facts/index.html', '404.html', 'sitemap.xml'):
    print(f'{name}: {(REPO / name).stat().st_size:,} bytes')
