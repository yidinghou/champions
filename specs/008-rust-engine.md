# 008 Rust engine, matching Python draw for draw

Depends on 006 and 007, so the engine it ports has charge moves and the Fake Out rule. Spec 009 builds the search
on it, and spec 010 builds the tournament on it.

## Why

Simulating games is the bottleneck for search and for reinforcement learning. The Python engine plays a turn in
about 0.44 ms: 400 random-policy games on the meta teams, 6,402 turns, take 2.8 s. A search decision runs thousands
of playouts, and RL needs millions of turns.

A second engine only helps if it is **the same engine**. If the fast engine plays even slightly differently, nothing
it produces can be trusted, and nobody can tell where it went wrong. So Rust must match Python draw for draw, and the
Python engine stays the reference (constitution §2).

The original port did match. It ran 3,300 games with 0 mismatches, including random teams that cover every modelled
move, and it was about 49× faster per turn on one core. An audit of it found these problems, which this spec fixes:
- **Parity was checked by hand.** `rust/compare.py` had six subcommands, but `scripts/gate.sh` never built Rust or
  ran any of them.
- **Tests silently needed a pre-built binary.** The explorer tests call Analyze, so the gate depended on a binary
  that might be stale or missing.
- **A tracked file was rewritten at runtime.** `rust/engine_data.json` was committed, yet every explorer,
  tournament or compare start rewrote it. The binary found it through the source folder recorded at compile time,
  so the binary couldn't be moved.
- **Unsupported content panicked.** Rust aborted on an ability or item missing from its lists, a new effect key,
  volatile or target kind, or more than 256 moves (move ids were one byte). In the explorer that became an HTTP 500.
  In a search or a tournament, it killed the process.
- **The Python version was wrong.** The project allowed Python 3.8+, but parity needs 3.12+, because Rust copies
  3.12's float summation.
- **The state digest was defined twice,** in `main.rs` and in `compare.py`.
- **Two smaller problems:** the release profile carried `debug = 1`, and Rust code singled out moves by display name
  (Solar Beam, Solar Blade, Earthquake).
- **There were no Rust unit tests.** Keep using no external crates.

## Behaviour

- **Running parity,** I get one summary line: how many games and turns, how many events and RNG draws, and
  "0 mismatches". If a game differs, I see:
  - its label, seed, policy seed and format;
  - the first differing event, with the six events before it, or else the first differing state digest.

  I can write the failing games to a file and rerun just those.
- **Running `scripts/gate.sh`** with `cargo` installed builds the Rust crate, runs its unit tests and runs parity, and
  fails on any mismatch. Without `cargo`, it prints one line saying Rust was skipped, and every Rust-backed test
  reports itself as skipped, with the reason.
- **Adding a move or an effect** to the Python tables needs no Rust data step: the next build exports it. If the
  Rust engine doesn't model the new thing yet:
  - only the games that use it fail, each with an error naming it;
  - parity reports that as a mismatch, so the gap can't hide.
- **Benchmarking,** I can time the same random-policy games in both engines and see the speed-up.
- **Cloning fresh,** I find no generated file in git. The binary and its data file can be copied elsewhere together
  and still run.

## Acceptance

**Cases.** None. The Rust engine has no page of its own. Its human acceptance is watched in spec 010: a game played
in Rust is opened in the explorer, where the Python engine plays every turn to the saved result, and every turn's
search, run again, reads "matches the game". The cases of 002–007 are walked again in spec 009, once Analyze runs on
Rust.

**Automated** (in the gate whenever `cargo` exists):

1. **Engine parity.**
   - **How each game is played:** by the uniform random policy (the solver's own random-choice function), from
     (teams, seed, policy seed), up to 60 turns, in both engines. Each game's full event log is compared, including
     every RNG draw with its label and value, along with the state digest after the start and after every turn.
   - **Meta games:** two different meta teams, picked at random.
   - **Random-team games:** teams drawn from everything the engine models:
     - every modelled move;
     - every modelled or inert ability;
     - every modelled item, with about a quarter of the Pokémon holding their own Mega Stone;
     - team sizes 2, 3, 4, 4 or 6 in doubles and 1, 3 or 4 in singles, with about 15% of games singles.
   - **Gate size:** 100 meta and 300 random games. Expect about 400 games, 138,000 events and 34,000 RNG draws in
     about 6 s, with **0 mismatches**.
   - **Engine errors:** any game Python ends with an engine error must end with an error in Rust too.
   - **On demand:** the default size is 200 meta and 800 random games. The original port ran 3,300.
2. **Errors, not crashes.** The binary gets one games file holding a good game, a game that uses a move id it doesn't
   know, and a game with an ability it doesn't know. Expect:
   - three output lines;
   - the good game played normally;
   - each bad game's error naming the thing, in the Python engine's wording ("move not modeled: \<id\>",
     "ability not modeled: \<id\>");
   - exit status 0.

   With the data file removed, the binary exits non-zero with one line naming the missing path and how to rebuild it,
   not a panic trace. A malformed input file gets one line saying so.
3. **Rust unit tests** (`cargo test`), where a failure would be hard to read from parity. At least:
   - the RNG against values taken from Python 3.12 and pinned in the test: the first draws of `random`, `getrandbits`
     and `randint` for several seeds, one of them over 32 bits, and the draws after restoring a saved state;
   - the 3.12 float sum on inputs where plain addition gives a different answer;
   - the digest of one fixed state.
4. **Skips.** With no binary and no `cargo`, the test suite passes. Every Rust-backed test is listed as skipped with a
   reason such as "champions-rs isn't built and cargo isn't installed". No test fails or hangs for lack of Rust.
5. **Python version.** On Python older than 3.12, the gate stops at once with "Python 3.12 or newer is required: Rust
   parity reproduces 3.12's float summation". `pyproject.toml` requires 3.12 or newer.

## Contracts

### The `champions-rs` binary

- **Built** with `cargo build --release` in `rust/`, as `champions-rs`. Its engine data is a generated file **beside
  the binary**. The binary finds that file relative to its own location, never through a path recorded at compile
  time.
- **Called** as `champions-rs COMMAND FILE [flags]`. FILE is a JSON input, and the Python side sends it on standard
  input.
- **Output:** one JSON line per input item on standard output, in input order, and one timing summary line on
  standard error.
  - An item the engine can't play gives a line carrying `error`: text naming the thing. The next item still runs.
  - The exit status is 0 whenever the input and data could be read. It is non-zero, with one line naming the
    problem, only when they can't.

| Command | Arrives in | Each input item | Each output line |
|---|---|---|---|
| `run` | 008 | `teams` (two lists of team specs), `seed`, `policy_seed`, `max_turns` (default 60), `format` (`doubles` or `singles`, default doubles). From 009, `state` (a snapshot, see 009) may replace `teams` and `seed`. | With `--record`: `events` (the event log), `states` (the digest after the start and after each turn), `error` (null or text). Without it: no lines, timing only. |
| `mcts` | 009 | A position, either as `teams`, `seed`, `format` and `turns` (each turn a list of choice dicts, replayed in Rust), or as `state`. Then the search settings: `iterations` (null means use `budget`), `budget` (seconds, default 5), `mcts_seed` (default 0), `policy` (`random` or `greedy`), `root` (`moves`, `status`, `switches`, `protect`; a missing key takes the search's default), `explore` (default 0.2), `workers` (default 1). | `value`; `matrix` (the mean result per cell, where an untried cell holds the root's average); `row_mix`; `col_mix`; `rows` and `cols` (joint actions, each a list of choice dicts); `counts` (iterations per cell); `iterations`, `nodes`, `max_depth`, `playouts`, `seconds`. |
| `tournament` | 010 | `teams`, `seed`, `budget` (seconds per search), `root`, `max_turns`, `top` | `turns`: one entry per turn, holding `value`, `iterations`, `p1` and `p2` (each side's top `top` options as [choice dicts, share], ties in candidate order) and `played` ([Player 1's choices, Player 2's choices]). Then `winner` (0, 1, −1 for a draw, null at the turn cap) and `turn`. |

- **`run` flags:**
  - `--record` prints the lines above;
  - `--repeat N` plays the file N times and records only the first, for benchmarks.
- **`run`'s timing line** gives games, turns, errors, seconds, games per second and milliseconds per turn.
- **`mcts`'s timing line** gives iterations, seconds of search and iterations per second.
- **Shares and values** go out at full precision. Rounding is the reader's job (spec 010).

### Shapes shared with the Python engine

- **Team spec:** `species`, `ability`, `item`, `nature`, `sp` (stat points as "hp/atk/def/spa/spd/spe"), `moves`,
  and an optional absolute `hp`, as the Python engine reads them.
- **Choice dict:** the engine's own action dict. A switch is `side`, `slot` and `switch` (a team index). A move is
  `side`, `slot`, `move` (an id) and `target` ([side, slot] or null), with `mega: true` only when Mega Evolving and
  `pivot_to` only when set. Rust reads and writes exactly these.
- **Event log:** the Python engine's event dicts (turn, kind, data), in order. Every RNG draw is an event of kind
  `rng` with its label and value. Rust writes the same dicts, and they compare equal after a JSON round trip.
- **State digest, defined once.** It lives in the Python engine, beside the snapshot. The parity harness uses that
  definition; it doesn't keep its own copy. Rust writes the same structure. By role, it holds:
  - the turn and the winner;
  - the field: weather and its turns left, terrain and its turns left, and Trick Room's turns left, each null when
    absent;
  - per side: the active slots (a team index or null), the side conditions with a non-zero counter (sorted by name),
    and whether the side has used its Mega Evolution;
  - per Pokémon, in team order:
    - HP, status and status turns;
    - stat stages, in the engine's stat order;
    - item, ability, and types joined by "/";
    - turns out and last move;
    - PP per move, in move order;
    - whether it has Mega Evolved;
    - its volatiles, sorted by name, each value canonicalised (an object becomes name-sorted pairs).

### Shared engine decisions, by role

- **The RNG.** The Rust generator is CPython's `random.Random` (MT19937), draw for draw:
  - seeding from any non-negative integer, including ones over 32 bits;
  - `random()`, `getrandbits(k)` for k up to 32, `randint` by rejection sampling, and `choice`;
  - continuing from `getstate()`'s saved state (used from 009 on).
- **The draw order.** What is drawn, when, and under which label is the Python engine's. Rust draws the same.
- **The engine data export.** It is generated from the Python tables at build time, and holds:
  - per modelled move: name, type, category, base power, accuracy, PP, priority, target kind, flags, multi-hit and
    its effects entry;
  - any per-move rule that Python keys by move, as a field. Today that is half power in Grassy Terrain, and solar
    weakness unless spec 006 already moved it into the charge entry. The point is that Rust names no move in code;
  - per species: name, base species, types, base stats, abilities, and whether it is a Mega;
  - the type chart, the Mega Stones, the modelled and inert abilities, and the modelled and inert items.
- **The build step.** One build step exports the data and then runs `cargo build --release`, which is incremental.
  - **Who runs it:** the gate and the parity harness; from 009, the explorer at startup; from 010, the tournament's
    `run`.
  - **Without `cargo`:** an existing binary is used only if it is no older than `rust/src` and its data could be
    exported beside it. Otherwise the error says what's missing: "champions-rs needs building and cargo isn't
    installed".

### The parity harness

`python3 rust/compare.py` provides:
- **`parity`:** `--meta N`, `--random N`, `--seed S`, `--show K` (how many mismatches to print) and `--dump FILE`
  (write the failing games);
- **`bench`:** `--games N` and `--repeat R`.

Spec 009 adds `restore-parity`, `mcts-parity` and `mcts-bench`. Spec 010 adds `tournament-parity`.

Each check ends with one summary line and exits non-zero on any mismatch. The summary names:
- the games and turns;
- the events and RNG draws;
- the engine errors;
- the mismatch count.

### The gate

`scripts/gate.sh` runs these steps:
1. It checks the Python version.
2. When `cargo` exists:
   - it builds Rust first, so tests never meet a stale binary;
   - it runs `cargo test`;
   - it runs each parity check at its gate size: engine parity here; restore and MCTS parity from 009; tournament
     parity from 010.
3. It runs the Python unit tests.

Without `cargo`, step 2 is one line: "cargo not found: Rust build and parity skipped".

## Constraints

- **Draw-for-draw parity (§2).** A difference is a bug in whichever side broke it, never a tolerance.
- **The Python engine stays the reference.** Rust reads the Python tables through the export and holds no game data
  of its own. Its code may list what it models (its abilities, items and effect kinds), but it singles out no move
  or species by name.
- **No dependencies (§6).** The crate uses the standard library only. The Python side uses the standard library and
  `unittest`. Python 3.12 or newer.
- **Errors, not crashes (§7).** The things Rust doesn't model are checked per game, not at load. So one unknown
  ability fails only the games that use it, and loading data that Rust can't fully use never aborts. Nothing caps
  the number of moves below what the export holds: if a limit is ever reached, the error names it, and ids never
  wrap silently.
- **Generated files stay out of git (§9).** The engine data export is never committed, and `rust/` ignores it and
  `target/`.
- **No debug info in the release profile.**
- **The parity harness asks the engine.** It uses the engine's own digest and the solver's own random policy,
  never copies.

## Non-goals

- **Rust as the reference.** Python defines behaviour; Rust never leads.
- **Linking Rust into Python.** Python talks to the binary as a subprocess with JSON files, with no extension module
  or foreign-function interface.
- **The test RNGs in Rust.** The forced, labelled and enumerating RNGs stay Python-only, and so do the catalogue's
  scripted cases.
- **Gaussian draws.** The engine makes none. `gauss_next` in a saved state is ignored.
- **The search.** That is spec 009.
- **The tournament.** That is spec 010.

## Measures

| Measure | How | Expect about |
|---|---|---|
| Per-turn speed, one core | `rust/compare.py bench` (400 meta games, Rust repeated 20 times) | Python 0.44 ms/turn, Rust 0.009 ms/turn: **49×** |
| Gate engine parity | 100 meta + 300 random games | 400 games, 138,000 events, 34,000 RNG draws, 0 mismatches, about 6 s |
| Largest parity run | on demand | 3,300 games, 0 mismatches (the original port) |
| Rust games per second | the `bench` Rust line | about 7,000 games/s |

## Open questions

- **Where the data file goes.** Default: the same folder as the binary, named `engine_data.json`.
- **How standard input is named.** Default: FILE `-` means standard input, which is portable. `/dev/stdin` works too.
- **Whether to keep `--repeat`.** Default: keep it; `bench` needs it to time Rust over enough turns.
- **Gate sizes.** Default: those above, with the whole Rust step of the gate under about a minute (009 and 010
  included).
- **Digest or snapshot.** Should the digest be replaced by the whole snapshot (spec 009's shape), so Rust also writes
  snapshots? Default: no. Keep the compact digest; the event log already catches every RNG divergence.
