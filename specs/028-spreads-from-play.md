# 028 The guess at a spread learns from turn order and damage, and says why

Depends on 027. The owner, 2026-12-08: "we don't know stat alignments, but after the first few moves we should update
our prior. (idk how I should check for this or log it in the UI somewhere so I can know it's happening)". Asked what
should move it: turn order and damage. Asked where to see it: a note in the game log, and the sheet on the bench icon.

## What

- **Turn order moves the guess at Speed** (built with 027). Each pair of moves I entered back to back, one theirs and
  one mine, at the same priority, keeps the natures and spreads that could produce that order. The engine says what
  each one's Speed would be (stages, Tailwind, Trick Room, paralysis, a Choice Scarf), so no rule is repeated. While
  their item isn't seen, a Choice Scarf counts at its chance. A tie keeps both orders. A turn with a Mega Evolution is
  left out.
- **Damage moves the guess at attack and bulk.** For each hit the opponent deals and takes whose HP I set on its card,
  the engine gives each candidate's range of HP percent over the damage rolls, nature, spread, item and ability
  together. A candidate whose range misses the entered percent, allowing the page's 1% rounding, is kept at a small
  weight. An HP left as the engine had it is no clue: it is the stand-in's own roll.
- **The log says why,** under the turn's line for that Pokémon (a hit it took, under my move's line): "↳ moved after
  Charizard (152): Speed 151 or less · Adamant 38% → 51%", naming the nature the clue moved most and, for a hit, the
  stats it bears on whose range moved ("Sp. Def 105–107 → 94–107"), or "· no change". The bench icon's sheet shows the Speed
  range still possible, and their plate's panel every stat's range (from the natures and spreads at 1% or more).
- **A turn redone or a log entry changed** works the clues out again from the record.
- **HP I entered for one of theirs stays the share I saw** when a clue changes its stand-in's HP.

## Why

- At the median species, the likeliest nature and spread is right 18% of the time (027). A Pokémon that outspeeds or
  survives what it shouldn't is the clue a player reads.
- Most turns teach little: on Reg M-D usage, Garchomp is at 154 or 169 Speed 96% of the time (84% on Reg M-C), so only
  a Pokémon between those tells its natures apart. A note that says "no change" shows the clue was read.

## Default

- **A candidate a clue rules out keeps 0.5% of its weight**, so a mistyped entry can't wipe out the guess for good.

## Case

`play-closed-clues`: `python3 -m champions play --case play-closed-clues --closed-sheet`. Look-for lines in
`cases/play-closed-clues.json`. Watch:
- Garchomp's Rock Slide leaves Charizard at a sliver: its likeliest Attack drops to the low end and Modest rises, under
  the Rock Slide line.
- Charizard's Flamethrower does more to Garchomp than the stand-in's roll: a nature lowering Sp. Def rises and its
  Sp. Def range opens downward, under the Flamethrower line. Charizard moves first in that run: Garchomp first, its
  stand-in's Rock Slide knocks Charizard out.
- A reading no set can make changes nothing.

## Contracts

- 027's notes carry `speed: true` for a Speed clue, and `damage: true` for a damage clue, with `move_name` (a hit theirs
  dealt) or `hit_by` (a hit theirs took: my move's name).
- **The engine's hit step** takes an optional observer, `battle.hit_seen`, told of each hit as it is about to land;
  `pipeline/hit.roll_damage` is the one copy of a hit's damage. Without an observer nothing changes.

## Non-goals

- Spreads the usage data doesn't list: the guess picks among the listed ones.
- (Built:) a nature that clashes with its spread keeps 0.5% of its weight, by the play page's rule for drawn sets: a
  nature lowering a stat with 20+ points, or raising an attacking stat with none while the other has 20+.
- The usage data gives nature and spread apart from each other and from the item, so a clue on Speed can raise an odd
  pairing (Timid for a physical Garchomp). Joining them needs data the sources don't give.
- Clues from recoil amounts, drain, end-of-turn chip and the rest.
- A hit after which something else moves the same Pokémon's HP in that action (a Sitrus Berry, a second hit, a
  multi-hit move, a Substitute) isn't read.
- Item and ability learned from damage: a hit weighs them at their chances, but only nature and spread move, as with
  turn order.
