# 056 Their six from a list, and turns told apart: build file

## Plan

- **`static/closed.js`:** `matchRow` draws every match; `countRow` is the line above it. The twelve (`SHOW_MAX`) is gone.
- **`static/watch.css`:** the screen's picking layout hangs on `.s.tp:has(.cbar)`, so it ends when the picker does.
- **`static/watch.js`:** `band` gives a turn its shade by its number, for a past turn and the open one alike; `render` puts the open turn's on the body.
- **`static/walk.js`:** a walk can also `tap` anything by its selector, and `scroll` a list.
- **`static/new.js`:** `sentAt` finds where a turn's send-ins start, and `sentRows` draws them under the next turn. `player.js` finds a row by its
  step's number, since a turn's last rows can stand under the next.

## Measures

- `tests/js/closed.test.mjs`: one type lists all its Pokémon, two narrow it, a name filters, Enter adds the lit one.
- Redrawing the whole roster takes about 13 ms a keystroke, and fetches no picture again.

## Gaps

- The five longest names ("Tauros Paldea Blaze Breed") are cut in the list; the whole name is on hover.
- ↑ and ↓ go through the list in reading order, not by row.
