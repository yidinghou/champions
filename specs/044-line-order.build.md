# 044 build

## Plan

The engine's cards say each move's priority; `static/order.js` works out places; `new.js` plays the lines again in order.

## Choices

- **A reorder replays the lines, not their results.** What a line set is absolute HP, which is wrong in another order.
- **Two lists:** `placed`, the order they happened, and `lines`, the order I did things, which is what Esc follows.
- **A move whose priority changed during the turn has no rank** (Grassy Glide after a Grassy Surge): it stays where it was typed.
- **A U-turn that goes before other lines asks who came in first,** and the lines after it wait for the answer.
- **An HP changed by hand on an old card turns placing off** for that turn: a replay would lose it.
- **An end of turn line with only words it can't read is refused.** It logged the end of the turn before.

## Measures

- 940 tests pass. Walked in a browser at 1440x900 on the closed sheet: `play-line-order` (10 checks) and
  `play-going-back` (21), with no page errors.

## Gaps

- Rust parity was not run on its own: no rule changed.
- After "chomp illusion" the lines before it can't be moved, nor late ones placed among them.
- Quick Claw and the like, which move a Pokémon out of its rank, can't be told by dragging.
- If the end of the turn was logged by hand, a knocked-out one's line needs one Esc first.
