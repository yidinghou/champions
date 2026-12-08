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
- **Damage moves the guess at attack and bulk** (still to build). For each hit the opponent deals and takes, the engine
  gives each candidate's range of HP percent over the damage rolls, nature, spread, item and ability together. A
  candidate whose range misses the entered percent, allowing the page's 1% rounding, is kept at a small weight.
- **The log says why,** under the turn's line for that Pokémon: "↳ moved before Charizard (152): Speed 153 or more ·
  Jolly 26% → 69%", naming the nature the clue moved most, or "· no change". The bench icon's sheet shows the Speed
  range still possible, and their plate's panel every stat's range (from the natures and spreads at 1% or more).
- **A turn redone or a log entry changed** works the clues out again from the record.

## Why

- At the median species, the likeliest nature and spread is right 17% of the time. A Pokémon that outspeeds or survives
  what it shouldn't is the clue a player reads.
- Most turns teach little: Garchomp is at 154 or 169 Speed 84% of the time, so only a Pokémon between those tells its
  natures apart. A note that says "no change" shows the clue was read.

## Default

- **A candidate a clue rules out keeps 0.5% of its weight**, so a mistyped entry can't wipe out the guess for good.

## Case

`play-real` at the closed-sheet path, as in 027. Log Garchomp's Rock Slide, then Charizard's Flamethrower. Watch: the
turn's log notes "moved before Charizard (152): Speed 153 or more", and the bench icon's Speed range starts at 152.

## Contracts

- 027's notes carry `speed: true` for a Speed clue.

## Non-goals

- Spreads the usage data doesn't list: the guess picks among the listed ones.
- (Built:) a nature that clashes with its spread keeps 0.5% of its weight, by the play page's rule for drawn sets: a
  nature lowering a stat with 20+ points, or raising an attacking stat with none while the other has 20+.
- The usage data gives nature and spread apart from each other and from the item, so a clue on Speed can raise an odd
  pairing (Timid for a physical Garchomp). Joining them needs data the sources don't give.
- Clues from recoil amounts, drain, end-of-turn chip and the rest.
