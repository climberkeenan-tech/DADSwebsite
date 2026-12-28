#!/usr/bin/env python3
"""Bring the words that were changed in the private preview into the real site.

The preview keeps every change in its own database (collection "edits"). Save that list to a file, then:

    python3 tools/apply_edits.py <edits.json>            shows every change, where it belongs, and what needs a second look
    python3 tools/apply_edits.py <edits.json> --write    also changes the files, for every change that is safe to make by itself

A change is made by itself only if the old words stand in exactly one place in the source files, or in the one place that
belongs to the page and entry it was made on. Everything else is listed for a person to do. A change that touches a price, a
saving, a guest review, a phone number, a count of beds or guests, or the words Top 10 is always marked, because other
pages and the data for search engines say the same thing and have to follow.

After --write: python3 tools/build_site.py && python3 tools/check_site.py
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if len(sys.argv) < 2 or sys.argv[1].startswith('-'):
    sys.exit(__doc__)
WRITE = '--write' in sys.argv
raw = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
docs = raw.get('docs', raw) if isinstance(raw, dict) else raw
edits = [d.get('data', d) for d in docs]
edits = sorted((e for e in edits if e.get('before') is not None), key=lambda e: e.get('at', 0))

LOOK = [(r'\$\s?\d|\bsav(e|ing|ings)\b|\bcheap|\bdiscount|\blowest\b', 'a price or a saving'),
        (r'\(\d{3}\) \d{3}-\d{4}|@', 'a phone number or an email address'),
        (r'\b(\d+|seven|ten|four|nineteen) (bed|bedroom|bath|bathroom|guest|kitchen)s?\b|\bsleeps\b|square feet', 'a fact about the house that other pages repeat'),
        (r'\bstars?\b|\breviews?\b|\brated\b|\bvoted\b|\baward', 'a rating, a review or an award'),
        (r'—|–|;', 'a dash or semicolon the site does not use')]


def flat(s):
    """The same words however they are stored: straight quotes, single spaces."""
    s = s.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').replace('\u00a0', ' ').replace('\u200b', '')
    return re.sub(r'\s+', ' ', s).strip()


def strings(node, path=()):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from strings(v, path + (k,))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from strings(v, path + (i,))
    elif isinstance(node, str):
        yield path, node


def put(node, path, value):
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = value


SKIP = ('sources', 'unsure', 'open', 'url', 'id', 'coords_from', '_changes')
files = {}
index = json.loads((REPO / 'content/guides/index.json').read_text(encoding='utf-8'))
belongs = {f"guides/{li['slug']}/index.html": [lv['file'] for lv in li['levels']] if 'levels' in li else [li['slug']] for li in index['lists']}
for name in ['content/content.json', 'content/guides/index.json'] + [f'content/guides/{f}.json' for fs in belongs.values() for f in fs]:
    files[name] = json.loads((REPO / name).read_text(encoding='utf-8'))
pages = {'index.html': (REPO / 'index.html').read_text(encoding='utf-8')}

done = by_hand = 0
for e in edits:
    page, before, after = e.get('page', ''), e['before'], e.get('after', '')
    notes = sorted({why for pattern, why in LOOK if re.search(pattern, before + ' ' + after, re.I) and not (why.startswith('a dash') and not re.search(pattern, after))})
    if after == '':
        notes.append('the words were taken out completely')
    if any(p.get('href') for p in e.get('inside', [])) and e.get('tag') not in ('a', 'h2', 'h3'):
        notes.append('there is a link inside this sentence')
    own = [f'content/guides/{f}.json' for f in belongs.get(page, [])] or (['content/guides/index.json'] if page == 'guides/index.html' else ['content/content.json'])
    hits = [(f, path) for f in own + [f for f in files if f not in own] for path, s in strings(files[f]) if not any(str(k).startswith(SKIP) for k in path) and flat(s) == flat(before)]
    near = [h for h in hits if h[0] in own]
    chosen = near if len(near) == 1 else hits if len(hits) == 1 else []
    if not chosen and page == 'index.html' and not hits:      # words typed straight into the homepage
        same = [m.start() for m in re.finditer(re.escape(before), pages['index.html'])]
        chosen = [('index.html', same[0])] if len(same) == 1 else []
    print(f"\n{page}  {e.get('where', '')}")
    print('   was:', before)
    print('   now:', after or '(nothing)')
    for n in notes:
        print('   LOOK:', n)
    if chosen and after:
        f, path = chosen[0]
        print('   goes to', f, '' if f == 'index.html' else ' / '.join(map(str, path)))
        done += 1
        if WRITE:
            if f == 'index.html':
                pages[f] = pages[f].replace(before, after, 1)
            else:
                put(files[f], path, after)
    else:
        by_hand += 1
        print('   BY HAND:', f'{len(hits)} places hold these words' if hits else 'the words are put together by a tool or stand between tags')

if WRITE and done:
    for name, data in files.items():
        text = json.dumps(data, indent=1 if name.startswith('content/guides/') else 2, ensure_ascii=False) + '\n'
        path = REPO / name
        if json.loads(path.read_text(encoding='utf-8')) != data:
            path.write_text(text, encoding='utf-8')
    if pages['index.html'] != (REPO / 'index.html').read_text(encoding='utf-8'):
        (REPO / 'index.html').write_text(pages['index.html'], encoding='utf-8')
print(f"\n{len(edits)} changes: {done} {'made' if WRITE else 'can be made'} by this script, {by_hand} by hand.")
