# 044 Lines in the order they happened

Depends on 024, 040 and 043. The owner's ask, 2026-12-31: "I want to order as I enter, unless there are clear priority
differences, like pre turn or post turn. And within each order I can drag each order to finalize."

## What

In a watched game's open turn:

- **Lines stay in the order I type them,** unless their priority says otherwise: switches, then Mega Evolutions, then moves
  from the highest priority to the lowest, then the end of the turn. A line typed late goes to its place by itself.
- **I drag a line within its own rank** in the turn log, or press ⌥↑ and ⌥↓. The other lines dim, and it can't be dropped
  among them. The turn is played again in the new order, so "-30" is off what the target had by then.
- **One that was knocked out can still be given its line,** in case it moved first. It goes before the knock-out.
- **A late line with others of its rank has a gold edge** until I drag it (045).
- **An order that can't have happened is refused,** in words, and nothing changes: a flinch before a move that was logged,
  a target that wasn't there.
- **Esc takes back the last thing I did,** a drag included; then the last line I typed, wherever it went.

In any game's typed line:

- **Ctrl U clears the box, and Esc right after brings it back.** Ctrl W takes the last word.
- **↑ and ↓ (or Ctrl P and Ctrl N) go through the tiles;** Enter or Tab takes the outlined one.
- **`l` and `r` are the left and right one** on the screen: a target across the field, or after `my` or `opp`, that side's.
- **`hit` is a word.** It was read as White Herb, when the target could hold one.

## Why

- A forgotten line meant going back past every line after it. A switch typed after a move was refused.
- On a closed sheet the order says who is faster. It is read when the turn is played, so only the final order counts.

## Default

No new setting.

## Case

- **`play-line-order`** (`python3 -m champions play --case play-line-order --closed-sheet`, and `--walk` to watch it).

## Contracts

- **A card of `POST /api/play/expect`** has `priority`: {"side,slot": {move: its priority as that action began}}.
- **A case's `walk`** can also hold {drag, onto}, two lines of the turn log by their words, and `alt` on a press.

## Non-goals

- Dragging one Mega Evolution past another: the engine orders those by Speed.
- Field lines (`sun`, `tr`), a berry eaten above half HP, and moves aimed at the partner: later specs.
