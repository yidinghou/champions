# 049 Click a square, and watch what tends to follow: build file

## Plan

- **`explore/playon.py`** plays the games with `api.play` and a light search for both sides a turn (3,000 iterations two a side, 1,000 four), picking by the play rule
  (`slot.plays`), four games at once. Opening another square stops the one before.
- **`static/playon.js`** is the overlay, with a `Field` and a `Player` of its own. It sits in `<body>`, so the page can redraw under it.

## Measures

- Two a side, turn 1 of `play-coin-flip`: two squares took 0.6 and 0.8 s, and 1.2 and 1.4 MB. On this machine only, as the next.
- Four a side, turn 1 of `play-tour`: 5.8 s and 12.8 MB, games of 9 to 40 turns, 15 of 16 with a winner. At 3,000 iterations, 19.3 s.

## Gaps

- 16 games tell a good pair from a bad one, not two close ones: 8 of 16 could be anything from about 25% to 75%.
- After 40 turns a game counts as neither's.
- After a knock-out, who comes in is taken in order, for both sides, not searched.
- It shares the processor with the open turn's search, which gets through a little less while it runs.
