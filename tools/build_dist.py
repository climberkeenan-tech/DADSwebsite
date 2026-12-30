#!/usr/bin/env python3
"""Collect the files that go online into dist/, and nothing else.

The repository also holds working files (old design candidates, the fact file,
build tools, unused photos). None of that belongs on the public site. This
script copies the pages plus exactly the media files the pages point at, so
dist/ is the folder to publish (the host's "build output directory").

Usage: python3 tools/build_dist.py       (run tools/build_site.py first)
"""
import hashlib
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DIST = REPO / 'dist'
LIMIT = 25 * 1024 * 1024          # the host (Cloudflare) refuses any single file above 25 MiB
SITE = 'https://www.ashevilleviews.com/'
PAGES = ['index.html', 'facts/index.html', '404.html']
guides_index = REPO / 'content' / 'guides' / 'index.json'
if guides_index.exists():          # the Top 10 lists: the page with all of them and one page for each list
    PAGES += ['guides/index.html'] + [f'guides/{li["slug"]}/index.html' for li in json.loads(guides_index.read_text(encoding='utf-8'))['lists']]
FIXED = ['css/site.css', 'css/guides.css', 'js/site.js', 'js/guides.js', 'favicon.svg', 'favicon.ico', 'apple-touch-icon.png', 'sitemap.xml',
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
            ref = posixpath.normpath((base / ref).as_posix())
        if ref.startswith('assets/'):
            want.add(ref)

# the film files are named in the script
script = (REPO / 'js' / 'site.js').read_text(encoding='utf-8')
base_dir = re.search(r'data-base="([^"]+)"', (REPO / 'index.html').read_text(encoding='utf-8')).group(1)
films = {base_dir + name for name in set(re.findall(r"'(tour-[\w-]+\.mp4)'", script))}
want |= films
# Apple devices get the same films in pieces: a playlist beside each film and every file the playlist names.
# There is none for the AV1 film, which the page never gives them.
for film in films:
    if film.endswith('-av1.mp4'):
        continue
    playlist = film[:-len('.mp4')] + '.m3u8'
    want.add(playlist)
    if (REPO / playlist).is_file():
        listing = (REPO / playlist).read_text(encoding='utf-8')
        want |= {base_dir + (piece or first) for piece, first in re.findall(r'^([\w-]+\.m4s)$|URI="([^"]+)"', listing, re.M)}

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

# Styles and scripts stay on the visitor's phone for a year (see _headers), so each page asks for them by their content:
# css/site.css?v=1a2b3c4d. A changed file gets a new number, and with it everybody gets the new file at once.
number = {f: hashlib.sha256((DIST / f).read_bytes()).hexdigest()[:8] for f in FIXED if re.fullmatch(r'(css|js)/[\w-]+\.(css|js)', f) and (DIST / f).is_file()}
unnumbered = []
for page in PAGES:
    if not (DIST / page).is_file():
        continue
    raw = re.sub(r'((?:href|src)="[^"]*?)((?:css|js)/[\w-]+\.(?:css|js))"', lambda m: f'{m[1]}{m[2]}?v={number[m[2]]}"' if m[2] in number else m[0], (DIST / page).read_text(encoding='utf-8'))
    unnumbered += [f'{page} asks for {ref} without its number' for ref in re.findall(r'(?:href|src)="([^"]*\.(?:css|js))"', raw) if not ref.startswith('http')]
    (DIST / page).write_text(raw, encoding='utf-8')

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
for sheet in sorted((DIST / 'css').glob('*.css')):
    for ref in sorted(set(re.findall(r'url\(\s*["\']?([^"\')]+)', sheet.read_text(encoding='utf-8')))):
        if not ref.startswith('data:') and not ((DIST / 'css') / ref).resolve().is_file():
            broken.append(f'css/{sheet.name} points at {ref}')

count = sum(1 for p in DIST.rglob('*') if p.is_file())
print(f'dist/: {count} files, {total / 1e6:.1f} MB')
for rel in missing:
    print('  MISSING', rel)
for rel, size in big:
    print(f'  TOO BIG for the host (over 25 MiB): {rel} is {size / 1048576:.1f} MiB')
for line in broken:
    print('  NOT IN dist/:', line)
for line in unnumbered:
    print('  OLD COPY RISK:', line)
sys.exit(1 if missing or big or broken or unnumbered else 0)
