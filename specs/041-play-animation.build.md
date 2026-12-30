# 041 build

## Plan

The server says what happened in more detail; the page turns each step into cues on a clock, and draws any moment of it.
Three looks a kind were built behind a flag on the field itself; the owner's picks stayed and the rest went.

## Choices

- **Effects are functions of time.** `fxplan.js` turns a step and the boards on each side of it into cues (`{kind, at,
  len}` in ms). `pose.js` says what each Pokémon looks like at a moment, `fx.js` draws what flies over the field, and
  `weather.js` what stays. Nothing keeps its own timer, so the scrub bar, pause and back work. Falling weather is the
  exception: it loops.
- **No battle rule in the page.** HP slides only by what the step says, and always ends on the engine's board.
- **A lunge** goes 40% of the way at most, 70 px at most, and stops where the sprite's edge meets the middle line.
- **The row's height is fixed:** four side tags fit in it, so the field doesn't grow when a screen goes up.
- **Choosing** uses the watched game's reader with a `choose` mode (`choosing.js` maps what was read onto the engine's
  menu), so a name or nickname works the same in both.

## Tasks

1. One change: `recorder.py`, `steps.py`, the page, the cases, this spec and build file.

## Measures

- `tests/test_field_effects.py` runs the plan over whole recorded games: every cue fits its step, a move is one lunge at
  most, and each step's HP ends on the engine's board. It also counts Reflect and Trick Room down to their end.
- `tests/js/choosing.test.mjs`: typed lines against the menu.
- Browser: both cases, every line played on its own, on Soft paper and on Dusk, with no page errors.

## Gaps

- Paralysis, sleep, poison and freeze were watched on made-up turns while choosing; the cases show only a burn.
