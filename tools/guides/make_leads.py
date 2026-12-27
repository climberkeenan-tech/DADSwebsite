#!/usr/bin/env python3
"""Put the research on the chosen places next to the instructions, one file per list, for whoever writes the entries.

Usage: python3 tools/guides/make_leads.py <out_dir>
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
plan = json.loads((ROOT / 'tools/guides/allocation.json').read_text(encoding='utf-8'))
bad = 0
for slug, page in plan.items():
    if slug.startswith('_'):
        continue
    found = json.loads((ROOT / f'content/guides/research/{page["research"]}.json').read_text(encoding='utf-8'))['candidates']

    def lead(start):
        hits = [c for c in found if c['name'].lower().startswith(start.lower())] or [c for c in found if start.lower() in c['name'].lower()]
        if len(hits) != 1:
            print(f'{slug}: "{start}" matches {len(hits)}: {[h["name"] for h in hits]}')
            return None
        return hits[0]

    places = []
    for rank, p in enumerate(page['places'], 1):
        c = lead(p['pick'])
        bad += c is None
        places.append({'rank': rank, 'settle_first': p['note'], 'candidate_notes': c})
    spare = [lead(a) for a in page['alternates']]
    bad += spare.count(None)
    names = [p['candidate_notes']['name'] for p in places if p['candidate_notes']]
    if len(set(names)) != 10:
        print(f'{slug}: {len(set(names))} different places')
        bad += 1
    (out / f'{slug}.json').write_text(json.dumps({'slug': slug, 'title': page['title'], 'level': page.get('level'), 'angle': page['angle'],
                                                  'places': places, 'alternates_in_order': spare}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{slug}: {len(places)} places, {len(spare)} alternates')
sys.exit(1 if bad else 0)
