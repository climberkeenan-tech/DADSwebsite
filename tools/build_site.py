#!/usr/bin/env python3
"""Write every generated part of the site from content/content.json.

One fact file feeds everything, so the questions, the fact sheet and the
structured data can never disagree with each other:

  index.html          the marked blocks only (structured data, the questions, 'Last updated')
  facts/index.html    the fact sheet, a plain page with every fact as text
  guides/             the local guides, one page per file in content/guides/ (none are written when that folder is empty)
  404.html            the page for an address that does not exist
  sitemap.xml         every page with the time its text last changed
  content/faq-jsonld.json   a copy of the question data, for reference

Usage: python3 tools/build_site.py      (then: python3 tools/check_site.py)
"""
import html
import json
import re
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
kit = json.loads((REPO / 'content' / 'content.json').read_text(encoding='utf-8'))
rental = json.loads((REPO / 'content' / 'jsonld.json').read_text(encoding='utf-8'))

import guide_pages as G      # noqa: E402  (tools/guide_pages.py reads content/guides/)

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
    """Visible text: escaped, curly quotes, with a few hyphenated words and the 5 of 5 Seasons kept on one line."""
    out = G.esc(s)
    for word in ('Pack-n-Play', 'Wi-Fi', '8-person', 'walk-in', 'check-out?', '5 Seasons'):
        out = out.replace(word, f'<span class="nowrap">{word}</span>')
    return out


def ext(href, label):
    """A link inside a sentence. The new-tab notice is a described-by note, so the sentence reads clean in the raw HTML."""
    return f'<a href="{esc(href)}" target="_blank" rel="noopener" aria-describedby="new-tab">{label}</a>'


def answer(item, up=''):
    """An answer as HTML. 'link' wraps the first match of its text with a link: 'to' names an outside address
    in the fact file's links, 'page' is a page of this site ('up' leads from the page being written to the site root)."""
    out = text(item['a'])
    # Addresses in the text may wrap anywhere. The form for a dated quote is no link: its placeholders lead nowhere.
    # This comes before the link, or it would also change the address inside the link.
    for plain, shown in ((text(links['quote_pattern']), ADDR_FORM), (host_path(links['book_direct']), f'<span class="addr">{host_path(links["book_direct"])}</span>')):
        out = out.replace(plain, shown)
    link = item.get('link')
    if link:
        needle = text(link['text'])
        assert needle in out, f"link text not in answer: {link['text']}"
        tag = f'<a href="{up}{link["page"]}">{needle}</a>' if 'page' in link else ext(links[link['to']], needle)
        out = out.replace(needle, tag, 1)
    return out


ADDR_FORM = f'<span class="addr">{text(links["quote_pattern"])}</span>'


def host_path(url):
    """An address as it is shown in a list: without the scheme and the leading www."""
    return esc(re.sub(r'^https?://(www\.)?', '', url).rstrip('/'))


# Where to see the price, with its link to the page where the quote is shown
price_html = answer({'a': kit['pricing']['text'], 'link': kit['pricing']['link']})


NOWRAP_CHECKOUT = '<span class="nowrap">check-out</span>'

# The Airbnb rating: every sentence about it is built from the score and the count in the fact file
RATING = kit['rating']
rating_line = f"{NAME} is rated {RATING['score']} out of 5 from {RATING['count']} reviews on Airbnb"
assert RATING['text'] == f"Rated {RATING['score']} out of 5 from {RATING['count']} reviews on Airbnb.", 'rating.text does not match rating.score and rating.count'


# A few rows of the fact sheet are typed into this script. These tests run before any file is written,
# so a build that stops here leaves every page as it was.
know_text = {g['topic']: g['text'] for g in kit['good_to_know']}
assert 'six kings, three queens and a day bed' in kit['bedrooms_summary']['text'], 'the beds changed: update the Beds row in this script'
assert 'Up to two pets can stay, and a non-refundable fee applies for each pet.' in know_text['Pets'], 'the pet rule changed: update the Pets row in this script'
assert 'It ranges from two to five nights' in know_text['Minimum stay'], 'the minimum stay changed: update the Minimum stay row in this script'
assert 'from 10:00 pm to 6:00 am' in know_text['Quiet hours'], 'the quiet hours changed: update the Quiet hours row in this script'
assert 'free parking for 4 to 6 cars' in know_text['Parking and driveway'], 'the parking changed: update the Parking row in this script'


def ld(obj, pad='  '):
    body = json.dumps(obj, indent=2, ensure_ascii=False).replace('</', '<\\/')
    body = '\n'.join(pad + line for line in body.split('\n'))
    return f'{pad}<script type="application/ld+json">\n{body}\n{pad}</script>'


def fill(page, name, body):
    """Replace what stands between <!-- build:name ... --> and <!-- /build:name -->."""
    pat = re.compile(r'(<!-- build:' + name + r'\b[^>]*-->)(.*?)(<!-- /build:' + name + r' -->)', re.S)
    assert len(pat.findall(page)) == 1, f'marker build:{name} not found exactly once'
    return pat.sub(lambda m: m.group(1) + body + m.group(3), page)


# ---------------------------------------------------------------- the Top 10 lists: data and page code
GUIDES_URL = SITE + 'guides/'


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
# On the other pages the name goes with the id, so a page that is read alone says whose website it is part of
WEBSITE = {'@type': 'WebSite', '@id': SITE + '#website', 'name': NAME, 'url': SITE}
facts_ld = {
    '@context': 'https://schema.org',
    '@graph': [
        {
            '@type': 'WebPage',
            '@id': FACTS_URL + '#webpage',
            'url': FACTS_URL,
            'name': seo['facts_title'],
            'description': seo['facts_description'],
            'isPartOf': WEBSITE,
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
# House rules, the price line and the listing-title sentence: the same words as the fact file, never typed twice
know_rows = '\n'.join(
    '          <div>\n'
    f"            <dt>{text(g['topic']).replace('check-out', NOWRAP_CHECKOUT)}</dt>\n"
    f"            <dd>{text(g['text'])}</dd>\n"
    '          </div>' for g in kit['good_to_know'])
home = fill(home, 'know', '\n' + know_rows + '\n          ')
home = fill(home, 'price', f'<p class="book__price">{price_html}</p>')
home = fill(home, 'score', esc(RATING['score']))
home = fill(home, 'rating', esc(rating_line) + '.')
home = fill(home, 'ratingdate', f"Rating as of {esc(RATING['as_of'])}.")
home = fill(home, 'allreviews', 'Read all the reviews on Airbnb')      # no count here: it changes every month
home = fill(home, 'listed', esc(prop['also_listed_as']['sentence']).replace('“', '&ldquo;').replace('”', '&rdquo;'))
home = fill(home, 'guides', G.home_block())
home = fill(home, 'footguides', '<li><a href="guides/">Top 10 lists</a></li>')
home_path.write_text(home, encoding='utf-8')
(REPO / 'content' / 'faq-jsonld.json').write_text(json.dumps(faq_ld, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

# ---------------------------------------------------------------- the fact sheet
def rows(pairs):
    return '\n'.join(f'            <div><dt>{esc(k)}</dt>\n            <dd>{v}</dd></div>' for k, v in pairs)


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
    ('Pets', 'Welcome, up to two pets. A non-refundable fee applies for each pet.'),
    ('Check-in', esc(kit['check_in_out']['check_in'].capitalize())),
    ('Check-out', esc(kit['check_in_out']['check_out'].capitalize())),
    ('Minimum stay', 'Two to five nights, depending on the dates'),
    ('Quiet hours', '10:00 pm to 6:00 am'),
    ('Parking', 'Free, for 4 to 6 cars'),
    ('Price', esc(kit['pricing']['short'])),
    ('Managed by', esc(prop['manager'])),
    ('Guest rating', f"{esc(kit['rating']['text'])} Rating as of {esc(kit['rating']['as_of'])}."),
]
drives = [(d['place'], esc(d['time'].capitalize()) + ' by car') for d in kit['drive_times']]

levels = []
for lvl in kit['bedrooms']:
    rooms = []
    for r in lvl['rooms']:
        note = f". {text(r['notes'])}." if r.get('notes') else '.'
        rooms.append(f"              <li><strong>{esc(r['name'])}:</strong> {esc(r['beds'])}{note}</li>")
    levels.append(f"            <h3 class=\"facts__sub\">{esc(lvl['level'])}</h3>\n            <ul>\n" + '\n'.join(rooms) + '\n            </ul>')

AMEN = [('Play', 'play'), ('Unwind', 'unwind'), ('Gather', 'gather'), ('Practical', 'practical')]
amen = '\n'.join(f"            <div class=\"facts__group\">\n            <h3 class=\"facts__sub\">{label}</h3>\n            <ul>\n{bullets(kit['amenities'][k])}\n            </ul>\n            </div>" for label, k in AMEN)
know = [(g['topic'], text(g['text'])) for g in kit['good_to_know']]
qa = '\n'.join(f"            <div>\n              <h3>{text(i['q'])}</h3>\n              <p>{answer(i, '../')}</p>\n            </div>" for i in kit['faq']['items'])
summ = kit['summary']
HEAD_COMMON = f'''  <meta name="theme-color" content="#0B1626">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{esc(NAME)}">'''
OG_IMAGE = f'''  <meta property="og:image" content="{SITE}assets/img/photos/share-home.jpg">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{esc(NAME)} at dusk, seen from above: a barn-red lodge with white trim and a lit front porch, with fog in the valley and mountains behind.">
  <meta property="og:locale" content="en_US">'''


guides_line = ' Top 10 lists: ' + ', '.join(f'<a href="../guides/{g["slug"]}/">{esc(g["name"].lower())}</a>' for g in G.LISTS) + '.'


def plain_footer(up, here):
    """The short footer of the plain pages."""
    links = [('Back to the house', up)]
    if here != 'facts':
        links.append(('Fact sheet', up + 'facts/'))
    if here != 'guides':
        links.append(('Top 10 lists', up + 'guides/'))
    row = ''.join(f'<a href="{href}">{esc(label)}</a>' for label, href in links)
    return f'''  <footer class="site-footer on-dark">
    <div class="wrap">
      <div class="site-footer__base">
        <p>&copy; {esc(NAME)}. {esc(full_address)}.</p>
        <p class="site-footer__links">{row}</p>
      </div>
    </div>
  </footer>
  <p id="new-tab" hidden>Opens in a new tab</p>'''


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


def page_top(title, description, url, up, ld_obj, head='', share=None, body=''):
    """Everything from the doctype to the site header, the same on every plain page. 'up' leads to the site root.
    head: more lines for the head. share: (address, alt text) of the picture shown when the page is shared. body: a class for the body."""
    og, card = (OG_IMAGE, SITE + 'assets/img/photos/share-home.jpg') if not share else (f'''  <meta property="og:image" content="{share[0]}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{esc(share[1])}">
  <meta property="og:locale" content="en_US">''', share[0])
    return f'''<!doctype html>
<html lang="en-US" class="plain">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{url}">
{HEAD_COMMON}
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{url}">
{og}
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{card}">
  <link rel="icon" href="{up}favicon.ico" sizes="32x32">
  <link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="{up}apple-touch-icon.png">
  <link rel="preload" href="{up}fonts/libre-caslon-display-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="{up}fonts/figtree-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="{up}css/site.css">
{head}{ld(ld_obj) if ld_obj else ''}
</head>
<body{f' class="{body}"' if body else ''}>
{header(up, up)}
'''


facts = page_top(seo['facts_title'], seo['facts_description'], FACTS_URL, '../', facts_ld) + f'''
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
            <p>{price_html}</p>
            <p>{esc(prop['official']['sentence'])} Reservations are handled by {esc(prop['manager'])}, the company that manages the house.</p>
            <p><a class="btn btn--gold" href="{esc(links['book_direct'])}" target="_blank" rel="noopener">Book direct{ARROW}{NEW_TAB}</a></p>
            <ul>
              <li>Email: <!--email_off--><a href="mailto:{esc(prop['email'])}">{esc(prop['email'])}</a><!--/email_off--></li>
              <li>Book direct: {ext(links['book_direct'], host_path(links['book_direct']))}</li>
              <li>Price for your dates: {ext(links['quote'], host_path(links['quote']))}</li>
              <li>The same page with dates in its address: {ADDR_FORM}</li>
              <li>On Airbnb: {ext(links['airbnb'], host_path(links['airbnb']))}</li>
              <li>On Vrbo: {ext(links['vrbo'], host_path(links['vrbo']))}</li>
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
        <p class="facts__note">You will want a car. Rideshare is scarce in the area. <a href="../#location">See the view from the house</a>.{guides_line}</p>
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
        <h2 class="h2" id="f-know">House rules and what to know before you book</h2>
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
            <p>{esc(rating_line)}. Rating as of {esc(kit['rating']['as_of'])}.</p>
            <p><a href="../#reviews">Read ten guest reviews on the homepage</a> or {ext(kit['rating']['link'], 'read all the reviews on Airbnb')}.</p>
        </div>
      </section>
    </div>
  </main>

{plain_footer('../', 'facts')}
</body>
</html>
'''
(REPO / 'facts').mkdir(exist_ok=True)
(REPO / 'facts' / 'index.html').write_text(facts, encoding='utf-8')

# ---------------------------------------------------------------- 404
lost = f'''<!doctype html>
<html lang="en-US" class="plain">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>Page not found | {esc(NAME)}</title>
  <meta name="robots" content="noindex">
  <meta name="theme-color" content="#0B1626">
  <link rel="icon" href="/favicon.ico" sizes="32x32">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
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

# ---------------------------------------------------------------- local guides: the pages
def crumbs(trail):
    """trail: (label, href) pairs. The last one is the page itself and is not a link."""
    items = [f'            <li><a href="{href}">{esc(label)}</a></li>' for label, href in trail[:-1]]
    items.append(f'            <li aria-current="page">{esc(trail[-1][0])}</li>')
    return ('        <nav class="crumbs" aria-label="Breadcrumb">\n          <ol>\n' + '\n'.join(items)
            + '\n          </ol>\n        </nav>')


def crumbs_ld(url, trail):
    return {'@type': 'BreadcrumbList', '@id': url + '#breadcrumb', 'itemListElement': [
        {'@type': 'ListItem', 'position': n, 'name': label, 'item': item} for n, (label, item) in enumerate(trail, 1)]}


def page_ld(url, title, description, modified, trail, more=(), image=None):
    page = {'@type': 'WebPage', '@id': url + '#webpage', 'url': url, 'name': title, 'description': description,
            'isPartOf': WEBSITE, 'breadcrumb': {'@id': url + '#breadcrumb'}, 'dateModified': modified, 'inLanguage': 'en-US'}
    if image:
        page['primaryImageOfPage'] = {'@type': 'ImageObject', 'url': image}
    if more:
        page['mainEntity'] = [{'@id': m['@id']} for m in more if m['@type'] == 'ItemList']
    return {'@context': 'https://schema.org', '@graph': [page, crumbs_ld(url, trail), *more]}


def status_block(up):
    st = G.X.get('status') or {}
    if not st.get('items'):
        return ''
    pairs = [(i['topic'], text(i['text']) + ' <span class="sources">Sources: '
              + ', '.join(ext(x['url'], text(x['label'])) for x in i['sources']) + '.</span>') for i in st['items']]
    return f'''    <section class="wrap roads" id="status" aria-labelledby="g-status">
      <h2 class="h2" id="g-status">{text(st['title'])}</h2>
      <div class="roads__text">
        <dl class="fact-list">
{rows(pairs)}
        </dl>
        <p class="facts__note">Checked <time datetime="{st['as_of']['date']}">{esc(st['as_of']['shown'])}</time>. Conditions change, so follow the links before you drive.</p>
      </div>
    </section>'''


guide_pages = []      # (path inside the site, address, time its text last changed)
gdir = REPO / 'guides'
if gdir.exists():     # everything in guides/ is written by this script, so a list taken off leaves no page behind
    shutil.rmtree(gdir)
gdir.mkdir()
shared = dict(crumbs=crumbs, prop=prop, summ=summ, links=links, new_tab=NEW_TAB)
# 'tj' hides what guides.js will show with a movement (map pins, trail lines, extra facts on phones). If that script fails, or does not arrive within 8 seconds, all of it is shown without the script.
GUIDE_FILES = '  <link rel="stylesheet" href="{up}css/guides.css">\n  <script>!function(r,t){{r.add(t);setTimeout(function(){{r.contains(t+"-ready")||r.remove(t)}},8000)}}(document.documentElement.classList,"tj")</script>\n  <script src="{up}js/guides.js" defer onerror="document.documentElement.classList.remove(\'tj\')"></script>\n'


# a new line between two blocks of text, for readers that take the tags out and would join the words
BLOCKS = re.compile(r'(</(?:p|li|dt|dd|h[1-6]|div|figcaption|blockquote|summary)>)(?=<(?:p|li|dt|dd|h[1-6]|div|figcaption|blockquote|ul|ol|dl|details|summary)\b)')


def write_guide(path, url, title, description, up, trail, body, end, more, share):
    """One Top 10 page. The structured data and the icons come after the text, so a reader that stops early has read the words."""
    when = G.X['checked']['time']
    top = page_top(title, description, url, up, None, GUIDE_FILES.format(up=up), share, 'tt-page')
    page = top + body + '\n' + plain_footer(up, 'guides' if up == '../' else 'guide') + '\n' + end + ld(page_ld(url, title, description, when, trail, more, share[0])) + '\n</body>\n</html>\n'
    page = BLOCKS.sub('\\1\n', page)
    (REPO / path).parent.mkdir(exist_ok=True)
    (REPO / path).write_text(page, encoding='utf-8')
    guide_pages.append((path, url, when))


trail_index = [('Home', SITE), ('Top 10 lists', GUIDES_URL)]
share_of = lambda name, alt: (f'{SITE}assets/img/guides/share-{name}.jpg', alt)      # noqa: E731
body, end = G.index_body(shared, status_block('../'))
write_guide('guides/index.html', GUIDES_URL, G.X['title'], G.X['description'], '../', trail_index, body, end, (), share_of('index', 'Top 10 lists for Asheville, Swannanoa and Black Mountain'))
for g in G.LISTS:
    url = f"{GUIDES_URL}{g['slug']}/"
    body, end = G.list_page(g, shared)
    write_guide(f"guides/{g['slug']}/index.html", url, g['title'], g['description'], '../../', trail_index + [(g['name'], url)], body, end, G.list_ld(g, url),
                share_of(g['slug'], f"Top 10 {g['name'].lower()} {g['where']}"))

# ---------------------------------------------------------------- sitemap
sitemap = f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>{SITE}</loc><lastmod>{UPDATED_TIME}</lastmod></url>
  <url><loc>{FACTS_URL}</loc><lastmod>{UPDATED_TIME}</lastmod></url>
''' + ''.join(f'  <url><loc>{url}</loc><lastmod>{when}</lastmod></url>\n' for _, url, when in guide_pages) + '</urlset>\n'
(REPO / 'sitemap.xml').write_text(sitemap, encoding='utf-8')

for name in ['index.html', 'facts/index.html', '404.html', 'sitemap.xml'] + [path for path, _, _ in guide_pages]:
    print(f'{name}: {(REPO / name).stat().st_size:,} bytes')
