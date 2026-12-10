"""Quick stats from games.json (made by games.py), with optional charts.

    python scripts/stats.py games.json [--charts OUT_DIR] [--deck-has "Card A" "Card B"]

- mulligans: how often you keep 7 / 6 / 5 and the win rate for each
- lands in a kept 7-card hand vs win rate (games without a mulligan)
- game length (your turns) vs win rate
- play vs draw
--deck-has keeps only games where your deck contains all the given cards
(useful when your replays mix several decks). Charts need matplotlib.
"""
import argparse
import json
import math
from collections import defaultdict


def wr(rows):
    n = len(rows); w = sum(rows)
    if not n:
        return '   -'
    se = 100 * math.sqrt(w / n * (1 - w / n) / n)
    return f'{w:4d}-{n - w:<4d} {100 * w / n:5.1f}% (+-{1.96 * se:4.1f})'


def table(title, groups, order=None):
    print(f'\n{title}')
    for k in order or sorted(groups):
        if groups.get(k):
            print(f'  {str(k):>6}: {len(groups[k]):4d} games  {wr(groups[k])}')


def bar_chart(path, title, labels, rows):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    vals = [100 * sum(r) / len(r) if r else 0 for r in rows]
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=100)
    ax.bar([str(x) for x in labels], vals, color='#5aa9e6', width=.6)
    for i, r in enumerate(rows):
        if r:
            ax.text(i, vals[i] + 2, f'{vals[i]:.0f}%\n{sum(r)}-{len(r) - sum(r)}', ha='center')
    ax.axhline(50, color='grey', lw=1, ls='--'); ax.set_ylim(0, 110); ax.set_ylabel('games won, %')
    ax.set_title(title); fig.tight_layout(); fig.savefig(path); plt.close(fig)
    print('chart ->', path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('games_json')
    ap.add_argument('--charts')
    ap.add_argument('--deck-has', nargs='*', default=[])
    a = ap.parse_args()
    G = [g for g in json.load(open(a.games_json)) if g.get('win') is not None]
    G = [g for g in G if all(c in (g.get('deck') or []) for c in a.deck_has)]
    print(f'{len(G)} finished games')

    kept = defaultdict(list)
    for g in G:
        if g.get('kept'):
            kept[g['kept']].append(g['win'])
    table('Cards kept (after mulligans)', kept, sorted(kept, reverse=True))

    lands = defaultdict(list)
    for g in G:
        if g.get('kept') == 7 and not g['mulls'] and g.get('kept_lands') is not None:
            lands[g['kept_lands']].append(g['win'])
    table('Lands in a kept 7 (no mulligan)', lands)

    order = ['<=5', '6-8', '9-12', '13+']
    length = defaultdict(list)
    for g in G:
        t = len(g['turns'])
        length[order[0] if t <= 5 else order[1] if t <= 8 else order[2] if t <= 12 else order[3]].append(g['win'])
    table('Game length (your turns)', length, order)

    table('Play / draw', {'play': [g['win'] for g in G if g['on_play']], 'draw': [g['win'] for g in G if not g['on_play']]},
          ['play', 'draw'])
    print('\n(+-x) = 95% interval. Differences smaller than that are probably noise.')

    if a.charts:
        import os
        os.makedirs(a.charts, exist_ok=True)
        ks = sorted(lands)
        bar_chart(os.path.join(a.charts, 'lands_in_hand.png'), 'Lands in kept 7 vs win rate', ks, [lands[k] for k in ks])
        bar_chart(os.path.join(a.charts, 'game_length.png'), 'Game length (your turns) vs win rate', order, [length[k] for k in order])


if __name__ == '__main__':
    main()
