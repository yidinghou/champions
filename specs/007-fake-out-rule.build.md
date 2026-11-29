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

## Measures

| Measure | Expected | Measured |
|---|---|---|
| MCTS mix on the failing Fake Out, before (3 s) | about 92% | 94% |
| MCTS mix after | about 90% on Night Slash, no Fake Out | 96% on Night Slash actions, no Fake Out |
| Shortlist before | Night Slash at Golisopod 0.26, Fake Out at Golisopod 0.20, Night Slash at Tyranitar 0.13 | the same (plus a switch to Garchomp, which the filter always keeps) |
| Gate test count | about 536 -> 538 | 577 -> 581, no existing test edited |
| Engine behaviour | unchanged | 8,138 seeded turns hash the same when chosen from the old option list; with the new list the random players pick differently, as intended |

**Walk of `fakeout-second-turn`,** through the explorer's analyze and step calls: line 1 at 0.5 and 3 s (17% each);
line 2 over 1,600 rolls (20-24 and 17-21, crits 30-36 and 26-31, the target flinched every time) and a Meganium
Protect; line 3 from all 36 cells (4 options, no Fake Out); line 4 (no first-turn failure in any State 1 row played
once). Line 2 says a Protect still goes first, and how to find a protecting foe: none of the grid's 6 columns has
Whimsicott Protect. **Check by eye:** the case on screen.

## Gaps

None so far.
