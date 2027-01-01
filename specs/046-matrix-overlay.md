# 046 The matrix over the whole screen

Depends on 040 and 045. The owner's ask, 2026-12-31: "let's make the matrix MCTS search be entire overlay on screen".

## What

- **⌃M, or ▦ Matrix on a past turn, covers the whole screen** with what MCTS thinks. The game stays as it was underneath.
- **Esc, ⌃M or ✕ Close goes back.** So does a letter, a digit or "-", which starts my line; ⌃K closes it and opens the menu.
- **Nothing is logged while it covers the entry:** Enter, Tab and Backspace do nothing.
- **Every square is the same width,** however many options there are. A name too long for it is cut, and the hover has it whole.
- **A spread move doesn't say whom it hits:** no "everyone else" or "both foes", except on the hover.
- **↻ Restart search** thinks about the open turn again from nothing, on the next seed. A saved game keeps the seed, so it
  replays the same.
- **The cases `play-line-order` and `play-going-back` search 10,000 iterations** (they stopped at 2,000). A game that isn't a
  case has no such stop: it thinks until the turn is in.
- **Also fixed: the last one to move, knocked out, was asked for a move.** The box named the last one left
  before the engine had confirmed the knockout; now it waits for that. Case: `play-last-one-down`.
- **Before the leads are named** it says there is nothing to search yet. It used to stop the page there.
- **The title and their options stay put** as it scrolls down, and my options as it scrolls sideways. The arrow keys scroll it, and
  ← and → go between turns once there are any (⇧← and ⇧→ since 048).

## Why

In the field's place it had half the screen: it scrolled both ways, and the field was gone anyway.

## Default

No new setting.

## Case

- **`play-line-order`** (`python3 -m champions play --case play-line-order --closed-sheet`): name the leads, then ⌃M.

## Non-goals

- What the matrix works out: the same options and values.
