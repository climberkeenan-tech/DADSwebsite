#!/usr/bin/env python3
"""Check the built pages the way a crawler that runs no script would read them.

Reads the raw HTML of every page (no browser) and checks that every fact in
content/content.json is on the homepage and the fact sheet as plain text, that the
structured data matches the fact file, that nothing tells search or AI crawlers to
stay away, that every local file and every section a page links to exists, that the
two files the host reads (_redirects, _headers) point at pages and sections that
exist, that the contact address stays readable on a host that hides email addresses,
and that each local guide prints what its data file holds, in the agreed plain style.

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

# The local guides: content/guides/index.json names them, and each has a data file and a page
GUIDES = REPO / 'content' / 'guides'
gindex = json.loads((GUIDES / 'index.json').read_text(encoding='utf-8')) if (GUIDES / 'index.json').exists() else None
guides = [json.loads((GUIDES / f'{slug}.json').read_text(encoding='utf-8')) for slug in gindex['order']] if gindex else []
guide_files = (['guides/index.html'] + [f"guides/{g['slug']}/index.html" for g in guides]) if gindex else []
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
    check(on(page, kit['pricing']['text']), f'{page}: the pricing explanation is missing')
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
headers = (REPO / '_headers').read_text(encoding='utf-8')
for host in ('https://:project.pages.dev/*', 'https://:version.:project.pages.dev/*'):
    check(re.search(re.escape(host) + r'\n[ \t]+X-Robots-Tag: noindex', headers), f'_headers: no noindex rule for {host}')
check(not re.search(r'^(/|https://(www\.)?ashevilleviews)', headers, re.M), '_headers: a rule would touch the real address')
check(len(re.findall(r'X-Robots-Tag', headers, re.I)) == 2 and not re.search(r'ai-grounding|ai-training|nosnippet|noarchive', headers, re.I), '_headers: an extra robots or AI limit')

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

# ---- 9. The local guides print what their data files hold, in the plain style agreed for them
SITE = 'https://www.ashevilleviews.com/'
PRAISE = ('amazing', 'awesome', 'stunning', 'breathtaking', 'world-class', 'world class', 'must-see', 'must-visit', 'must see', 'must visit',
          'hidden gem', 'unforgettable', 'incredible', 'gorgeous', 'legendary', 'top-rated', 'top rated', 'mouthwatering', 'delicious',
          'perfect', 'the best', 'best-kept', 'iconic', 'charming', 'cozy', 'vibrant', 'nestled', 'boasts', 'famous', 'favorite', 'beloved')


def prose_faults(words):
    """What the guide text must not hold. Returns the list of faults found in one piece of text."""
    out = []
    low = words.lower()
    for bad, why in (('—', 'an em dash'), ('–', 'an en dash'), (';', 'a semicolon'), ('!', 'an exclamation mark'), ('$', 'an amount'), ('[', 'a placeholder')):
        if bad in words:
            out.append(why)
    out += [f'the praise word "{w}"' for w in PRAISE if re.search(r'\b' + re.escape(w) + r'\b', low)]
    if re.search(r'\b(we|our|ours|us|We|Our)\b', words):
        out.append('first person (we, our, us)')
    if re.search(r'\b\d{1,2}(:\d\d)?\s?(am|pm|a\.m\.|p\.m\.)(?![a-z])', low):
        out.append('a clock time (opening hours go out of date)')
    return out


def slug_of(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower().replace('&', ' and ')).strip('-')


if gindex:
    check(not gindex.get('draft'), 'guides: content/guides/index.json is still marked as a draft')
    home, facts_page = pages['index.html'], pages['facts/index.html']
    check('href="guides/"' in home, 'index.html: no link to the local guides')
    gi = guide_pages.get('guides/index.html', '')
    gi_text = visible(gi) if gi else ''
    check(f'<link rel="canonical" href="{SITE}guides/">' in gi, 'guides/index.html: canonical')
    check(f'<title>{html.escape(gindex["title"])}</title>' in gi, 'guides/index.html: title differs from its data file')
    check(gi.count(f'content="{html.escape(gindex["description"], quote=True)}"') == 3, 'guides/index.html: description differs from its data file')
    for para in gindex['intro'] + gindex['method'] + [gindex['drive_note'], gindex['teaser'], gindex['also_note']]:
        for fault in prose_faults(para):
            check(False, f'guides index text has {fault}: {para[:60]}')
    # The drive times to the towns are the fact file's own sentence, so the guides and the homepage cannot disagree
    for para in gindex['intro'] + gindex['method'] + [kit['summary']['drive_sentence']]:
        check(glue(para) in glue(gi_text), f'guides/index.html: text missing: {para[:60]}')
    check(glue(gindex['teaser']) in glued['index.html'], 'index.html: the line about the local guides is missing')
    check(f'<lastmod>{gindex["checked"]["time"]}</lastmod>' in sm and f'<loc>{SITE}guides/</loc>' in sm, 'sitemap.xml: the guides page or its date is missing')
    for item in (gindex.get('status') or {}).get('items', []):
        check(glue(item['text']) in glue(gi_text) and all(x['url'] in gi for x in item['sources']) and item['sources'], f'guides/index.html: status or its sources missing: {item["topic"]}')
        for fault in prose_faults(item['text']):
            check(False, f'guides status "{item["topic"]}" has {fault}')
    # A sentence about the guides may name only guides that are on the site, and the answer that sends readers
    # to the guides names every one of them. Both went wrong once, when a guide was written before it was published.
    topics = {'restaurants': r'restaurant', 'hikes': r'\bhik', 'things-to-do': r'things to do', 'breweries': r'brewer',
              'cocktail-bars': r'cocktail', 'art-and-culture': r'\bart and culture\b', 'outdoor-adventures': r'outdoor adventure'}
    said = [('guides index', x) for x in gindex['intro'] + gindex['method'] + [gindex['teaser'], gindex['description']]]
    said += [(f"guides/{g['slug']}", x) for g in guides for x in g['intro'] + g['method'] + [g['description'], g['card']]]
    said += [('faq: ' + i['q'], i['a']) for i in kit['faq']['items']]
    for where, words in said:
        for sentence in re.split(r'(?<=[.?])\s+', words):
            if 'guide' in sentence.lower():
                for slug, pattern in topics.items():
                    check(slug in gindex['order'] or not re.search(pattern, sentence, re.I), f'{where}: names a guide that is not on the site ({slug}): {sentence[:70]}')
    to_guides = [i for i in kit['faq']['items'] if (i.get('link') or {}).get('page') == 'guides/']
    check(len(to_guides) == 1, 'faq: one answer should link to the local guides page')
    for i in to_guides:
        for slug in gindex['order']:
            check(re.search(topics.get(slug, slug.replace('-', ' ')), i['a'], re.I) is not None, f'faq: "{i["q"]}" does not name the guide {slug}')
    seen_names = {}
    for g in guides:
        f = f"guides/{g['slug']}/index.html"
        raw = guide_pages.get(f, '')
        if not raw:
            continue
        t, url = visible(raw), f"{SITE}guides/{g['slug']}/"
        check(not g.get('draft'), f'{f}: its data file is still marked as a draft')
        check(f'<link rel="canonical" href="{url}">' in raw, f'{f}: canonical')
        check(f'<title>{html.escape(g["title"])}</title>' in raw, f'{f}: title differs from its data file')
        check(raw.count(f'content="{html.escape(g["description"], quote=True)}"') == 3, f'{f}: description differs from its data file')
        check(f'<h1 class="page-title">{html.escape(g["h1"])}</h1>' in raw, f'{f}: h1 differs from its data file')
        blocks_g = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)]
        ok = len(blocks_g) == 1 and [n['@type'] for n in blocks_g[0]['@graph']] == ['WebPage', 'BreadcrumbList']
        check(ok, f'{f}: structured data should be one WebPage and one BreadcrumbList')
        if ok:
            check(blocks_g[0]['@graph'][0]['dateModified'] == g['checked']['time'], f'{f}: dateModified differs from the date it was checked')
            check([i['item'] for i in blocks_g[0]['@graph'][1]['itemListElement']] == [SITE, SITE + 'guides/', url], f'{f}: breadcrumb data is wrong')
        check(re.fullmatch(re.escape(g['checked']['date']) + r'T\d\d:\d\d:\d\d\+00:00', g['checked']['time']) is not None, f'{f}: checked.time is not on checked.date with a UTC offset')
        check(g['checked']['shown'] in t and f'datetime="{g["checked"]["date"]}"' in raw, f'{f}: no Checked date')
        check(f'<loc>{url}</loc><lastmod>{g["checked"]["time"]}</lastmod>' in sm, f'sitemap.xml: {url} or its date is missing')
        check(f'href="guides/{g["slug"]}/"' in home, f'index.html: no link to the guide {g["slug"]}')
        check(f'href="../guides/{g["slug"]}/"' in facts_page, f'facts/index.html: no link to the guide {g["slug"]}')
        check(f'href="{g["slug"]}/"' in gi, f'guides/index.html: no link to the guide {g["slug"]}')
        for para in g['intro'] + g['method'] + [g['card'], g['description'], g['title'], g['h1']]:
            for fault in prose_faults(para):
                check(False, f'{f}: {fault} in: {para[:60]}')
        for para in g['intro'] + g['method']:
            check(glue(para) in glue(t), f'{f}: text missing: {para[:60]}')
        places = g['places'][:10]
        check(6 <= len(places) <= 10 and str(len(places)) in g['title'], f'{f}: {len(places)} places, and the title must give that number')
        order = [p['miles_from_swannanoa_center'] for p in places]
        check(order == sorted(order), f'{f}: the places are not listed from nearest to farthest (by road miles)')
        check(len({slug_of(p['name']) for p in places}) == len(places), f'{f}: two places share a name')
        heads = re.findall(r'<h2 class="place__name"[^>]*><span class="place__num">(\d+)\.</span> (.*?)</h2>', raw)
        check(heads == [(str(n), html.escape(p['name'])) for n, p in enumerate(places, 1)], f'{f}: the numbered headings differ from the data file')
        for p in places:
            name = p['name']
            check(seen_names.setdefault(name, f) == f, f'{f}: {name} is also in {seen_names[name]}')
            check(glue(p['summary']) in glue(t), f'{f}: summary missing: {name}')
            check(f'href="#{slug_of(name)}"' in raw and f'id="{slug_of(name)}"' in raw, f'{f}: no jump link for {name}')
            for fact in p.get('facts', []):
                check(glue(fact['value']) in glue(t), f'{f}: {name}: fact missing: {fact["label"]}')
            for field in ('address', 'phone'):
                if p.get(field):
                    check(glue(p[field]) in glue(t), f'{f}: {name}: {field} missing')
            if p.get('phone'):
                check(f'href="tel:+1{re.sub(r"[^0-9]", "", p["phone"])[:10]}"' in raw, f'{f}: {name}: the phone link does not dial the number shown')
            check(p.get('url', '').startswith('https://') and f'href="{html.escape(p["url"], quote=True)}"' in raw, f'{f}: {name}: no link to its website')
            check(bool(p.get('area')) and bool(p.get('kind')), f'{f}: {name}: kind or area missing')
            for words in [p['summary'], p['kind'], p.get('helene', '')] + p.get('good_for', []) + [x for fact in p.get('facts', []) for x in (fact['label'], fact['value'])]:
                for fault in prose_faults(words):
                    check(False, f'{f}: {name}: {fault} in: {words[:60]}')
        if g.get('also_consider'):
            check(glue(gindex['also_note']) in glue(t), f'{f}: the note above "Also worth a look" is missing')
        check(not {a['name'] for a in g.get('also_consider', [])} & {p['name'] for p in places}, f'{f}: a place is both on the list and under "Also worth a look"')
        for a in g.get('also_consider', []):
            check(a.get('url', '').startswith('https://') and f'href="{html.escape(a["url"], quote=True)}"' in raw, f'{f}: also worth a look: no link for {a["name"]}')
            check(glue(a['why']) in glue(t), f'{f}: also worth a look missing: {a["name"]}')
            for fault in prose_faults(a['why'] + ' ' + a['kind']):
                check(False, f'{f}: {a["name"]}: {fault}')
        for bad, why in (('—', 'an em dash'), ('$', 'an amount'), ('[', 'a placeholder')):
            check(bad not in spoken(raw), f'{f}: the page has {why}')

print(f'{passes} checks passed, {len(fails)} failed')
for f in fails:
    print('  FAIL', f)
sys.exit(1 if fails else 0)
