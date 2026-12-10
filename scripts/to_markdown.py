"""Turn an Endstep replay into a readable turn-by-turn log (Markdown).

    python scripts/to_markdown.py REPLAY [REPLAY ...] [-d OUT_DIR]

Players are shown as ME and OPP. The log has: mulligans and kept hands, your deck
for every game (after sideboarding), life/hand/board at each of your main phases,
attackers and blockers, spells cast and cards changing zones.
Handy for reading a game yourself or pasting it into an AI chat for review.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from endstep.replay import Replay  # noqa: E402

SKIP = {'MANA_LOG', 'SPELL_REMOVED_FROM_STACK', 'SHUFFLE', 'TOKEN_CREATED', 'PRIORITY', 'HAND_SETTLED', 'CARD_ATTACHMENT'}
MOVES = re.compile(r'Battlefield -> (Graveyard|Exile|Hand|Library)|Hand -> (Exile|Graveyard)|'
                   r'Library -> (Graveyard|Exile)|Graveyard -> (Battlefield|Hand|Exile)')


def name(c):
    return c.get('name', '?') if c else '?'


def creature(c):
    s = f"{name(c)} {c.get('power')}/{c.get('toughness')}"
    if c.get('tapped'): s += ' T'
    if c.get('hasSummoningSickness'): s += ' sick'
    if c.get('attachedCards'): s += ' +att'
    if c.get('counters'): s += ' cnt' + json.dumps(c['counters'])
    return s


def board(p):
    b = [c for c in p.get('battlefield') or [] if c]
    types = lambda c: c.get('types') or []
    cr = [creature(c) for c in b if 'Creature' in types(c)]
    ln = [c for c in b if 'Land' in types(c)]
    ot = [name(c) + (' T' if c.get('tapped') else '') for c in b if 'Creature' not in types(c) and 'Land' not in types(c)]
    s = (f"creatures[{'; '.join(cr)}] lands {len(ln)} ({sum(1 for c in ln if not c.get('tapped'))} untapped: "
         f"{'/'.join(sorted(set(name(c) for c in ln)))})")
    return s + (f" other[{'; '.join(ot)}]" if ot else '')


def convert(path):
    r = Replay(path)
    def anon(s):
        s = s or ''
        for who, tag in sorted(((r.me, 'ME'), (r.opponent, 'OPP')), key=lambda x: -len(x[0])):
            if not who:
                continue
            pat = re.escape(who)
            if len(who) <= 2:   # very short names: whole words only, so card names stay intact
                pat = r'\b' + pat + r'\b'
            s = re.sub(pat, tag, s, flags=re.I)   # case-insensitive: some log lines capitalise the nick
        return s
    out = [f'# {r.header.get("formatId", "")} replay', 'ME = you, OPP = opponent. A state line is printed at the start of each main phase 1.']
    game, pool, opp_cast = 0, None, {}
    for rec, st in r.walk():
        k = rec.get('k')
        pa = (st or {}).get('pendingAction') or {}
        if pa.get('contextType') == 'sideboard' and pa.get('message') == f'Sideboard for {r.me}':
            pool = [c.get('name') for c in pa.get('cardOptions') or []]
        if k == 'action':
            a = rec['action']; me = r.player(st)
            if a.get('type') in ('MULLIGAN', 'KEEP_HAND') and me:
                out.append(f"  [{a['type']}] hand: {', '.join(name(c) for c in me.get('hand') or [] if c)}")
            if a.get('type') == 'SIDEBOARD_SUBMIT' and pool:
                cnt = {}
                for i in a.get('orderedCards', []):
                    cnt[pool[i]] = cnt.get(pool[i], 0) + 1
                out.append(f"  [MY DECK FOR GAME {game + 1}] ({sum(cnt.values())}) " +
                           ', '.join(f'{v} {c}' for c, v in sorted(cnt.items())))
            continue
        if k != 'event':
            continue
        e = rec['event']; t = e.get('type'); msg = anon(e.get('message', ''))
        if t == 'GAME_STARTED':
            game += 1; out.append(f'\n## GAME {game}: {msg}'); continue
        if t == 'TURN_BEGAN':
            out.append('\n### ' + msg); continue
        if t == 'TURN_PHASE':
            me, op = r.player(st), r.player(st, mine=False)
            if not me or not op:
                continue
            ph = e.get('phase'); both = (me.get('battlefield') or []) + (op.get('battlefield') or [])
            if ph == 'MAIN1':
                h = [name(c) for c in me.get('hand') or [] if c]
                out.append(f"  STATE life ME {me.get('life')} / OPP {op.get('life')} | ME hand({len(h)}): {', '.join(h)} | "
                           f"OPP hand {op.get('handSize')} lib {op.get('librarySize')} gy {len(op.get('graveyard') or [])} | "
                           f"ME lib {me.get('librarySize')} gy {len(me.get('graveyard') or [])}\n  ME {board(me)}\n  OPP {board(op)}")
            if ph == 'COMBAT_DECLARE_BLOCKERS':
                at = [f"{name(c)} {c.get('power')}/{c.get('toughness')}" for c in both if c and c.get('isAttacking')]
                if at: out.append('  ATTACKING: ' + ', '.join(at))
            if ph == 'COMBAT_FIRST_STRIKE_DAMAGE':
                bl = [f"{name(c)} {c.get('power')}/{c.get('toughness')}" for c in both if c and c.get('isBlocking')]
                if bl: out.append('  BLOCKING: ' + ', '.join(bl))
            continue
        if t == 'CARD_ZONE_CHANGE':
            if MOVES.search(msg) and 'Token' not in msg:
                out.append('  · ' + msg[:140])
            continue
        if t in SKIP or (t == 'SPELL_RESOLVED' and not re.search('fizzle|counter', msg, re.I)):
            continue
        if t == 'ATTACKERS_DECLARED' and 'declared 0' in msg:
            continue
        if t == 'SPELL_CAST' and msg.startswith('OPP'):
            opp_cast[re.sub(r' targeting.*$', '', re.sub(r'^OPP cast ', '', msg))] = 1
        out.append('  · ' + t + ': ' + re.sub(r'\[Zone Changer:.*$', '', msg)[:220])
    out.append('\n## OPP cards cast in this match: ' + ', '.join(opp_cast))
    return anon('\n'.join(out))   # final pass over everything written


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('replays', nargs='+')
    ap.add_argument('-d', '--out-dir', default='.')
    ap.add_argument('--numbered', action='store_true',
                    help='name logs game_001.md, ... instead of after the input file (file names may contain nicks)')
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    for i, f in enumerate(a.replays, 1):
        base = f'game_{i:03d}' if a.numbered else re.sub(r'(\.esreplay|\.jsonl\.gz|\.jsonl)$', '', os.path.basename(f))
        out = os.path.join(a.out_dir, base + '.md')
        try:
            text = convert(f)
        except Exception as ex:  # a broken/partial file should not stop the batch
            print('skipped', os.path.basename(f), '-', ex, file=sys.stderr)
            continue
        with open(out, 'w') as fh:
            fh.write(text)
        print('ok', out)


if __name__ == '__main__':
    main()
