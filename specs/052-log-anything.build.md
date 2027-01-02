# 052 Log anything I saw: build file

## Plan

- **`engine/told.py`:** `Cards.nothing` stands in for `run_move` when a card says the action did nothing; `apply` also sets the field and
  a gained item. It all lives in `fixes`, which expect, record, save and replay already carried.
- **`explore/real.py`** checks the new fields. The engine still gets a legal stand-in choice for that action, so nothing else changes.
- **`static/reader.js`** reads items, the field, `something` and `failed`; `gearAndField` in `static/new.js` puts them on the card.
- **`explore/entered.py`** keeps their six, from `Play.post`. Only the `champions play` command turns it on.

## Choices

- **A skipped word warns, it doesn't block** (the owner: "warning is fine").
- **Entered teams are committed** (the owner), and kept apart from team files since their sets are incomplete.

## Found while walking it

- **A move of theirs I had logged could be pushed off its set** by another seen later, and that later line was then refused. A move used
  in a recorded turn now stays (`ClosedSheet.used`).
- **Typing after a turn had closed itself was dropped.**
- **The key log never kept a ✕ message:** the event was copied before its answer came.

## Found in review

- **An item named as it was used up isn't given back.** `item focus sash` still says it holds one now.
- **`sand` is Sandaconda until the line has named it,** and the weather after that; `sandstorm` is always the weather.
- **What starts at the end of the turn has that turn taken off its count,** since the field has ticked by then.
- **A file of entered teams that can't be read is left alone,** with a warning in the terminal.
- **The review scores only what was really used:** a stand-in has no score, and a move that only failed keeps its own.

## Measures

- `tests/test_log_anything.py`, and the 052 checks in `tests/js/reader.test.mjs`.

## Gaps

- `tox` after a move is the badly poisoned status: Toxtricity as a target takes `toxt`.
- A move they used still isn't marked as seen for the guess about the rest of the set; only its place on the set is kept.
