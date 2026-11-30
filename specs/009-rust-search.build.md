# 009 Rust search: build file

## Plan

**Approach.** Teach `champions-rs` to take up a Python snapshot, port the search (the prior's ranking, the move
validation and SM-MCTS), prove both against Python, then put a small Python bridge behind Analyze.

| New or changed | What |
|---|---|
| `rust/src/restore.rs` | a battle from a snapshot, naming anything it doesn't know |
| `rust/src/prior.rs` | the damage estimate, switch scoring and the root filter (`solver/prior.py`) |
| `rust/src/mcts.rs` | the node key, the tree, the playout policies, workers as threads |
| `rust/src/game.rs`, `main.rs` | `validate`; `run`'s `state` input; the `mcts` command |
| `solver/native.py` | the one Python entry point to the Rust search, a drop-in for `solve_mcts` |
| `explore/api.py`, `cli.py` | Analyze on the bridge, without the lock; the build step at startup |
| `rust/compare.py`, the gate | `restore-parity`, `mcts-parity`, `mcts-bench` |

**Risks.** The search is only equal if every draw from its own random stream happens in the same order, positions
share nodes exactly when Python's keys are equal, and every float is added the way Python adds it (3.12's compensated
sum for `sum()`, plain addition for `+=`).

## Choices

- **No fallback** to the Python search without a binary; **Analyze uses `--workers`** (default 1); **the explorer
  builds on every start** (all defaults).
- **The tournament's root filter** is needed by MCTS parity now, so it is defined once now, in `solver/rollout.py`,
  for 010 to use.
- **Row and column labels** are made in Python from the choice dicts Rust returns, so there is one copy of them.
- **A battle with no choices** is answered by the bridge with Python's own trivial result; the `mcts` command answers
  it the same way when asked directly.
- **A crashed binary** raises a "Rust unavailable" error, which Analyze shows as a 400 like an unsupported position.

## Tasks

1. **Snapshots in Rust:** restore, `run`'s `state` input, `restore-parity`. Toward check 2.
2. **The search in Rust:** prior, validate, MCTS, the `mcts` command, `mcts-parity`, `mcts-bench`, the gate. Toward
   check 1.
3. **The bridge and Analyze:** `native.py`, the API without the lock, startup build, tests. Toward checks 3 and 4.
4. **Cases, docs and measures:** every case walked again with Analyze on Rust.

## Changes while building

- **Speed work, after parity passed.** The first port ran 6,238 iterations a second. Most of the time went to short
  lists allocated one item at a time, log data built while the log was off, and the standard hash. A fixed-size short
  list (`few.rs`), building log data only when it is kept and a faster hash took it to 12,400, with parity unchanged.
  The engine got faster with it: 0.0040 ms a turn (008 measured 0.0087), 44 times Python's.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Iterations a second, 1 thread | Python 160, Rust 10,300: 62× | Python 302, Rust 12,400: 41× |
| Iterations a second, 10 threads | Rust 54,000: 300× | Rust 57,441: 190× |
| Iterations per Analyze at 3 s | 60–70× Python | 35–43× (below). Rust meets the speed expected; Python is about twice as fast here |
| Gate MCTS parity | 20 positions × 150, 0 mismatches, about 15–20 s | 20 positions, each sent twice, 0 mismatches, 8.2 s |
| Gate restore parity | 50 + 150 games, about 170 running at the cut, about 2 s | 174 running, 0 mismatches, 1.0 s |
| Whole gate | | about 40 s |

Iterations at State 0, `budget` 3, seed 1, one worker:

| Position | Python | Rust | Ratio |
|---|---|---|---|
| default teams | 1,559 | 60,506 | 39× |
| explorer-tour | 3,459 | 123,528 | 36× |
| weather-terrain | 967 | 38,624 | 40× |
| sand-and-snow | 868 | 33,477 | 39× |
| blocked-moves | 2,586 | 111,829 | 43× |
| charge-moves | 2,535 | 101,431 | 40× |
| charge-moves-rain | 3,926 | 137,083 | 35× |
| charge-moves-sun | 3,858 | 140,865 | 37× |
| fakeout-second-turn | 1,889 | 74,863 | 40× |
| opening | 1,487 | 54,586 | 37× |

**Larger parity runs:** 60 and 132 positions at 150 iterations and 40 at 1,500, each 0 mismatches; restore parity on
three sets of about 2,650 games, 0 mismatches. Both planted bugs (an average roll of 91, HP tenths rounded down)
failed 18 of 20 positions.

**Checks.** 1 and 2: above. 3: `tests/test_native.py` (four settings field for field, the trivial result, errors).
4: `tests/test_explore.py` (the Analyze tests; an unknown volatile is a 400 naming it; two requests of 1.5 s finish
together). Against the running explorer, two 3 s requests at once each got about 73,500 iterations and both answered
in 3.2 s. Without `cargo` and a binary the suite passes with 19 tests skipped, each with the reason.

## Gaps

**Three case lines quote how a timed search split its shares, and no longer hold.** The spec says to record these
here and not to loosen them. Five runs of each position agree, so this is not chance. Rust is not wrong: at a fixed
iteration count it equals Python. With about 40 times the iterations the mix moves further.

1. **weather-terrain line 7, and line 8, which reuses its cell.** Line 7 asks for the column where Pelipper uses Surf
   and Gyarados Protects. The grid lists 6 of Player 2's 10 columns, the ones with the biggest shares, and in Rust
   none of the 6 has Surf (0 of 5 runs). Python's shorter search listed it at 1%. So the rain-boosted Surf and its
   damage range can't be reached.
2. **fakeout-second-turn line 1.** It says every cell is +1.00, the mix is even and the grid shows the same 6 of
   Player 2's 9 columns. In Rust the cells run from +0.99 to +1.00, Player 1's mix is 29/24/21/17/9/1% with one
   option folded, and Player 2's is 50/46/1/1/1/1% with four folded. All 6 of Player 1's options are still there, and
   lines 2–4 hold.
3. **charge-moves line 2.** It says Player 1's 6 options are all in the grid. They are, but two are under 5% and
   folded behind '↓ view more' (32/28/22/15/2/1%).

**Every other line holds** by script: all of blocked-moves, charge-moves-rain, charge-moves-sun, sand-and-snow and
opening; the rest of the three cases above (damage ranges, engine text and the options at later states unchanged);
and explorer-tour's values, folds, damage ranges and rows. explorer-tour line 2 still says "about 3,900 at 3 s with
the Python search", which is about Python; the header now reads about 123,000. Lines about looks are checked by eye in
the walk-through.

The spec's "60–70×" is not met as a ratio (35–43×); see Measures.

**Owner's decision:** these three lines are fine as they are. They are left unchanged and 009 is merged with the gap
recorded. At the walk-through, expect them to differ as described above.
