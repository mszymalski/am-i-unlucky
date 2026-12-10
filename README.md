# am-i-unlucky

*Spoiler: probably not. But your replays can tell you a lot more than that.*

Python tools to analyse **your own** [Endstep](https://endstep.cc) replays:
turn your games into readable logs, a game-by-game table and a handful of
statistics (mulligans, lands in hand, game length, mana luck, card usage).

They came out of a two-month project where I reviewed ~350 of my Pauper matches
with an AI assistant before a big tournament. This repo has the replay
parser and the analyses that turned out to be worth keeping. **No data is
included** – you bring your own replays, and nothing leaves your computer.

- Python 3.9+, standard library only (`matplotlib` only for charts)
- Works for any player and any deck – your name is read from each replay
- Works for any format Endstep records (built and tested on Pauper)

---

## Contents

1. [Quick start](#quick-start)
2. [Getting your replays](#getting-your-replays)
3. [The scripts](#the-scripts)
   - [to_markdown.py – readable game logs](#to_markdownpy--readable-game-logs)
   - [games.py – one record per game](#gamespy--one-record-per-game)
   - [stats.py – win rate by mulligans, lands, game length](#statspy--win-rate-by-mulligans-lands-game-length)
   - [luck.py – were you really unlucky?](#luckpy--were-you-really-unlucky)
   - [card_usage.py – drawn, cast, stuck in hand](#card_usagepy--drawn-cast-stuck-in-hand)
4. [Reviewing games with an AI assistant](#reviewing-games-with-an-ai-assistant)
5. [Writing your own analysis](#writing-your-own-analysis)
6. [The replay format](#the-replay-format)
7. [Reading the numbers (please read)](#reading-the-numbers-please-read)
8. [Limitations](#limitations)
9. [Privacy](#privacy)
10. [FAQ](#faq)
11. [Contributing](#contributing)
12. [License](#license)

---

## Quick start

```bash
git clone https://github.com/mszymalski/am-i-unlucky.git
cd am-i-unlucky

# put your downloaded replays in a folder, e.g. replays/
python scripts/games.py replays/ -o games.json      # build the game table
python scripts/stats.py games.json                  # print the statistics
python scripts/luck.py replays/                     # check your mana luck
python scripts/card_usage.py replays/               # per-card usage table
python scripts/to_markdown.py replays/*.esreplay -d logs/   # readable logs
```

On Windows use `py` instead of `python` and `replays\` instead of `replays/`.

For charts:

```bash
pip install matplotlib
python scripts/stats.py games.json --charts charts/
```

---

## Getting your replays

1. On Endstep, open your match history.
2. Use the download button on a replay. Repeat for the matches you want.
3. Put all the files in one folder (for example `replays/` inside this repo –
   it is already in `.gitignore`, so you can't commit it by accident).

Accepted files: `.esreplay`, `.jsonl.gz` and plain `.jsonl` – it's the same
format, compressed or not. The scripts detect compression by the file content,
not by the extension.

Tips:

- **Download regularly.** Endstep only keeps your recent games, so older
  replays disappear from the history.
- **More is better.** A few games are enough for logs; for statistics you
  want at least 100–200 games (see [Reading the numbers](#reading-the-numbers-please-read)).
- Replays from different decks can sit in one folder. Use `--deck-has` in
  `stats.py` to look at one deck at a time.
- You can open a downloaded replay again on Endstep ("Open a replay file")
  to watch the game while reading the log.

---

## The scripts

All scripts take `--help`.

### to_markdown.py – readable game logs

```bash
python scripts/to_markdown.py REPLAY [REPLAY ...] [-d OUT_DIR] [--numbered]
```

Turns each replay into a Markdown text log of the whole match. Players are
shown as **ME** and **OPP** (both names are replaced everywhere, including
in log lines where Endstep capitalises the nick).

What the log contains:

- mulligans and the exact hand you kept (`[MULLIGAN]`, `[KEEP_HAND]`)
- your exact 60-card deck for every game after sideboarding (`[MY DECK FOR GAME n]`)
- at the start of every main phase 1: life totals, your hand, hand/library/graveyard
  sizes, and both boards (creatures with power/toughness, tapped, summoning sick,
  counters; lands and how many are untapped; other permanents)
- attackers and blockers in every combat
- spells cast, abilities activated, triggers, damage, life changes
- cards leaving the battlefield, going to graveyard/exile, returning to hand
- at the end: a list of all cards the opponent cast in the match

Example (shortened):

```text
## GAME 1: Game started. ME goes first.
  [KEEP_HAND] hand: Ramosian Rally, Plains, Novice Inspector, Search Party Captain, Ramosian Rally, Salt Road Packbeast, Plains
  · HAND_KEPT: ME kept 7.
  · HAND_KEPT: OPP kept 7.

### Turn 3 (ME)
  STATE life ME 20 / OPP 20 | ME hand(6): Ramosian Rally, Plains, Search Party Captain, ... | OPP hand 7 lib 52 gy 0 | ME lib 52 gy 0
  ME creatures[Novice Inspector 1/2] lands 1 (1 untapped: Plains) other[Clue Token]
  OPP creatures[] lands 1 (0 untapped: Goldmire Bridge)
  · LAND_PLAYED: ME played Plains
  · ATTACKERS_DECLARED: ME declared 1 attacker
  ATTACKING: Novice Inspector 1/2
  · BLOCKERS_DECLARED: OPP declared 0 blockers
  · PLAYER_LIFE_CHANGED: OPP's life: 20 -> 19
  · ABILITY_ACTIVATED: ME activated Clue Token

### Turn 4 (OPP)
  · LAND_PLAYED: OPP played Vault of Whispers
  · SPELL_CAST: OPP cast Navigator's Compass
```

Notes:

- Turn numbers are global (turn 1 = first player's first turn, turn 2 = the
  other player's first turn, ...).
- The `STATE` line is taken at the start of main phase 1, i.e. after the draw
  and before the land drop of that turn.
- Some noisy events (mana payments, priority passes, shuffles) are left out
  on purpose, so the log stays readable.
- `--numbered` names the logs `game_001.md`, `game_002.md`, ... instead of
  after the input file. Use it if you want to share logs – see [Privacy](#privacy).

### games.py – one record per game

```bash
python scripts/games.py REPLAY_DIR [-o games.json] [--numbered]
```

Reads every replay in the folder and writes one JSON record per game. This
table is the input for `stats.py`, and the easiest starting point for your own
analysis (load it in Python, pandas, a notebook, or a spreadsheet after
converting).

One record looks like this (comments added):

```jsonc
{
  "match": "2026-11-06-20-00_casual_xxx_win.esreplay",
  "n": 1,                 // game number in the match (1, 2, 3)
  "on_play": true,        // you went first
  "mulls": 0,             // number of mulligans you took
  "kept": 7,              // cards you kept
  "kept_lands": 2,        // lands in the hand you kept
  "kept_hand": ["Plains", "Novice Inspector", "..."],
  "win": true,            // null if the game has no result (e.g. unfinished file)
  "end_turn": 12,         // global turn number when the game ended
  "end_reason": "concede",
  "deck": ["Plains", "Plains", "..."],   // your exact 60 for this game (after sideboarding)
  "turns": [ ... ]        // one entry per YOUR turn, see below
}
```

Each entry of `turns`:

| field | meaning |
|---|---|
| `turn` | global turn number |
| `land_played` | did you play a land this turn |
| `main1.lands_bf` | your lands on the battlefield at the start of main phase 1 (before the land drop) |
| `main1.untapped_lands` | of those, untapped |
| `main1.creatures_bf` | your creatures on the battlefield |
| `main1.hand_lands` | lands in your hand |
| `main1.hand_spells` | non-land cards in your hand as `[name, mana value]` |
| `main1.lib` | cards left in your library |
| `main1.lands_seen` | lands you have seen so far (hand + battlefield + graveyard + exile, no tokens) |
| `end_untapped`, `end_lands_bf`, `end_hand_lands`, `end_hand_spells` | the same, at the end of your turn – e.g. to find turns where you left mana unused |

Examples of questions you can answer from this table in a few lines of Python:
how often you miss a land drop by turn 4, how much mana you leave unused,
win rate on the play vs on the draw for a given deck, which opening hands you
keep and how they do.

### stats.py – win rate by mulligans, lands, game length

```bash
python scripts/stats.py games.json [--deck-has "Card A" "Card B"] [--charts OUT_DIR]
```

Prints four tables, each with wins-losses, win rate and a 95% interval:

- **Cards kept** – how often you keep 7 / 6 / 5 and how you do with each
- **Lands in a kept 7** – games without a mulligan, by the number of lands in the hand
- **Game length** – by the number of your turns (≤5, 6–8, 9–12, 13+)
- **Play / draw**

Example output (illustrative numbers):

```text
695 finished games

Cards kept (after mulligans)
       7:  539 games   402-137   74.6% (+- 3.7)
       6:  127 games    73-54    57.5% (+- 8.6)
       5:   26 games    10-16    38.5% (+-18.7)

Lands in a kept 7 (no mulligan)
       1:  177 games   141-36    79.7% (+- 5.9)
       2:  212 games   169-43    79.7% (+- 5.4)
       3:  125 games    83-42    66.4% (+- 8.3)
       4:   23 games     9-14    39.1% (+-19.9)

Game length (your turns)
     <=5:  354 games   298-56    84.2% (+- 3.8)
     6-8:  221 games   133-88    60.2% (+- 6.5)
    9-12:   94 games    50-44    53.2% (+-10.1)
     13+:   26 games     5-21    19.2% (+-15.1)

(+-x) = 95% interval. Differences smaller than that are probably noise.
```

Options:

- `--deck-has "Card A" "Card B"` – only games where your deck contains all
  the listed cards. Use one or two signature cards to pick a deck out of a
  mixed folder.
- `--charts OUT_DIR` – also saves `lands_in_hand.png` and `game_length.png`
  (needs `matplotlib`).

### luck.py – were you really unlucky?

```bash
python scripts/luck.py REPLAY_DIR
```

Two checks against pure probability (the hypergeometric distribution):

1. **Opening hands.** For every game, the number of lands in your first 7
   cards, grouped by how many lands your deck has, next to the number you
   should expect.
2. **Draws after keeping.** In games where you kept 7, the lands you drew up
   to your 5th turn vs the expected number, in standard deviations (SD).

Example (illustrative):

```text
16-land deck: 627 hands
  0 lands:   48   expected   62.2
  1 lands:  195   expected  183.4
  2 lands:  210   expected  211.6
  3 lands:  123   expected  123.4
  4 lands:   44   expected   39.1
  5+ lands:   7   expected    7.3

Lands drawn after keeping 7 (to your 5th turn, 397 games): 578 vs 570.5 expected (+0.39 SD)
```

Anything within about ±2 SD is normal variance. In my case it was +0.39 SD –
the shuffler was fine, my memory of "always flooding" was not.

Notes: the opening hand is the first 7 cards of every game, including hands
you then mulliganed. A land is anything with the type Land, so modal or
double-faced cards count by the face shown.

### card_usage.py – drawn, cast, stuck in hand

```bash
python scripts/card_usage.py REPLAY_DIR [--name-filter REGEX]
```

A Markdown table, one row per card:

| column | meaning |
|---|---|
| games drawn | games in which the card was in your hand at some point |
| drawn | copies seen in your hand |
| cast | copies cast or played (lands count as played) |
| % cast | cast / drawn |
| in hand at end | copies still in your hand when the game ended |
| lost games: drawn / in hand at end | the same, for lost games only |

Cards that are often stuck in your hand in lost games are worth a look
(too expensive? situational? dead in some matchups?). It's a hint, not proof –
in a game you lose quickly, everything is "stuck in hand".

`--name-filter` keeps only replay files whose name matches the regex, e.g.
`--name-filter "2026-12"` for one month (if your files are named by date).

---

## Reviewing games with an AI assistant

This is how I used the logs, and it's the part I'd recommend most:

1. Convert the match: `python scripts/to_markdown.py replays/that_match.esreplay -d logs/`
2. Paste the log into a chat with an AI assistant (Claude, ChatGPT, ...), or
   point an AI coding assistant at the `logs/` folder.
3. Ask **one narrow question** at a time, for example:
   - "In game 2, turn 9 – was there a better attack?"
   - "Did I lose game 3 to mana, to the matchup, or to a decision?"
   - "Which of my sideboard cards did I actually draw and cast?"
4. Check the answer against the log and the card text. AI assistants get
   card interactions wrong more often than you'd think – always verify
   with the Oracle text and, if needed, the Comprehensive Rules.

For questions over many games, give the assistant `games.json` (or let it
write a small script against it) instead of dozens of logs.

---

## Writing your own analysis

`endstep/replay.py` gives you the game state at every step:

```python
import sys; sys.path.insert(0, '.')          # run from the repo root
from endstep.replay import Replay, is_land

r = Replay('replays/some_match.esreplay')
print(r.me, 'vs', r.opponent)                # player names from the header

for rec, state in r.walk():                  # every record + the state after it
    if rec.get('k') != 'event':
        continue
    e = rec['event']
    if e['type'] == 'SPELL_CAST':
        me = r.player(state)                 # your player object
        opp = r.player(state, mine=False)    # opponent's player object
        print(e['message'], '| my life', me['life'], '| opp lands',
              sum(map(is_land, filter(None, opp['battlefield']))))
```

Useful fields on a player object: `name`, `life`, `hand` (your cards; the
opponent's hand is hidden, use `handSize`), `battlefield`, `graveyard`,
`exile`, `librarySize`, `manaPool`.
Useful fields on a card: `id`, `name`, `types`, `cmc`, `power`, `toughness`,
`tapped`, `hasSummoningSickness`, `counters`, `attachedCards`, `isAttacking`,
`isBlocking`, `isToken`.
Lists can contain `null` for hidden cards – filter them out (`filter(None, ...)`).

Events you'll use most: `GAME_STARTED`, `TURN_BEGAN` (has `playerName`,
`turnNumber`), `TURN_PHASE` (has `phase`, e.g. `MAIN1`,
`COMBAT_DECLARE_BLOCKERS`), `LAND_PLAYED`, `SPELL_CAST`, `ABILITY_ACTIVATED`,
`ATTACKERS_DECLARED`, `BLOCKERS_DECLARED`, `CARD_ZONE_CHANGE`,
`PLAYER_LIFE_CHANGED`, `MULLIGAN`, `HAND_KEPT`, `GAME_OUTCOME`
(message `Winner: <name>`, plus `endReason`).

The quickest way to learn the event types is to print them from one replay:

```python
from collections import Counter
print(Counter(rec['event']['type'] for rec, _ in r.walk() if rec.get('k') == 'event'))
```

---

## The replay format

What I worked out from the files (Endstep may change it – the header has a
`formatVersion`):

- **File:** gzip-compressed JSON Lines, one JSON object per line.
- **Line 1 – header:** `format` (`endstep-replay`), `formatVersion`, `seat`
  (your seat), `players` (`name`, `seat`, `isBot`), `formatId` (e.g. `Pauper`),
  `result`, `games`, `complete`, `recordedAt`.
- **Then records**, each with a `k` field:
  - `key` – a full snapshot of the game state (`state`)
  - `diff` – a patch to the previous state (`patch`)
  - `event` – an entry of the game log (`event`: `type`, `message`, and extra
    fields depending on the type)
  - `action` – a decision you made (`action`: `type` such as `MULLIGAN`,
    `KEEP_HAND`, `SIDEBOARD_SUBMIT`)
  - `chapter` – chapter markers (not used by these scripts)
- **Patch format:**
  - `{"s": value}` – set the value
  - `{"o": {key: patch, ...}}` – patch the listed keys of an object
  - `{"d": [keys]}` – delete those keys from an object (not the whole object!)
  - `{"a": [items]}` – rebuild an array; each item is `{"v": obj}` (a new
    object), `{"id": x}` (keep the existing element with that id) or
    `{"id": x, "p": patch}` (keep it and patch it)
- **Cards move between zones**, so an element referenced by id may come from
  another zone. The reader keeps a registry of every card seen, by id.
- **Sideboarding:** the state has a `pendingAction` with `contextType:
  "sideboard"` and `cardOptions` (your whole 75). The `SIDEBOARD_SUBMIT`
  action lists indexes into *that* list. The pool is re-ordered at every
  sideboarding, so always resolve indexes against the pool shown right
  before the submit (a bug I had for a while: game 3 decks were wrong).

---

## Reading the numbers (please read)

Magic has a lot of variance, and a few hundred games is a small sample.

- **Look at the interval.** 60% vs 70% over 50 games each is not a real
  difference. The ±x printed by `stats.py` is a 95% interval; if two
  intervals overlap a lot, assume noise.
- **Correlation is not causation.** "Hands with 3 lands win less" can mean
  3-landers are bad, *or* that you keep weak 3-landers and mulligan weak
  1-landers. Your own keep/mulligan rules shape these numbers.
- **Selection effects.** Long games are lost more often – but often because
  the matchup was already bad, not because the game was long.
- **Opponents matter.** Casual games, ranked games and tournaments have
  different opponents. Don't mix them if you want to compare decks.
- **Most ideas will end "in the noise".** That's normal and still useful:
  it stops you from changing your deck because of three bad games.

Use the numbers as questions ("why do I lose my long games?"), then look at
the actual games.

---

## Limitations

- **Your side only.** A replay is recorded from your seat: your hand and your
  sideboarding are there, the opponent's hand, library and sideboarding are
  not. You only see the opponent's cards once they are revealed or played.
- **Decks are read from the sideboard screen.** If a match has no sideboard
  screen (probably Bo1 games), `deck` is missing for that game and those games
  are skipped by `--deck-has` and `luck.py`.
- **Snapshots are per main phase 1.** Things that happen in the middle of a
  turn are in the event log, not in the `turns` snapshots.
- **Not every event type is handled.** The scripts use the common ones;
  unusual cards may produce events that the logs show raw or leave out.
- **Format may change.** If Endstep changes the replay format, the reader
  may need an update. Broken files are skipped with a message instead of
  stopping the whole run.
- Built and tested on ~800 Pauper games of one player. Bug reports with a
  (privacy-checked) example are welcome.

---

## Privacy

- The scripts only read the files you pass them. No network access, no
  account, no upload.
- Your replays contain **your opponents' nicknames**. Before sharing any
  output:
  - `to_markdown.py` already replaces both names with ME/OPP inside the log;
  - file names come from your replay files and may contain nicks – use
    `--numbered` on `to_markdown.py` and `games.py` to get neutral names;
  - `games.json` contains your decklists – fine to share if you want to.
- Don't commit your replays. `replays/`, `*.esreplay`, `*.jsonl.gz`,
  `games.json`, `logs/` and `charts/` are in `.gitignore`.
- Please don't share other people's replays without their consent.

---

## FAQ

**Do I need to know Python?**
No, only how to run a command in a terminal. Install Python 3.9 or newer and
run the commands from [Quick start](#quick-start).

**Does it work for formats other than Pauper?**
It should – nothing is Pauper-specific. It was only tested on Pauper.

**Does it download replays for me?**
No. Use the download button on Endstep. The tools only read local files.

**Can I see what my opponent sideboarded?**
No, it's not in your replay. You can see which new cards they cast in games 2
and 3 (the list at the end of each log helps).

**Is there a simulator / AI that plays the games?**
No. I built one during the project and dropped it – a hand-written simulator
is a lot of work and too inaccurate to trust. Reviewing real games gave much
better results.

**Is this an official Endstep tool?**
No, it's a fan project, not affiliated with Endstep.

---

## Contributing

Issues and pull requests are welcome – especially:

- events or card types that the logs show wrongly
- new analyses that worked for you (please include how you checked they're
  not just noise)
- support for new replay format versions

Please never attach replays with other players' names in an issue; run them
through `to_markdown.py --numbered` first, or cut the relevant part.

---

## License

MIT – see [LICENSE](LICENSE). Not affiliated with Endstep.
