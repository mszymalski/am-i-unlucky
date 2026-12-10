"""Was I unlucky? Opening hands and land draws vs pure math (hypergeometric).

    python scripts/luck.py REPLAY_DIR

1) Lands in your first 7 cards of every game, grouped by the number of lands
   in your deck, compared with the expected counts.
2) Lands drawn after a 7-card keep (up to your 5th turn) vs expected, in
   standard deviations. Within about +-2 SD is normal variance.
"""
import argparse
import math
import os
import sys
from collections import Counter
from math import comb

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from endstep.replay import Replay, is_land  # noqa: E402
from games import analyse, replay_files  # noqa: E402


def hyp(k, lands, n=7, deck=60):
    return comb(lands, k) * comb(deck - lands, n - k) / comb(deck, n)


def first_sevens(path):
    """(game number, lands in the first 7 cards seen, set of land names) per game."""
    r = Replay(path)
    land_names, out, game, done = set(), [], 0, set()
    for rec, st in r.walk():
        if st:
            for p in st.get('players') or []:
                for z in ('hand', 'battlefield', 'graveyard', 'exile'):
                    for c in (p or {}).get(z) or []:
                        if is_land(c):
                            land_names.add(c.get('name'))
        if rec.get('k') != 'event':
            continue
        e = rec['event']; t = e['type']
        if t == 'GAME_STARTED':
            game += 1
        elif t in ('MULLIGAN', 'HAND_KEPT') and e.get('playerName') == r.me and game not in done \
                and (t == 'HAND_KEPT' or 'chose' in e.get('message', '')):
            done.add(game)
            hand = [c for c in r.player(st)['hand'] if c]
            if len(hand) == 7:
                out.append((game, sum(map(is_land, hand))))
    return out, land_names


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('replay_dir')
    a = ap.parse_args()
    hands, after = [], [0, 0.0, 0.0, 0]   # observed, expected, variance, games
    for f in replay_files(a.replay_dir):
        try:
            sevens, land_names = first_sevens(f)
            games = {g['n']: g for g in analyse(f)}
        except Exception as ex:
            print('skipped', os.path.basename(f), '-', ex, file=sys.stderr)
            continue
        for n, h_lands in sevens:
            g = games.get(n)
            if not g or len(g.get('deck') or []) != 60:
                continue
            deck_lands = sum(1 for c in g['deck'] if c in land_names)
            hands.append((h_lands, deck_lands))
            turns = [t for t in g['turns'] if 'main1' in t]
            if g['mulls'] or len(turns) < 5:
                continue
            s = turns[4]['main1']
            draws, drawn = (60 - s['lib']) - 7, s['lands_seen'] - h_lands
            if draws <= 0 or drawn < 0:
                continue
            p = (deck_lands - h_lands) / 53
            after[0] += drawn; after[1] += draws * p
            after[2] += draws * p * (1 - p) * (53 - draws) / 52; after[3] += 1

    print(f'Opening 7s: {len(hands)}')
    for dl in sorted(set(h[1] for h in hands)):
        H = [h for h in hands if h[1] == dl]
        obs = Counter(min(h[0], 5) for h in H)
        print(f'\n{dl}-land deck: {len(H)} hands')
        for k in range(6):
            exp = len(H) * (hyp(k, dl) if k < 5 else sum(hyp(j, dl) for j in range(5, 8)))
            print(f'  {k if k < 5 else "5+"} lands: {obs.get(k, 0):4d}   expected {exp:6.1f}')
    if after[3]:
        sd = (after[0] - after[1]) / math.sqrt(after[2]) if after[2] else 0
        print(f'\nLands drawn after keeping 7 (to your 5th turn, {after[3]} games): '
              f'{after[0]} vs {after[1]:.1f} expected ({sd:+.2f} SD)')


if __name__ == '__main__':
    main()
