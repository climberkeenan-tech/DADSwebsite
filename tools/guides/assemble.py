#!/usr/bin/env python3
"""Turn the guides workflow results (journal) into content/guides/<slug>.json candidates.
Usage: python3 tools/guides/assemble.py <journal.jsonl> <out_dir> [--digest]   (journal.jsonl is written by a run of write_and_check.workflow.js)
Writes <out_dir>/<key>.places.json (the places after the fact-check verdicts are applied, sorted nearest first)
and prints a digest: verdicts, problems, corrections applied, text faults, owner questions."""
import json, re, sys
from pathlib import Path

journal, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
labels, results = {}, {}
for line in journal.read_text(encoding='utf-8').splitlines():
    try:
        e = json.loads(line)
    except Exception:
        continue
    if e.get('type') == 'started':
        labels[e['agentId']] = e['label']
    elif e.get('type') == 'result' and e.get('result') is not None:
        results[labels.get(e['agentId'], e['agentId'])] = e['result']

PRAISE = ('amazing', 'awesome', 'stunning', 'breathtaking', 'world-class', 'world class', 'must-see', 'must-visit', 'must see', 'must visit',
          'hidden gem', 'unforgettable', 'incredible', 'gorgeous', 'legendary', 'top-rated', 'top rated', 'mouthwatering', 'delicious',
          'perfect', 'the best', 'best-kept', 'iconic', 'charming', 'cozy', 'vibrant', 'nestled', 'boasts', 'famous', 'favorite', 'beloved')

def faults(words):
    o = []; low = words.lower()
    for bad, why in (('—', 'em dash'), ('–', 'en dash'), (';', 'semicolon'), ('!', 'exclamation'), ('$', 'amount'), ('[', 'placeholder')):
        if bad in words: o.append(why)
    o += [f'praise "{w}"' for w in PRAISE if re.search(r'\b' + re.escape(w) + r'\b', low)]
    if re.search(r'\b(we|our|ours|us|We|Our)\b', words): o.append('first person')
    if re.search(r'\b\d{1,2}(:\d\d)?\s?(am|pm|a\.m\.|p\.m\.)(?![a-z])', low): o.append('clock time')
    return o

for key in [label.split(':', 1)[1] for label in results if label.startswith('write:')]:      # every guide the run wrote
    g, c = results.get(f'write:{key}'), results.get(f'check:{key}')
    print('=' * 100); print(key.upper(), '| written:', bool(g), '| checked:', bool(c))
    if not g:
        continue
    verdicts = {v['name']: v for v in (c or {}).get('verdicts', [])}
    kept = []
    for n, p in enumerate(g['places'], 1):
        v = verdicts.get(p['name'])
        tag = v['verdict'] if v else ('NO VERDICT' if c else 'unchecked')
        print(f"\n[{n}] {p['name']} | {p['kind']} | {p['area']} | {p['miles_from_swannanoa_center']} mi, {p['minutes_from_swannanoa_center']} min | conf {p['confidence']} | VERDICT: {tag}")
        if v:
            print('    open_now:', v['open_now'][:300])
            for pr in v.get('problems', []):
                print('    PROBLEM:', pr[:500])
            if v.get('corrected'):
                print('    corrected fields:', list(v['corrected']))
        if '--digest' in sys.argv:
            print('    summary:', p['summary'])
            print('    good_for:', p['good_for'])
            for f in p['facts']: print(f"    {f['label']}: {f['value']}")
            print('    helene:', p['helene'], '| addr:', p['address'], '| phone:', p['phone'], '| url:', p['url'])
            print('    open_evidence:', p['open_evidence'][:300])
            if p['unknowns']: print('    unknowns:', ' / '.join(p['unknowns'])[:600])
        if c and (not v or v['verdict'] in ('drop', 'unverified')):
            continue
        q = dict(p)
        if v and v['verdict'] == 'fix':
            for field, value in (v.get('corrected') or {}).items():
                q[field] = value
        q['check'] = {'verdict': tag, 'open_now': v['open_now'] if v else '', 'sources': v.get('sources', []) if v else []}
        kept.append(q)
    kept.sort(key=lambda p: (p['miles_from_swannanoa_center'], p['minutes_from_swannanoa_center']))
    for p in kept:
        for words in [p['summary'], p['kind'], p['helene']] + p['good_for'] + [x for f in p['facts'] for x in (f['label'], f['value'])]:
            for fault in faults(words):
                print(f"  TEXT FAULT {p['name']}: {fault}: {words[:140]}")
    print(f"\n  kept {len(kept)} of {len(g['places'])}:", [p['name'] for p in kept])
    print('  also_consider:', [(a['name'], a['why'][:160]) for a in g['also_consider']])
    for a in g['also_consider']:
        for fault in faults(a['why'] + ' ' + a['kind']): print(f"  TEXT FAULT also {a['name']}: {fault}")
    print('  left_out:', [(a['name'], a['reason'][:200]) for a in g['left_out']])
    print('  owner_should_confirm:'); [print('    -', x[:400]) for x in g['owner_should_confirm']]
    print('  writer notes:'); [print('    -', x[:500]) for x in g['notes']]
    if c:
        print('  checker missed:'); [print('    -', x[:600]) for x in c.get('missed', [])]
        print('  checker notes:'); [print('    -', x[:500]) for x in c.get('notes', [])]
    (out / f'{key}.places.json').write_text(json.dumps({'guide': key, 'checked_on': g['checked_on'], 'places': kept, 'also_consider': g['also_consider'],
        'left_out': g['left_out'], 'owner_should_confirm': g['owner_should_confirm'], 'notes': g['notes'],
        'missed': (c or {}).get('missed', []), 'check_notes': (c or {}).get('notes', [])}, indent=1, ensure_ascii=False), encoding='utf-8')
