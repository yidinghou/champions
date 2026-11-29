# 009 Rust search behind the explorer's Analyze

Depends on 008. It ports the search the explorer and the tournament wait on, and puts it behind Analyze. Spec 010
builds the tournament and saved games on it.

## Why

**The search, not the engine, is what everything waits on.** Analyze at the explorer's default 3 s runs only about
560 to 3,000 Python iterations, measured at State 0 of the default teams and of five seeded cases. A tournament
searched in Python at 5 s per turn took about 79 s per game.

**The Rust engine (008) makes playouts cheap, but the tree search still runs in Python.** To get the speed, the
search must move to Rust too. It must match Python exactly, or the explorer's numbers stop being the reference
search's numbers.

**The explorer's positions exist only as Python snapshots.** The page holds every state as an engine snapshot (002),
including edited sets and the RNG mid-game. To search them, Rust must take up a snapshot exactly, RNG state included.

The original port matched Python on 132 positions, with identical root tables, counts, mixes, values and tree
statistics. It ran about 62× the iterations per second on one thread and about 300× on ten. The audit found two
problems:
- the server kept a lock around every Rust search, though the searches are separate processes and no longer share
  any engine global;
- the explorer tests that call Analyze silently needed a pre-built binary (see 008).

## Behaviour

- **Studying a position,** I press Analyze and get the same reply as spec 002, with about 60–70× the iterations in
  the same seconds. So the grid's shares settle, and fewer cells read "untried".
- **Starting `champions explore`,** the binary is built, or found up to date, before the page opens. If it can't
  be, the command stops with one message saying what's missing. It doesn't open a page whose Analyze can only fail.
- **Analyzing a position Rust can't search** (content it doesn't model), the page shows the error naming the thing
  (400, never 500), and the page stays usable.
- **Two Analyze requests at once** (two tabs, or Analyze while a turn is stepping) run side by side. Neither queues
  behind the other.
- **As a developer,** I still have the Python search. It is the reference: parity compares the two at fixed
  iteration counts, and its tests keep running without Rust.

## Acceptance

**Cases.** No new case. Walk again, with Analyze now on Rust, every seeded case of the earlier specs:

| Case | From | Command |
|---|---|---|
| explorer-tour | 002–004 | `python3 -m champions explore --case explorer-tour` |
| weather-terrain | 003 | `python3 -m champions explore --case weather-terrain` |
| blocked-moves | 005 | `python3 -m champions explore --case blocked-moves` |
| charge-moves | 006 | `python3 -m champions explore --case charge-moves` |
| charge-moves-rain | 006 | `python3 -m champions explore --case charge-moves-rain` |
| charge-moves-sun | 006 | `python3 -m champions explore --case charge-moves-sun` |
| fakeout-second-turn | 007 | `python3 -m champions explore --case fakeout-second-turn` |

Walk each case as its own spec finally writes it. explorer-tour has 12 lines: 1–7 from 002, 8–9 from 003 and 10–12
from 004. weather-terrain is the version 003 settles on: 003 flags that some of today's lines can't be reached
through the Matrix and leaves the rewrite to its builder.

Check two things in each:
1. **Every look-for line still holds as written.** The lines name options, damage ranges and engine text, which
   don't depend on how many iterations a search runs. A line that quotes a share or a value from a timed search is
   a gap in that case: write it under Gaps in the build file, don't loosen it.
2. **Analyze answers with far more iterations.** After the first Analyze at State 0, at the default 3 s, the Matrix
   header's "N iterations" reads about 60–70× what the Python search gets at the same state. That is tens of thousands
   to about 180,000, where Python got about 560–3,000. Record each case's number, with the Python number at the same
   state, under Measures in the build file.

**Automated** (in the gate whenever `cargo` exists):

1. **MCTS parity** (`rust/compare.py mcts-parity`).
   - **The positions:** meta and random-team games (008's mix) after 0 to 6 random-policy turns.
   - **The settings, varied per position:**
     - random or greedy playouts, two to one;
     - the search's default root filter, or the tournament's (spec 010);
     - 1 or 3 workers, two to one;
     - exploration 0.2;
     - a fixed iteration count (150).
   - **Each position goes to Rust twice:** once as teams, seed and turns replayed in Rust, and once as a snapshot.
   - **Compared exactly:** rows, columns, iterations, nodes, maximum depth, playouts, counts, matrix, both mixes and
     the value.
   - **Gate size:** 20 positions. Expect **0 mismatches**.
   - **On demand:** 60 positions take about 55 s of Python. The original port ran 132.
2. **Restore parity** (`rust/compare.py restore-parity`). Games are cut after 1 to 12 random-policy turns, the
   snapshot there goes to Rust, and both engines play on for up to 30 more turns. Event logs and digests are compared
   as in 008; the first digest checks the restored state itself. Gate size: 50 meta and 150 random games, of which
   about 170 are still running at the cut. Expect **0 mismatches** in about 2 s.
3. **The search bridge.**
   - For a handful of positions, the Rust bridge and the Python search are called with the same arguments at a fixed
     iteration count. Their results are equal field for field: labels, matrix, mixes, value, actions and statistics
     other than seconds.
   - A battle with no choices gives Python's trivial result.
4. **Analyze over HTTP.**
   - The explorer tests that call `/api/analyze` run against the binary the gate just built, and skip with a reason
     when there is none.
   - A snapshot carrying a volatile Rust doesn't know gets a 400 whose error names it ("volatile not modeled:
     \<name\>").
   - Two concurrent Analyze requests both answer, and each takes about its own budget, not the sum of both.

## Contracts

- **`champions-rs mcts`**, and `run`'s `state` input: the fields are in spec 008's command table.
- **The snapshot Rust reads** is the Python engine's snapshot, which the explorer's page already holds (002). By role:
  - `format`, `turn` and `winner`;
  - `arena`: weather, terrain, their turns left, Trick Room, and who has moved this turn;
  - `seed`, which is ignored;
  - `rng_state`: Python's `getstate()`, that is the version, 624 state words plus the position, and `gauss_next`,
    which is ignored;
  - `log`, which is ignored. The bridge leaves it out;
  - `sides`, each holding `active`, `conditions`, `mega_used` and `team`. Each team member holds:
    - species, types, ability, item and moves;
    - stats, hp and max_hp;
    - side and idx;
    - stages, status, status_turns and volatiles;
    - last_move, turns_out, pp, mega, nature and sp.

  A name Rust doesn't know (a species, ability, item, move, status, volatile, side condition, weather or terrain)
  gives an error naming it.
- **The Rust search bridge** is the one Python entry point to the Rust search, and the explorer and the tournament
  share it.
  - **It is a drop-in for the Python search.** It takes the same arguments: budget, iterations, policy, seed, root,
    workers and explore. It returns the same result: value, row and column labels, matrix, both mixes, row and column
    actions, and statistics (iterations, nodes, maximum depth, seconds, playouts, minimum and maximum per cell,
    counts). Its description reads "MCTS, N iterations (P playouts)", where P is the playout policy.
  - **Its errors:** an error line from the binary becomes the engine's Unsupported error, carrying the binary's text.
    A crashed binary becomes an error quoting the end of its standard error output.
- **`POST /api/analyze`:** request and reply are unchanged from spec 002. The search behind it is the Rust bridge, run
  with:
  - the page's budget;
  - the server's `--workers`;
  - the seed and root filter that 002 fixes.

  Spec 010 adds the rerun of a saved turn's search.
- **`champions explore` at startup** runs spec 008's build step. If that fails, it exits with the build step's
  message and doesn't open a page.
- **What parity covers.** These are the search rules Python defines and Rust mirrors, listed so a reader knows what
  "exact" includes:
  - regret matching with exploration 0.2;
  - nodes shared by HP rounded up to tenths of max HP;
  - a playout when a shared node's options don't fit the exact position;
  - playouts capped at 60 turns;
  - the root prior's ranking: an average roll of 92, a status score of 0.10, a priority bonus of 0.10, and ties kept
    in candidate order;
  - worker *k* seeded from the search seed by Python's worker-seed rule, each worker running its share of the
    iterations, rounded up, with the root statistics summed in worker order;
  - Python 3.12's compensated float sum, wherever Python sums floats.

## Constraints

- **Exact parity at fixed iteration counts (§2).** A search with a time budget runs a timing-dependent number of
  iterations, so it can't be compared. Parity always fixes the count.
- **Results independent of threads.** Workers are threads in Rust and processes or inline calls in Python. Each
  worker grows its own tree from its own seed, so results don't depend on thread scheduling.
- **No lock around searches.** The server stays stateless (§8). Each search is its own process. If any lock is left
  (for example around spec 003's turn recorder), it doesn't cover searches, and its comment says what it guards.
- **The Python search stays the reference.** Parity runs it with workers called inline, because the sandbox refuses
  multiprocessing's semaphores. Its own unit tests don't need Rust.
- **Errors, not crashes (§7).** An unknown policy or a bad root key in a search request is an error line, not a panic.
- **No external crates (§6).**

## Non-goals

- Moving the live page, `champions recommend`, the two-turn search or the rollout solver to Rust. That is the
  roadmap's "one solver".
- Changing the search: its algorithm, its defaults, or the root filter Analyze uses.
- Comparing searches run with a time budget.
- Falling back to the Python search when there is no binary. See the open questions.
- The tournament and rerunning saved searches. That is spec 010.

## Measures

| Measure | How | Expect about |
|---|---|---|
| Iterations per second, 1 thread | `rust/compare.py mcts-bench` (6 positions × 1,000 iterations, random playouts) | Python 160/s, Rust 10,300/s: **62×** (the original; 64× when this spec was written) |
| Iterations per second, 10 threads | the same, 20× the iterations | Rust 54,000/s: **300×** Python's single process |
| Iterations per Analyze at 3 s | State 0, `budget` 3, seed 1, both searches | **60–70×**. Python 564 / 1,027 / 1,244 / 746 / 2,952 / 2,240 vs Rust 39,588 / 65,907 / 82,754 / 50,884 / 177,573 / 147,431, for the default teams, charge-moves, weather-terrain, fakeout-second-turn, and the draft explorer-tour and blocked-moves cases. Record this for every case in the table above. |
| Gate MCTS parity | 20 positions at 150 iterations | 0 mismatches, about 15–20 s, mostly the Python side |

## Open questions

- **No binary and no `cargo`.** Should the explorer fall back to the Python search, with a visible tag? Default: no.
  It stops at startup with the build step's message, because a silent switch would show slower, different numbers.
- **Analyze's workers.** Default: 1, set by the explorer's `--workers` flag as now.
- **Building at startup.** Should the explorer build on every start? Default: yes. The build is incremental and takes
  well under a second when nothing changed.
