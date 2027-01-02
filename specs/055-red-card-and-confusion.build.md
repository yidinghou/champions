# 055 Red Card and effect tags: build file

## Plan

- **`static/new.js`:** in `applyLine`, a line that put something on their sheet and left a switch nobody named goes through `relay`, as a
  line typed late does (044).
- **`engine/recorder.py`, `engine/steps.py`:** each Pokémon's record carries `labels.effect_labels`, which only the board at rest had;
  `static/field.js` draws them and `fxplan.fitted` says which fit.
- **`explore/real.py`:** a card keeps a target the action sent out (`out`), so its HP can be told.
- **`engine/steps.py`:** `correct` folds HP told after a send-out into the hit it corrects.
- **`handlers/items.py`, `pipeline/__init__.py`**, and `effects.rs`, `moves.rs`: the ally and Sheer Force.

## Measures

- Two tests in `tests/test_items.py`, four in `tests/test_real.py`, one in `tests/test_explore.py`, `fitted` in `tests/js/fxplan.test.mjs`, three catalogue runs, a rule set in `rust/compare.py`, and the two cases' own walks.

## Gaps

- The numbers are Showdown's. None was checked in Champions itself.
