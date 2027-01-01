# Constitution

Every spec in `specs/` obeys these principles. A plan or task that breaks one is wrong, even if its spec doesn't
repeat the rule. When a spec and this file disagree, stop and write the conflict under Gaps in the spec's
`NNN-name.build.md`.

## What the project is for

A Pokémon Champions doubles battle engine and solver, built to become a reinforcement-learning environment. Speed,
determinism, legal-action lists and correctness come first. The browser tools exist so a person can **see** that the
engine and the solver do the right thing, without reading code.

## 1. One copy of every rule

The engine is the only place a battle rule lives. The solver, the play server and its page **ask the engine**. They
never re-implement a rule.
- If the solver needs to know "is this move blocked, and by what?", "who does this move really hit?" or "will this
  move fail?", the engine answers with a pure function that has no side effects. The engine's own move steps call
  that same function.
- Labels shown in a UI (weather names, status reasons, effect names) come from the engine's tables, not from a second
  list.
- A constant shared across components (how many options a saved search keeps, the root filter's settings, how a
  tournament seeds each search) is defined once.

*Why:* before this rule, four copies of "no damage if blocked" drifted apart. Two target-picking copies disagreed with
the engine. And the Fake Out check was copied out of the engine.

## 2. The Python engine is the reference for the rules; Rust is the fast path

- The Python engine defines correct behaviour. Its tests and the mechanic catalogue are the source of truth.
- The Rust engine must match Python **draw for draw**: the same seed gives the same event log and the same random
  draws. A difference is a bug in whichever side broke parity, not a tolerance to widen.
- **A search that play uses lives in Rust alone.** The gate checks it by its own properties: it gives the same result
  for the same seed and count, a stop at N iterations equals an N-iteration search, a peek changes nothing, and it only
  plays legal options. Nothing ports it to Python to compare.
- **So does the net that play uses** (066): how a position is encoded for it, and its forward pass. Training reads
  positions Rust encoded. The training library's forward pass must match Rust's within a tolerance the spec states; this
  is the one check that isn't exact, because the two add floats in different orders.
- Parity is checked by the gate, not by hand.

## 3. Deterministic and seeded

Every game, search, tournament and case is seeded. Running the same thing twice gives the same output. A saved game
replays exactly, and its saved searches rerun exactly, until the engine or search changes. When they do, the tool
says so ("drifted") rather than showing wrong numbers.

- **A search that uses a net depends on it.** A saved game names its net by a hash of the file, and replaying it with
  another net reads as drifted.
- **Training is the exception.** Its self-play games are seeded and each replays alone, given its net. The weights that
  come out needn't be the same bit for bit from run to run; the run records its seeds, settings and the nets it made.

## 4. Acceptance a person can watch

Every behaviour change ships with at least one **seeded case**: a file in `cases/` that the play page opens with
`python3 -m champions play --case NAME`. (Up to 019 the explorer opened its own cases with `champions explore --case
NAME`; they stay in `cases/` as data.)
- A case has a title, the two teams, an optional seed and optional pre-played turns, and numbered **look-for**
  lines. Each line says what to click or press and the exact text or damage range to expect.
- **The builder walks every line before hand-off,** through the play server's own endpoints, and through the page
  itself for a line about the page, and fixes any line that isn't true. A case is never handed over unchecked.
- **A case fixes its search's iterations** (`think_iterations`), so its look-for lines hold. When the search uses a
  net, the case names the net too.
- Automated checks (unit tests, parity runs) are the builder's gate. They don't replace the case.

## 5. Measure, then choose

- **Record numbers.** Speed, win rates, disagreement counts and mix shares are recorded in the build file's
  Measures. A conclusion that differs from the spec's expectation is written down, not hidden.
- **Every default names its screen.** A setting's default is chosen by a measured screen, or by the owner. The specs
  README's Defaults table says which, in one sentence a person can check.
- **Prefer search-decided options.** Widening the options and letting the search decide beats a hand-tuned rule.
  Compare variants head to head before picking one.

## 6. No dependencies, except to train

Everything a person runs to play uses only Python's standard library, and the tests use `unittest`. The Rust crate uses
no external crates.
- **Training may use `torch` and `numpy`,** as an optional extra that only the training code imports. Playing, the play
  server and the gate work without them; a test that needs them skips with a reason.

Python 3.12 or newer is required.

## 7. Errors, not crashes

Unsupported content (an unmodelled move, ability or item, a malformed case, a stale binary) produces a clear error
that names the thing. It never aborts a process, hangs a page or silently plays something else.
- The play page shows the error.
- Tests that need a built Rust binary skip with a reason when there is none.

## 8. The user interface

- **In play, my side is "You" and the engine's "MCTS",** or "Them" in a real game (019, 021). Each side has one
  colour, used for everything of that side.
- **One visual element per idea.** The main complaint is always clutter.
- **Never hide a number the user reads** (base power, category, damage) behind hover just to declutter.
- **Field-wide effects cover the whole field evenly.** Prefer animations that only change opacity, so the first and
  last frames match.
- **One command, one server, one page.** No second terminal and no cross-origin API.
- **The server holds the game:** the page only draws it and sends my picks (018).
- **New UI is built on the real page, then rated part by part** with 👍 or 👎 and a why (019); the owner's ratings
  choose the next round. Static mock-ups come first only when the owner asks to compare options.

## 9. Generated files stay out of git

- Scratch scripts and measurements go in `.tmp/`; saved games go in `runs/`. Both are ignored.
- Data derived from other tracked files (the Rust engine's data export) is generated at build time, not committed.
- Data that can't be regenerated from a fresh clone (meta teams built from a cache the clone doesn't have) is
  committed as data.
- The one net that play uses is committed, so a fresh clone can play. Every other checkpoint, and the self-play games,
  stay in `runs/`.

## 10. Docs that live, docs that don't

- **Living:** `docs/DECISIONS.md` (numbered decisions) and `docs/ENGINE.md` (how the engine works and how to add a
  mechanic). Each spec that makes a decision adds a numbered entry.
- **The search's guide is living too** (047). A change to how the play search works updates its guide in the same change:
  the numbers by its command, the words by hand.
- **Not living:** issue drafts, spikes and decision forms are working papers. When their work lands, file their open
  items as issues and move their citations into a decision entry.
