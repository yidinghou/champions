# 010 Tournaments and saved games in the explorer

Depends on 009. Spec 010:
- plays a round-robin between real top-tournament teams in Rust;
- saves every game;
- makes the explorer the one place to open a saved game or a whole run.

This is where the owner watches Rust play the same game as Python.

## Why

The project needs two questions answered:
- Does the search play well against real teams?
- Does the Rust engine and search (008, 009) play the same game as the Python reference?

A resumable round-robin that saves every game answers the first. Opening those games in the explorer answers the
second, by eye:
- the Python engine plays every saved turn to the saved result;
- each turn's own search, run again, gives the saved numbers.

The evidence from the original build:
- **Speed.** The Python-searched loop at 5 s per turn took about 79 s per game: 313 games (5 full rounds), mean 15.7
  turns, 0 replay mismatches. Played in Rust at 0.1 s per turn, a game takes about 2 s: 2,378 games (42 full rounds),
  mean 15.2 turns, 0 replay mismatches, 0 errors. 0.1 s of Rust search is about 2.5× the iterations the old 5 s
  Python search got.
- **The old viewers each did half the job.** The old replay page (`champions sim view`) could only play a game
  through. The explorer could open a saved game only as one state, with the turns before it folded into the start and
  not animated.
- **The explorer's numbers weren't the players' numbers.** Its Analyze ran a different search from the one the
  players drew from: 3 s instead of 5, another seed, and another root filter.
- **The files keep only each side's top 3 options, as text.** For 32% of the moves actually played (3,128 of 9,852),
  the file can't say how likely the move was. And 286 times, two of the top 3 read the same (for example, a move with
  and without Mega Evolving). Running the game's own search again fixes both, because the seed and iteration count
  are known.
- **The audit found:**
  - how many options a saved search keeps (`TOP`, 3), its 3-decimal rounding, the tournament's root filter (`ROOT`)
    and the per-turn search seeding rule were each copied in 3–4 places;
  - `scripts/meta_teams.py` needs `sources/cache`, which is gitignored, so the meta teams can't be regenerated in a
    fresh clone, and the script still edits `sys.path`.

## Behaviour

**Running a tournament**
- I start a round-robin with one command. Each round plays every pair of teams twice, sides swapped, with N games at
  once. Each game is saved as it finishes, and `standings.md` is kept up to date.
- I stop it with Ctrl-C and start it again with the same folder. It skips the saved games and replays only those that
  were in flight.
- A game that fails is written to `errors/` with its message, and the run goes on. The next run retries it.
- `report` rewrites and prints the standings.

**A saved game in the explorer**
- **Opening.** `--case FILE` opens a saved game, or any replay, as State 0 … State T on the Path. Each turn is played
  with the game's own luck, so its Field animation shows what really happened. `--turn N` opens at State N with the
  whole line still on the Path.
- **The header** shows who played which side and the result, a Play the game button, and, when I'm off the game, a
  Back to the game button.
- **Before any search,** each game state's tile on the Path already shows the saved score for Player 1.
- **The "In the game" card** says what the file knows about the turn, with no search: the score the players' search
  gave, and what each side played with its share of the mix.
- **The first Analyze** at a game state runs **the game's own search again, exactly**: the same seed, iteration count
  and root filter, with 1 worker. Its header says "matches the game" when it gives the saved top options, shares and
  score, and "differs from the game" when it doesn't. "Analyze again" runs a fresh search for the seconds I set.
- **The pair that was played is always in the grid,** outlined, even when it's outside the leading 6 or would fold
  away. Clicking it shows the game's own roll: the next game state.
- **Watching.** Play the game plays each turn on the Field, then moves on by itself, until the end or until I pause.
  Shift+← and Shift+→ go to the previous and next state on the Path.
- **Branching.** From any game state I can play other pairs, or re-roll the played one. My states run on a branch row
  below; the game's states stay on the top row, and Back to the game returns me.
- **Drift.** If today's engine plays the file differently, a red warning at the top says how, and the line stops
  there. The same warning prints in the terminal. Nothing is shown as if it matched.

**A whole run in the explorer**
- **The Games list.** `--run DIR` opens a Games list: standings, head to head, then every game with filters and a
  sparkline of Player 1's score. Clicking a game opens it in the same page, with no restart. "All games of …" goes
  back.

**Retired**
- `champions sim view` and its page are gone. `champions sim replay` stays, and its help points at
  `champions explore --case FILE`.

## Acceptance

### The owner's walk-through

This is the proof the owner chose that Rust plays the same game as Python. It was walked when this spec was written,
through the server's own functions. The numbers below are from that run. Winners, lengths, iteration counts and
shares depend on how many iterations 0.1 s buys on the machine, so yours may differ. Everything else is exact.

1. **Play the run.**
   - Run `python3 scripts/tournament.py run runs/spec010-check --teams 'teams/meta/0[17]-*.json' --rounds 1
     --workers 2`.
   - The terminal prints "0 games already saved; 2 workers, 2 teams, MCTS 0.1 s per turn".
   - Then one line per game, in either order, for example
     "r001-01-lexiconvgc-vs-07-daredevilzz26: 07-daredevilzz26 in 11 turns (2s)" and
     "r001-07-daredevilzz26-vs-01-lexiconvgc: 07-daredevilzz26 in 8 turns (1s)". Neither line ends in
     "REPLAY MISMATCH".
   - Then "done: 2 games -> runs/spec010-check/standings.md".
2. **Check the folder.**
   - `runs/spec010-check` holds:
     - `games/` and `results/`, each with the two game ids above;
     - `claims/<start time>/`, with the same two names;
     - `standings.md`.
   - `errors/` is empty.
   - `standings.md` begins "# Tournament: 2 games, 1 full rounds". Its Checks end with "Replays that don't play back
     the same: 0." and "Games that raised an error and have no saved game yet: 0 (OUT/errors/)."
3. **Resume.** The same command again prints "2 games already saved", plays nothing, and ends
   "done: 2 games -> runs/spec010-check/standings.md".
4. **The Games list.** `python3 -m champions explore --run runs/spec010-check` opens on the Games list. Check:
   - the header reads "spec010-check" and "2 games · MCTS against MCTS";
   - **Standings** lists both teams with Score, W-L-D, Games, and "Brings (leads first)" as four sprites. 01 brings
     charizard, grimmsnarl, archaludon and basculegion-male; 07 brings tyranitar, milotic, staraptor and gholdengo;
   - **Head to head** is 2 × 2, with the diagonal empty;
   - **Games** reads "2 shown · click a game to open it", with columns Round, Player 1, Player 2, Winner, Turns and
     "Score for Player 1, turn by turn";
   - the filters ("any team", "any result", "any length") each narrow the list, and the count follows;
   - clicking a team's name filters to its games.
5. **Open a game.** Click the row for r001-01-lexiconvgc-vs-07-daredevilzz26. Check:
   - the header reads "Round 1 · 01-lexiconvgc (Player 1) vs 07-daredevilzz26 (Player 2) · Player 2 won in 11 turns";
   - there is no red warning;
   - the Path's top row runs State 0 to State 11, every tile already holding a score;
   - the top bar offers "All games of spec010-check".
6. **State 0, before any search.** Check:
   - "In the game" reads "The search the players drew from scored this state -0.59 for Player 1.";
   - then "Player 1 played Charizard ⇄ Archaludon + Grimmsnarl Fake Out → Milotic · 23% of its mix";
   - then "Player 2 played Tyranitar ⇄ Staraptor + Milotic Blizzard → both foes · 20% of its mix";
   - the Analyze bar reads: This first Analyze runs the game's own search again (1,093 tries, with its seed).
     "Analyze again" then runs a fresh one for the seconds set here.
7. **The first Analyze.** Press Analyze. Check:
   - the busy text is "Running the game's own search again…";
   - the Matrix header shows the value -0.59, then "1,093 iterations", then "the game's own search · matches the
     game";
   - the played cell is outlined.
8. **Every turn matches.** Go to each later state (click its tile, or Shift+→) and press Analyze. States 0 to 10
   all read **"matches the game"**: 11 of 11 in the original. State 11 is the end: its Result card reads "Player 2
   won." and it has no Analyze.
9. **The other game.** Open r001-07-daredevilzz26-vs-01-lexiconvgc from "All games of spec010-check". Its header
   reads "… · Player 1 won in 8 turns", and States 0–7 all read "matches the game" (8 of 8).
10. **Play the game.** From State 0, press "▶ Play the game". Each turn animates, then the page moves to the next
    state by itself. The button reads "❚❚ Pause" while playing, and play stops at the last state. Pressing it at the
    last state starts again from State 0.
11. **Branch.** At State 2, click any cell other than the outlined one, then "Go to State 3 →".
    - A tile appears on a "Branch" row below the game's top row, and the bar says "(your branch)".
    - "Back to the game at State 2" returns to the game, with the game's line still ahead.
    - At State 2, "Analyze again" runs a fresh search for the seconds set, with no "matches" badge.
12. **The committed fixture.** Run `python3 -m champions explore --case tests/fixtures/tournament_game.json`.
    - The terminal prints the game's title and its look-for line, and no "warning:" line.
    - On the page, every state before the last reads "matches the game". The original fixture's 5 of 5 did, in
      0.7 s of searching in all.
13. **Open partway.** The same command with `--turn 3` opens at State 3, with States 0 to the end on the Path.
14. **The old viewer is gone.** `champions sim view` is no longer a command, and `champions sim replay FILE` still
    prints the game.

**What this proves:**
- **Steps 5–9 put Python against Rust.** The line of states is built by the Python engine. So a Rust-played game that
  reaches its saved winner and length with no warning means the Python engine agrees with Rust on every turn.
- **"Matches the game"** means the Rust search, started from the Python engine's state, reproduces the search that
  chose the moves.
- **Tournament parity in the gate** (below) closes the loop: the Python search gives the same numbers.

### Drift, by hand or by test

Work on a copy of the fixture:
- **A refused turn.** Change turn 2's first choice to a move that Pokémon doesn't have. The red warning reads "Today's
  engine refuses turn 2 of the saved game (\<the engine's message\>), so the game stops at State 1.", and the Path
  ends at State 1.
- **A different result.** Change the saved winner to the other team. The warning reads "With today's engine this game
  ends differently: \<team\> won in T turns, not \<other team\> won in T turns as saved."
- **Extra turns.** Append a turn after the end. The warning reads "With today's engine the game is over after turn T,
  but the file has N turns."
- **A different search.** Rerun a turn's search with another iteration count. It reads "the game's own search ·
  differs from the game".

### Automated

1. **Saved games**, using the fixture:
   - the line has one state per saved turn and ends with the saved winner, with no warning;
   - each turn starts on the board the last one ended on, and its steps (003) end on its own board;
   - each line entry's `via` names the pair played;
   - **every** turn's search, run again with the played pair, has `matches` true and the played pair in the grid;
   - a search with another iteration count has `matches` false;
   - malformed searches get 400: a non-integer seed, 0 iterations or over 1,000,000, a root count outside 0–12, an
     unknown root key;
   - the three drift warnings above.
2. **A run, over HTTP.**
   - A folder holding the fixture as its one game serves a page whose data lists it, with no start state.
   - `/api/game` with its id returns its start and line.
   - The ids "../../server", "nope" and 3 each get 400.
3. **The played pair.** A search where the played row and column are each side's least likely option (Python search,
   300 iterations, default teams) still puts both in the grid, as a 7th row and a 7th column. With no `played`, the
   reply's `played` is [null, null].
4. **The tournament,** with 2 teams and a short budget. This needs the binary, so it skips with a reason without it:
   - a run stopped after one game, then run again, plays only the rest;
   - two workers never play the same game;
   - a game that raises an error writes `errors/<id>.txt`, and the next run retries it;
   - every saved game has `replay_ok` true;
   - `standings.md` has the sections listed under Contracts.
5. **Tournament parity** (`rust/compare.py tournament-parity`, in the gate when `cargo` exists).
   - **How it works:** Rust tournament games on two meta teams at a short budget. Each turn's search is redone in
     Python: the Python search, the saved iteration count, the shared seeding rule and the tournament root filter.
   - **What must be identical:** the rounded value, both sides' top options, and the drawn pair. The seeds the shared
     rule gives must be the ones the game used.
   - **Gate size:** 1 game at 0.02 s. Expect **0 mismatches**.
   - **On demand:** 2 games, 29 turns and about 32 s of Python search, when this spec was written.
6. **Meta teams.** `scripts/meta_teams.py` without `sources/cache` exits with one line naming the missing cache and
   saying the committed `teams/meta` is what the tournament uses. It never prints a traceback.

## Contracts

### Commands

**`python3 scripts/tournament.py run OUT`**
- **Flags:**
  - `--teams GLOB`: default `teams/meta/*.json`;
  - `--budget S`: seconds of Rust search per turn, default 0.1;
  - `--workers N`: games at once, default 8;
  - `--hours H`: stop starting games after H hours;
  - `--rounds R`: stop after R rounds.

  With neither `--hours` nor `--rounds`, it plays until stopped.
- **First** it runs spec 008's build step.
- **Fewer than 2 team files:** "need at least 2 team files matching '\<GLOB\>'".
- **Workers** are plain subprocesses, started by `run` through an internal `worker` subcommand.

**`python3 scripts/tournament.py report OUT [--teams GLOB]`**
- Rewrites `standings.md` and prints it.

**`python3 -m champions explore [--case NAME|FILE [--turn N]] [--run DIR] …`**
- 002 owns `--case` and the other flags. This spec adds:
  - **Cases with turns:** a case with `turns` opens as a line of states;
  - **`--turn N`:** opens at State N, clamped to the line;
  - **`--run DIR`:** on its own, the page opens on the Games list. With `--case`, it opens on the case, and the list
    is one click away.
- **A run with no saved games:** `--run` stops with "no saved games in DIR/games".
- **The terminal** prints the case's title, its numbered look-for lines, then "warning: \<text\>" when the line
  drifted.

**`champions sim view`**
- Removed, along with its page. `champions sim replay` stays.

### Shared tournament definitions, each defined once

These live in one Python place. The tournament, the explorer and the parity harness all import them. Rust receives
TOP, the root filter and the turn cap with every `tournament` call (008's table), and mirrors the seeding rule.
Tournament parity checks the mirror.

| Definition | Value |
|---|---|
| Game id | `r` + the round as 3 digits + `-` + Player 1's team + `-vs-` + Player 2's team. A team is named by its file's stem, e.g. `r001-01-lexiconvgc-vs-07-daredevilzz26` |
| Schedule | each round, every pair of team names in sorted order, each pair twice: first with the earlier name as Player 1, then swapped |
| Game seed | CRC-32 of the game id. It seeds the battle and one Python `random.Random` stream |
| Seeding rule, per turn | 1. Draw the search's seed: 30 random bits from the stream. 2. Run one search: Rust MCTS, `budget` seconds, random playouts, the tournament root filter, 1 worker, exploration 0.2. 3. Player 1 draws its joint action from the row mix (one `random()`, cumulative pick). 4. Player 2 draws from the column mix the same way. 5. Play both. |
| End | a win, or 40 turns (capped) |
| Tournament root filter (`ROOT`) | moves 2, status 1, switches 2, protect 1: the search's default plus each slot's most-used status move |
| `TOP` | 3 options per side saved |
| Rounding | shares and values saved to 3 decimals |
| A saved search's summary | each side's top TOP options as [label, rounded share], ties in candidate order, plus the rounded value. The rerun's `matches` compares exactly this. |

### The run folder (OUT)

| Path | Holds | Written |
|---|---|---|
| `games/<id>.json` | the saved game (below) | when the game ends, atomically (write, then rename) |
| `results/<id>.json` | that game's `tournament` block alone | the same |
| `errors/<id>.txt` | the error and traceback of a game that failed | on failure. A game with a saved file is no longer counted as failed. |
| `claims/<start time>/<id>` | empty: a worker of this run took this game | before playing, created exclusively. Each run start gets a new folder, so a resumed run ignores a stopped run's claims. |
| `standings.md` | the standings | at start, every 30 s, and at the end |

`standings.md` holds, in order:
- the title "# Tournament: N games, F full rounds";
- a settings line;
- the table # | Team | Score | W-L-D | ± | Moves as run | Bring (leads first), where Score counts a win 1 and a
  draw ½, ± is a 95% interval, and Moves as run counts how many of the brought sets' usual moves the set plays as
  they are;
- "Head to head": the row team's score against the column team, with the games played;
- "Checks":
  - how often Player 1 won;
  - the draws, and how many came at the turn cap;
  - the mean turns and seconds per game;
  - "Replays that don't play back the same: N.";
  - "Games that raised an error and have no saved game yet: N (OUT/errors/).";
- the time it was updated.

### The saved-game file

A saved game is an engine replay, and so a case (002):
- `version` 1, `format` "doubles", `seed`;
- `teams`: the four each side brought, leads first, as team specs;
- `turns`: one list of choice dicts per turn, Player 1's then Player 2's.

It also carries:
- `title`: "Round R: P1 (Player 1) vs P2 (Player 2), Player K (NAME) won in T turns", or "…, a draw in T turns".
- `look_for`: one line. "A tournament game: each turn is a state. At a state, Analyze runs the game's own search
  again and outlines the pair played; 'In the game' says what each side played."
- `tournament`:
  - `id`, `round`, and `p1` and `p2` (team names);
  - `winner`: a team name, or null for a draw or the cap;
  - `turns`, `capped`, `seconds`;
  - `replay_ok`: the Python engine replays the saved turns to the same winner, turn and event count as its own play
    of them, and to the winner and turn Rust reported;
  - `budget`, `root`, `max_turns`.
- `analysis`: one entry per turn:
  - `turn`, counted from 1;
  - `value`: Player 1's view, rounded;
  - `iterations`;
  - `p1` and `p2`: the top TOP as [label, rounded share];
  - `played`: [Player 1's label, Player 2's label].

  Labels are the solver's own text for a joint action.

Any file with `version`, `format`, `seed`, `teams` and `turns` opens with `--case`. Everything else is optional.
Without `tournament` and `analysis`, there is no rerun, no "In the game" and no badge. The header then shows the
title, or "A saved game".

### Team files (`teams/meta/*.json`)

Each file holds:
- `name`;
- `bring`: the four that battle, leads first;
- `team`: six team specs;
- `sets`: per species, `form`, `category`, `usual` (its four most-used moves by usage) and `changes` (how the set
  was adjusted to what the engine simulates);
- `event`, `record`, `players` and `source`.

The tournament reads `name`, `bring`, `team` and `sets[…].usual`. The rest is provenance. The files are committed as
data. The appendix gives their contents, because `origin/feature/mcts` doesn't have them and they can't be rebuilt
without the cache.

### Explorer endpoints (additions to 002)

**`POST /api/analyze`** gains two optional request fields:
- **`search`:** {`seed`, `iterations`, `root`, `top`: {`p1`, `p2`, `value`}}. It reruns that search exactly: Rust,
  that iteration count, 1 worker, that seed and root filter.
  - The reply adds `matches`: true exactly when the rerun's saved summary equals `top`.
  - **Bad searches get 400:** iterations outside 1 to 1,000,000, a root key other than moves, status, switches and
    protect, or a count outside 0 to 12. The message is "a search runs 1 to 1000000 iterations, with root counts 0 to
    12 of moves, status, switches, protect".
- **`played`:** {`row`, `col`}, as choice dicts. The reply adds `played` [i, j]: where that row sits in `options` and
  that column in `table.cols`, or null when the search doesn't have it. When the search has it outside the leading 6,
  it is added as a 7th row or column.

**`POST /api/game {id}`** exists only with `--run`.
- **Reply:** {`start`: the game's first state, as 002's page holds a state; `game`: the game view}.
- **Bad ids:** an id that isn't one of the run's `games/` files gets 400 "no such game in this run". No path is ever
  built from the id.

**The game view** is {`title`, `line`, `warning` (text or null)}. A tournament game adds:
- `tournament`;
- `analysis`;
- `searches`: per turn {`seed` (from the seeding rule), `iterations`, `root`, `top` (the file's summary)}.

**A `line` entry** is 002's `/api/step` reply, built by the same code, with `seed` null, plus
`via` {`row`, `col`, `rowCombo`, `colCombo`}.

**The page's start-up data** adds:
- `game`: the view for `--case`;
- `open`: `--turn`;
- `run`, for `--run`: {`name`, `games`, `bring`}. `games` has one entry per game: `id`, `round`, `p1`, `p2`,
  `winner`, `turns`, `capped` and `values` (Player 1's score per turn). `bring` maps each team to its four species.

### Page text, exact

| Where | Text |
|---|---|
| Matrix header, rerun | "the game's own search · matches the game" (green), or "the game's own search · differs from the game" (red) |
| Matrix header, played pair absent | "the pair played in the game isn't among this search's options" |
| Analyze bar at a game state | This first Analyze runs the game's own search again (N tries, with its seed). "Analyze again" then runs a fresh one for the seconds set here. |
| Busy | "Running the game's own search again…" |
| In the game | "The search the players drew from scored this state V for Player 1.", then per side "Player K played \<pair\> · NN% of its mix". Instead of the share: "not in the saved top 3", or "two options in the saved top 3 read the same, so its share is unclear". A side that had no choice reads "had nothing to choose". |
| Game header | "Round R · P1 (Player 1) vs P2 (Player 2) · Player 1 won in T turns", or "Player 2 won in T turns", or "no winner after T turns"; buttons "▶ Play the game" / "❚❚ Pause" and "Back to the game at State K" |
| Path | game states on the top row; a branch on a row labelled "Branch"; "(your branch)" after the state's name |
| Games list | "\<run\>" and "N games · MCTS against MCTS"; "Standings", "Head to head", "Games"; "N shown · click a game to open it"; Winner "Player 1", "Player 2", "draw" or "none (turn limit)"; nav "All games of \<run\>"; "Back to the open game" |
| Filters | team: "any team" or each team. result: "any result", "Player 1 won", "Player 2 won", "no winner". length: "any length", "up to 10 turns", "11 to 20 turns", "21 to 30 turns", "over 30 turns" |

## Constraints

- **One copy of every rule (§1).** TOP, the rounding, ROOT and the seeding rule are each defined once and imported.
  No reader re-derives them.
- **The engine plays the line.** It is played by the Python engine, using the battle's own RNG, never a fresh roll.
  Its animation comes from spec 003's recorder, and its entries reuse 002's step reply. The tournament's label and
  replay pass uses the engine too.
- **Deterministic (§3).** A saved game replays exactly, and its searches rerun exactly. When they don't, the page
  says so (§3, Drift). A rerun always uses 1 worker, as the game did.
- **Errors, not crashes (§7).**
  - a failed game is recorded against its id;
  - a bad `/api/game` id gets 400;
  - a refused saved turn becomes a warning, not a 500.
- **The interface (§8).**
  - "Player 1" and "Player 2" throughout;
  - one command, one server: the Games list and the games are served by the same `champions explore`;
  - the server stays stateless. `/api/game` reads the file each time, and the page holds every state.
- **Generated files (§9).**
  - `runs/` is ignored;
  - `teams/meta` is committed as data;
  - `scripts/meta_teams.py` is an optional refresh. It doesn't edit `sys.path`, and it fails clearly without its
    cache.
- **The fixture.** `tests/fixtures/tournament_game.json` is one game, copied as written from a run on the meta teams:
  a short one, 12 turns or fewer. `tests/fixtures/README.md` says which run and game it came from, and that it is to
  be re-saved from a new run, never edited, if an engine change makes it drift.
- **The sandbox.** Workers are plain subprocesses, because the sandbox refuses multiprocessing's semaphores.

## Non-goals

- **Saving each turn's full grid.** Runs stay small, and a search is rerun when it's looked at.
- **Rerunning searches ahead of time,** in the background or in a batch. A rerun happens when Analyze is pressed.
- **More filters:** upsets, big swings, or by round.
- **More saved-game views:** a game-wide log, HP-percent toggles, or sticky Missed / Protected labels.
- **A code-version stamp** in game files. The drift check is the guard.
- **A one-file, no-server replay page.**
- **Ratings** (Elo or the like), or teams beyond `teams/meta`.
- **A Python-searched tournament loop.** Tournament parity is the Python reference check.

## Measures

| Measure | How | Expect about |
|---|---|---|
| Seconds per game, Python search at 5 s/turn | the original 2026-11-27 run | 79 s (313 games, 5 rounds, mean 15.7 turns, 0 replay mismatches) |
| Seconds per game, Rust at 0.1 s/turn | `standings.md` of a long run | 2 s (2,378 games, 42 rounds, mean 15.2 turns, 0 replay mismatches, 0 errors) |
| Player 1's win share | the same run | 48% (2,378 games); 52% in the Python run |
| Rerunning one turn's search in the explorer | the walk-through | under 0.2 s per turn: an 11-turn game's 11 reruns took 2.0 s. The Python search took about 3 s per turn. |
| Building a game's line | opening a 20-turn game | about 0.1 s, about 1 MB of states and animation |
| Played options outside the saved top 3 | over a run's games | 32% (3,128 of 9,852 in the 2026-11-27 run) |
| Top-3 label collisions | the same | 286 |

## Open questions

- **A `champions tournament` command** instead of `scripts/tournament.py`. Default: keep the script; it's what the
  owner runs.
- **A fixed-iteration tournament option,** so a whole run reproduces on any machine. Default: no. Searches stay timed,
  and each game still reruns exactly, because its iteration counts are saved.
- **Default workers.** Default: 8.
- **The team files.** If they are supplied alongside the specs, use them as they are. Otherwise write them from the
  appendix, with `form`, `category` and `changes` left out. Nothing reads those fields.

## Appendix: the meta teams, as data

These are the eight files of `teams/meta`, each named by its stem. Ids are the engine's: lower case, no spaces. Their
`source` reads: "Champions Lab winning teams (2026-11-10); sets from usage data (munchstats-doubles: data date
2026-10-06 is 51 days old (over 30)), adjusted by scripts/meta_teams.py". The "/" in two event names stands for a
"|" in the original.

| File | Name | Event | Record | Players | Bring (leads first) |
|---|---|---|---|---|---|
| 01-lexiconvgc | LexiconVGC | The Grand Champions Festival Encore | 17-2 | 4254 | charizard, grimmsnarl, archaludon, basculegion-male |
| 02-joeux9 | JoeUX9 | 4th Annual St. Jude VGC Charity Tournament | 14-2 | 728 | charizard, farigiraf, garchomp, incineroar |
| 03-ayushxd | AyushXD | POKÉMON CHAMPIONS INDIAN LEAGUE S2 | 13-2 | 626 | gengar, archaludon, politoed, incineroar |
| 04-beedrillvgc | Beedrillvgc | Free entry! $250 Global VGC Welcome Tour! | 12-2 | 414 | charizard, sinistcha, incineroar, garchomp |
| 05-shaikhvgc786 | shaikhvgc786 | Maddo's Cup #10 / 100€ for the Winner / Reg M-B | 13-2 | 412 | raichu, farigiraf, garchomp, torkoal |
| 06-gabb | Gabb | Free entry! $250 Global VGC Welcome Tour! P2 | 12-2 | 392 | kingambit, farigiraf, charizard, garchomp |
| 07-daredevilzz26 | Daredevilzz26 | Sitrus-Series/Champions-MB/#67/ $50 for 1st | 11-1 | 280 | tyranitar, milotic, staraptor, gholdengo |
| 08-louie-john-valencia | Louie John Valencia | Khun Champions Cup #2 | 13-1 | 266 | charizard, farigiraf, garchomp, kingambit |

Each team's six specs, in file order. SP is hp/atk/def/spa/spd/spe. "Usual" is `sets[species].usual`.

| File | Species | Ability | Item | Nature | SP | Moves (in order) | Usual moves (by usage) |
|---|---|---|---|---|---|---|---|
| 01 | charizard | blaze | charizarditey | modest | 2/0/0/32/0/32 | flamethrower, protect, weatherball, solarbeam | heatwave, protect, weatherball, solarbeam |
| 01 | grimmsnarl | prankster | lightclay | careful | 32/0/19/0/15/0 | lightscreen, reflect, partingshot, fakeout | lightscreen, reflect, partingshot, spiritbreak |
| 01 | pelipper | drizzle | focussash | modest | 2/0/0/32/0/32 | hurricane, weatherball, tailwind, wideguard | hurricane, weatherball, tailwind, wideguard |
| 01 | archaludon | stalwart | leftovers | modest | 32/0/0/1/29/4 | electroshot, protect, dracometeor, snarl | electroshot, protect, flashcannon, dragonpulse |
| 01 | basculegion-male | adaptability | choicescarf | adamant | 2/32/0/0/0/32 | flipturn, protect, psychicfangs, headsmash | lastrespects, wavecrash, aquajet, protect |
| 01 | venusaur | chlorophyll | lifeorb | modest | 2/0/0/32/0/32 | sludgebomb, protect, sleeppowder, gigadrain | sludgebomb, protect, sleeppowder, earthpower |
| 02 | charizard | blaze | charizarditey | modest | 2/0/0/32/0/32 | flamethrower, protect, weatherball, solarbeam | heatwave, protect, weatherball, solarbeam |
| 02 | farigiraf | sapsipper | sitrusberry | bold | 27/0/20/0/19/0 | trickroom, protect, thunderbolt, raindance | trickroom, helpinghand, psychic, protect |
| 02 | venusaur | chlorophyll | focussash | modest | 2/0/0/32/0/32 | sludgebomb, protect, sleeppowder, gigadrain | sludgebomb, protect, sleeppowder, earthpower |
| 02 | garchomp | sandveil | garchompitez | modest | 2/0/0/32/0/32 | protect, flamethrower, dracometeor, dragontail | protect, powergem, rockslide, dragonclaw |
| 02 | incineroar | intimidate | chopleberry | careful | 32/0/14/0/20/0 | fakeout, partingshot, protect, snarl | fakeout, flareblitz, partingshot, darkestlariat |
| 02 | sylveon | pixilate | fairyfeather | modest | 32/0/2/32/0/0 | weatherball, bodyslam, detect, yawn | hypervoice, hyperbeam, quickattack, detect |
| 03 | gengar | cursedbody | gengarite | modest | 2/0/0/32/0/32 | shadowball, protect, sludgebomb, disable | shadowball, protect, sludgebomb, perishsong |
| 03 | archaludon | stalwart | leftovers | modest | 32/0/0/1/29/4 | electroshot, protect, dracometeor, snarl | electroshot, protect, flashcannon, dragonpulse |
| 03 | politoed | drizzle | sitrusberry | calm | 32/0/2/32/0/0 | protect, weatherball, icebeam, surf | protect, weatherball, icebeam, muddywater |
| 03 | swampert | noability | swampertite | adamant | 2/32/0/0/0/32 | protect, flipturn, earthquake, rockslide | protect, wavecrash, icepunch, earthquake |
| 03 | vivillon | noability | focussash | timid | 2/0/0/32/0/32 | sleeppowder, hurricane, protect, ragepowder | sleeppowder, hurricane, protect, ragepowder |
| 03 | incineroar | intimidate | chopleberry | careful | 32/0/14/0/20/0 | fakeout, partingshot, protect, snarl | fakeout, flareblitz, partingshot, darkestlariat |
| 04 | charizard | blaze | charizarditey | modest | 2/0/0/32/0/32 | flamethrower, protect, weatherball, solarbeam | heatwave, protect, weatherball, solarbeam |
| 04 | venusaur | chlorophyll | focussash | modest | 2/0/0/32/0/32 | sludgebomb, protect, sleeppowder, gigadrain | sludgebomb, protect, sleeppowder, earthpower |
| 04 | sinistcha | noability | sitrusberry | bold | 32/0/14/0/20/0 | gigadrain, ragepowder, trickroom, protect | matchagotcha, ragepowder, trickroom, protect |
| 04 | incineroar | intimidate | chopleberry | careful | 32/0/14/0/20/0 | fakeout, partingshot, protect, snarl | fakeout, flareblitz, partingshot, darkestlariat |
| 04 | floette-eternal | noability | floettite | modest | 2/0/0/32/0/32 | protect, gigadrain, substitute, synthesis | protect, dazzlinggleam, calmmind, moonblast |
| 04 | garchomp | sandveil | garchompitez | modest | 2/0/0/32/0/32 | protect, flamethrower, dracometeor, dragontail | protect, powergem, rockslide, dragonclaw |
| 05 | raichu | lightningrod | raichunitey | timid | 2/0/0/32/0/32 | protect, thunder, fakeout, encore | protect, zapcannon, focusblast, fakeout |
| 05 | farigiraf | sapsipper | sitrusberry | bold | 27/0/20/0/19/0 | trickroom, protect, thunderbolt, raindance | trickroom, helpinghand, psychic, protect |
| 05 | mawile | intimidate | mawilite | brave | 32/32/0/0/2/0 | protect, ironhead, rockslide, brickbreak | playrough, suckerpunch, protect, ironhead |
| 05 | garchomp | sandveil | garchompitez | modest | 2/0/0/32/0/32 | protect, flamethrower, dracometeor, dragontail | protect, powergem, rockslide, dragonclaw |
| 05 | vivillon | noability | focussash | timid | 2/0/0/32/0/32 | sleeppowder, hurricane, protect, ragepowder | sleeppowder, hurricane, protect, ragepowder |
| 05 | torkoal | drought | charcoal | quiet | 32/0/0/32/2/0 | flamethrower, protect, weatherball, solarbeam | eruption, protect, weatherball, earthpower |
| 06 | kingambit | defiant | chopleberry | adamant | 32/32/0/0/2/0 | nightslash, ironhead, protect, brickbreak | kowtowcleave, suckerpunch, ironhead, protect |
| 06 | aerodactyl | unnerve | focussash | jolly | 2/32/0/0/0/32 | rockslide, tailwind, aerialace, wideguard | rockslide, tailwind, dualwingbeat, wideguard |
| 06 | sylveon | pixilate | fairyfeather | modest | 32/0/2/32/0/0 | weatherball, bodyslam, detect, yawn | hypervoice, hyperbeam, quickattack, detect |
| 06 | farigiraf | sapsipper | sitrusberry | bold | 27/0/20/0/19/0 | trickroom, protect, thunderbolt, raindance | trickroom, helpinghand, psychic, protect |
| 06 | charizard | blaze | charizarditey | modest | 2/0/0/32/0/32 | flamethrower, protect, weatherball, solarbeam | heatwave, protect, weatherball, solarbeam |
| 06 | garchomp | sandveil | garchompitez | modest | 2/0/0/32/0/32 | protect, flamethrower, dracometeor, dragontail | protect, powergem, rockslide, dragonclaw |
| 07 | tyranitar | sandstream | tyranitarite | adamant | 2/32/0/0/0/32 | rockslide, protect, earthquake, stoneedge | rockslide, knockoff, protect, lowkick |
| 07 | excadrill | sandrush | focussash | adamant | 2/32/0/0/0/32 | ironhead, protect, rockslide, earthquake | ironhead, protect, rockslide, highhorsepower |
| 07 | milotic | competitive | leftovers | modest | 32/0/32/0/2/0 | protect, hydropump, icebeam, blizzard | protect, scald, icebeam, icywind |
| 07 | sinistcha | noability | sitrusberry | bold | 32/0/14/0/20/0 | gigadrain, ragepowder, trickroom, protect | matchagotcha, ragepowder, trickroom, protect |
| 07 | staraptor | intimidate | staraptite | jolly | 2/32/0/0/0/32 | closecombat, aerialace, protect, tailwind | closecombat, bravebird, protect, roost |
| 07 | gholdengo | goodasgold | lifeorb | modest | 2/0/0/32/0/32 | makeitrain, shadowball, protect, thunderbolt | makeitrain, shadowball, protect, nastyplot |
| 08 | charizard | blaze | charizarditey | modest | 2/0/0/32/0/32 | flamethrower, protect, weatherball, solarbeam | heatwave, protect, weatherball, solarbeam |
| 08 | aerodactyl | unnerve | focussash | jolly | 2/32/0/0/0/32 | rockslide, tailwind, aerialace, wideguard | rockslide, tailwind, dualwingbeat, wideguard |
| 08 | farigiraf | sapsipper | sitrusberry | bold | 27/0/20/0/19/0 | trickroom, protect, thunderbolt, raindance | trickroom, helpinghand, psychic, protect |
| 08 | garchomp | sandveil | garchompitez | modest | 2/0/0/32/0/32 | protect, flamethrower, dracometeor, dragontail | protect, powergem, rockslide, dragonclaw |
| 08 | sylveon | pixilate | fairyfeather | modest | 32/0/2/32/0/0 | weatherball, bodyslam, detect, yawn | hypervoice, hyperbeam, quickattack, detect |
| 08 | kingambit | defiant | chopleberry | adamant | 32/32/0/0/2/0 | nightslash, ironhead, protect, brickbreak | kowtowcleave, suckerpunch, ironhead, protect |

The sets were fitted to what the engine simulated after specs 005–007. If the rebuilt engine refuses one of them,
that is a gap, not a reason to edit the team.
