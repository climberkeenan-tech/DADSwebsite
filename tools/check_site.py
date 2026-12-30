#!/usr/bin/env python3
"""Check the built pages the way a crawler that runs no script would read them.

Reads the raw HTML of every page (no browser) and checks that every fact in
content/content.json is on the homepage and the fact sheet as plain text, that the
structured data matches the fact file, that nothing tells search or AI crawlers to
stay away, that every local file and every section a page links to exists, that the
two files the host reads (_redirects, _headers) point at pages and sections that
exist, that the contact address stays readable on a host that hides email addresses,
and that each Top 10 list prints every word of its data file, with a way to reach, park at and
book every place.

Usage: python3 tools/check_site.py        exit code 1 when a check fails
"""
import html
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
kit = json.loads((REPO / 'content' / 'content.json').read_text(encoding='utf-8'))
fails, passes = [], 0


def check(ok, label):
    global passes
    if ok:
        passes += 1
    else:
        fails.append(label)


def norm(s):
    s = html.unescape(s).replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def visible(raw):
    """The text a reader gets without running scripts: tags, scripts and styles removed."""
    body = raw[raw.index('<body'):]
    body = re.sub(r'<(script|style|noscript)\b.*?</\1>', ' ', body, flags=re.S)
    body = re.sub(r'<!--.*?-->', ' ', body, flags=re.S)
    return norm(re.sub(r'<[^>]+>', ' ', body))


def spoken(raw):
    """Every word a crawler takes from a page, not only the text on screen: the body text with its noscript parts,
    the title, the text attributes (alt, title, aria-label, content and every data- attribute that holds words: the script
    shows data-caption and data-album in the photo viewer and turns data-scroll-row into a label) and each string in the structured data."""
    parts = []
    body = raw[raw.index('<body'):]
    body = re.sub(r'<(script|style)\b.*?</\1>', ' ', body, flags=re.S)
    body = re.sub(r'<!--.*?-->', ' ', body, flags=re.S)
    parts.append(re.sub(r'<[^>]+>', ' ', body))
    parts += re.findall(r'<title>(.*?)</title>', raw, re.S)
    parts += [value for name, value in re.findall(r'\b(alt|title|aria-label|placeholder|content|data-[a-z-]+)="([^"]*)"', raw)
              if name not in ('data-stem', 'data-base')]      # those two hold file paths

    def walk(node):
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif isinstance(node, str):
            parts.append(node)
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
        walk(json.loads(block))
    return norm(' '.join(parts))


def glue(s):
    """Text with spacing and punctuation spacing ignored, for 'is this sentence on the page' checks."""
    return re.sub(r'\s+', '', norm(s))


pages = {'index.html': (REPO / 'index.html').read_text(encoding='utf-8'),
         'facts/index.html': (REPO / 'facts' / 'index.html').read_text(encoding='utf-8')}
text = {k: visible(v) for k, v in pages.items()}
glued = {k: glue(v) for k, v in text.items()}

# The Top 10 lists: content/guides/index.json names them. Each has one page, and one data file (the hikes have one file per level)
GUIDES = REPO / 'content' / 'guides'
gindex = json.loads((GUIDES / 'index.json').read_text(encoding='utf-8')) if (GUIDES / 'index.json').exists() else None
lists = gindex['lists'] if gindex else []
for li in lists:
    li['_parts'] = [{**json.loads((GUIDES / f'{name}.json').read_text(encoding='utf-8')), '_file': name, '_level': level}
                    for name, level in ([(lv['file'], lv['id']) for lv in li['levels']] if 'levels' in li else [(li['slug'], None)])]
guide_files = (['guides/index.html'] + [f"guides/{li['slug']}/index.html" for li in lists]) if gindex else []
guide_pages = {f: (REPO / f).read_text(encoding='utf-8') if (REPO / f).exists() else '' for f in guide_files}
for f, raw in guide_pages.items():
    check(bool(raw), f'{f}: the page is missing (run tools/build_site.py)')
guide_pages = {f: raw for f, raw in guide_pages.items() if raw}
every_page = {**pages, '404.html': (REPO / '404.html').read_text(encoding='utf-8'), **guide_pages}


def on(page, sentence):
    return glue(sentence) in glued[page]


# ---- 1. Every fact is in the raw HTML of both pages
for page in pages:
    for item in kit['faq']['items']:
        check(on(page, item['q']), f'{page}: question missing: {item["q"]}')
        check(on(page, item['a']), f'{page}: answer missing: {item["q"]}')
    check(on(page, kit['pricing']['text']), f'{page}: the line on where to see the price is missing')
    check(on(page, kit['summary']['text']), f'{page}: the summary sentence is missing')
    check(on(page, kit['summary']['who_sentence']), f'{page}: the who-stays sentence is missing')
    for group in kit['amenities'].values():
        for line in group:
            check(on(page, line), f'{page}: amenity missing: {line}')
    for d in kit['drive_times']:
        check(d['place'] in text[page] and d['time'].replace('about ', '') in text[page], f'{page}: drive time missing: {d["place"]}')
    for g in kit['good_to_know']:
        check(on(page, g['text']), f'{page}: good-to-know missing: {g["topic"]}')
    for lvl in kit['bedrooms']:
        for r in lvl['rooms']:
            check(on(page, r['name']) and on(page, r['beds']), f'{page}: bedroom missing: {r["name"]}')
    a = kit['property']['address']
    check(a['street'] in text[page] and a['zip'] in text[page], f'{page}: the address is missing')
    check(f"{kit['rating']['score']} out of 5 from {kit['rating']['count']} reviews on Airbnb" in text[page] and f"Rating as of {kit['rating']['as_of']}" in text[page], f'{page}: the rating sentence or its date is missing')
    check(kit['rating'].get('guest_favorite') is True or not re.search(r'guest favou?rite', pages[page], re.I), f'{page}: says Guest favorite, but the fact file does not say that the listing shows the badge')
    check(not re.search(r'parking for 4 cars|hanging chair|&copy; \d{4}|around the fire\b', pages[page]), f'{page}: holds words that were corrected on 2026-12-30')
    check(not re.search(r'from (?!%d\b)\d+ reviews' % kit['rating']['count'], text[page]) and not re.search(r'all (?!%d\b)\d+ reviews' % kit['rating']['count'], text[page], re.I), f'{page}: a review count differs from the fact file')
    check(f'href="{kit["links"]["book_direct"]}"' in pages[page], f'{page}: no plain link to the booking page')
    check(f'href="{kit["links"]["quote"]}"' in pages[page], f'{page}: no plain link to the page that shows the quote')
    check(kit['links']['quote_pattern'] in text[page], f'{page}: the address form for a dated quote is missing')
    check(kit['updated']['shown'] in text[page] and f'datetime="{kit["updated"]["date"]}"' in pages[page], f'{page}: no Last updated date')
    check(on(page, kit['property']['also_listed_as']['sentence']), f'{page}: the Airbnb listing title is missing')
    check(on(page, kit['property']['official']['sentence']), f'{page}: the official-website sentence is missing')

for r in kit['reviews_verified']['reviews']:
    for para in r['text'].split('\n'):
        if para.strip():
            check(on('index.html', para), f'index.html: review by {r["name"]} is not word for word')

# ---- 2. Nothing that must not be said
for page in list(pages) + ['404.html']:
    t = spoken(every_page[page])
    for bad, why in (('—', 'an em dash'), ('$', 'a price'), ('sunset', 'the word sunset'), ('grill', 'a grill'),
                     ('BBQ', 'a BBQ'), ('fire pit', 'a fire pit'), ('fire table', 'a fire table'),
                     ('discount', 'a discount'), ('save ', 'a saving'), ('best rate', 'a best rate claim'),
                     ('lowest', 'a lowest price claim'), ('price match', 'a price match claim'), ('[', 'a placeholder')):
        check(bad.lower() not in t.lower(), f'{page}: the text, a text attribute or the structured data has {why}')
    check(not re.search(r'per night|\ba night\b|from \$|\d dollars', t, re.I), f'{page}: the text, a text attribute or the structured data hints at an amount')

# How the rent is worked out is nobody's business but the owner's (taken out on 2026-12-30): the site only says where to get a quote
for page, raw in every_page.items():
    found = re.search(r'flex(?:ible|ed)? (?:pric|rent|rate)|nightly rate|(?:changes?|varies|vary|rises?|depends?) with (?:the )?demand|dynamic pric|how pricing works|price changes', spoken(raw), re.I)
    check(not found, f'{page}: says how the rent is worked out: {found and found[0]!r}')

# The script's own words (labels it shows or speaks) follow the same rules
js_words = norm(' '.join(m.group(2) for m in re.finditer(r"""(['"])((?:\\.|(?!\1)[^\\\n])*)\1""", (REPO / 'js' / 'site.js').read_text(encoding='utf-8'))))
for bad, why in (('—', 'an em dash'), ('sunset', 'the word sunset'), ('grill', 'a grill'), ('BBQ', 'a BBQ'), ('fire pit', 'a fire pit'),
                 ('fire table', 'a fire table'), ('discount', 'a discount'), ('best rate', 'a best rate claim'),
                 ('lowest', 'a lowest price claim'), ('price match', 'a price match claim')):
    check(bad.lower() not in js_words.lower(), f'js/site.js: a string has {why}')
check(not re.search(r'per night|\ba night\b|\$\d|\d dollars', js_words, re.I), 'js/site.js: a string hints at an amount')

# Facts that are typed into the homepage by hand must agree with the fact file
for page in pages:
    years = re.findall(r'\b[Bb]uilt (?:in )?(\d{4})\b', text[page])
    check(years and all(int(y) == kit['property']['built'] for y in years), f'{page}: the year built is missing or differs from the fact file: {years}')
    lots = re.findall(r'\babout [\d.]+ acres?\b', text[page], re.I)
    check(lots and all(x.lower() == kit['property']['lot'].lower() for x in lots), f'{page}: the lot size is missing or differs from the fact file: {lots}')
    ins = re.findall(r'\bafter \d{1,2}:\d\d [ap]m\b', text[page], re.I)
    outs = re.findall(r'\bby \d{1,2}:\d\d [ap]m\b', text[page], re.I)
    check(ins and all(x.lower() == kit['check_in_out']['check_in'].lower() for x in ins), f'{page}: a check-in time is missing or differs from the fact file: {ins}')
    check(outs and all(x.lower() == kit['check_in_out']['check_out'].lower() for x in outs), f'{page}: a check-out time is missing or differs from the fact file: {outs}')

# No two blocks of text joined with nothing between their tags: a reader that joins tag text would glue the words
for page, raw in every_page.items():
    joins = re.findall(r'</(?:p|li|dt|dd|h[1-6]|div|td|th|figcaption|blockquote|summary)><(?:p|li|dt|dd|h[1-6]|div|td|th|figcaption|blockquote|ul|ol|dl|details|summary)\b', raw)
    check(not joins, f'{page}: {len(joins)} blocks of text are joined with nothing between their tags, such as {joins[:1]}')
    breaks = re.findall(r'\w<br\s*/?>\w', raw)
    check(not breaks, f'{page}: a line break has words touching on both sides, such as {breaks[:1]} (put a new line after the break)')

# ---- 3. Nothing that tells crawlers to stay away
for page, raw in {**pages, **guide_pages}.items():
    # Each of these removes a page, or its text, from search results or from AI answers (Google and Bing)
    check(not re.search(r'nosnippet|noindex|noarchive|nocache|max-snippet|data-nosnippet|ai-grounding|ai-training', raw, re.I), f'{page}: has a robots, snippet or AI limit')
check('noindex' in (REPO / '404.html').read_text(encoding='utf-8'), '404.html: should carry noindex')
robots = (REPO / 'robots.txt').read_text(encoding='utf-8')
for bot in ('Googlebot', 'Bingbot', 'OAI-SearchBot', 'ChatGPT-User', 'Claude-SearchBot', 'Claude-User', 'PerplexityBot', 'Perplexity-User'):
    check(f'User-agent: {bot}' in robots, f'robots.txt: {bot} is not named')
check(not re.search(r'^Disallow:\s*/\s*$', robots, re.M), 'robots.txt: blocks the whole site')
check('Sitemap: https://www.ashevilleviews.com/sitemap.xml' in robots, 'robots.txt: no Sitemap line')
check(not re.search(r'GPTBot|ClaudeBot|Google-Extended|CCBot|__usage_ai-training', robots), 'robots.txt: names a training crawler or the no-training signal (they are allowed through the * group)')

# ---- 4. Structured data
blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', pages['index.html'], re.S)]
types = [b.get('@type', 'graph') for b in blocks]
check(types == ['VacationRental', 'graph', 'FAQPage'], f'index.html: structured data blocks are {types}')
rental = json.loads((REPO / 'content' / 'jsonld.json').read_text(encoding='utf-8'))
check(blocks and blocks[0] == rental, 'index.html: the rental data differs from content/jsonld.json')
if len(blocks) == 3:
    qa = [(q['name'], q['acceptedAnswer']['text']) for q in blocks[2]['mainEntity']]
    check(qa == [(i['q'], i['a']) for i in kit['faq']['items']], 'index.html: the question data differs from the fact file')
    for q, a in qa:
        check(on('index.html', q) and on('index.html', a), f'index.html: question data not visible: {q}')
    page_node = [n for n in blocks[1]['@graph'] if n['@type'] == 'WebPage'][0]
    check(page_node['dateModified'] == kit['updated']['time'], 'index.html: dateModified differs from the fact file')
dumped = json.dumps(blocks)
check(not re.search(r'"(price|priceRange|offers|aggregateRating|review)"', dumped), 'structured data: holds a price or a rating (not allowed)')
check('geo' not in rental, 'structured data: has coordinates (not verified yet)')
occ = rental['containsPlace']
check(occ['numberOfBedrooms'] == int([f for f in kit['key_facts'] if f['label'] == 'Bedrooms'][0]['value']), 'rental data: bedrooms differ')
check(occ['occupancy']['value'] == int([f for f in kit['key_facts'] if f['label'] == 'Sleeps'][0]['value']), 'rental data: guests differ')
check(sum(b['numberOfBeds'] for b in occ['bed']) == int([f for f in kit['key_facts'] if f['label'] == 'Beds'][0]['value']), 'rental data: beds differ')
key = {f['label']: f['value'] for f in kit['key_facts']}
check(occ['numberOfBathroomsTotal'] == int(key['Bathrooms']), 'rental data: bathrooms differ')
check(occ['floorSize']['value'] == int(key['Square feet'].replace(',', '')), 'rental data: floor size differs')
check(occ['yearBuilt'] == kit['property']['built'], 'rental data: year built differs')


def clock(words):
    """'after 4:00 pm' as 16:00:00"""
    m = re.search(r'(\d{1,2}):(\d\d) (am|pm)', words)
    return f"{int(m.group(1)) % 12 + (12 if m.group(3) == 'pm' else 0):02d}:{m.group(2)}:00"


check(rental['checkinTime'] == clock(kit['check_in_out']['check_in']), 'rental data: check-in time differs')
check(rental['checkoutTime'] == clock(kit['check_in_out']['check_out']), 'rental data: check-out time differs')
a = kit['property']['address']
check([rental['address'][k] for k in ('streetAddress', 'addressLocality', 'addressRegion', 'postalCode', 'addressCountry')]
      == [a['street'], a['city'], a['state'], a['zip'], a['country']], 'rental data: address differs')
check(rental['name'] == kit['property']['name'] and rental['email'] == kit['property']['email'], 'rental data: name or email differs')
check(rental['potentialAction']['target'] == kit['links']['book_direct'], 'rental data: booking link differs')
WORDS = {1: 'a', 3: 'three', 6: 'six'}
beds = {b['typeOfBed']: b['numberOfBeds'] for b in occ['bed']}
check(f"{WORDS.get(beds.get('King'))} kings, {WORDS.get(beds.get('Queen'))} queens and {WORDS.get(beds.get('Day bed'))} day bed" in kit['bedrooms_summary']['text'],
      'rental data: the kinds of bed differ from the bedrooms summary')
for label, shown in (('Bedrooms', 'Bedrooms'), ('Sleeps', 'Guests'), ('Beds', 'Beds'), ('Bathrooms', 'Bathrooms'),
                     ('Full kitchens', 'Full kitchens'), ('Square feet', 'Square feet')):
    check(re.search(r'<dt>' + shown + r'</dt>\s*<dd>' + re.escape(key[label]) + r'</dd>', pages['index.html']) is not None,
          f'index.html: the at-a-glance panel does not show {shown} {key[label]}')
VISIBLE_FOR = {'hotTub': 'hot tub', 'wifi': 'Wi-Fi', 'kitchen': 'kitchens', 'washerDryer': 'washers', 'tv': 'TVs', 'fireplace': 'fireplace',
               'ac': 'Air conditioning', 'heating': 'heating', 'crib': 'travel crib', 'microwave': 'microwave', 'ovenStove': 'oven, stove',
               'petsAllowed': 'Pets are welcome', 'smokingAllowed': 'No smoking', 'parkingType': 'Free parking'}
for f in occ['amenityFeature']:
    word = VISIBLE_FOR.get(f['name'], f['name'])
    check(word.lower() in text['index.html'].lower(), f'rental data: "{f["name"]}" is not stated in words on the page')
for url in rental['image']:
    local = url.replace('https://www.ashevilleviews.com/', '')
    stem = local.rsplit('-', 1)[0]
    check(stem in pages['index.html'], f'rental data: image not shown on the page: {local}')
check(kit['links']['quote'] in rental['sameAs'] and kit['links']['quote'].endswith('/' + rental['identifier']), "rental data: the manager's page for the house is not in sameAs, or its id differs from the identifier")
# The address form for a dated quote: the manager's page plus three fields, printed with placeholders, as text
form = kit['links']['quote_pattern']
check(form == kit['links']['quote'] + '?checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&num_guests=N', 'links.quote_pattern is not the quote page plus the check-in, check-out and guest fields')
check(form in kit['faq']['items'][0]['a'] and 'cost' in kit['faq']['items'][0]['q'], 'the cost answer does not give the address form for a dated quote')
check(form not in kit['pricing']['text'], 'pricing.text (the Book section) holds the address form: it belongs in the cost answer and on the fact sheet')
for page, raw in every_page.items():
    check(not re.search(r'check-?(in|out)=\d', raw, re.I), f'{page}: prints a dated quote address with real dates (they go stale): only the form with placeholders is allowed')
    bad = [v for v in re.findall(r'(?:href|src)="([^"]*)"', re.sub(r'<script\b.*?</script>', '', raw, flags=re.S)) if re.search(r'[<>\s]', v) or not v]
    check(not bad, f'{page}: a broken address in a link: {bad[:2]}')
    check('checkin=YYYY-MM-DD' not in ''.join(re.findall(r'href="[^"]*"', raw)), f'{page}: the address form is a link (its placeholders lead nowhere)')
    check(raw.count(html.escape(form)) == raw.count('<span class="addr">' + html.escape(form) + '</span>'), f'{page}: the address form is printed outside the span that lets it wrap on a phone')
for url in rental['sameAs'] + [rental['potentialAction']['target']]:
    check(url in pages['index.html'], f'rental data: link not on the page: {url}')
facts_blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', pages['facts/index.html'], re.S)]
check(len(facts_blocks) == 1 and {n['@type'] for n in facts_blocks[0]['@graph']} == {'WebPage', 'BreadcrumbList'}, 'facts: structured data should be one WebPage and one BreadcrumbList')

# ---- 5. Head tags
home = pages['index.html']
check(f'<title>{html.escape(kit["seo"]["title"])}</title>' in home, 'index.html: title differs from the fact file')
check(len(re.findall(r'<meta (?:name|property)="(?:description|og:description|twitter:description)" content="' + re.escape(html.escape(kit['seo']['description'], quote=True)) + '">', home)) == 3, 'index.html: description differs from the fact file')
check('<link rel="canonical" href="https://www.ashevilleviews.com/">' in home, 'index.html: canonical')
# the picture of a shared link: the size the tags give, and small enough for WhatsApp
for page in ('index.html', 'facts/index.html'):
    tags = dict(re.findall(r'<meta (?:property|name)="(og:image|og:image:width|og:image:height|twitter:image)" content="([^"]+)"', pages[page]))
    at = 'https://www.ashevilleviews.com/assets/img/photos/share-home.jpg'
    check(tags == {'og:image': at, 'og:image:width': '1200', 'og:image:height': '630', 'twitter:image': at}, f'{page}: the picture for shared links is {tags}')
share_file = REPO / 'assets' / 'img' / 'photos' / 'share-home.jpg'
if share_file.exists():
    check(share_file.stat().st_size < 300_000, f'share-home.jpg is {share_file.stat().st_size:,} bytes: chats are reported to drop pictures over 300 KB')
check(f'<meta name="google-site-verification" content="{kit["seo"]["google_site_verification"]["value"]}">' in home, 'index.html: the Search Console verification tag of the previous site is gone')
check('<link rel="canonical" href="https://www.ashevilleviews.com/facts/">' in pages['facts/index.html'], 'facts: canonical')
for page, raw in {**pages, **guide_pages}.items():
    # Airbnb's trademark guidelines: the name may appear in body text only, never in a title or a heading
    titles = re.findall(r'<title>(.*?)</title>', raw, re.S) + re.findall(r'<h[1-6]\b[^>]*>(.*?)</h[1-6]>', raw, re.S)
    check(not any('airbnb' in t.lower() for t in titles), f'{page}: the word Airbnb is in a title or heading')
    check(len(re.findall(r'<h1\b', raw)) == 1, f'{page}: should have exactly one h1')
    check('lang="en-US"' in raw, f'{page}: no language')
sm = (REPO / 'sitemap.xml').read_text(encoding='utf-8')
check(sm.count('<loc>') == 2 + len(guide_files) and '<loc>https://www.ashevilleviews.com/</loc>' in sm and '<loc>https://www.ashevilleviews.com/facts/</loc>' in sm
      and sm.count(f'<lastmod>{kit["updated"]["time"]}</lastmod>') >= 2, 'sitemap.xml: pages or dates are wrong')
check(re.fullmatch(re.escape(kit['updated']['date']) + r'T\d\d:\d\d:\d\d\+00:00', kit['updated']['time']) is not None, 'fact file: updated.time is not on updated.date with a UTC offset')
check('changefreq' not in sm and 'priority' not in sm, 'sitemap.xml: has changefreq or priority (ignored by Google and Bing)')

# ---- 6. Every local file and every section a page links to exists
ids = {page: set(re.findall(r'\bid="([^"]+)"', raw)) for page, raw in every_page.items()}
for page, raw in every_page.items():
    base = (REPO / page).parent
    refs = set(re.findall(r'(?:href|src|poster)="([^"]+)"', raw))
    for srcset in re.findall(r'(?:srcset|imagesrcset)="([^"]+)"', raw):
        refs |= {part.strip().split(' ')[0] for part in srcset.split(',')}
    for ref in sorted(refs):
        if re.match(r'(https?:|mailto:|data:|tel:)', ref):
            continue
        path, _, frag = ref.partition('#')
        path = path.split('?')[0]
        target = REPO / page if not path else (REPO / path.lstrip('/') if path.startswith('/') else base / path).resolve()
        if target.is_dir():
            target = target / 'index.html'
        check(target.exists(), f'{page}: missing file {ref}')
        if frag and target.exists():
            where = str(target.relative_to(REPO))
            check(frag in ids.get(where, ()), f'{page}: the link {ref} leads to a section that does not exist')

# The film: every whole file the page may ask for is there, and the ones Apple devices may get are also there in pieces
site_js = (REPO / 'js/site.js').read_text(encoding='utf-8')
films = sorted(set(re.findall(r"'(tour-[\w-]+)\.mp4'", site_js)))
video_dir = REPO / re.search(r'data-base="([^"]+)"', (REPO / 'index.html').read_text(encoding='utf-8')).group(1)
check(len(films) == 5, 'the page script names the five films')
lengths = []
for stem in films:
    check((video_dir / f'{stem}.mp4').is_file(), f'film {stem}.mp4 is there')
    if stem.endswith('-av1'):
        continue
    playlist = video_dir / f'{stem}.m3u8'
    check(playlist.is_file(), f'film {stem} is there in pieces for Apple devices')
    if playlist.is_file():
        listing = playlist.read_text(encoding='utf-8')
        parts = re.findall(r'^([\w-]+\.m4s)$|URI="([^"]+)"', listing, re.M)
        check(len(parts) > 10 and all((video_dir / (a or b)).is_file() for a, b in parts), f'film {stem}: every piece in its playlist is there')
        check(listing.rstrip().endswith('#EXT-X-ENDLIST'), f'film {stem}: the playlist has an end')
        lengths.append(sum(float(x) for x in re.findall(r'#EXTINF:([\d.]+)', listing)))
check(not lengths or max(lengths) - min(lengths) < 0.5, 'the films in pieces are all the same length')

# ---- 7. The two files the host reads
real = {'/': 'index.html', '/facts/': 'facts/index.html', **{'/' + f[:-len('index.html')]: f for f in guide_files}}
rules = [line.split() for line in (REPO / '_redirects').read_text(encoding='utf-8').splitlines()
         if line.strip() and not line.startswith('#')]
check(len(rules) >= 6, '_redirects: the old addresses are missing')
for rule in rules:
    line = ' '.join(rule)
    check(len(rule) == 3 and rule[2] == '301', f'_redirects: not "old new 301": {line}')
    if len(rule) != 3:
        continue
    old, new = rule[0], rule[1]
    check(old.startswith('/') and old.rstrip('/') + '/' not in real and not old.startswith(('/assets', '/guides')), f'_redirects: would forward a real page: {line}')
    path, _, frag = new.partition('#')
    page = real.get(path)
    check(page is not None, f'_redirects: forwards to a page that does not exist: {line}')
    if page and frag:
        check(frag in ids[page], f'_redirects: no section "{frag}" on {page}: {line}')
# _headers: the host's free copies of the site stay out of search, and no rule limits search or AI on the real address
blocks = {}
for line in (REPO / '_headers').read_text(encoding='utf-8').splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    if line[0] in ' \t':
        blocks[pattern].append(line.strip())
    else:
        pattern = line.strip()
        check(pattern not in blocks, f'_headers: {pattern} is there twice')
        blocks[pattern] = []
FREE = ('https://:worker.:account.workers.dev/*', 'https://:project.pages.dev/*', 'https://:version.:project.pages.dev/*')
for pattern in FREE:
    check(blocks.get(pattern) == ['X-Robots-Tag: noindex'], f'_headers: no noindex rule for {pattern}')
for pattern, lines in blocks.items():
    if pattern in FREE:
        continue
    check(pattern.startswith('/'), f'_headers: an unexpected address: {pattern}')
    check(lines and all(re.fullmatch(r'[A-Za-z-]+: \S.*', x) for x in lines), f'_headers: a line under {pattern} is not "Name: value"')
    check(not re.search(r'x-robots-tag|noindex|nosnippet|noarchive|content-signal|ai-grounding|ai-training', ' '.join(lines), re.I), f'_headers: a search or AI limit on the real address under {pattern}')

# ---- 8. The contact address stays readable where the host hides email addresses
# Cloudflare swaps an address in the page text, or in a link, for a code that only script can read.
# Text between <!--email_off--> and <!--/email_off--> is left alone, and so are <head> and <script>.
for page, raw in every_page.items():
    body = raw[raw.index('<body'):]
    body = re.sub(r'<script\b.*?</script>', ' ', body, flags=re.S)
    kept = re.findall(r'<!--email_off-->(.*?)<!--/email_off-->', body, flags=re.S)
    rest = re.sub(r'<!--email_off-->.*?<!--/email_off-->', ' ', body, flags=re.S)
    if page in pages:
        check(any(kit['property']['email'] in k for k in kept), f'{page}: the contact address is not marked to stay readable')
    check(not re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', rest), f'{page}: an email address the host would hide')

# ---- 9. The Top 10 lists: every word of the data files is on the page, every place can be reached, nothing that must not be said
SITE = 'https://www.ashevilleviews.com/'
GONE = ('cradleofforestry.com', 'flatironhotel.com/luminosa')      # taken over by a gambling site, and a page that is gone
LEVEL = {'easy': ('Easy',), 'medium': ('Moderate',), 'hard': ('Hard',)}      # AllTrails' own word for each level


def faults(words):
    """What the text of a list must not hold."""
    out = [why for bad, why in (('—', 'an em dash'), ('–', 'an en dash'), (';', 'a semicolon'), ('!', 'an exclamation mark')) if bad in words]
    if re.search(r'\[[^\]]*\]|\b(TODO|TBD|XXX|lorem)\b', words):
        out.append('a placeholder')
    if re.search(r'\b(happy ending|discount code)\b', words, re.I):
        out.append('words that do not belong here')
    return out


def every_text(node, skip=('sources', 'unsure', 'open', 'url', 'alltrails_url', 'coords_from', 'id', 'near', 'lat', 'lng')):
    """Every string of a data file that the page prints."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k not in skip and not k.startswith('_'):
                yield from every_text(v)
    elif isinstance(node, list):
        for v in node:
            yield from every_text(v)
    elif isinstance(node, str):
        yield node


if gindex:
    home, facts_page = pages['index.html'], pages['facts/index.html']
    photos = json.loads((GUIDES / 'photos.json').read_text(encoding='utf-8'))
    coords = json.loads((GUIDES / 'coords.json').read_text(encoding='utf-8'))
    gi = guide_pages.get('guides/index.html', '')
    gi_text = glue(visible(gi)) if gi else ''
    share = lambda name: f'{SITE}assets/img/guides/share-{name}.jpg'      # noqa: E731
    for f, raw in guide_pages.items():
        # People land here from a search. Reader views and text tools drop asides, headers and footers, so the name has to be in the text itself
        kept = visible(re.sub(r'<(aside|footer|script)\b.*?</\1>', ' ', raw, flags=re.S))
        check(kept.count(kit['property']['name']) >= 1 and 'vacation rental house' in kept, f'{f}: its own text does not say which house this is')
        # With the tags taken out and nothing put in their place, a number must not run into the word or the number beside it
        for row in re.findall(r'<a class="row".*?</a>|<h[34] class="park__title">.*?</h[34]>|<(?:li|article) class="tt-card.*?</(?:li|article)>', raw, re.S):
            bare = html.unescape(re.sub(r'<svg.*?</svg>|<[^>]+>', '', row, flags=re.S))
            parts = [html.unescape(x).strip() for x in re.findall(r'>([^<>]+)<', re.sub(r'<svg.*?</svg>', '', row, flags=re.S)) if x.strip()]
            check(' '.join(bare.split()) == ' '.join(' '.join(parts).split()), f'{f}: words run together without the tags: {bare[:70]}')
    check('href="guides/"' in home, 'index.html: no link to the page with all the lists')
    check(len(lists) == 13, f'guides: {len(lists)} lists in the index, and the owner asked for 13')
    check(glue(gindex['teaser']) in glued['index.html'], 'index.html: the line about the Top 10 lists is missing')
    for page, raw, words in [('index.html', home, ''), ('facts/index.html', facts_page, '')] + [(f, r, '') for f, r in guide_pages.items()]:
        check(not re.search(r'\b(the|our) local guides?\b|local guides on this', visible(raw), re.I), f'{page}: still speaks of the local guides (they are Top 10 lists now)')

    # Every photo a page shows is credited on that page, the ones on its cards too. A Creative Commons photo needs the name, the source and the license.
    for page, raw in [('index.html', home)] + list(guide_pages.items()):
        shown = set(re.findall(r'assets/img/guides/photo-([a-z0-9-]+?)-\d+\.webp', raw))
        check(page == 'facts/index.html' or shown, f'{page}: no guide photo found')
        for ph in sorted(shown):
            p = photos['photos'][ph]
            check(html.escape(p['url'], quote=True) in raw and html.escape(p['credit'], quote=False) in html.unescape(raw).replace('&', '&amp;'), f'{page}: the photo {ph} is shown without its credit')
            check(not p.get('license') or (p['license'] in raw and (not p.get('license_url') or p['license_url'] in raw)), f'{page}: the photo {ph} is shown without its license')

    def head_of(f, raw, url, title, description, name):
        check(f'<link rel="canonical" href="{url}">' in raw, f'{f}: canonical')
        check(f'<title>{html.escape(title)}</title>' in raw, f'{f}: title differs from its data file')
        check(raw.count(f'content="{html.escape(description, quote=True)}"') == 3, f'{f}: description differs from its data file')
        check(len(title) <= 95 and 90 <= len(description) <= 200, f'{f}: the title has {len(title)} characters and the description {len(description)}')
        check(f'<meta property="og:image" content="{share(name)}">' in raw, f'{f}: no picture for a shared link')
        check(f'<loc>{url}</loc><lastmod>{gindex["checked"]["time"]}</lastmod>' in sm, f'sitemap.xml: {url} or its date is missing')
        check(gindex['checked']['shown'] in visible(raw) and f'datetime="{gindex["checked"]["date"]}"' in raw, f'{f}: does not say when it was checked')
        for note in gindex['how'] + [gindex['drive_note']]:
            check(glue(note) in glue(visible(raw)), f'{f}: how we picked: text missing: {note[:60]}')
        used, have = set(re.findall(r'<use href="#(i-[a-z0-9-]+)"', raw)), set(re.findall(r'<symbol id="(i-[a-z0-9-]+)"', raw))
        check(used <= have, f'{f}: icons without a drawing: {sorted(used - have)}')
        ids_here = re.findall(r'\bid="([^"]+)"', raw)
        check(len(ids_here) == len(set(ids_here)), f'{f}: an id is used twice: {sorted({i for i in ids_here if ids_here.count(i) > 1})}')
        for bad in GONE:
            check(bad not in raw, f'{f}: links to {bad}')
        for word in ('—', '['):
            check(word not in visible(raw), f'{f}: the page has "{word}"')
        for href in re.findall(r'href="(http[^"]*)"', raw):
            check(href.startswith(('https://', 'http://www.loc.gov')), f'{f}: a link that is not https: {href[:90]}')

    if gi:
        head_of('guides/index.html', gi, SITE + 'guides/', gindex['title'], gindex['description'], 'index')
        for item in (gindex.get('status') or {}).get('items', []):
            check(glue(item['text']) in gi_text and item['sources'] and all(html.escape(x['url'], quote=True) in gi for x in item['sources']), f'guides/index.html: road notes or their sources missing: {item["topic"]}')
        check(gindex['status']['as_of']['shown'] in visible(gi), 'guides/index.html: the road notes do not say when they were checked')
    for words in every_text({k: gindex[k] for k in ('title', 'description', 'intro', 'teaser', 'how', 'how_hikes', 'drive_note', 'house', 'no_map', 'lists', 'status')}):
        for fault in faults(words):
            check(False, f'guides index text has {fault}: {words[:70]}')

    answer = [i for i in kit['faq']['items'] if (i.get('link') or {}).get('page') == 'guides/']
    check(len(answer) == 1, 'faq: one answer should link to the page with all the lists')
    for word in ('hikes', 'fine dining', 'coffee and breakfast', 'breweries', 'arts and culture', 'family fun', 'rainy day', 'shopping', 'happy hour', 'must do', 'girls and guys weekend'):
        check(answer and word in answer[0]['a'].lower(), f'faq: the answer about things to do does not name: {word}')

    for li in lists:
        f, url = f"guides/{li['slug']}/index.html", f"{SITE}guides/{li['slug']}/"
        raw = guide_pages.get(f, '')
        if not raw:
            continue
        g = glue(visible(raw))
        head_of(f, raw, url, li['title'], li['description'], li['slug'])
        check(f'href="guides/{li["slug"]}/"' in home, f'index.html: no link to the list {li["slug"]}')
        check(f'href="../guides/{li["slug"]}/"' in facts_page, f'facts/index.html: no link to the list {li["slug"]}')
        check(f'href="{li["slug"]}/"' in gi, f'guides/index.html: no link to the list {li["slug"]}')
        for other in lists:
            check(other is li or f'href="../{other["slug"]}/"' in raw, f'{f}: no link to the list {other["slug"]}')
        blocks_g = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)]
        graph = blocks_g[0]['@graph'] if len(blocks_g) == 1 else []
        kinds = [n['@type'] for n in graph]
        check(kinds == ['WebPage', 'BreadcrumbList'] + ['ItemList'] * len(li['_parts']) + ['FAQPage'], f'{f}: structured data holds {kinds}')
        check(not re.search(r'"(aggregateRating|review|ratingValue)"', json.dumps(graph)), f'{f}: structured data holds a rating (ratings of others are not ours to mark up)')
        if graph:
            check(graph[0]['dateModified'] == gindex['checked']['time'], f'{f}: dateModified differs from the date it was checked')
            check([i['item'] for i in graph[1]['itemListElement']] == [SITE, SITE + 'guides/', url], f'{f}: breadcrumb data is wrong')
            said = [(q['name'], q['acceptedAnswer']['text']) for q in graph[-1]['mainEntity']]
            check(said == [(q['q'], q['a']) for part in li['_parts'] for q in part['qa']], f'{f}: the question data differs from the data file')
        for k, part in enumerate(li['_parts']):
            level, spot = part['_level'], f"{f} ({part['_file']})"
            places = part['places']
            check(len(places) == 10, f'{spot}: {len(places)} places')
            if graph:
                items = graph[2 + k]['itemListElement']
                check([(i['position'], i['item']['name'], i['url']) for i in items] == [(n, p['name'], f"{url}#{p['id']}") for n, p in enumerate(places, 1)], f'{spot}: the list data differs from the data file')
            heads = re.findall(r'<span class="entry__num" data-ed-fixed>(\d+)</span>\s*<h[23] class="entry__name" id="([^"]+)-name">(.*?)</h[23]>', raw)
            for n, p in enumerate(places, 1):
                check((str(n), p['id']) in [(a, b) for a, b, _ in heads] and any(b == p['id'] and norm(c) == norm(p['name']) for a, b, c in heads), f'{spot}: no numbered heading for {n}. {p["name"]}')
                where = f'{spot}: {p["name"]}'
                m = re.search(r'<section class="entry[^"]*" id="' + re.escape(p['id']) + r'".*?</section>', raw, re.S)
                check(m is not None, f'{where}: no entry')
                if not m:
                    continue
                block, words = m.group(0), glue(re.sub(r'<[^>]+>', ' ', m.group(0)))
                check('61 South Lexington' not in words or 'early 2027' in words, f'{where}: names the Biltmore Avenue Garage, but not the repairs that can close it in early 2027')
                check('Whole house' not in p['best_for'] or p['whole_house']['answer'] == 'Yes', f'{where}: tagged "Whole house", but the entry does not say yes to 19 people')
                for text_ in [p['name'], p['kind'], p['area'], p['hook'], p['tip'], p['whole_house']['how'], p['parking']['name'], p['parking']['text'], *p['story'], *p['best_for'], *p['facts'].values()] \
                        + [x for q in p['picks'] for x in (q['name'], q['why'])] + [q['text'] for q in p['proof']] + [s['what'] for s in p.get('steps', [])] + [x for x in (p.get('address'), p.get('phone')) if x]:
                    check(glue(text_) in words, f'{where}: text missing: {text_[:60]}')
                check(len(' '.join(p['story']).split()) >= 90 and len(p['picks']) == 3 and len(p['parking']['text'].split()) >= 15 and p['proof'], f'{where}: the write-up is too thin')
                links_ = [p.get('url')] + [q['url'] for q in p['proof']] + ([p['book']['url']] if p.get('book') else []) + ([p['hike']['alltrails_url']] if p.get('hike') else [])
                for u in links_:
                    check(not u or f'href="{html.escape(u, quote=True)}"' in block, f'{where}: link missing: {u}')
                if p.get('phone'):
                    digits = re.sub(r'\D', '', re.split(r'\b(?:ext|x)\b', p['phone'])[0])
                    check(len(digits) == 10 and f'href="tel:+1{digits}"' in block, f'{where}: the phone link does not dial the number shown')
                key_ = f"{part['_file']}/{p['id']}"
                check(p.get('phone') or p.get('url') or p.get('book'), f'{where}: no way to reach the place')
                check('google.com/maps/dir/' in block or key_ in gindex['no_map'] or coords[key_]['mode'] in ('home', 'area'), f'{where}: no directions to the parking')
                line = re.search(r'<p class="entry__where">.*?</p>', block, re.S)
                check(line and (' drive from the house<' in line[0] or gindex['no_map'].get(key_, '?') in html.unescape(line[0])), f'{where}: the time under the name does not say that it is a drive')
                if level:
                    h = p['hike']
                    check(h['alltrails_url'].startswith('https://www.alltrails.com/') and h['alltrails_label'] in LEVEL[level], f'{where}: AllTrails calls it {h["alltrails_label"]}, and it is on the {level} list')
                    # An honest time: never faster than the pace Shenandoah National Park gives its visitors, or 2 mph plus an hour per 1,000 feet
                    slow = max(h['miles'] / {'easy': 1.5, 'medium': 1.3, 'hard': 1.2}[level], h['miles'] / 2 + h['gain_ft'] / 1000)
                    hours = [float(n) / (60 if (u or h['time'].split()[-1]).startswith('min') else 1) for n, u in re.findall(r'([\d.]+)(?: (hr|min))?', h['time'])]
                    check(hours and min(hours) >= .85 * slow and max(hours) >= slow, f'{where}: {h["time"]} for {h["miles"]} miles and {h["gain_ft"]} feet is faster than an ordinary walker, who needs {slow:.1f} hours')
                    row = re.search(r'<a class="row" href="#' + re.escape(p['id']) + r'".*?</a>', raw, re.S)[0]
                    check(h['time'][1:] + ' on foot<' in row and '<span class="row__by">drive</span>' in row, f'{where}: the list does not say which time is the walk and which is the drive')
                    check(f'{h["miles"]:g} mi' in norm(re.sub(r'<[^>]+>', '', block)) and f'{h["gain_ft"]:,} ft' in block, f'{where}: miles or climb missing')
                    check('google.com/maps/dir/' in block and 'class="trail"' in block and len(p.get('steps', [])) >= 2, f'{where}: directions, trail map or steps missing')
                if key_ in gindex['parkway']:
                    check('planyourvisit/roadclosures.htm' in block, f'{where}: needs the Parkway, and the road status link is missing')
            for q in part['qa']:
                check(glue(q['q']) in g and glue(q['a']) in g, f'{spot}: question missing: {q["q"]}')
            for b in part['bench']:
                check(glue(b['name']) in g and glue(b['why']) in g and f'href="{html.escape(b["url"], quote=True)}"' in raw, f'{spot}: one of the three more is missing: {b["name"]}')
            check(not {b['name'] for b in part['bench']} & {p['name'] for p in places}, f'{spot}: a place is on the list and among the three more')
            for words in every_text({k_: v for k_, v in part.items() if not k_.startswith('_')}):
                for fault in faults(words):
                    check(False, f'{spot}: {fault} in: {words[:70]}')

print(f'{passes} checks passed, {len(fails)} failed')
for f in fails:
    print('  FAIL', f)
sys.exit(1 if fails else 0)
