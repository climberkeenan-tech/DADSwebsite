#!/usr/bin/env python3
"""Write content/guides/index.json and content/guides/<slug>.json from the checked places.

Usage: python3 tools/guides/make_guides.py <places_dir> <repo> <meta.json> <checked UTC time, e.g. 2026-12-13T01:40:00+00:00> [index file]

<places_dir> holds <key>.places.json written by assemble.py (only places whose verdict was confirmed or fix).
A guide of the index that has no places file there is left as it is in content/guides/ (its date stays too),
so a new guide can be added without the research files of the older ones.
<meta.json> holds, per guide key: slug, nav_label, title, h1, description, card, intro[], method[], address_label (optional),
  drop[] (names left off the page), spare[] (names moved to "Also worth a look": {"name":..., "why":...}),
  also_drop[] (names of the writer's own "Also worth a look" entries left off the page), also_edits{} (name -> {field: value} for those entries),
  also[] (extra "Also worth a look" entries: name, kind, area, url, why), edits{} (name -> {field: value} last-minute corrections).
  The writer's own "Also worth a look" entries are printed after the spares unless also_drop names them.
  In title, h1, description and intro: {n} is the number of places, {N} the same as a word, {min} and {max} the shortest and longest drive from the house in minutes.
  {others} and {Others} name the other guides of this build, from each guide's "short" in the meta file, so a guide never names one that is not on the site.
The index text comes from index.json next to this script."""
import datetime, json, sys
from pathlib import Path

places_dir, repo, meta_file, when = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
here = Path(__file__).resolve().parent
meta = json.loads(meta_file.read_text(encoding='utf-8'))
index = json.loads((Path(sys.argv[5]) if len(sys.argv) > 5 else here / 'index.json').read_text(encoding='utf-8'))
t = datetime.datetime.fromisoformat(when)
assert t.utcoffset() == datetime.timedelta(0), 'the time must be in UTC'
checked = {'date': t.date().isoformat(), 'time': t.isoformat(timespec='seconds'), 'shown': f"{t.strftime('%B')} {t.day}, {t.year}"}
WORDS = {6: 'Six', 7: 'Seven', 8: 'Eight', 9: 'Nine', 10: 'Ten'}
KEEP = ('name', 'kind', 'area', 'summary', 'good_for', 'facts', 'address', 'address_label', 'phone', 'url',
        'miles_from_swannanoa_center', 'minutes_from_swannanoa_center', 'helene')


def public(notes):
    """Notes about sources stay. Notes about how the research session itself ran do not belong in the repository."""
    housekeeping = ('memory', 'scratch', '/tmp/', '/home/', 'session', 'permission', 'personal detail', 'private detail', 'web search', 'worth saving')
    return [n for n in notes if not any(w in n.lower() for w in housekeeping)]


def from_house(minutes):
    return max(5, int(round((minutes + index['house_extra_minutes']) / 5.0)) * 5)


out_dir = repo / 'content' / 'guides'
out_dir.mkdir(parents=True, exist_ok=True)
owner = {}
for key in index['order']:
    m = meta[key]
    if not (places_dir / f'{key}.places.json').exists():
        assert (out_dir / f"{m['slug']}.json").exists(), f'{key}: no places file and no guide data to keep'
        print(f'{key}: no places file here, content/guides/{m["slug"]}.json kept as it is')
        continue
    src = json.loads((places_dir / f'{key}.places.json').read_text(encoding='utf-8'))
    by_name = {p['name']: p for p in src['places']}
    for name, fields in m.get('edits', {}).items():
        assert name in by_name, f'{key}: edit for a place that is not there: {name}'
        place = by_name[name]
        rows = {f['label']: f for f in place['facts']}
        for field, value in fields.items():
            if field == 'fact_set':            # {label: new value}: replace the text of a row that is there
                for label, words in value.items():
                    assert label in rows, f'{key}: {name}: no fact row {label}'
                    rows[label]['value'] = words
            elif field == 'fact_replace':      # {label: [old words, new words]}: change part of a row
                for label, (was, now) in value.items():
                    assert label in rows and rows[label]['value'].count(was) == 1, f'{key}: {name}: {label}: the words to replace are not there once: {was}'
                    rows[label]['value'] = rows[label]['value'].replace(was, now)
            elif field == 'fact_append':       # {label: sentence}: add a sentence to a row that is there
                for label, words in value.items():
                    assert label in rows, f'{key}: {name}: no fact row {label}'
                    rows[label]['value'] = rows[label]['value'].rstrip() + ' ' + words
            elif field == 'fact_add':          # [{label, value}]: new rows at the end
                for row in value:
                    assert row['label'] not in rows, f'{key}: {name}: the row {row["label"]} is already there'
                    place['facts'].append(row)
            else:
                place[field] = value
    off = set(m.get('drop', [])) | {s['name'] for s in m.get('spare', [])}
    for name in off:
        assert name in by_name, f'{key}: {name} is named in drop or spare but is not among the checked places'
    places = [p for p in src['places'] if p['name'] not in off]
    places.sort(key=lambda p: (p['miles_from_swannanoa_center'], p['minutes_from_swannanoa_center']))
    assert 6 <= len(places) <= 10, f'{key}: {len(places)} places after drop and spare (6 to 10 fit on the page)'
    n = len(places)
    drives = [from_house(p['minutes_from_swannanoa_center']) for p in places]
    fill = {'n': str(n), 'N': WORDS[n], 'max': str(max(drives)), 'min': str(min(drives)), 'shown': checked['shown']}
    rest = [meta[k]['short'] for k in index['order'] if k != key]      # the other guides, as this build has them
    fill['others'] = rest[0] if len(rest) == 1 else ', '.join(rest[:-1]) + ' and ' + rest[-1]
    fill['Others'] = fill['others'][0].upper() + fill['others'][1:]
    sub = lambda s: s.format(**fill)
    theirs = {a['name']: dict(a) for a in src.get('also_consider', [])}
    for name in list(m.get('also_drop', [])) + list(m.get('also_edits', {})):
        assert name in theirs, f'{key}: {name} is named in also_drop or also_edits but the writer did not suggest it'
    for name, fields in m.get('also_edits', {}).items():
        theirs[name].update(fields)
    also = [{'name': s['name'], 'kind': by_name[s['name']]['kind'], 'area': by_name[s['name']]['area'],
             'url': by_name[s['name']]['url'], 'why': s['why']} for s in m.get('spare', [])]
    also += [{k: a[k] for k in ('name', 'kind', 'area', 'url', 'why')} for name, a in theirs.items() if name not in m.get('also_drop', [])]
    also += m.get('also', [])
    assert len({a['name'] for a in also} | {p['name'] for p in places}) == len(also) + len(places), f'{key}: a name appears twice on the page'
    guide = {
        'slug': m['slug'], 'nav_label': m['nav_label'], 'title': sub(m['title']), 'h1': sub(m['h1']),
        'description': sub(m['description']), 'card': sub(m['card']), 'intro': [sub(x) for x in m['intro']],
        'checked': checked,
        'places': [{k: p[k] for k in KEEP if k in p} for p in places],
        'also_consider': also,
        'method': [sub(x) for x in m['method']],
    }
    if m.get('address_label'):
        guide['address_label'] = m['address_label']
    (out_dir / f"{m['slug']}.json").write_text(json.dumps(guide, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    # The evidence behind each line stays in the repository, next to the page data (it is not published)
    ev_dir = out_dir / 'evidence'
    ev_dir.mkdir(exist_ok=True)
    evidence = {
        'about': 'Where each line of the guide comes from. One research agent wrote each place from live sources and a second one checked it. '
                 'This file is not published. The page is built from ../' + m['slug'] + '.json only.',
        'checked': checked,
        'places': [{'name': p['name'], 'on_the_page': p['name'] not in off, 'confidence': p.get('confidence'),
                    'open_evidence': p.get('open_evidence'), 'unknowns': p.get('unknowns', []), 'check': p.get('check')} for p in src['places']],
        'left_out': src.get('left_out', []), 'owner_should_confirm': src.get('owner_should_confirm', []),
        'editor_changes': {'edits': m.get('edits', {}), 'moved_to_also_worth_a_look': m.get('spare', []), 'left_off': m.get('drop', []),
                           'also_edits': m.get('also_edits', {}), 'also_left_off': m.get('also_drop', [])},
        'writer_notes': public(src.get('notes', [])), 'checker_missed': public(src.get('missed', [])), 'checker_notes': public(src.get('check_notes', [])),
    }
    (ev_dir / f"{m['slug']}.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    owner[key] = src.get('owner_should_confirm', [])
    print(f"{key}: {n} places, longest drive {fill['max']} min, also worth a look: {[a['name'] for a in also]}")

index['checked'] = checked
(out_dir / 'index.json').write_text(json.dumps(index, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
(places_dir / 'owner_should_confirm.json').write_text(json.dumps(owner, indent=1, ensure_ascii=False), encoding='utf-8')
print('index: checked', checked)
