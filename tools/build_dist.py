#!/usr/bin/env python3
"""Collect the files that go online into dist/, and nothing else.

The repository also holds working files (old design candidates, the fact file,
build tools, unused photos). None of that belongs on the public site. This
script copies the pages plus exactly the media files the pages point at, so
dist/ is the folder to publish (the host's "build output directory").

Usage: python3 tools/build_dist.py       (run tools/build_site.py first)
"""
import json
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DIST = REPO / 'dist'
LIMIT = 25 * 1024 * 1024          # Cloudflare Pages refuses any single file above 25 MiB
SITE = 'https://www.ashevilleviews.com/'
PAGES = ['index.html', 'facts/index.html', '404.html']
guides_index = REPO / 'content' / 'guides' / 'index.json'
if guides_index.exists():          # the local guides: one page for the list of guides and one for each guide
    listing = json.loads(guides_index.read_text(encoding='utf-8'))
    drafts = [name for name, data in [('index', listing)] + [(slug, json.loads((guides_index.parent / f'{slug}.json').read_text(encoding='utf-8'))) for slug in listing['order']] if data.get('draft')]
    if drafts:
        sys.exit('Not building dist/: these guide files are still marked as drafts: ' + ', '.join(drafts))
    PAGES += ['guides/index.html'] + [f'guides/{slug}/index.html' for slug in listing['order']]
FIXED = ['css/site.css', 'js/site.js', 'favicon.svg', 'sitemap.xml',
         'fonts/figtree-latin-wght-normal.woff2', 'fonts/libre-caslon-display-latin-400-normal.woff2',
         'fonts/LICENSE-Figtree.txt', 'fonts/LICENSE-LibreCaslonDisplay.txt',
         '_headers',      # read by the host: keeps its free duplicate address out of search indexes
         '_redirects']    # read by the host: forwards the previous website's addresses

if DIST.exists():
    shutil.rmtree(DIST)
want, missing = set(PAGES + FIXED), []

# the IndexNow key file: a 32-character name at the top level
want |= {p.name for p in REPO.glob('*.txt') if re.fullmatch(r'[0-9a-f]{32}\.txt', p.name)}

for page in PAGES:
    raw = (REPO / page).read_text(encoding='utf-8')
    base = Path(page).parent
    refs = set(re.findall(r'(?:href|src|poster)="([^"#?]+)', raw))
    for srcset in re.findall(r'(?:srcset|imagesrcset)="([^"]+)"', raw):
        refs |= {part.strip().split(' ')[0] for part in srcset.split(',')}
    refs |= set(re.findall(r'content="(' + re.escape(SITE) + r'assets/[^"]+)"', raw))      # share image
    refs |= set(re.findall(r'"(' + re.escape(SITE) + r'assets/[^"]+)"', raw))               # structured data images
    for stem in re.findall(r'data-stem="([^"]+)"', raw):                                     # the photo viewer asks for these
        refs |= {f'{stem}-{w}.{ext}' for w in (800, 1600, 2400) for ext in ('avif', 'jpg')}
    for ref in refs:
        if ref.startswith(SITE):
            ref = ref[len(SITE):]
        elif re.match(r'(https?:|mailto:|data:|tel:|/)', ref):
            continue
        else:
            ref = str((base / ref)).replace('\\', '/')
            ref = re.sub(r'(^|/)[^/]+/\.\./', r'\1', ref).lstrip('./')
        if ref.startswith('assets/'):
            want.add(ref)

# the film files are named in the script
script = (REPO / 'js' / 'site.js').read_text(encoding='utf-8')
base_dir = re.search(r'data-base="([^"]+)"', (REPO / 'index.html').read_text(encoding='utf-8')).group(1)
want |= {base_dir + name for name in set(re.findall(r"'(tour-[\w-]+\.mp4)'", script))}

total, big = 0, []
for rel in sorted(want):
    src = REPO / rel
    if not src.is_file():
        missing.append(rel)
        continue
    dst = DIST / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    size = src.stat().st_size
    total += size
    if size > LIMIT:
        big.append((rel, size))

# robots.txt for the public folder: the working folders are not there, so no Disallow lines are needed
robots = (REPO / 'robots.txt').read_text(encoding='utf-8')
(DIST / 'robots.txt').write_text('\n'.join(line for line in robots.split('\n') if not line.startswith('Disallow:')) + ('' if robots.endswith('\n') else '\n'), encoding='utf-8')

# Last, read the pages as they stand in dist/: every local file they point at has to be in dist/ too
broken = []
for page in PAGES:
    if not (DIST / page).is_file():
        continue
    raw = (DIST / page).read_text(encoding='utf-8')
    refs = set(re.findall(r'(?:href|src|poster)="([^"#?]+)', raw))
    for srcset in re.findall(r'(?:srcset|imagesrcset)="([^"]+)"', raw):
        refs |= {part.strip().split(' ')[0] for part in srcset.split(',')}
    for ref in sorted(refs):
        if re.match(r'(https?:|mailto:|data:|tel:)', ref):
            continue
        target = (DIST / ref.lstrip('/')) if ref.startswith('/') else ((DIST / page).parent / ref).resolve()
        if target.is_dir():
            target = target / 'index.html'
        if not target.is_file():
            broken.append(f'{page} points at {ref}')
css = (DIST / 'css' / 'site.css').read_text(encoding='utf-8') if (DIST / 'css' / 'site.css').is_file() else ''
for ref in sorted(set(re.findall(r'url\(\s*["\']?([^"\')]+)', css))):
    if not ref.startswith('data:') and not ((DIST / 'css') / ref).resolve().is_file():
        broken.append(f'css/site.css points at {ref}')

count = sum(1 for p in DIST.rglob('*') if p.is_file())
print(f'dist/: {count} files, {total / 1e6:.1f} MB')
for rel in missing:
    print('  MISSING', rel)
for rel, size in big:
    print(f'  TOO BIG for Cloudflare Pages (over 25 MiB): {rel} is {size / 1048576:.1f} MiB')
for line in broken:
    print('  NOT IN dist/:', line)
sys.exit(1 if missing or big or broken else 0)
