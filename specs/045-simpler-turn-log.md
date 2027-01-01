# 045 A simpler turn log and board

Depends on 041 and 044. The owner's ask, 2026-12-31: "too busy and too many symbols, we should simplify and get rid of some
text"; then, from mock-ups, columns with a little more, and boxes for the targets.

## What

The turn log, in a watched game and against the engine, for the open turn and the past ones:

- **A row is who, the move, then each target** with what it took. Sprites stand for names; the hover names them.
- **Each target sits in a box of its side's colour,** blue mine and pink theirs. The mover's partner has a dashed box, on a
  row of its own under the foes. A move on the user itself shows only what it did.
- **A small line says what else happened:** a crit, a drop in a stat, an ability that blocked it, Life Orb.
- **A knock-out is "KO" on the hit that did it,** not a second row.
- **Hidden until the hover:** what I didn't say, and what a closed sheet learned from the line.
- **The drag handle shows on hover.** A late line to check has a gold edge.
- **Gone:** the pills, tags, ability marks, icons for each kind of row, "My" and "Opp", and the legend.
- **Each turn, open or past, has three parts, always shown:** Pre-move (switches, Megas and what they set off), Moves, and
  Post-move (burn, recovery, send-ins). An empty part has a dash.
- **A field effect is its length:** "5 turns" beside Trick Room.
- **The board fills its width:** my back down the left, theirs down the right, each under its side's name with its screens and
  hazards. The four stand between, each two set a little toward its own back. In a narrow window the backs are sprites alone.
- **The board has a dashed edge only in Trick Room.** It had one the whole time a turn was being entered.

## Why

One spread move took five lines, with up to nine pills and tags.

## Default

No new setting.

## Case

- **`play-line-order`** (`python3 -m champions play --case play-line-order --closed-sheet`): log an Earthquake with a partner.

## Non-goals

- Otherwise the board, the entry line and the Matrix keep their shapes.
