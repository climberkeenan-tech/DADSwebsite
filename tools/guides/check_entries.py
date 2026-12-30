#!/usr/bin/env python3
"""Check one or more Top 10 guide files against tools/guides/brief.txt: shape, lengths, wording, links.

Usage: python3 tools/guides/check_entries.py content/guides/fine-dining.json [more files]
Prints one line per problem and exits 1 if there is any.
"""
import json
import re
import sys
from pathlib import Path

BEST_FOR = {'Whole house', 'Kids', 'Teens', 'Couples', 'Celebration', 'First night', 'Last night', 'Rainy day', 'Winter', 'Summer', 'Spring',
            'Fall', 'Free', 'Dogs', 'Sunset', 'Sunrise', 'Close to the house', 'Splurge', 'Cheap eats', 'Live music', 'Outdoor seating',
            'Late night', 'Quick stop', 'Half day', 'Full day', 'Big view', 'Waterfall', 'Swimming', 'Hands-on', 'Thrills'}
PICKS = {'Order this', 'Drink this', 'Do this', 'See this', 'Shop for', 'Play this'}
FACTS = {'price', 'hours', 'booking', 'kids', 'dogs', 'time_needed', 'season', 'limits', 'weather', 'wear', 'food', 'best_time', 'winter',
         'safety', 'fee', 'toilets', 'signal'}
BANNED = ['nestled', 'boasts', 'hidden gem', 'must-visit', 'must visit', 'must-see', 'must see', 'must-try', 'must try', 'vibrant', 'bustling',
          'tapestry', 'testament', 'elevate', 'elevated', 'unforgettable', 'breathtaking', 'stunning', 'picturesque', 'iconic', 'whether you',
          'look no further', 'perfect for', 'in the heart of', 'something for everyone', 'culinary', 'delve', 'curated', 'foodie', 'mouthwatering',
          'mouth-watering', 'delectable', 'unparalleled', 'seamless', 'indulge', 'a feast for', 'not just', 'more than just', "isn't just",
          "it's worth noting", 'worth noting', 'rest assured', 'treat yourself', 'step into', 'embark', 'our favorite', 'my favorite', 'we loved',
          'we love', 'i love', 'we ate', 'we tried', 'michelin star', 'michelin-star', 'amazing', 'incredible', 'awesome', 'world-class',
          'one-of-a-kind', 'game-changer', 'game changer', 'epic']
problems = []


def words(s):
    return len(re.findall(r"[\w$][\w'’.,/$%&-]*", s or ''))


def say(where, what):
    problems.append(f'{where}: {what}')


def text(where, s, low, high, period=False, quoteless=False):
    if not isinstance(s, str) or not s.strip():
        return say(where, 'missing')
    n = words(s)
    if not low <= n <= high:
        say(where, f'{n} words, wanted {low} to {high}')
    if s != s.strip() or '  ' in s or '\n' in s:
        say(where, 'stray spaces or line breaks')
    for sign, name in (('—', 'em dash'), ('–', 'en dash'), (';', 'semicolon'), ('!', 'exclamation mark'), ('[', 'square bracket'), ('…', 'ellipsis')):
        if sign in s:
            say(where, f'{name} in: ...{s[max(0, s.index(sign) - 25):s.index(sign) + 25]}...')
    low_s = f' {s.lower()} '
    for b in BANNED:
        if re.search(r'(?<![\w-])' + re.escape(b) + r'(?![\w-])', low_s):
            say(where, f'banned wording "{b}"')
    if re.search(r'[\U0001F000-\U0001FAFF\u2600-\u27BF]', s):
        say(where, 'emoji')
    if period and not s.rstrip('"”').endswith(('.', '?')):
        say(where, 'should end with a period')


def link(where, u, need=True):
    if not u:
        if need:
            say(where, 'missing link')
        return
    if not re.match(r'https?://[^\s"<>]+\.[^\s"<>]+$', u):
        say(where, f'not a web address: {u}')


for name in sys.argv[1:]:
    path = Path(name)
    try:
        d = json.loads(path.read_text(encoding='utf-8'))
    except Exception as e:
        say(path.name, f'cannot be read as JSON: {e}')
        continue
    hikes = path.stem.startswith('hikes')
    tag = path.stem
    if d.get('slug') != path.stem:
        say(tag, f'slug is {d.get("slug")}, the file is {path.stem}')
    if hikes and d.get('level') not in ('easy', 'medium', 'hard'):
        say(tag, 'level must be easy, medium or hard')
    text(f'{tag} intro', d.get('intro'), 35, 65, True)
    places = d.get('places') or []
    if len(places) != 10:
        say(tag, f'{len(places)} places, wanted 10')
    ids, starts = set(), {}
    for i, p in enumerate(places, 1):
        w = f'{tag} #{i} {p.get("name", "?")}'
        if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', p.get('id') or ''):
            say(w, 'id must be kebab-case')
        if p.get('id') in ids:
            say(w, 'id used twice')
        ids.add(p.get('id'))
        text(f'{w} kind', p.get('kind'), 1, 8)
        text(f'{w} area', p.get('area'), 1, 12)
        text(f'{w} hook', p.get('hook'), 7, 17, True)
        story = p.get('story') or []
        if len(story) != 2:
            say(w, 'story needs exactly 2 paragraphs')
        for n, para in enumerate(story, 1):
            text(f'{w} story {n}', para, 45, 95, True)
        if story:
            first = ' '.join(story[0].split()[:2]).lower()
            if first in starts:
                say(w, f'starts like {starts[first]}: "{first}"')
            starts[first] = p.get('name')
        if p.get('picks_label') not in PICKS:
            say(w, f'picks_label must be one of {sorted(PICKS)}')
        if len(p.get('picks') or []) != 3:
            say(w, 'needs exactly 3 picks')
        for n, k in enumerate(p.get('picks') or [], 1):
            text(f'{w} pick {n} name', k.get('name'), 1, 8)
            text(f'{w} pick {n} why', k.get('why'), 8, 24, True)
        text(f'{w} tip', p.get('tip'), 15, 48, True)
        bf = p.get('best_for') or []
        if not 2 <= len(bf) <= 4 or set(bf) - BEST_FOR:
            say(w, f'best_for needs 2 to 4 from the list, not {sorted(set(bf) - BEST_FOR) or len(bf)}')
        wh = p.get('whole_house') or {}
        if wh.get('answer') not in ('Yes', 'Call first', 'Split up'):
            say(w, 'whole_house.answer must be Yes, Call first or Split up')
        text(f'{w} whole_house', wh.get('how'), 8, 32, True)
        facts = p.get('facts') or {}
        if set(facts) - FACTS:
            say(w, f'unknown facts {sorted(set(facts) - FACTS)}')
        for k, v in facts.items():
            text(f'{w} facts.{k}', v, 2, 34)
        for k in (('dogs', 'best_time', 'winter') if hikes else ('hours',)):
            if k not in facts and not any(k.replace('_', ' ') in u.lower() for u in p.get('unsure') or []):
                say(w, f'facts.{k} is missing: find it, or say in "unsure" that {k.replace("_", " ")} could not be confirmed')
        if not p.get('address'):
            say(w, 'address missing')
        ph = p.get('phone')
        if ph is not None and not re.fullmatch(r'\(\d{3}\) \d{3}-\d{4}', ph):
            say(w, f'phone must look like (828) 555-0100, not {ph}')
        link(f'{w} url', p.get('url'), need=not p.get('phone'))      # a place whose only page is dead is reached by phone
        b = p.get('book')
        if b is not None:
            text(f'{w} book', b.get('label'), 1, 6)
            link(f'{w} book', b.get('url'))
        pk = p.get('parking') or {}
        text(f'{w} parking.name', pk.get('name'), 1, 14)
        text(f'{w} parking.text', pk.get('text'), 18, 60, True)
        pr = p.get('proof') or []
        if not 2 <= len(pr) <= 4:
            say(w, 'proof needs 2 to 4 lines')
        for n, k in enumerate(pr, 1):
            text(f'{w} proof {n}', k.get('text'), 4, 18)
            link(f'{w} proof {n}', k.get('url'))
        op = p.get('open') or {}
        text(f'{w} open', op.get('what'), 4, 26)
        link(f'{w} open', op.get('url'))
        if not re.fullmatch(r'20\d\d-\d\d(-\d\d)?', op.get('date') or ''):
            say(w, 'open.date must be YYYY-MM or YYYY-MM-DD')
        if not p.get('sources'):
            say(w, 'sources missing')
        for s in p.get('sources') or []:
            link(f'{w} source', s)
        if not isinstance(p.get('unsure'), list):
            say(w, 'unsure must be a list, empty if everything is settled')
        if hikes:
            h = p.get('hike') or {}
            if not (h.get('alltrails_url') or '').startswith('https://www.alltrails.com/'):
                say(w, 'hike.alltrails_url missing')
            if h.get('alltrails_label') not in ('Easy', 'Moderate', 'Hard'):
                say(w, 'hike.alltrails_label must be Easy, Moderate or Hard')
            for k, low, high in (('miles', .1, 20), ('gain_ft', 5, 6000), ('rating', 3, 5), ('reviews', 5, 30000)):
                if not isinstance(h.get(k), (int, float)) or not low <= h[k] <= high:
                    say(w, f'hike.{k} missing or odd: {h.get(k)}')
            if h.get('route') not in ('Out and back', 'Loop', 'Point to point'):
                say(w, 'hike.route must be Out and back, Loop or Point to point')
            text(f'{w} hike.time', h.get('time'), 2, 8)
            steps = p.get('steps') or []
            if not 3 <= len(steps) <= 5:
                say(w, f'steps needs 3 to 5, has {len(steps)}')
            miles = [s.get('mile') for s in steps if s.get('mile') is not None]
            if miles != sorted(miles) or any(not isinstance(m, (int, float)) or m > (h.get('miles') or 99) for m in miles):
                say(w, f'steps are out of order or longer than the hike: {miles}')
            for n, s in enumerate(steps, 1):
                text(f'{w} step {n}', s.get('what'), 4, 16)
    bench = d.get('bench') or []
    if len(bench) != 3:
        say(tag, 'bench needs exactly 3')
    for k in bench:
        text(f'{tag} bench {k.get("name")}', k.get('why'), 10, 24, True)
        text(f'{tag} bench {k.get("name")} area', k.get('area'), 1, 12)
        link(f'{tag} bench {k.get("name")}', k.get('url'))
    qa = d.get('qa') or []
    if not 3 <= len(qa) <= 4:
        say(tag, 'qa needs 3 or 4')
    for k in qa:
        text(f'{tag} question', k.get('q'), 5, 24)
        if not (k.get('q') or '').endswith('?'):
            say(tag, f'not a question: {k.get("q")}')
        text(f'{tag} answer to "{(k.get("q") or "")[:40]}"', k.get('a'), 30, 70, True)

for line in problems:
    print(line)
print(f'{len(sys.argv) - 1} file(s), {len(problems)} problem(s)')
sys.exit(1 if problems else 0)
