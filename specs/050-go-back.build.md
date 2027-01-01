# 050 Go back to a turn, or let MCTS choose again: build file

## Plan

- **`explore/lines.py`:** `Line` holds what of `Game` differs between lines; `LinesMixin` has `go_back` and `take_line`. Every state was
  kept already, so a turn opens from its snapshot.
- **A reroll** searches nothing: `Game.locked` keeps each turn's search result, and `_settle`, the second half of `lock`, plays the turn
  with another draw.
- **`static/watch.js`** draws the buttons, and `goTo` in `static/new.js` sends them.
- **`explore/saved.py`:** before this, a second game with the same teams, result and starting minute replaced the first one's file.

## Gaps

- The same luck means the same dice, in the order they are thrown: a different choice can use them up differently.
- MCTS's pick can differ the second time with the same position: it thinks for as long as I take, not for a fixed count. In a case
  that fixes its iterations it is the same.
