# 054 Typing a turn: build file

## Plan

- **`static/reader.js`:** `readSpare` reads a line again for one that has moved (`acted`) or has no action (`idle`), with no moves on offer.
- **`static/new.js`:** `idle` says who has no action; `recStep` doesn't wait for them; a `note` line is kept in `notes`. `entryKey` and `pick.js`
  no longer go back. `closedTurn` and `addLine` are the Add a line button.
- **`engine/told.py`:** a card's Pokémon says whether it is `inside`. **`explore/real.py`** checks `notes` and keeps them with the turn.
- **`static/walk.js`:** a `back` step presses the Back button; `play-going-back` and `play-line-order` use it.

## Measures

- `tests/test_entry_fixes.py`, the 054 checks in `tests/js/reader.test.mjs`, and the case's own walk.

## Gaps

- An item said after its holder moved goes with the last line logged. An HP can't be typed on that line: a berry's healing goes on the next
  line that names it, or at the end of the turn.
