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

## Gaps

None so far.
