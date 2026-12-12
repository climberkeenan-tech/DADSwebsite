#!/usr/bin/env python3
"""Check the built pages the way a crawler that runs no script would read them.

Reads the raw HTML of index.html and facts/index.html (no browser) and checks that
every fact in content/content.json is there as plain text, that the structured data
matches the fact file, that nothing tells search or AI crawlers to stay away, that
every local file the pages point at exists, that the two files the host reads
(_redirects, _headers) point at pages and sections that exist, and that the contact
address stays readable on a host that hides email addresses.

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


def glue(s):
    """Text with spacing and punctuation spacing ignored, for 'is this sentence on the page' checks."""
    return re.sub(r'\s+', '', norm(s))


pages = {'index.html': (REPO / 'index.html').read_text(encoding='utf-8'),
         'facts/index.html': (REPO / 'facts' / 'index.html').read_text(encoding='utf-8')}
text = {k: visible(v) for k, v in pages.items()}
glued = {k: glue(v) for k, v in text.items()}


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
    check('4.94 out of 5 from 48 reviews on Airbnb' in text[page], f'{page}: the rating sentence is missing')
    check(f'href="{kit["links"]["book_direct"]}"' in pages[page], f'{page}: no plain link to the booking page')
    check(kit['updated']['shown'] in text[page] and f'datetime="{kit["updated"]["date"]}"' in pages[page], f'{page}: no Last updated date')
    check(on(page, kit['property']['also_listed_as']['sentence']), f'{page}: the Airbnb listing title is missing')
    check(on(page, kit['property']['official']['sentence']), f'{page}: the official-website sentence is missing')

for r in kit['reviews_verified']['reviews']:
    for para in r['text'].split('\n'):
        if para.strip():
            check(on('index.html', para), f'index.html: review by {r["name"]} is not word for word')

# ---- 2. Nothing that must not be said
for page in pages:
    t = text[page]
    for bad, why in (('—', 'an em dash'), ('$', 'a price'), ('sunset', 'the word sunset'), ('grill', 'a grill'),
                     ('BBQ', 'a BBQ'), ('fire pit', 'a fire pit'), ('fire table', 'a fire table'),
                     ('discount', 'a discount'), ('save ', 'a saving'), ('best rate', 'a best rate claim'),
                     ('lowest', 'a lowest price claim'), ('price match', 'a price match claim'), ('[', 'a placeholder')):
        check(bad.lower() not in t.lower(), f'{page}: the visible text has {why}')
    check(not re.search(r'per night|\ba night\b|from \$|\d dollars', t, re.I), f'{page}: the visible text hints at an amount')

# ---- 3. Nothing that tells crawlers to stay away
for page, raw in pages.items():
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
for url in rental['sameAs'] + [rental['potentialAction']['target']]:
    check(url in pages['index.html'], f'rental data: link not on the page: {url}')
facts_blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', pages['facts/index.html'], re.S)]
check(len(facts_blocks) == 1 and {n['@type'] for n in facts_blocks[0]['@graph']} == {'WebPage', 'BreadcrumbList'}, 'facts: structured data should be one WebPage and one BreadcrumbList')

# ---- 5. Head tags
home = pages['index.html']
check(f'<title>{html.escape(kit["seo"]["title"])}</title>' in home, 'index.html: title differs from the fact file')
check(len(re.findall(r'<meta (?:name|property)="(?:description|og:description|twitter:description)" content="' + re.escape(html.escape(kit['seo']['description'], quote=True)) + '">', home)) == 3, 'index.html: description differs from the fact file')
check('<link rel="canonical" href="https://www.ashevilleviews.com/">' in home, 'index.html: canonical')
check('<link rel="canonical" href="https://www.ashevilleviews.com/facts/">' in pages['facts/index.html'], 'facts: canonical')
for page, raw in pages.items():
    # Airbnb's trademark guidelines: the name may appear in body text only, never in a title or a heading
    titles = re.findall(r'<title>(.*?)</title>', raw, re.S) + re.findall(r'<h[1-6]\b[^>]*>(.*?)</h[1-6]>', raw, re.S)
    check(not any('airbnb' in t.lower() for t in titles), f'{page}: the word Airbnb is in a title or heading')
    check(len(re.findall(r'<h1\b', raw)) == 1, f'{page}: should have exactly one h1')
    check('lang="en-US"' in raw, f'{page}: no language')
sm = (REPO / 'sitemap.xml').read_text(encoding='utf-8')
check(sm.count('<loc>') == 2 and '<loc>https://www.ashevilleviews.com/facts/</loc>' in sm and sm.count(f'<lastmod>{kit["updated"]["time"]}</lastmod>') == 2, 'sitemap.xml: pages or dates are wrong')
check(re.fullmatch(re.escape(kit['updated']['date']) + r'T\d\d:\d\d:\d\d\+00:00', kit['updated']['time']) is not None, 'fact file: updated.time is not on updated.date with a UTC offset')
check('changefreq' not in sm and 'priority' not in sm, 'sitemap.xml: has changefreq or priority (ignored by Google and Bing)')

# ---- 6. Every local file a page points at exists
for page, raw in pages.items():
    base = (REPO / page).parent
    refs = set(re.findall(r'(?:href|src)="([^"#]+)', raw))
    for srcset in re.findall(r'(?:srcset|imagesrcset)="([^"]+)"', raw):
        refs |= {part.strip().split(' ')[0] for part in srcset.split(',')}
    for ref in sorted(refs):
        if re.match(r'(https?:|mailto:|data:|tel:)', ref):
            continue
        target = (base / ref.split('?')[0]).resolve()
        if target.is_dir():
            target = target / 'index.html'
        check(target.exists(), f'{page}: missing file {ref}')

# ---- 7. The two files the host reads
ids = {page: set(re.findall(r'\bid="([^"]+)"', raw)) for page, raw in pages.items()}
rules = [line.split() for line in (REPO / '_redirects').read_text(encoding='utf-8').splitlines()
         if line.strip() and not line.startswith('#')]
check(len(rules) >= 6, '_redirects: the old addresses are missing')
for rule in rules:
    line = ' '.join(rule)
    check(len(rule) == 3 and rule[2] == '301', f'_redirects: not "old new 301": {line}')
    if len(rule) != 3:
        continue
    old, new = rule[0], rule[1]
    check(old.startswith('/') and old not in ('/', '/facts/', '/facts') and not old.startswith('/assets'), f'_redirects: would forward a real page: {line}')
    path, _, frag = new.partition('#')
    page = {'/': 'index.html', '/facts/': 'facts/index.html'}.get(path)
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
for page, raw in pages.items():
    body = raw[raw.index('<body'):]
    body = re.sub(r'<script\b.*?</script>', ' ', body, flags=re.S)
    kept = re.findall(r'<!--email_off-->(.*?)<!--/email_off-->', body, flags=re.S)
    rest = re.sub(r'<!--email_off-->.*?<!--/email_off-->', ' ', body, flags=re.S)
    check(any(kit['property']['email'] in k for k in kept), f'{page}: the contact address is not marked to stay readable')
    check(not re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', rest), f'{page}: an email address the host would hide')

print(f'{passes} checks passed, {len(fails)} failed')
for f in fails:
    print('  FAIL', f)
sys.exit(1 if fails else 0)
