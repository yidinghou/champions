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

## Tasks

1. **Engine: the shared decisions,** and the stages use them. Toward the engine-decision checks (1) and (8).
2. **Solver: the estimate and switch scoring ask the engine.** Toward the parity table, sweep, mutation and score
   checks (2-5).
3. **Solver: position scoring asks the engine.** Toward check 6.
4. **Live: calc and target names ask the engine.** Toward check 7 and the live page's lines.
5. **Case, docs, measures:** `blocked-moves`, decision 034, `ENGINE.md`, the issue draft marked done.

## Gaps

None so far.
