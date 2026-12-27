"""Compare every traced trail with the length AllTrails gives in the entry. Usage: python3 tools/guides/maps/check_routes.py"""
import json
from terrain import *
from hikes import H
E = {}
for s in ('easy', 'medium', 'hard'):
    for p in json.load(open(ROOT + f'/content/guides/hikes-{s}.json', encoding='utf-8'))['places']: E[p['id']] = p
print('entries without a route:', sorted(set(E) - set(H)), '| routes without an entry:', sorted(set(H) - set(E)))
for k, p in E.items():
    h = H.get(k)
    if not h: continue
    la, lo = [q[0] for q in h['pts']], [q[1] for q in h['pts']]
    try: line, names, off = Net(min(la) - .07, min(lo) - .07, max(la) + .07, max(lo) + .07, avoid=h.get('avoid', ())).route(h['pts'])
    except SystemExit as e: print(k, 'FAILED', e); continue
    m = sum(dist(a, b) for a, b in zip(line, line[1:])) / 1609.344 * (1 if h['mode'] == 'loop' else 2); a = p['hike']['miles']; pk = p['parking']; d = dist((pk['lat'], pk['lng']), h['pts'][0]) if pk.get('lat') else -1
    print(f"{k:30s} traced {m:5.2f}  AllTrails {a:5.1f} {'<<<' if abs(m - a) > max(.35, .12 * a) else '   '} lot to start {round(d):4d} m  snap {[round(x) for x in off]}  {h['mode']}  {p['hike']['route']}")
