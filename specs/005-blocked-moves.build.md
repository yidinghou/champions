# 005 Blocked moves: build file

## Plan

**Approach.** A new engine module, `engine/decisions.py`, holds the pure decisions. The engine's absorb, immunity,
redirect, target and terrain stages call them and then act as before. The move estimate, switch scoring, position
scoring and the live calc call the same functions, and one `hit_damage` gives them damage.

| Module | Change |
|---|---|
| `engine/decisions.py` | the move as used, absorbed by, immunity, blocked, redirected to, targets, landing, hit damage |
| `engine/pipeline/{absorb,immunity,targets,terrain,hit}.py`, `engine/redirect.py` | decide through it, then act |
| `calc/field.py` | `is_grounded` can be told to ignore the ability, so Mold Breaker needs no copy of the Pokemon |
| `solver/prior.py` | `reach` (who a choice really lands on, and whether the spread cut applies); estimate and switch scoring |
| `solver/evaluate.py` | blocked and overrides; a bounded cache whose key has everything damage reads |
| `live/scout.py`, `live/solve.py` | calc through `hit_damage`; "who it hits" through targets |

**Contracts and constraints.** As written: pure decisions, no change to any log or outcome, existing tests unedited,
`calc/` still imports nothing from the engine, no copy of a Pokemon in the Mold Breaker check.

**Risks.** The engine refactor could change an outcome. The existing tests, the recorder's replay checks and a
before/after comparison of whole seeded games guard it.

## Choices

- **The hit-damage helper** lives beside the decisions, in the engine (default).
- **The live page's "who it hits" names show redirection** (default).
- **No Volt Absorb line** in the case (default).
- **Position scoring's cache** drops its oldest entry at 200,000, and its key also says whether the target is at full
  HP, since Multiscale reads that.

- **Case line 3** words the Air Balloon and Levitate immunities without a reason on screen: the engine's `immune`
  event names no cause for them, and the logs must not change. **Line 5** points at the field's plate for "SpA +1":
  the board card has never shown stat changes (spec 002).

## Tasks

1. **Engine: the shared decisions,** and the stages use them. Toward the engine-decision checks (1) and (8).
2. **Solver: the estimate and switch scoring ask the engine.** Toward the parity table, sweep, mutation and score
   checks (2-5).
3. **Solver: position scoring asks the engine.** Toward check 6.
4. **Live: calc and target names ask the engine.** Toward check 7 and the live page's lines.
5. **Case, docs, measures:** `blocked-moves`, decision 034, `ENGINE.md`, the issue draft marked done.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Parity sweep | about 5,000 turns, 0 disagreements | 5,472 turns, 0 disagreements |
| The four examples, before and after | 0.74, 0.86, 1.00, 0.19; all 0 after | the same |
| No-ability Rotom control | 92 -> 122 of 125 HP | the same |
| Case line 2's estimates: EQ, Dragon Claw at Rhyperior and Metagross, Thunderbolt at Metagross | 0.08, 0.27, 0.16, 0.37 before; 0.66, 0.27, 0.16, 0 after | the same, and the case's 6 options at State 0 |
| Shortlist build time | 249 -> 320 us a call (+28%) | 126 -> 182 us (+45%), two runs |
| MCTS speed, 1,500 iterations on 3 positions | 517 -> 474 /s (-8%) | 639 -> 615 and 630 -> 606 /s (-4%) |
| Engine behaviour | unchanged | 8,138 seeded turns hash the same before and after; the existing tests pass unedited |
| Mutation check (`.tmp/mutate.py`) | each undoing fails check 2 or 3 | every target reached: 22 rules and the sweep fail; no redirection: 4 rules and the sweep fail |

**Walk.**
- `blocked-moves`, lines 1-5, through the explorer's analyze and step calls at 0.3, 1 and 3 s. Rhyperior takes
  116-138 (crits 174-190), and Weather Ball does 21-25 from Rhyperior and 22-26 from Metagross (600 rolls).
- The live page's lines 1-3 in a browser, clicks sent by script: "calc 21-26%" on Rillaboom, "no effect (immune)" on
  Pelipper, then on Rillaboom with an Air Balloon.
- The earlier cases again, since switch scoring changed: the tour, `weather-terrain` and `sand-and-snow` still offer
  every option their lines use.
- **Check by eye:** `blocked-moves` on screen (its page is unchanged; it was walked by the calls, not clicked).

## Gaps

None so far.
