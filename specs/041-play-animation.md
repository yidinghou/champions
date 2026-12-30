# 041 How a played turn looks, and choosing by typing

Depends on 040. The owner's ask, 2026-12-29: "I want to wire in animations for moves, spread moves, Protect, statuses,
etc." They chose each look on the field itself, from three of each, behind a flag that is now gone.

## What

Against the engine, the field plays each step with these looks:

| What happens | How it looks |
|---|---|
| An attack | A short lunge and back, 0.28 s, never over the middle line. The hit lands at its peak. |
| A spread attack | One lunge between those it hits. They all take the damage at the same moment. |
| Damage | The bar drains and the icon shakes. The icon doesn't flash; the name and bar stay still. |
| Protect | A ring closes round the Pokémon, flashes when it stops something, and stays until the end of the turn. |
| A status | Acted out, in its colour: flames, bolts, Zs, bubbles, or ice closing over. Then its chip, in the same colour. |
| A stat change | Arrows rise or fall. |
| Screens, Tailwind | A wash over that side. |
| Weather | A shower (rain, sun, sand or snow), then a faint one stays while it lasts. |
| Terrain | A wash, and the middle line keeps its colour while it lasts. |
| Trick Room | The field twists once, and a dashed frame stays while it lasts. |
| A berry or item used | It pops and bursts, and "used" stays on the plate. |
| A switch | Shrinks out, drops in. |
| A faint | Greys out and sinks a little, in its own row. |

- **Turns left.** The middle line names the weather, the terrain and Trick Room with their turns left. Under "My side"
  and "Their side", a tag for each screen and Tailwind says the same ("Reflect · 4 left"); a hazard's has no count.
  The tags are on a watched game's board too.
- **Any moment can be shown.** Pause, step and the scrub bar move every effect, forward and back.
- **Choosing by typing.** Against the engine I type my choices as lines, as in a watched game (040), on the same
  screen. The old choosing panel is gone. Every turn's lines are in the turn log; a click on one plays that step.

## Why

- A turn used to play with the same shake for every hit, and Protect, a status and Trick Room showed only as words.
- Nothing on the page said how long a screen or Tailwind had left.
- The owner on the old panel: "can we just remove that and use the new one?"

## Default

The looks above, always on. With the system's reduced motion, nothing lunges, twists or falls.

## Case

Both at `/open`, on vs Engine:

- **`play-animation`** (`python3 -m champions play --case play-animation`): attacks, Protect, a burn, stat arrows, a
  berry, a switch and a faint.
- **`play-field`** (`python3 -m champions play --case play-field`): sun, rain, Grassy Terrain, Trick Room, two screens
  and Tailwind, with their turns left.

## Contracts

What a step tells the page, beside what it did:

- `arena.room`: `{id, name, left}` or null. `arena.sides`: for each side, `[{id, name, left}]`; a hazard's `left` is null.
- A move's `aim`: `side`, `foe` or `field`, when it isn't aimed at a Pokémon. `guard`: it put a shield up.
- An effect's `used`: `{id, name}` of an item used up, and `after`: how many hits had landed. A hit's `each`: its
  damage, hit by hit. `eot`: the step belongs to the end of the turn.

## Non-goals

- The moving field on a watched game's board, which shows the state after each line.
- Sound, and a look of its own for each move.
