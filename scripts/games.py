"""Extract one record per game from a folder of Endstep replays.

For every game: your exact deck (from the sideboard screen), play/draw, mulligans,
cards kept, result, and a snapshot of each of your turns (lands on the battlefield,
lands and spells in hand, land drop made, untapped lands at end of turn).

    python scripts/games.py REPLAY_DIR [-o games.json]

Your name is read from each replay's header, so it works for anyone's replays.
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from endstep.replay import Replay, is_land  # noqa: E402


def snapshot(r, st):
    P = r.player(st)
    hand = [c for c in P['hand'] if c]
    bf = [c for c in P['battlefield'] if c]
    own = lambda zone: [c for c in P.get(zone) or [] if c and not c.get('isToken')]
    seen = own('hand') + own('battlefield') + own('graveyard') + own('exile')
    return dict(
        lands_bf=sum(is_land(c) for c in bf),
        untapped_lands=sum(is_land(c) and not c.get('tapped') for c in bf),
        creatures_bf=sum('Creature' in (c.get('types') or []) for c in bf),
        hand_lands=sum(is_land(c) for c in hand),
        hand_spells=[(c['name'], c.get('cmc')) for c in hand if not is_land(c)],
        lib=P['librarySize'],
        lands_seen=sum(is_land(c) for c in seen),
    )


def analyse(path):
    r = Replay(path)
    ME = r.me
    games, g, first_pool, next_deck, pool, owner = [], None, None, None, None, None
    st = None
    for rec, st in r.walk():
        k = rec.get('k')
        if st:
            pa = st.get('pendingAction') or {}
            if pa.get('contextType') == 'sideboard' and pa.get('message') == f'Sideboard for {ME}':
                pool = [c['name'] for c in pa['cardOptions']]  # re-ordered at every sideboarding
                if first_pool is None:
                    first_pool = pool                          # first 60 = game 1 deck
        if k == 'action' and rec['action'].get('type') == 'SIDEBOARD_SUBMIT' and pool:
            next_deck = [pool[i] for i in rec['action']['orderedCards']]
        if k != 'event':
            continue
        e = rec['event']; t = e['type']
        if t == 'GAME_STARTED':
            g = dict(n=len(games) + 1, on_play=e['message'].startswith(f'Game started. {ME} goes'),
                     mulls=0, kept=None, win=None, end_turn=None, turns=[], deck_idx=next_deck)
            games.append(g); owner = None
        elif g is None:
            continue
        elif t == 'MULLIGAN' and e.get('playerName') == ME and 'chose' in e['message']:
            g['mulls'] += 1
        elif t == 'HAND_KEPT' and e.get('playerName') == ME:
            g['kept'] = e.get('amount')
            hand = [c for c in r.player(st)['hand'] if c]
            g['kept_lands'] = sum(map(is_land, hand))
            g['kept_hand'] = [c.get('name') for c in hand]
        elif t == 'TURN_BEGAN':
            if owner == ME and g['turns']:
                end = snapshot(r, st)
                g['turns'][-1].update(end_untapped=end['untapped_lands'], end_hand_lands=end['hand_lands'],
                                      end_lands_bf=end['lands_bf'], end_hand_spells=end['hand_spells'])
            owner = e.get('playerName')
            if owner == ME:
                g['turns'].append(dict(turn=e['turnNumber'], land_played=False))
        elif t == 'TURN_PHASE' and e.get('phase') == 'MAIN1' and owner == ME and g['turns'] and 'main1' not in g['turns'][-1]:
            g['turns'][-1]['main1'] = snapshot(r, st)
        elif t == 'LAND_PLAYED' and e.get('playerName') == ME and owner == ME and g['turns']:
            g['turns'][-1]['land_played'] = True
        elif t == 'GAME_OUTCOME':
            g['win'] = e['message'] == f'Winner: {ME}'
            g['end_turn'] = e.get('turnNumber')
            g['end_reason'] = e.get('endReason')
    for g in games:
        idx = g.pop('deck_idx')
        if first_pool:
            g['deck'] = list(idx) if idx else first_pool[:60]
    return games


def replay_files(folder):
    pats = ('*.esreplay', '*.jsonl.gz', '*.jsonl')
    return sorted(f for p in pats for f in glob.glob(os.path.join(folder, p)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('replay_dir')
    ap.add_argument('-o', '--out', default='games.json')
    ap.add_argument('--numbered', action='store_true',
                    help='store match_001, ... instead of the file name (file names may contain nicks)')
    a = ap.parse_args()
    rows = []
    for i, f in enumerate(replay_files(a.replay_dir), 1):
        try:
            gs = analyse(f)
        except Exception as ex:  # a broken/partial file should not stop the batch
            print('skipped', os.path.basename(f), '-', ex, file=sys.stderr)
            continue
        for g in gs:
            g['match'] = f'match_{i:03d}' if a.numbered else os.path.basename(f)
            rows.append(g)
    with open(a.out, 'w') as fh:
        json.dump(rows, fh, indent=1)
    print(len(rows), 'games ->', a.out)


if __name__ == '__main__':
    main()
