# 008 Rust engine: build file

## Plan

**Approach.** A std-only Rust crate in `rust/` that ports the Python engine module for module, playing from the same
team specs with the same CPython random stream. Python exports the engine's tables beside the binary at build time.
`rust/compare.py` plays seeded random games in both and compares every event, every draw and a state digest.

| Rust module | Ports |
|---|---|
| `json.rs`, `rng.rs` | a small JSON reader/writer; CPython's MT19937 `random.Random`, and 3.12's float sum |
| `data.rs` | the exported tables |
| `state.rs` | Pokemon, sides, the battle, the event log, the digest |
| `calc.rs` | the damage formula and its item, ability, field and type modifiers |
| `rules.rs` | decisions, stages, status, volatiles, arena, screens, items, redirect, mega |
| `effects.rs` | every effect, ability and item handler, dispatched in Python's order |
| `moves.rs`, `game.rs` | the move pipeline, charge, pivots; turn order, residuals, the turn loop, legal choices |
| `policy.rs`, `main.rs` | the solver's random policy; the `run` command |

On the Python side: `engine/replay.digest` (the one definition), `champions/rustbin.py` (export, build, run),
`rust/compare.py`, `teams/meta/` and the gate.

**Risks.** Any difference in draw order or float rounding breaks parity. The harness reports the first differing event,
so differences are found one at a time. Dictionary iteration order matters where Python's effect entries are iterated:
the export keeps their order.

## Choices

- **The data file** sits beside the binary, named `engine_data.json`; **stdin** is `-`; **`--repeat`** is kept;
  **gate sizes** as the spec says; the **digest** stays compact (all defaults).
- **`teams/meta` is written now** from spec 010's appendix, since engine parity needs it.
- **Rules Python keys by name become data:** Grassy Terrain's halving (`grassy_halved` on the move) and Light Ball's
  species (a named constant, exported).

## Tasks

1. **Python groundwork:** the digest, the export and build step, `teams/meta`, Python 3.12. Toward check 5.
2. **Rust: JSON and the random generator,** with their unit tests. Toward check 3.
3. **Rust: the engine and `run`.** Toward checks 2 and 3.
4. **Parity harness and gate:** `compare.py`, fix every mismatch, skips. Toward checks 1, 4 and 5.
5. **Docs and measures.**

## Changes while building

- **Tasks 2 and 3 became one commit:** the crate doesn't compile until it has a program to build.
- **The export also carries the nature table,** so Rust holds no copy.
- **Team specs:** Rust reads species, ability, item, nature, sp, moves and hp, as the contract lists. The extra
  settings Python takes for tests (starting status, PP, volatiles) are refused by name rather than ignored.
- **A Python quirk found by parity** is copied, not fixed: see decision 036. Two of about 27,000 games differed, both
  with two Pokemon of one species on a side. It is on the follow-up list.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Python per turn (400 meta games, 6,454 turns) | 0.44 ms | 0.171 ms (0.222 with the event log on) |
| Rust per turn (the same, 20 times) | 0.009 ms | 0.0087 ms |
| Speed-up | 49× | 20×. Rust matches; Python ran faster here |
| Rust games per second | about 7,000 | 7,155 |
| Gate parity (100 meta + 300 random) | 400 games, 138,000 events, 34,000 draws, 0 mismatches, about 6 s | 400 games, 127,170 events, 31,375 draws, 0 mismatches, 2.2 s after the build |
| Largest parity run | 3,300 games, 0 mismatches | 3,300 games, 62,361 turns, 1,017,874 events, 251,679 draws, 0 mismatches. After the fix, four runs of 4,500 games each also had 0 |
| Whole gate | Rust step under about a minute | about 27 s in all |

**What the gate's 400 games reach** (measured on one seed with the same generator): every modeled move is used and
every modeled ability is on a team; every kind of random draw happens. The seed is fixed, so the gate plays the same
games every time. Rarer interactions need the larger runs.

**Checks.** 1 parity: above. 2 errors: `tests/test_rust.py`. 3 `cargo test`: 5 tests (the generator against pinned
values, the 3.12 sum, JSON, one digest). 4 skips: run with no `cargo` and no binary, the suite passes with the 5
binary-backed tests skipped as "champions-rs isn't built and cargo isn't installed". 5 version: on Python 3.9.6 the
gate stops with the required line. Parity's report was checked by planting a one-point change in Leftovers healing:
80 of 400 games failed, each naming the first differing event.

## Gaps

None. The speed-up is lower than expected for the reason in the table; no acceptance line depends on it.
