# 038 Entry hazards: Toxic Debris, Toxic Spikes, Stealth Rock, Spikes and Mortal Spin

Depends on 037. The owner's ask, 2026-12-09: "go ahead with these both" (037 and this).

## What

Hazards lie on a side and hurt the Pokémon that come in on it, in both engines, by Showdown's rules:

- **Toxic Spikes:** up to 2 layers. A grounded Pokémon coming in is poisoned (badly with 2 layers); a grounded Poison
  type takes them away instead; a Steel type is untouched.
- **Stealth Rock:** a Pokémon coming in loses 1/8 of its max HP, times its weakness to Rock (1/32 to 1/2).
- **Spikes:** up to 3 layers; a grounded Pokémon coming in loses 1/8, 1/6 or 1/4 of its max HP.
- **Toxic Debris** (Glimmora, 97%): hit by a physical attack, it lays a layer of Toxic Spikes on the attacker's
  side, up to 2.
- **Mortal Spin:** hits both foes, poisons them, and clears the hazards, Leech Seed and binding off the user's side.
- The explore board's field chips show each side's hazards and layers ("Spikes ×2"), beside Reflect or Tailwind. The
  play page's step list says each hazard laid, absorbed or cleared, and the damage each one does on entry.

## Why

- Toxic Debris is 0.48% of M-D ability usage, the largest one left after 037, and it needs Toxic Spikes. Mortal Spin
  (11% of Glimmora) and Stealth Rock come with it. Spikes is not used in M-D, and costs one table row once hazards
  exist.

## Default

No new setting. The numbers are Showdown's. Champions has no Heavy-Duty Boots.

## Case

- **`play-hazards`** (`python3 -m champions play --case play-hazards`): Glimmora's Toxic Debris laying Toxic Spikes
  when Fake Out hits it, Stealth Rock set beside it, then a Garchomp switching in that takes Stealth Rock's damage
  (1/16: it resists Rock) and is poisoned, and a second Stealth Rock that fails. Mortal Spin's clearing is in the
  catalogue (`entry-hazards`), since MCTS's team sets no hazards.

## Contracts

- **Side conditions:** `toxicspikes`, `spikes` (layers) and `stealthrock` in `side.conditions`, so they are in a state
  dump and the field's chips.
- **A new target kind,** `foeSide`.

## Non-goals

- Sticky Web, Rapid Spin, Defog, Court Change and Tidy Up: none is used in M-D.
- Choosing who comes in after Emergency Exit or a hazard: as in 037, the first on the bench.
