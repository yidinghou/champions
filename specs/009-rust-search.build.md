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

## Gaps

None so far.
