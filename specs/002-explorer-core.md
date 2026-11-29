# 002 Explorer core: study a position by hand

Depends on 001. This is the page every later spec is watched in:
- 003 animates how each state was reached, and adds the Path and the weather;
- 004 adds the set editor;
- 005–007 are checked here;
- 009 puts the Rust search behind Analyze;
- 010 opens saved games and tournament runs here.

## Why

The engine and the solver are meant to become an RL environment, and the owner can't check them by reading code. He
needs to **see** a position, see what the search thinks of every pairing of the two sides' options, and play any
pairing to see what happens. The first tool was a replay page that played a whole game by itself. It couldn't answer
"what if Player 2 had played X?", and a turn that was a pure coin flip didn't look like one.

The explorer replaced it: a local page where you Analyze a state, read the search's grid of pairings, watch one roll
of a pairing, and make it the next state. It was built in 14 commits from 2026-11-25 (`9e91721`) to 2026-11-29
(`39bf69c`). Its design was settled through static mock-ups the owner picked from, and those picks are written down
below as behaviour. An audit of the final code found these problems, which this spec fixes:
- **The page is one 1,870-line file:** about 440 lines of CSS and 1,400 of script. It has about 15 page-wide
  variables and inline `onclick` handlers. Matrix, board, Field, preview, state tree, editor and Games list share
  every global.
- **The `/api/step` reply is built twice:** once for a played turn, and again for each turn of a saved game.
- **There are two board builders:** one reads the battle, the other the turn recorder's snapshot. They must agree
  field by field, and a test (`drawn()`) exists only to catch them drifting apart.
- **UI labels are copied from the engine.** The server keeps its own weather names, effect names and status
  reasons (`WEATHER_NAMES`, `EFFECT_NAMES`, `STATUS_WHY`).
- **The server sends what the page never reads.** It sends 12 options per side (`LISTED`), and a second list for
  Player 2 (`opp_options`) that duplicates the grid's columns. The page reads only the grid's 6 per side. For the
  default teams that's 9,789 of the reply's 17,654 bytes (55%).
- **Leftovers from the removed Choices card:**
  - CSS that matches nothing (`.nosprite`, the `.scale-row label` of the old colour-scale toggle, and badge colours
    for `.immune` / `.protected` / `.missed` / `.blocked` that no badge carries);
  - a second colour scale: the score chip uses a hue ramp with olive at 0, not the Matrix's red-to-green mix.
- **A malformed case crashes the command.** A case file without `teams` raises a raw `KeyError`.

## Behaviour

**Opening it**
- I run `python3 -m champions explore`. My browser opens the built-in 4v4 at State 0, and every Pokémon on it carries
  Protect.
- `--teams FILE` opens my own teams, for example a 2v2 endgame with HP set.
- `--case NAME` opens a seeded case from `cases/`. Before the page opens, the terminal prints the case's title and
  its numbered look-for lines. An unknown name lists the cases there are.
- A reload starts over. The server holds nothing.

**Studying a position**
- I press **Analyze**. The search runs for the seconds in the bar (3 by default), and the bar shows
  "Analyzing (3 s)…".
- Then the **Matrix** shows Player 1's options as rows and Player 2's as columns. Each cell is the search's mean
  result for that pair, from −1 (Player 2 won every simulated game) to +1 (Player 1 won every one).
- Rows and columns are as big as their share of the mix, so I see at a glance what each side mostly plays. Options
  under 5% fold away behind a "view more" button. The cells are on a red-to-green scale, true red at −1. A pair the
  search never tried is hatched and says "untried".
- I hover a row or column header, and its option floats beside it in full: each move wired to whoever it hits, its
  share, and its score against the other side's mix. Every other row or column fades.
- I click a header to pin its option under the grid, one per player. With both pinned, a line gives that pair's
  average and how many simulated games it rests on.

**Trying a pairing**
- I click a cell. A window plays one roll of that pair (damage, crits, misses), with the cell's average beside it. I
  can re-roll the luck as often as I like. Closing the window changes nothing.
- **"Go to State N →"** makes the roll I watched the next state. Watching and committing are two separate actions.
- Every state I visit stays in the page. States are named by the turns played to reach them: State 0, State 1, and a
  prime for each edit (State 1′). I can go back to any state, try another pair from it, and branch.

**Reading the board**
- One card shows both sides, a column each. Each Pokémon has its sprite, name, types, status, effects, its ability
  and item, its HP bar, and its four moves in a 2×2 grid. PP shows on a move once it has been used.
- After a turn, a faded red ghost on each HP bar and "−N" show the HP lost getting here.
- The field's weather, terrain and Trick Room, and each side's Tailwind, screens and guards, are chips with their
  turns left.

**When something goes wrong**
- A bad request, or a choice the engine refuses, shows its message in red in the Analyze bar or the window's footer.
  The page stays usable.
- At a finished game the Matrix gives way to the result.

## Acceptance

### Cases

**`explorer-tour`**: "Explorer tour: Analyze, the Matrix, a preview, How we got here, the Path and the set editor".
Seed 1, no pre-played turns. It is written and walked; `cases/explorer-tour.json` holds it. Specs 002, 003 and 004
share it. Each line below is tagged with the spec that makes it true. A 002 build writes the file with lines 1–7 (line
7 without its How-we-got-here sentence) and walks them. 003 and 004 add their lines, and the file ends as below.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1 | Garchomp | Sand Veil | — | Earthquake, Protect |
| Player 1 | Dragonite | Inner Focus | — | Dragon Claw, Protect |
| Player 2 | Rillaboom | Overgrow | — | Snarl, Protect |
| Player 2 | Pangoro | Scrappy | — | Snarl, Protect |

Why these teams:
- Player 1 has 3 × 2 = 6 joint options at every state the case visits: Dragon Claw at either foe or Protect, times
  Earthquake or Protect.
- Player 2's dummies have Protect and Snarl. Snarl does 6–13% a hit, and as a spread move it gives each dummy only 2
  options, so all 4 of Player 2's options fit in the grid.
- Earthquake hits Dragonite too, which is immune (a Flying type), so the partner wire U-turns and the Field shows
  "Immune".
- Rillaboom is first in board order and halves Earthquake, so nothing faints on turn 1. Dragon Claw at Rillaboom
  crosses Earthquake's wire to Pangoro in an X.

Look for:
1. [002] State 0: the board card reads 'State 0 · before turn 1'. Player 1: Garchomp (Sand Veil, 183/183; Earthquake
   PHY 100, Protect STA) and Dragonite (Inner Focus, 166/166; Dragon Claw PHY 80, Protect). Player 2's dummies:
   Rillaboom (Overgrow, 175/175) and Pangoro (Scrappy, 170/170), each with Snarl SPE 55 and Protect. No PP shows
   yet. Press Analyze (MCTS for 3 s): the bar reads 'Analyzing (3 s)…'.
2. [002] The Matrix head reads 'Player 1 +1.00', then the iterations (about 80,000 at 3 s on the original machine), a
   −1…+1 scale and the 'untried' swatch. Player 1's 6 options are rows, Player 2's 4 are columns, and every cell reads
   +1.00 on full green (an odd +0.98 or +0.99 with fewer iterations): the dummies can't win, so the shares say little
   and can differ on another machine. Rows and columns are sized by share. Options under 5% fold: on the original
   machine '↓ view more' under Player 1's column hides 1 option, and '→ view more' at the end of Player 2's header row
   hides 2 (hover it: 'Show 2 more Player 2 options (0.4% of the mix)'). Click each to unfold, and again to fold.
3. [002] Hover the row header that reads Garchomp, a ground disc, 'Earthquake → all', Dragonite, a dragon disc,
   'Dragon Claw' and Rillaboom's sprite ringed in red. Its option floats to the right under 'Player 1 MCTS':
   Earthquake's wire forks to Rillaboom and Pangoro and U-turns back into Dragonite. Dragon Claw's wire climbs to
   Rillaboom and crosses Earthquake's wire to Pangoro in an X. Under it: its share and 'against Player 2's mix: +1.00
   · favours Player 1'. Every other row of cells fades. Hover a row where Garchomp uses Protect: Protect has no wire.
   Hover a column header: its option floats below it, each Snarl forking to Garchomp and Dragonite.
4. [002] Under the grid both sides' top options are pinned, and their headers are tinted (Player 1's with a purple
   bar on its left, Player 2's with a red bar along its bottom). The line under them reads 'These two together: +1.00
   · average of N simulated games'. Click another row header: it takes Player 1's pin. Click it again: Player 1's
   half reads 'Click one of Player 1's row headers to see that option here.' and the 'These two together' line goes.
5. [002; the turn's animation is 003] Click the cell in the Earthquake + Dragon Claw → Rillaboom row and the column
   where both foes use Snarl (on the original machine the second column, dimmed at 0.2%). The window's title reads
   'State 0 → State 1 · Garchomp Earthquake → everyone else + Dragonite Dragon Claw → Rillaboom vs Rillaboom Snarl →
   both foes + Pangoro Snarl → both foes', then 'MCTS's average result for this pair over N simulated games: +1.00 ·
   favours Player 1.' The turn plays by itself in 4 steps.
   - (1) Earthquake: Dragonite 'Immune', Rillaboom −29 to −34, Pangoro −64 to −76.
   - (2) Rillaboom's Snarl: Garchomp −12 to −15, Dragonite −11 to −13, and the note 'Garchomp (P1)'s Sp. Atk fell by 1
     (stage -1)'.
   - (3) Dragon Claw: Rillaboom −64 to −76.
   - (4) Pangoro's Snarl: Garchomp −19 to −24, Dragonite −16 to −21.

   A crit is marked 'crit' and hits harder (Earthquake 96-114 to Pangoro). About one Snarl hit in 16 'Missed', and
   the other target then takes more (Rillaboom's 17-20 to Garchomp).
6. [002; the Path's tile is 003] Press 'Re-roll the luck': the footer's 'roll seed' changes, and the turn plays again
   with new numbers inside those ranges. Close the window (×): nothing changes, and the Path still has one tile. Open
   the same cell again and press 'Go to State 1 →'.
7. [002; the How-we-got-here sentence is 003] State 1: the board card reads 'State 1 · before turn 2 · faded red = HP
   lost getting here'. Every HP bar has a faded red ghost and '−N' after its numbers. PP now shows on the moves used:
   Earthquake 11/12, Dragon Claw 15/16, each Snarl 15/16, and none on Protect. Above the board: 'How we got here ·
   turn 1 from State 0', the pair, the same 'roll seed' as the window, and 'Re-roll this turn'. The field shows where
   the turn ended; it doesn't replay the roll you just watched.
8. [003] The Path: tiles '0' and '1', the hover window, and Analyze at State 1 (6 options again). The full line is in
   spec 003.
9. [003] State 1's Field animation. The full line is in spec 003.
10. [004] Edit Garchomp's Earthquake to Rock Slide and apply it as State 1′. The full line is in spec 004.
11. [004] Common set on Dragonite, then Discard. The full line is in spec 004.
12. [004] Random team for Player 2, from State 0, applied as State 0′. The full line is in spec 004.

The case file holds every line in full. How the numbers were found:
- **Damage ranges** come from 400 rolls of that pair through the explorer's own step call. Every roll had the same
  four steps and nothing fainted.
- **The cell's text and tries** come from the explorer's analyze call at 3 s. With the Rust search (009) it ran
  about 82,500 iterations. That cell was tried about 1,040 times, and every cell's mean rounded to +1.00.
- **The Python search** this spec runs at first gave 2,724 iterations at 3 s. The worst cell read +0.98, and
  Player 2's small options sat at 6.1%, so they didn't fold.

### Automated

The gate runs `tests/test_explore.py`. It keeps today's checks and adds the audit's:
- **The page:** `GET /` has no start-up placeholder left in it, and serves the page's modules.
- **Analyze:**
  - `options` has as many entries as `table.cells` has rows, and no more than 6 per side;
  - the reply has no `opp_options` and no option index;
  - the coin flip goes both ways. All four Pokémon are at 1 HP, so one pair wins for Player 1 and another doesn't,
    and analyzing the lost state gives a value under −0.9;
  - the same seed gives the same state.
- **Refusals:** a move the Pokémon lacks, a malformed state, a missing `col`, budget −1 and a non-JSON body are all
  400 with a message. An unknown path is 404. A finished game is (400, "the game is over") for both Analyze and step.
- **Who a move is aimed at** (today's `AimedAt` class):
  - a single target is the chosen one, the partner included;
  - spread moves reach every living foe, and Earthquake the partner too;
  - Helping Hand points at the partner;
  - moves on the user, its side or the field point at nobody;
  - `user` is a team index, whatever field slot the Pokémon is in.
- **The board:** it names the ability and item, and counts PP down (`Movesets`). Rain, Tailwind and Taunt show with
  their turns left, and one-turn effects don't (`FieldAndEffects`).
- **Labels come from the engine:** every weather, terrain, side-condition and effect label on the board equals the
  engine's own table entry, and the explorer defines none of them.
- **Cases:** every case in `cases/` opens. A case missing `teams`, or with an unknown species, gives an error that
  names the file and the problem.

## Contracts

### Command

`python3 -m champions explore [--case NAME | --teams FILE] [--seed N] [--budget S] [--workers N] [--port P] [--no-open]`
- **`--case NAME`:** a name in `cases/`, or a path ending in `.json`. The case's own seed is used and `--teams` is
  ignored.
  - Before serving, the command prints to stderr a blank line, the title, each look-for line as `  1. …`, and a
    blank line.
  - An unknown name exits 1 with `no case 'nope'; cases: a, b, c` (the names, sorted).
- **`--teams FILE`:** JSON `[[side 0 specs], [side 1 specs]]`. A spec is as in `teams/sample.json`, and may also set
  an absolute `hp`. With neither flag, the built-in teams below.
- **`--seed`** (default 1) is the battle's seed. **`--budget`** (default 3) is the starting seconds per Analyze.
  **`--workers`** (default 1) is the search's workers. **`--port`** defaults to 8002.
- **The server** binds `127.0.0.1` only. It prints `explorer at http://127.0.0.1:8002/  (Ctrl-C to stop)` to stderr
  and opens the browser unless `--no-open`.
- **Listing:** `python3 -m champions` lists `explore`. `docs/ENGINE.md`'s command table lists it once, as
  `python3 -m champions explore [--case NAME | --teams FILE]`.
- **Later additions:** spec 010 adds `--turn` and `--run`, and a saved game's path to `--case`.

The built-in teams. Every Pokémon carries Protect, because Protect is on most doubles sets.

| Side | Pokémon (ability): moves |
|---|---|
| Player 1 | Incineroar (Intimidate): Fake Out, Flamethrower, Night Slash, Protect · Garchomp (Sand Veil): Earthquake, Dragon Claw, Rock Slide, Protect · Venusaur (Overgrow): Giga Drain, Sludge Bomb, Sleep Powder, Protect · Rotom (Levitate): Surf, Shadow Ball, Will-O-Wisp, Protect |
| Player 2 | Gengar (Cursed Body): Shadow Ball, Sludge Bomb, Thunder Wave, Protect · Dragonite (Inner Focus): Dragon Claw, Extreme Speed, Ice Beam, Protect · Gyarados (Intimidate): Surf, Ice Beam, Earthquake, Protect · Salamence (Intimidate): Dragon Claw, Flamethrower, Earthquake, Protect |

### The case file (every spec uses this)

A case is `cases/NAME.json`: JSON, so no comments.
- **`title`:** one line naming the mechanic and what the case shows.
- **`look_for`:** a list of strings, printed numbered from 1. Each says what to click and the exact text or damage
  range to expect.
- **`teams`:** `[[spec, …], [spec, …]]` for doubles, Player 1 first, as in `--teams`.
- **`seed`:** optional, default 1.
- **`turns`:** optional. A list of turns, each a list of choice dicts (below), Player 1's then Player 2's.
  - What the explorer does with them (each turn becomes a state, played with the game's own luck) belongs to spec
    010.
  - A build without 010 refuses a case with turns, with an error that says so. It never folds the turns silently
    into the start.
- **Other fields** are ignored by 002. Spec 010's saved games carry more.
- **A malformed case** (not JSON, no `teams`, an unknown species, move, ability or item) is an error that names the
  file and the problem. It is never a traceback.

### A choice

A choice is the engine's own action dict:
- a move: {`side`, `slot`, `move` (an id), `target`: [side, slot] or null, and `mega` when it Mega Evolves};
- a switch: {`side`, `slot`, `switch`: a team index}.

### Endpoints

One server serves everything. Every reply is `Cache-Control: no-store`, except icons.

| Request | Does |
|---|---|
| `GET /` | the page, with its start-up data filled in |
| `GET` the page's module files | the page's scripts and styles, from a fixed list (no path is built from the request) |
| `GET /icon/<species>.png` | a species icon from `sources/icons/`, `image/png`, `max-age=86400`. Anything not in that folder is 404, so `/icon/../server.py` is 404 |
| `POST /api/analyze` | the search's view of a state (below) |
| `POST /api/step` | one turn played (below) |
| `POST /api/edit` | a state with new sets. It exists here; its behaviour is spec 004's |
| `POST /api/game` | spec 010's, only with `--run` |

**Every POST** takes a JSON object of at most 20 MB, because a state carries the whole event log.
- A body that is too big, isn't JSON or isn't an object is 400.
- An unknown path is 404.
- A request the server refuses, including a choice the engine refuses, is 400 `{"error": text}`.
- Anything else is 500 `{"error": "Type: message"}`. The connection is never just dropped.
- **Sprites travel once.** Every 200 reply adds `sprites`: {species: data URI}, holding only the sprites first used
  while answering it. The page merges them into what it has.

**`POST /api/analyze`**
- **Request:** {`state`, `budget`: seconds, default 3, 0 < budget ≤ 120}. Spec 010 adds `search` and `played`.
- **The search** runs with seed 1, the server's `--workers`, and the shared root filter: per slot, the top 2 damaging
  moves, Protect, and up to 2 switches, but no other status move. That filter is defined once, for the explorer and
  the tournament alike.
- **Refusals:** a finished game is 400 "the game is over". Nothing to choose is 400 "no choices to analyze". A bad
  budget is 400 "budget must be between 0 and 120 seconds".
- **Reply:** {`value`, `iterations`, `options`, `table`: {`cols`, `cells`, `tries`}}.
  - `value`: the position's expected score for Player 1, −1 to +1.
  - `options`: Player 1's options with the biggest shares, at most 6, biggest first. They are the grid's rows.
  - `table.cols`: Player 2's, the same way. They are the grid's columns.
  - `cells[i][j]`: the mean result for Player 1 of row i against column j. `tries[i][j]`: how many iterations tried
    that pair. 0 means untried, and the cell then holds the root's average, not a result.
- **An option** is {`combo`, `choices`, `p`, `score`}:
  - `combo`: one view per slot (below);
  - `choices`: the choice dicts that `/api/step` takes back;
  - `p`: its share of its side's mix;
  - `score`: its expected score against the other side's mix, in its own side's view.
- **The reply's shape doesn't depend on which engine answers.** Spec 009 swaps the search for Rust and changes no
  field.

**A slot's view** (in `combo`):
- Always: {`mon`: the user's name, `species`: its sprite key, `user`: its team index}.
- A switch adds {`switch`: the name coming in, `to`: its sprite key}.
- A move adds {`move`: display name, `type`, `cat`: physical / special / status, `bp`, `mega`, `hits`, `target`,
  `target_side`, `target_species`}.
- **`hits`:** [side, team index] of each Pokémon the move is aimed at, worked out from move data alone:
  - a move that picks its target: that target, if it is alive;
  - a move that hits all adjacent foes, or a random foe: each living foe;
  - a move that hits all adjacent Pokémon: each living foe, plus the living partner;
  - a move aimed at the adjacent ally: the partner;
  - anything else (the user, its side, the field, or a target the battle picks, like Counter): none.
- **`target`:** what the compact label shows:
  - a picked target: its name, but only when its side has two living actives, with `target_side` and
    `target_species`;
  - "both foes" for a move that hits all adjacent foes (with `target_side`);
  - "everyone else" for one that hits all adjacent Pokémon;
  - otherwise, nothing.

**`POST /api/step`**
- **Request:** {`state`, `row`: Player 1's choice dicts, `col`: Player 2's, `seed`: an integer}. The turn's luck is
  rolled from `seed`.
- **Refusals:** malformed choices are 400 "bad choices (…)". A choice the engine refuses is 400 with the engine's
  message. A finished game is 400 "the game is over".
- **Reply:** {`state`, `before`, `arena_before`, `after`, `field`, `steps`, `log`, `winner`, `turn`, `seed`}.
  - `state`: the state after the turn.
  - `before` and `after`: the boards before and after it.
  - `field`: after it.
  - `steps` and `arena_before`: as spec 003 defines them.
  - `log`: the turn's battle-log lines without RNG lines, at most 80.
  - `winner`: null, 0, 1, or −1 for a draw.
- **Determinism:** the same state, choices and seed always give the same reply.
- **Built in one place:** spec 010's saved-game line reuses this builder.

### A state, as the page holds it

{`state`, `board`, `field`, `before`, `winner`, `turn`, `steps`, `log`}, plus `arena_before` after a turn (003).
- `state`: the engine's snapshot of the whole battle, by role: the engine's replay snapshot, which includes the RNG
  state and the event log. It is the only thing the server needs back.
- `before`: null at the start and after an edit.

The page adds its own fields:
- `parent`;
- `via`: the pair that led here (row and column indexes, both combos, both choice lists), or {`edit`: the change
  texts} (004);
- `children`: one per pair, keyed by row and column, so the same cell returns to the same child;
- `next`: the pair last opened from here;
- `ahead`: the child last gone to;
- `pin`;
- `analysis`;
- `seed`;
- a roll id.

**A board** is a list per side, in team order. A Pokémon is:

| Field | Holds |
|---|---|
| `name`, `species`, `types`, `hp`, `max`, `status` | what the card draws. `species` is the sprite key |
| `active`, `slot` | on the field, and its field slot (null on the bench) |
| `boosts` | non-zero stat stages only |
| `effects` | short labels, such as "Taunted · 2 left", "Encore: Flamethrower", "Locked into Flip Turn", "Charging: Solar Beam", "Substitute · 45 HP", "Confused". One-turn effects (Protect, Endure, flinch, Follow Me, Rage Powder) are left out: the board is drawn between turns, where they mean nothing |
| `ability`, `item` | display names; `item` is null when there is none |
| `moves` | [{`id`, `move`, `type`, `cat`, `bp`, `pp`: left, `max`}] |
| `set` | {`ability` id, `item` id, `nature`, `sp`: "hp/atk/def/spa/spd/spe"}, which spec 004's editor changes |
| `mega` | it has Mega Evolved |

**A field** is {`all`: [{`name`, `left`}] for the weather, terrain and Trick Room; `sides`: one such list per side,
for Tailwind, screens, guards and "Mega used"}. `left` is the turns left, or null.

### The page's start-up data

It is embedded in the page, so the first paint needs no request: {`budget`, `sprites`, `typeicons`, `start`,
`catalog` (004)}. Spec 010 adds `game`, `open` and `run`. `start` is a state as above. `typeicons` maps each type to
its white icon. Any `</` inside the data is escaped, so no string in it can close the script.

### Docs

- **`docs/ENGINE.md`:**
  - **Command table:** the explorer has one line, `python3 -m champions explore [--case NAME | --teams FILE]`.
    Spec 010 adds its saved-game form.
  - **"Adding a mechanic"** gains the step "seed an explorer case in `cases/<mechanic>.json`", with the case
    format above and the rules for writing one:
    - Player 1 has 6 or fewer joint options at every state the case visits;
    - the opponents are dummies, with Protect and a damaging move that barely hurts;
    - weather comes from a lead's ability;
    - no line asks for a cell that uses a status move other than Protect, since the root filter doesn't offer
      one;
    - every line is walked through the explorer's own analyze and step calls before hand-off;
    - `tests/test_explore.py` checks that every case opens.
- **`docs/DECISIONS.md`** gains one numbered entry for the explorer's lasting choices:
  - the server holds nothing, and the page holds every state;
  - a seeded case is the acceptance unit for every behaviour change;
  - the sides are "Player 1" and "Player 2";
  - watching a roll and committing it are separate actions.

### Page text, exact

These strings are the contract the case lines check.
- **Head:** "MCTS explorer", and "both players MCTS · click a pairing to play it, then Analyze the state it leads to".
- **Board card title:**
  - "State 2 · before turn 3";
  - after a turn, "· faded red = HP lost getting here" is added;
  - after an edit, "· edited from State 2";
  - "game over" replaces "before turn 3" once the game ends.
- **Field row:** "Field", then its chips, for example "Rain 4 left".
- **Analyze bar:**
  - the button reads "Analyze", or "Analyze again" once analyzed;
  - the input reads "MCTS for [3] s" (at least 0.2, in steps of 0.5);
  - the busy label reads "Analyzing (3 s)…";
  - before the first Analyze: "Run MCTS on this state to see its matrix of pairings.";
  - errors show in red at the bar's end.
- **Result card**, which replaces the Analyze bar and the Matrix: "Player 1 won." / "Player 2 won." / "Draw." / "No
  winner (turn limit)."
- **Matrix:**
  - the card's title is "Matrix";
  - the head line holds "Player 1" with a value chip ("+0.42"; "0.00" near zero), "N iterations" (with thousands
    separators), a −1 … +1 gradient and a hatch labelled "untried";
  - the side titles read "Player 2 MCTS · % = its mix" across the top and "Player 1 MCTS / % = its mix" top left;
  - the fold buttons read "↓ view more" / "↑ view less" and "→ view more" / "← view less". Their tooltip is "Show N
    more Player 2 options (4.5% of the mix)", or "Hide Player 2's options under 5%".
- **A cell:** its text is its value, or "untried". Its tooltip is "<Player 1 pair> vs <Player 2 pair>", then either
  "+0.42: average of N simulated games starting with this pair" or "MCTS never tried this pair".
- **Popup hint:** "click to pin it below the grid", or "pinned below · click to unpin".
- **Score bar:** "against Player 2's mix: +0.12 · favours Player 1". It reads "about even" under 0.1, and it is in
  Player 1's view for both sides.
- **Pinned area:**
  - an empty half reads "Click one of Player 1's row headers to see that option here." ("column headers" for
    Player 2);
  - a pinned half's title carries "· pinned";
  - with both pinned: "These two together: +0.42 · average of N simulated games", or "These two together: MCTS
    never tried this pair".
- **A pair as text:** "Garchomp Earthquake → everyone else + Dragonite Dragon Claw → Rillaboom". A switch reads
  "Incineroar ⇄ Rotom". The two sides are joined by " vs ".
- **Preview window:**
  - title: "State 1 → State 2 · <pair>";
  - under it: "MCTS's average result for this pair over N simulated games: +0.42 · favours Player 1. This is one roll
    of its luck (damage, crits, misses); re-roll to see others.";
  - an untried pair instead: "MCTS never tried this pair, so its cell only holds the position's average. This is one
    roll of how it plays out.";
  - footer: "roll seed N" (with " · ends the game" if it does), "Re-roll the luck", "Go to State 2 →", and
    "Playing the turn…" while waiting.

## Constraints

- **One copy of every rule (§1).** The page computes no battle rule. Targets, legality, boards, steps and labels all
  come from the server. Spec 004's draft preview is no exception.
- **Labels come from the engine's tables (§1).** Weather, terrain, side-condition, effect, status-reason, ability,
  item and move names are read from the engine. The explorer keeps no copy of them.
- **The step reply is built in one place,** and one board builder serves the page's states and every animation step.
  A step's board may leave out what only the card and the editor read (003 says which).
- **The server sends only what the page reads.** No `opp_options`, no 12-option lists, no option index. Spec 003
  covers the recorder's unused fields.
- **The page is split into modules** along its parts: styles; chips and target wires; the Matrix and its popups;
  the board card; the turn player (003); the preview and keys; the state tree, API calls and Path; the set editor
  (004); saved games (010).
  - Each module owns its state and attaches its own event handlers. No inline `onclick`.
  - There are no libraries and no build step. The server serves the files as they are.
- **No dead CSS or helpers** from the old Choices card. One colour scale, the Matrix's red-to-green mix, colours every
  score: cells, value chips, Path tiles and score bars.
- **The server is stateless (§8).** The page holds every state and sends it back. One command, one server, and no
  cross-origin API.
- **A search and a turn recording never overlap** while the recorder wraps engine functions the Python search also
  calls. The lock that guards this says so, and spec 009 drops it for Rust searches.
- **Deterministic (§3).** Analyze always seeds the search with 1. The page draws a fresh 31-bit seed for each roll
  and shows it.
- **Errors, not crashes (§7):**
  - every refusal is a 400 with a message, and anything unexpected is a 500 with one;
  - the page shows both in red;
  - a bad case or teams file stops the command with a message naming the file.
- **The look (§8). Sides:**
  - The sides are "Player 1" and "Player 2". The policy is a small muted "MCTS" tag, never "MCTS vs opponent".
  - Purple `#5b43c7` is Player 1 and red `#c2335a` is Player 2. In dark mode they are `#9b8cf5` and `#f0698f`, and the
    page has its own dark palette under the system setting.
  - A Pokémon chip is solid side colour with white text (dark text in dark mode). Its sprite sits on a white disc, and
    sprites are drawn pixelated.
- **The look (§8). Moves and types:**
  - A move is never a filled chip. It is the white type icon in an 18px disc of the type colour, the move name, then
    "PHY 80" (category and base power) inline, small and muted. It is never hidden behind hover.
  - A move with a target in a step list sits on a 2px line of its type colour that ends in an arrowhead.
  - A type chip is the one place a type colour fills a shape: the white icon and the type name in capitals.
- **The look (§8). Colours and page:**
  - Orange `#d4571b` is only for damage and low HP. True red `#d03b3b` is the −1 end of the scale. Green is
    `#2f9e5b`, and warn-yellow `#d9a21b` is mid HP and pending edits.
  - HP bars are green over 50% and warn-yellow over 20%, else orange.
  - The font is the system UI font at 15px. The page is at most 1280px wide. A card is white with a 1px line and a
    12px radius, and its title is 12px muted capitals.
- **The Matrix's layout:**
  - It is a grid, not a table. Row 1 holds the side titles. Row 2 holds Player 2's headers, then one row per shown
    Player 1 option, then its fold button. Column 1 holds Player 1's headers, then one column per shown Player 2
    option, then its fold button.
  - **A compact label** is the user's sprite ringed in its side's colour, a 13px type disc and the move name. A
    target with a sprite is just its sprite, ringed in its own side's colour. A text target keeps its arrow ("→ both",
    "→ all"). A switch is "sprite ⇄ sprite". Each slot is two groups that don't break inside, so a narrow column wraps
    after the move name.
  - **Each header** shows its label and its share in 11px muted text. Headers under 2% are dimmed.
  - **Rows are sized** max(label, 0.5 × share × 320px). Columns share the card's width left after Player 1's
    headers: each is max(label, k × share), with k as close to 0.5 × that width as fits.
  - **When the labels alone don't fit,** Player 2's labels wrap after the move name and the columns split the width.
    The grid scrolls sideways only if even that can't fit. It is sized again on every render and resize. The 50%
    weight is fixed, with no slider.
  - **Folding:** options under 5% fold, except each side's top 2 (and spec 010's played pair). "→ view more" sits at
    the right end of Player 2's header row and "↓ view more" below Player 1's column, each outlined in its side's
    colour.
  - **Dividers:** a 1px line sits centred in every 7px gap and runs out through both header areas, so each label
    lines up with its cells. Sides are marked by their titles and ringed sprites only, with no tinted bands.
- **The Matrix's cells:**
  - At least 58 × 36px, with a 6px radius and bold 13px text that turns white once |value| > 0.55.
  - The colour is mixed from true red (−) or green (+) toward the card's colour by |value|.
  - An untried cell is hatched, in muted text. The pair you went with from this state is outlined 2px.
- **Hover and pin:**
  - The popup is 440px wide and ignores the mouse. It sits 10px right of a row header, centred on it, or 10px below
    a column header, centred on it, and is kept inside the window. While it shows, the other cells fade to 0.28.
  - A click pins that side's option, and a second click unpins it. A pinned row header gets a soft purple tint with
    a 3px bar on its left. A pinned column header gets a soft red tint with a 3px bar along its bottom.
  - **The default pin** is your pick, else the pair last played from this state, else each side's top option. A new
    Analyze clears your pins, the pair last played and the children, because a new search can order its options
    differently.
- **An option in full** (popup and pinned area):
  - its user rows in board order;
  - a column of the other side's living actives in board (team) order, not field-slot order. Foes it doesn't aim at
    fade to 0.6;
  - its share;
  - the score bar, centred on 0.
- **Target wires:**
  - Every wire leaves the move's right end in its type colour and ends in an arrowhead at the target's chip.
  - Foe wires run to a shared bend, then curve in, so crossed targets make an X. Two wires on one foe: the one from
    the row level with it stays straight, and the others land offset (at most 9px, at least 8px apart).
  - A wire to the partner U-turns off the move's end, runs back through the 18px gap between the user rows, and
    turns into the partner's chip.
  - Each move draws a 6px halo in the colour behind it, then its 2px strokes, so a later wire crosses an earlier one
    with a visible gap.
  - Moves aimed at the user, its side or the field draw no wire, and nothing follows their name. Every wire is solid.
- **The board card:**
  - Each Pokémon shows its sprite, name, type chips, a status badge, its effect chips, and "Ability · Item" in muted
    11px text beside the types. Then `hp/max`, the HP bar, and a 2×2 grid of moves drawn as above. PP shows only once
    a move is used ("15/16").
  - An active card is tinted in its side's soft colour with a side-coloured border. A bench card is at 0.6 opacity,
    and a fainted one at 0.35 in greyscale.
  - Field and effect chips are outlined on the track colour, never filled: a filled chip is a Pokémon. Each side's
    chips sit beside its title, outlined in its colour.
- **The preview window:**
  - A modal up to 1080px wide.
  - A pair that already has a child shows that child's roll, with no request.
  - **Go to:** on the child's own roll, it just goes there. On a new roll of a pair that has a child, it replaces that
    child, whose analysis and children go with it. With no child yet, it adds one. The new state doesn't replay the
    roll you just watched.
  - Esc or × closes it and changes nothing.
- **Buttons are disabled while a request runs.** Only the latest error shows.
- **New look needs mock-ups first (§8).** Every look above was picked from static mock-ups on toy data. Rebuild it as
  written. A change to the look goes through two or three mock-ups and the owner's pick.

## Non-goals

- **Covered by other specs:**
  - The Field animation, the step contract, the Path, and weather and terrain on the Field (003).
  - The set editor, `POST /api/edit`, Random team and the usage data (004).
  - Saved games, tournament runs, `--turn`, `--run`, `/api/game`, "In the game" and Play the game (010).
- **Remembering states across a reload.** The animation speed (003) is the only thing the page saves.
- **A headless-browser test.** There's none in the sandbox. The owner checks the look by eye against the case.
- **The scout, the card solver and the live page.**

## Measures

| Measure | Expect about |
|---|---|
| Analyze iterations at 3 s, explorer-tour State 0 | 2,700 with the Python search (2,724 here); 80,000–125,000 with Rust (009), depending on machine load |
| Analyze reply for the built-in 4v4 | under half of today's 17,654 bytes, once `opp_options` (6,647 B) and options past 6 (3,142 B) go |
| The start node for the built-in 4v4 | about 18.7 KB, 12.5 KB of it the engine snapshot |
| `/api/step` for the tour's turn 1 | about 2 ms and 27 KB (4 steps, each with a board) |
| The page | today 1,870 lines in one file (CSS lines 7–441). Record each module's size |
| explorer-tour State 0 shares at 3 s (Rust) | rows 25%, 25%, 23%, 15%, 13%, 0.1%; Player 2's top column 99%. Record what yours gives; with dummies the mix is close to arbitrary |
| `tests/test_explore.py` | 39 tests today. Record the count after the added checks |

## Open questions

- **How the page moves between states before spec 003 lands.** 003 owns the Path. Default: a plain row of
  state-name buttons, which 003 replaces.
- **How the module files are served.** Default: `GET /static/<file>` from a fixed list of the page's files, with the
  same no-store rule.
- **How a 002 build shows a turn before 003.** Default: the preview and the state show the turn's `log` lines as
  plain text. Line 5's numbers can be read there.
- **The default teams.** They are kept as above, because tests play random games on them. Default: unchanged.
