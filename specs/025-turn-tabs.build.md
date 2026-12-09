# 025 Turn tabs: build file

## Plan

`new.js` (tabs, the log's draft entry, back and forward), a new `pick.js` (picking by name), `card.js` (the draft's
lines). `engine/steps.py` flags a Mega's step so the log can mark it.

## Choices

- A pick shows in the log through the engine's own steps: those before the first move are the switches and Megas.
- The move card keeps 023's three panes; they already run hit, damage, crit, after effects.
- Changing a switch or Mega after moves were confirmed asks those cards again, with what was said kept.
- (Later.) A closed-sheet game adds an "Item or ability" step to the checklist (027), and "Did it hit" is ticked by
  Pokémon (023, 5f76262). Screenshot to take: `specs/img/025-watched-turn.png`
  ([docs/FOLLOW_ME_016.md](../docs/FOLLOW_ME_016.md), Screenshots).

  ![A watched turn 1, all four moves said: the field, the logger on its Moves tab ("That's the turn", Finalize turn) with Pre-move and Mega beside it, and the turn's log, Charizard's Flamethrower at Grimmsnarl −40%, Grimmsnarl's Fake Out at Farigiraf −9.0% and flinch, Charizard's Solar Beam charging, Farigiraf couldn't move](img/025-watched-turn.png)

## Tasks

1. Page. 2. Case, decision 052.

## Measures

None.

## Gaps

None.
