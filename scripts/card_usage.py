"""Which cards do you draw, cast, and get stuck with?

    python scripts/card_usage.py REPLAY_DIR [--name-filter REGEX]

Per card: games where you drew it, copies drawn, copies cast/played, copies still
in hand at the end of the game, and the same for lost games only. Cards often
stuck in hand when you lose are candidates for a closer look (not proof!).
"""
import argparse
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from endstep.replay import Replay  # noqa: E402
from games import replay_files  # noqa: E402


def analyse(path):
    r = Replay(path)
    games, g = [], None
    for rec, st in r.walk():
        me = r.player(st) if st else None
        if me and g is not None and g['started']:
            for c in me.get('hand') or []:
                if c and c.get('id') is not None:
                    g['seen'].setdefault(c['id'], c.get('name'))
        if rec.get('k') != 'event':
            continue
        e = rec['event']; t = e['type']
        if t == 'GAME_STARTED':
            g = dict(seen={}, cast=defaultdict(int), started=False, win=None, left={}); games.append(g)
        elif g is None:
            continue
        elif t == 'TURN_BEGAN':
            g['started'] = True
        elif t in ('SPELL_CAST', 'LAND_PLAYED') and e.get('playerName') == r.me:
            n = e.get('cardName') or re.sub(r'^.*? (?:cast|played) ', '', e.get('message', '')).split(' targeting')[0].strip()
            g['cast'][n] += 1
        elif t == 'GAME_OUTCOME':
            g['win'] = e['message'] == f'Winner: {r.me}'
            left = defaultdict(int)
            for c in (me or {}).get('hand') or []:
                if c:
                    left[c.get('name')] += 1
            g['left'] = left
    return [x for x in games if x['win'] is not None]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('replay_dir')
    ap.add_argument('--name-filter', default='', help='only replay files whose name matches this regex')
    a = ap.parse_args()
    T = defaultdict(lambda: defaultdict(int)); ng = nl = 0
    for f in replay_files(a.replay_dir):
        if not re.search(a.name_filter, os.path.basename(f)):
            continue
        try:
            gs = analyse(f)
        except Exception as ex:
            print('skipped', os.path.basename(f), '-', ex, file=sys.stderr)
            continue
        for g in gs:
            ng += 1; nl += not g['win']
            drawn = defaultdict(int)
            for n in g['seen'].values():
                drawn[n] += 1
            for n in set(drawn) | set(g['cast']) | set(g['left']):
                d = T[n]
                d['drawn'] += drawn[n]; d['cast'] += g['cast'].get(n, 0); d['left'] += g['left'].get(n, 0)
                d['games'] += drawn[n] > 0
                if not g['win']:
                    d['left_loss'] += g['left'].get(n, 0); d['drawn_loss'] += drawn[n]
    print(f'{ng} games ({nl} lost)\n')
    print('| card | games drawn | drawn | cast | % cast | in hand at end | lost games: drawn / in hand at end |')
    print('|---|---|---|---|---|---|---|')
    for n, d in sorted(T.items(), key=lambda x: -x[1]['drawn']):
        if n and d['drawn']:
            print(f"| {n} | {d['games']} | {d['drawn']} | {d['cast']} | {100 * min(d['cast'], d['drawn']) / d['drawn']:.0f}% "
                  f"| {d['left']} | {d['drawn_loss']} / {d['left_loss']} |")


if __name__ == '__main__':
    main()
