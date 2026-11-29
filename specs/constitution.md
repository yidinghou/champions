# Constitution

Every spec in `specs/` obeys these principles. A plan or task that breaks one is wrong, even if its spec doesn't
repeat the rule. When a spec and this file disagree, stop and write the conflict under Gaps in the spec's
`NNN-name.build.md`.

## What the project is for

A Pokémon Champions doubles battle engine and solver, built to become a reinforcement-learning environment. Speed,
determinism, legal-action lists and correctness come first. The browser tools exist so a person can **see** that the
engine and the solver do the right thing, without reading code.

## 1. One copy of every rule

The engine is the only place a battle rule lives. The solver, the explorer, the live page and the tournament **ask the
engine**. They never re-implement a rule.
- If the solver needs to know "is this move blocked, and by what?", "who does this move really hit?" or "will this
  move fail?", the engine answers with a pure function that has no side effects. The engine's own move steps call
  that same function.
- Labels shown in a UI (weather names, status reasons, effect names) come from the engine's tables, not from a second
  list.
- A constant shared across components (how many options a saved search keeps, the root filter's settings, how a
  tournament seeds each search) is defined once.

*Why:* before this rule, four copies of "no damage if blocked" drifted apart. Two target-picking copies disagreed with
the engine. And the Fake Out check was copied out of the engine.

## 2. The Python engine is the reference; Rust is the fast path

- The Python engine defines correct behaviour. Its tests and the mechanic catalogue are the source of truth.
- The Rust engine and search must match Python **draw for draw**: the same seed gives the same event log, the same
  random draws and the same search result at a fixed iteration count. A difference is a bug in whichever side broke
  parity, not a tolerance to widen.
- Parity is checked by the gate, not by hand, once the Rust engine exists.

## 3. Deterministic and seeded

Every game, search, tournament and case is seeded. Running the same thing twice gives the same output. A saved game
replays exactly, and its saved searches rerun exactly, until the engine or search changes. When they do, the tool
says so ("drifted") rather than showing wrong numbers.

## 4. Acceptance a person can watch

Every behaviour change ships with at least one **seeded case**: a file in `cases/` that the explorer opens with
`python3 -m champions explore --case NAME`.
- A case has a title, the two teams, an optional seed and optional pre-played turns, and numbered **look-for**
  lines. Each line says what to click and the exact text or damage range to expect.
- **The builder walks every line before hand-off,** through the explorer's own analyze and step calls, and fixes any
  line that isn't true. A case is never handed over unchecked.
- **Keep it clickable.** Player 1 has 6 or fewer joint options at each state the case visits. Opponents are dummies:
  Protect plus a damaging move that barely hurts. (A status-only dummy leaves Protect as its only option.)
- **Only ask for cells that exist.** The search's root keeps no status move except Protect, so a look-for line never
  asks for a Matrix cell where Sunny Day, a terrain move or another status move is used. Show those effects through
  abilities on entry, or through a pre-played turn.
- **Weather comes from a lead's ability,** so editing a set at State 0 brings it back.
- Automated checks (unit tests, parity runs) are the builder's gate. They don't replace the case.

## 5. Measure, then choose

- **Record numbers.** Speed, win rates, disagreement counts and mix shares are recorded in the spec's measures,
  next to the expected values. A conclusion that differs from the spec's expectation is written down, not hidden.
- **Prefer search-decided options.** Widening the options and letting the search decide beats a hand-tuned rule.
  Compare variants head to head before picking one.

## 6. No dependencies

The Python side uses only the standard library, and the tests use `unittest`. The Rust crate uses no external crates.
Python 3.12 or newer is required, because Rust parity reproduces 3.12's float summation.

## 7. Errors, not crashes

Unsupported content (an unmodelled move, ability or item, a malformed case, a stale binary) produces a clear error
that names the thing. It never aborts a process, hangs a page or silently plays something else.
- The explorer shows the error.
- The tournament records it against the game.
- Tests that need a built Rust binary skip with a reason when there is none.

## 8. The user interface

- **The sides are "Player 1" and "Player 2",** never "MCTS" vs "opponent", because both sides can be MCTS. The
  policy is a small tag.
- **Side identity is carried by the Pokémon chips:** solid side colour, sprite on a white disc. Moves are never
  solid-filled chips, because type colours would be mistaken for a side.
- **One visual element per idea.** The main complaint is always clutter.
- **Never hide a number the user reads** (base power, category, damage) behind hover just to declutter.
- **Field-wide effects cover the whole field evenly.** Prefer animations that only change opacity, so the first and
  last frames match.
- **One command, one server.** No second terminal and no cross-origin API.
- **The explorer's server is stateless:** the page holds every state it has visited.
- **Design new UI from static mock-ups first.** Two or three options on toy data, the user picks, then wire it in.

## 9. Generated files stay out of git

- Scratch scripts and measurements go in `.tmp/`; tournament runs go in `runs/`. Both are ignored.
- Data derived from other tracked files (the Rust engine's data export) is generated at build time, not committed.
- Data that can't be regenerated from a fresh clone (meta teams built from a cache the clone doesn't have) is
  committed as data.

## 10. Docs that live, docs that don't

- **Living:** `docs/DECISIONS.md` (numbered decisions) and `docs/ENGINE.md` (how the engine works and how to add a
  mechanic). Each spec that makes a decision adds a numbered entry.
- **Not living:** issue drafts, spikes and decision forms are working papers. When their work lands, file their open
  items as issues and move their citations into a decision entry.
