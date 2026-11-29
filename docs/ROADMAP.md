# Roadmap

What this project is, what was built from 24 to 29 November 2026, how the code is organized, and what comes next.
This page has no code; each milestone links to its spec, which has the detail.

## What this is

A battle engine and solver for **Pokémon Champions doubles** (VGC), built to become a reinforcement-learning
environment. The engine plays a turn exactly as the game does, with every random draw seeded. The solver chooses
a mixed strategy for both players at once, since both pick their moves at the same time. The browser tools exist so
a person can *see* the engine and the solver doing the right thing without reading code.

## Where it started (`feature/mcts`)

- **A Python battle engine.**
  - Each move runs as fixed stages: can it move, who does it target, Protect, immunity, the hit, after-effects.
  - Handlers driven by the data cover abilities, items, status, weather, terrain, screens and Mega Evolution.
  - The turn is about 0.4 ms in Python, around 250 random games per second per core.
- **A mechanic catalogue.** Every modelled mechanic has scripted cases and a coverage report.
- **Three solvers.**
  - An exact zero-sum matrix solver.
  - A two-turn depth-limited search, used by the live page.
  - Simultaneous-move **MCTS**. Its root shortlist keeps each Pokémon's top two attacks plus Protect and every
    switch.
- **A live page** to track a real game and get advice.
- **A replay viewer** for finished games.
- **Usage data** from four public sources, and an opponent-set prior built from it.
- **The bottleneck:** playing many games was slow. MCTS took 5 s per turn, about 79 s a game.

## What was built

### 1. The solver knows which moves are blocked ([spec 005](../specs/005-blocked-moves.md))

**Problem.** The solver's quick damage estimate checked only the type chart. It rated Earthquake into a Levitate
Pokémon at about 74% of its HP, and a Thunderbolt that the partner's Lightning Rod would pull away as a KO. MCTS
keeps only the top two attacks per Pokémon, so a blocked move pushed a real option out.

**Fix.**
- The engine now answers "is this blocked, and by what?" and "who is really hit?" as pure decisions.
- Its own move stages use them, and so do the solver's estimate, its position score and the live page's calc.

**Results.**
- **No disagreements:** about 5,000 single turns where the estimate and the engine agree, 0 disagreements.
- **Speed cost:** the shortlist costs 28% more, and MCTS runs about 8% fewer iterations per second.
- **The shortlist is needed:** a spike without it lost 5–15 to the version with it.

### 2. Two mechanics, ruled the way Showdown rules them ([006](../specs/006-charge-moves.md), [007](../specs/007-fake-out-rule.md))

**Charge moves** (Electro Shot, Meteor Beam, Solar Beam, Solar Blade, Sky Attack):
- **The charge turn** boosts Sp. Atk where the move does.
- **The release** comes the next turn, as the slot's only legal choice.
- **Weather:** rain skips Electro Shot's charge, sun skips the solar moves' charge, and Solar Beam and Solar Blade
  hit at half power in rain, sand or snow.
- **Rulings:** fourteen of Showdown's rulings are recorded as one decision.
- **Fuzz:** 150 games (1,194 charge turns) keep their invariants.

**Fake Out after the first turn.** The engine rightly fails a Fake Out once its user has been out a turn, but the
solver kept offering it.
- **Before the fix:** about 92% of MCTS's mix went to the failing move.
- **After the fix:** the solver applies the engine's own rule, and about 90% goes to the right attack.

### 3. The explorer: study a position by hand ([002](../specs/002-explorer-core.md), [003](../specs/003-how-we-got-here.md), [004](../specs/004-set-editor.md))

One command opens a page on any position:
- **Matrix.** Analyze runs the search and shows each pairing's expected score on a red-to-green grid. Each row or
  column is sized by its share of the mix.
- **Preview.** Click a cell to watch one roll of that pairing, re-roll the luck, or go to that roll as the next
  state.
- **Path.** States form a tree, so you can branch. The Path shows each state's score and the swing between them.
- **Field animation.** It replays how each state was reached, with weather and terrain drawn on the field.
- **Set editor.** Change any Pokémon's set, or draw common sets and whole teams from usage data.

**Seeded cases** open a prepared position and print what to look for, line by line. This is how every mechanic is
now checked by eye.

### 4. Tournaments and saved games ([010](../specs/010-tournaments-saved-games.md))

- **Tournaments.** A resumable round-robin between real top-tournament teams writes every game to disk, and the
  explorer opens a run as a Games list: standings, head to head, filters.
- **Saved games.** Any saved game opens as a line of states played with its own luck. Each turn's search is rerun
  and marked "matches the game", or flagged if the engine has drifted.
- The old replay viewer is retired.

### 5. Speed: a Rust engine and search ([008](../specs/008-rust-engine.md), [009](../specs/009-rust-search.md))

- **Draw-for-draw parity.** The engine and the search were ported to Rust with no external libraries, and Rust
  matches Python exactly. The same seed gives the same events, the same random draws, and the same search result at
  a fixed iteration count.

| | Python | Rust |
|---|---|---|
| One turn, single core | 1× | about 49× |
| Search iterations per second | 1× | about 62× (1 thread), about 300× (10 threads) |
| A tournament game | about 79 s (313 games) | about 2 s (2,378 games, 0 replay mismatches) |

- **Rust behind the tools.** The explorer's Analyze and the tournament now run in Rust. Python stays as the
  reference implementation that parity is checked against.

## What each tool does today

| Tool | What you can do |
|---|---|
| **Explorer** | Open a position, a seeded case, a saved game or a tournament run. Analyze, read the matrix, preview and play pairings, branch, edit sets, watch turns animate. |
| **Live** | Track a real game as it happens; see the damage calc, including blocked moves, and the two-turn search's advice. |
| **Tournament** | Run a resumable round-robin between meta teams in Rust; get standings and every game on disk. |
| **Catalogue** | See which mechanics are modelled and run their scripted cases. |
| **Recommend** | Get a play against a partly known opponent from the command line. |
| **Sources and belief** | Pull usage stats from public sources; ask what an opponent's set probably is. |

## How the code is organized

The target layout, after the clean-ups the specs ask for:

```
champions/
  data/          game tables: species, moves, abilities, items, type chart
  sources/       usage-stat scrapers and their snapshots
  belief/        the opponent-set prior from usage, narrowed by what's been seen
  calc/          damage calculator: stats, types, field, ability and item modifiers
  engine/        the reference battle engine
    state, rng     battle state; one seeded RNG every draw goes through
    pipeline/      one move as fixed stages, can-move through after-effects
    decisions      pure answers shared by the stages and the solver:
                   blocked and by what, absorbed, redirected, who is really hit, will it fail
    handlers/      effects keyed by move, ability and item data
    recorder       a turn as animation steps for the explorer
    replay         save, snapshot and restore a game
  catalogue/     every modelled mechanic, with scripted cases and coverage
  solver/
    actions        each side's options, minus moves sure to fail
    prior          the root shortlist, ranked by the engine-backed estimate
    mcts           simultaneous-move MCTS, the Python reference
    rust bridge    the same search run in the Rust binary
    matrix         exact zero-sum matrix solver
    search         two-turn search behind Live and Recommend (to retire)
  live/          the live-game page
  explore/       the explorer: a stateless server, and a page in modules
                 (board, matrix, preview, field, path, editor, games)
rust/            the engine and search again, matching Python draw for draw
                 engine, pipeline, calc, rng, mcts, prior, playout policies, restore;
                 data generated from the Python tables at build time
scripts/         gate (tests plus parity), tournament runner, solver comparisons
teams/meta/      top tournament teams, as data
cases/           seeded cases the explorer opens; the acceptance tests a person walks
specs/           what each feature does and why
docs/            the decision log, the engine guide, this roadmap
```

How the pieces connect:

```
 usage data ──► opponent-set prior ──► sets and teams
                                            │
     Python engine (reference)  ◄══ same seed, same draws ══►  Rust engine (fast)
                                            │
                MCTS solver: runs in Rust, checked against the Python reference
                                            │
          ┌────────────────┬────────────────┴───┬────────────────────┐
       explorer          live              tournament           catalogue
  study a position    a real game        self-play runs       mechanic cases
```

## How work is done now

- **Specs first.** Each feature starts as a spec: why, behaviour, acceptance, contracts, constraints, non-goals and
  measures. It is planned and built from there.
- **Acceptance you can watch.** Every behaviour change comes with a seeded case: a prepared position plus numbered
  lines saying what to click and the exact text or damage to expect. The builder checks each line by script before
  hand-off, then a person walks it in the explorer.
- **One copy of every rule.** The engine is the only place a rule lives. Everything else asks it.
- **Exact parity.** Rust is never "close enough". A difference from Python is a bug.

## What's next

**Now: make the rebuild solid.**
- The test gate builds Rust and runs parity, and tests that need the binary skip cleanly without it.
- Unsupported content (a new move, ability or item) gives a clear error instead of crashing Rust.
- Generated data stays out of version control, and shared constants (how a tournament seeds each search, how many
  options a saved search keeps) are defined once.

**Next: one solver, one app.**
- **One solver.** Move the live page and Recommend onto the Rust MCTS, and retire the two-turn search.
- **One app.** Converge Live and the explorer, starting with opening a live board in the explorer without typing it
  in again.
- **Switches.** The shortlist should anticipate them; it scores attacks against the current board only, so an
  attack that's good only against a Pokémon switching in gets cut.
- **Stability.** Re-measure the search's stability at equal wall-clock time. At 5 s in Python, re-seeding changed
  the top option on half of 8 test positions.

**Later: the reinforcement-learning track.**
- **Engine coverage, ranked by usage.** Dig, Fly and the other semi-invulnerable moves; Mold Breaker against
  Lightning Rod.
- **A learned value function.** It would replace the hand-written position score, trained by self-play with
  matrix-game backups. At about 2 s a game, thousands of games a run are now affordable.
- **Hidden information.** Choose a strategy that holds up across the opponent's likely sets (from the usage prior),
  then team preview and choosing which four to bring.
