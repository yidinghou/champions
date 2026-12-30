# 041 build

## Plan

The server says what happened in more detail; the page turns each step into cues on a clock, and draws any moment of it.
Three looks a kind were built behind a flag on the field itself; the owner's picks stayed and the rest went.

## Choices

- **Effects are functions of time.** `fxplan.js` turns a step and the boards on each side of it into cues (`{kind, at,
  len}` in ms). `pose.js` says what each Pokémon looks like at a moment, `fx.js` draws what flies over the field, and
  `weather.js` what stays. Nothing keeps its own timer, so a play can start anywhere and stop anywhere. Falling weather is the
  exception: it loops.
- **No battle rule in the page.** HP slides only by what the step says, and always ends on the engine's board.
- **One board element** (`field.js`) lives as long as the page, and each redraw puts it back in place, so typing in the
  logger never cuts a play short. At rest it draws `rest(board, arena)`, or the end of the last confirmed step.
- **What to play** is what the board hasn't shown yet: `playNew()` in `new.js` compares the turns and confirmed steps with
  what it has played. `player.js` runs steps once, with no controls. While the engine works out a new line, the board
  keeps what it had.
- **A lunge** goes 40% of the way at most, 70 px at most, and stops where the sprite's edge meets the middle of the board.
- **The row's height is fixed:** four side tags fit in it, an empty place is as tall as a Pokémon, and a back of six stays on one line.
- **Choosing** uses the watched game's reader with a `choose` mode (`choosing.js` maps what was read onto the engine's
  menu), so a name or nickname works the same in both.

## Tasks

1. One change: `recorder.py`, `steps.py`, the page, the cases, this spec and build file.

## Measures

- `tests/test_field_effects.py` runs the plan over whole recorded games: every cue fits its step, a move is one lunge at
  most, and each step's HP ends on the engine's board. It also counts Reflect and Trick Room down to their end.
- `tests/js/choosing.test.mjs`: typed lines against the menu.
- Browser: both cases, every line played on its own, on Soft paper and on Dusk, and a watched game logged by typing, with no page errors. The board's height
  stayed the same throughout.

## Gaps

- Paralysis, sleep, poison and freeze were watched on made-up turns while choosing; the cases show only a burn.
