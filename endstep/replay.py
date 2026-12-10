"""Reader for Endstep replay files (.esreplay / .jsonl.gz).

A replay is gzip-compressed JSON Lines:
  line 1   header: seat (your seat), players [{name, seat, isBot}], formatId, result, games
  then     records with k = 'key'    full game state
                          'diff'   patch to the previous state
                          'event'  game log event (GAME_STARTED, TURN_BEGAN, SPELL_CAST, ...)
                          'action' your own decisions (MULLIGAN, KEEP_HAND, SIDEBOARD_SUBMIT, ...)

Patch format: {"s": v} set; {"o": {...}} object patch; {"d": [keys]} delete keys;
{"a": [...]} array, items {"v": obj} | {"id": x} | {"id": x, "p": patch}.
Cards move between zones, so a registry of cards by id is kept while patching.

Usage:
    from endstep.replay import Replay
    r = Replay('my_match.esreplay')
    for rec, state in r.walk():
        ...
"""
import gzip
import json


def apply_patch(value, patch, registry):
    if patch is None:
        return value
    if 's' in patch:
        return patch['s']
    if 'o' in patch or 'd' in patch:
        out = dict(value) if isinstance(value, dict) else {}
        d = patch.get('d')
        if isinstance(d, list):
            for key in d:
                out.pop(key, None)
        elif d is True and 'o' not in patch:
            return None
        for key, sub in (patch.get('o') or {}).items():
            out[key] = apply_patch(out.get(key), sub, registry)
        return out
    if 'a' in patch:
        old = value if isinstance(value, list) else []
        out = []
        for item in patch['a']:
            if 'v' in item:
                new = item['v']
            else:
                prev = next((x for x in old if isinstance(x, dict) and str(x.get('id')) == str(item.get('id'))), None)
                if prev is None:
                    prev = registry.get(str(item.get('id')))
                new = apply_patch(prev, item['p'], registry) if 'p' in item else prev
            if isinstance(new, dict) and 'zone' in new:
                registry[str(new['id'])] = new
            out.append(new)
        return out
    return value


def register(obj, registry):
    if isinstance(obj, dict):
        if 'zone' in obj and 'id' in obj:
            registry[str(obj['id'])] = obj
        for v in obj.values():
            if isinstance(v, (dict, list)):
                register(v, registry)
    elif isinstance(obj, list):
        for v in obj:
            register(v, registry)


def load_lines(path):
    with open(path, 'rb') as fh:
        gz = fh.read(2) == b'\x1f\x8b'
    opener = gzip.open if gz else open
    with opener(path, 'rt', encoding='utf-8') as fh:
        return [json.loads(line) for line in fh if line.strip()]


class Replay:
    def __init__(self, path):
        self.path = path
        self.lines = load_lines(path)
        self.header = self.lines[0]
        seat = self.header.get('seat', 0)
        self.me = next(p['name'] for p in self.header['players'] if p['seat'] == seat)
        self.opponent = next((p['name'] for p in self.header['players'] if p['seat'] != seat), '?')

    def walk(self):
        """Yield (record, current_state) for every record after the header."""
        state, registry = None, {}
        for rec in self.lines[1:]:
            k = rec.get('k')
            if k == 'key':
                state = rec['state']
                register(state, registry)
            elif k == 'diff':
                register(state, registry)
                state = apply_patch(state, rec['patch'], registry)
            yield rec, state

    def player(self, state, mine=True):
        for p in (state or {}).get('players') or []:
            if p and (p.get('name') == self.me) == mine:
                return p
        return None


def is_land(card):
    return bool(card) and 'Land' in (card.get('types') or [])
