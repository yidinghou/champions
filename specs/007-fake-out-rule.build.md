# 007 No Fake Out that can only fail: build file

## Plan

**Approach.** The engine's first-turn check becomes a pure decision, `decisions.fails_not_first_turn`. The engine's
can-move stage calls it, and so does the solver's one list of per-slot options (`solver/actions.slot_choices`), which
every solver path reads. The engine's legal choices don't change.

**Risks.** `slot_choices` feeds MCTS, the joint actions and both playout policies. A slot must never be left empty.

## Choices

- **Only the first-turn rule** is left out (default). **The explorer doesn't mark** a left-out choice (default).

## Tasks

1. **Engine and solver:** the decision, used by both. Toward automated checks 1-5.
2. **Case, docs, measures:** `fakeout-second-turn`, the decision entry.

## Gaps

None so far.
