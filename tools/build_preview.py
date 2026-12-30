#!/usr/bin/env python3
"""Build the private preview of the whole site, with the click-to-edit layer added.

The preview is a claude.ai artifact. It is a copy of the real pages with four differences:
  - folder links end in index.html, because the preview has no web server behind it
  - tags meant for search engines and link cards are left out
  - tools/preview/editor.js is loaded, so the text can be edited in place
  - photos and film are not copied: the artifact already holds them, and keeps them when pages are replaced

Usage: python3 tools/build_preview.py <out_dir> [--published <list_files.json>]

Run tools/build_site.py first. With --published (the saved answer of the artifact's file list), the script also
writes <out_dir>/../publish.json: only the files that are new or different, ready to hand to the publish step.
It prints every photo or film the pages ask for that is in neither place.
"""
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if len(sys.argv) < 2 or sys.argv[1].startswith('-'):
    sys.exit(__doc__)
OUT = Path(sys.argv[1]).resolve()
if OUT == REPO or REPO in OUT.parents and OUT.name != 'preview-build':
    sys.exit('Give a folder outside the repository (or one named preview-build).')
published = None
if '--published' in sys.argv:
    listing = json.loads(Path(sys.argv[sys.argv.index('--published') + 1]).read_text(encoding='utf-8'))
    published = {f['path']: f.get('sha256') for f in listing['files']}

TITLE = 'Hope Views combined'     # the artifact's own name, kept in step with its first page
ABOUT = {
    'index.html': 'Private preview of the website for a seven-bedroom vacation rental house near Asheville and Black Mountain, '
                  'North Carolina. It opens on a tour film, then photos of every room, guest reviews, location, questions and booking. '
                  'The owner can switch on Edit text, click any sentence and type over it.',
    'facts/index.html': 'Private preview of the fact sheet page of a vacation rental website: beds, amenities, drive times, house rules and '
                        'booking. The owner can switch on Edit text, click any sentence and type over it.',
}
ABOUT_GUIDE = ('Private preview of a local guide page on a vacation rental website near Asheville and Black Mountain, North Carolina: '
               'Top 10 lists of places with details on parking, booking and what to expect. '
               'The owner can switch on Edit text, click any sentence and type over it.')

pages = ['index.html', 'facts/index.html']
pages += sorted(str(p.relative_to(REPO)) for p in (REPO / 'guides').glob('**/index.html'))
shared = ['css/site.css', 'js/site.js', 'fonts/figtree-latin-wght-normal.woff2', 'fonts/libre-caslon-display-latin-400-normal.woff2']
shared += [str(p.relative_to(REPO)) for name in ('css/guides.css', 'js/guides.js') for p in [REPO / name] if p.exists()]

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)


def folder_link(m):
    ref = m.group(2)
    if re.match(r'(https?:|mailto:|tel:|data:|sms:|/|#)', ref) or ref == '':
        return m.group(0)
    path, hash_, frag = ref.partition('#')
    if path.endswith('/') or path in ('.', '..'):
        path = path.rstrip('/') + '/index.html'
    return f'{m.group(1)}{path}{hash_}{frag}"'


wanted = set()
for page in pages:
    raw = (REPO / page).read_text(encoding='utf-8')
    depth = page.count('/')
    up = '../' * depth
    # for search engines and link cards only
    raw = re.sub(r'[ \t]*<!-- build:jsonld.*?<!-- /build:jsonld -->\n?', '', raw, flags=re.S)
    raw = re.sub(r'[ \t]*<script type="application/ld\+json">.*?</script>\n?', '', raw, flags=re.S)
    raw = re.sub(r'[ \t]*<link rel="(?:canonical|preload|icon|apple-touch-icon|alternate)"[^>]*>\n?', '', raw)
    raw = re.sub(r'[ \t]*<meta (?:property="og:|name="(?:twitter:|google-site-verification|description))[^>]*>\n?', '', raw)
    # the Claude app draws a page with viewport-fit=cover under its own top bar
    raw = raw.replace(', viewport-fit=cover', '')
    if page == 'index.html':
        raw = re.sub(r'<title>.*?</title>', f'<title>{TITLE}</title>', raw, count=1, flags=re.S)
    about = ABOUT.get(page, ABOUT_GUIDE)
    raw = re.sub(r'(<title>.*?</title>\n?)', lambda m: m.group(1).rstrip('\n') + f'\n  <meta name="claude:search" content="{about}">\n', raw, count=1, flags=re.S)
    raw = re.sub(r'(<html\b[^>]*)>', lambda m: f'{m.group(1)} data-ed-page="{page}">', raw, count=1)
    raw = re.sub(r'(<a\b[^>]*?\bhref=")([^"]*)"', folder_link, raw)
    raw = raw.replace('</body>', f'<script src="{up}preview/editor.js"></script>\n</body>', 1)
    raw = re.sub(r'[^",\s]+-1200\.(?:webp|avif) 1200w, ', '', raw)      # an artifact holds at most 512 files, so the middle size of the photos stays out
    raw = raw.replace(' data-pieces>', '>')      # the preview holds the film as whole files only, not in pieces for Apple devices
    if 'preview/editor.js' not in raw or 'data-ed-page' not in raw:
        sys.exit(f'{page}: the edit layer could not be added')
    target = OUT / page
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(raw, encoding='utf-8')

    # which photos and films the page asks for
    base = Path(page).parent
    # a <picture> with an AVIF version never asks for its JPEGs, so those are not counted
    shown = re.sub(r'<picture\b.*?</picture>', lambda m: re.sub(r'<img\b[^>]*>|<source\b(?![^>]*image/avif)[^>]*>', '', m.group(0)) if 'image/avif' in m.group(0) else m.group(0), raw, flags=re.S)
    refs = set(re.findall(r'\b(?:src|poster)="([^"]+)"', shown))
    for srcset in re.findall(r'<(?:source|img)\b[^>]*?\bsrcset="([^"]+)"', shown):
        refs |= {part.strip().split(' ')[0] for part in srcset.split(',')}
    for stem in re.findall(r'data-stem="([^"]+)"', raw):
        refs |= {f'{stem}-{w}.avif' for w in (800, 1600, 2400)}
    for ref in refs:
        if re.match(r'(https?:|data:)', ref):
            continue
        full = Path(os.path.normpath(REPO / base / ref))      # not resolve(): the photo folder may be a link to another place
        rel = str(full.relative_to(REPO))
        if rel.startswith('assets/'):
            wanted.add(rel)
site_js = (REPO / 'js/site.js').read_text(encoding='utf-8')
wanted |= {'assets/video/' + name for name in re.findall(r"'(tour-[\w-]+\.mp4)'", site_js)}

for rel in shared:
    (OUT / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / rel, OUT / rel)
(OUT / 'preview').mkdir()
shutil.copy2(REPO / 'tools/preview/editor.js', OUT / 'preview/editor.js')

# every link between preview pages leads to a file that is there
broken = []
for page in pages:
    raw = (OUT / page).read_text(encoding='utf-8')
    for ref in set(re.findall(r'<a\b[^>]*?\bhref="([^"]+)"', raw)):
        if re.match(r'(https?:|mailto:|tel:|sms:|#)', ref) or 'assets/' in ref:
            continue
        path, _, frag = ref.partition('#')
        target = (OUT / Path(page).parent / path).resolve()
        if not target.exists():
            broken.append(f'{page}: {ref}')
        elif frag and f'id="{frag}"' not in target.read_text(encoding='utf-8'):
            broken.append(f'{page}: {ref} (no such section)')

send, missing = {}, []
for path in sorted(OUT.glob('**/*')):
    if path.is_file():
        rel = str(path.relative_to(OUT))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if published is None or published.get(rel) != digest:
            send[rel] = str(path)
for rel in sorted(wanted):
    local = REPO / rel
    if local.exists():
        digest = hashlib.sha256(local.read_bytes()).hexdigest()
        if published is None or (published.get(rel) != digest and not (rel.startswith(('assets/img/photos/', 'assets/video/')) and rel in published)):
            send[rel] = str(local)
    elif published is None or rel not in published:
        missing.append(rel)
if published is not None:
    gone = sorted(p for p in published if not p.startswith('assets/') and not (OUT / p).exists())
    (OUT.parent / 'publish.json').write_text(json.dumps({'files': [{'as': k, 'path': v} for k, v in send.items()], 'remove': gone}, indent=1))
    total = sum(Path(v).stat().st_size for v in send.values())
    print(f'to send: {len(send)} files, {total / 1e6:.1f} MB; to remove: {gone}')
    held = len((set(published) | set(send)) - set(gone))
    print(f'the artifact will hold {held} files' + (', MORE THAN THE 512 IT MAY HOLD' if held > 512 else ''))
for line in broken:
    print('BROKEN LINK', line)
for rel in missing:
    print('MISSING MEDIA', rel)
print(f'{len(pages)} pages, {len(wanted)} photos and films named, {len(missing)} missing, {len(broken)} broken links, in {OUT}')
sys.exit(1 if broken else 0)
