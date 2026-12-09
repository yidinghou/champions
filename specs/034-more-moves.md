# 034 Stomping Tantrum, Triple Axel and the cheap moves left

Depends on 032 (M-D's common moves). The owner's ask, 2026-12-08: simulate the moves the tournament teams in
`teams/regmd/` had to swap out (Stomping Tantrum, Flower Trick, Triple Axel), then "rank backlog and fold in cheap
ones".

## What

Every move below can be played, in both engines.

- **Stomping Tantrum** doubles its power if the user's move failed on the turn before. Failing counts: it missed or
  every target was immune, it failed outright (Fake Out after the first turn, Sucker Punch into a status move), or
  the user couldn't move (flinched, fully paralyzed, asleep, frozen, hurt itself in confusion). Not counted: the
  target protected, or the user did nothing that turn (it had just switched in). Only the turn before counts, and
  switching out forgets it.
- **Triple Axel and Population Bomb** roll accuracy on every hit and stop at the first miss. Triple Axel's hits are 20,
  40 and 60 power. Skill Link makes only the first hit roll.
- **Always a critical hit:** Flower Trick, Frost Breath and Storm Throw. Battle Armor and Shell Armor still stop it.
- **Power from somewhere else:** Grass Knot by the target's weight, as Low Kick does. Stored Power by the user's raised
  stats, as Power Trip does. Water Spout by the user's HP, as Eruption does.
- **Setup:** Coil (+1 Attack, Defense and accuracy), Quiver Dance (+1 Sp. Atk, Sp. Def and Speed), Shell Smash
  (-1 Defense and Sp. Def, then +2 Attack, Sp. Atk and Speed).
- **Attacks with a side effect:** Lumina Crash (Sp. Def -2), Breaking Swipe (Attack -1 to each foe hit), Meteor Mash,
  Steel Wing, Fiery Dance and Charge Beam (a chance to raise the user's stat), Ice Fang (10% to freeze and 10% to
  flinch, each rolled on its own), Parabolic Charge (heals half the damage dealt), Infestation (traps for 4 to 5 turns
  and hurts each turn, as Magma Storm does).
- **A multi-hit move's log says how many times it hit:** "Garchomp was hit 2 times", after its last hit's damage, as
  Showdown's does, for each target. That makes a Triple Axel that stops at a miss readable.
- **The tournament teams play as listed:** `teams/regmd/` gets back Stomping Tantrum, Flower Trick and Triple Axel.

## Why

- Garchomp, the 11th most used Pokémon, runs Stomping Tantrum on 65% of its sets. On its own it is a fifth of all the
  M-D move usage the engine can't play.
- Every cheap move here is an existing effect with new numbers, so each one is a table entry.
- Share of M-D move usage the engine plays (Pikalytics, species with 1% or more, as 032 measured it): 97.1% now, 98.2%
  after.

## Default

No new setting. The Stomping Tantrum and per-hit accuracy rules are Showdown's.

## Case

- **`play-stomping-tantrum`:** a Garchomp whose Stomping Tantrum fails one turn (Charizard is immune) and hits at
  double power the next, then one that is Protected against and doesn't double.
- **`play-triple-axel`:** Triple Axel's hits rising 20, 40, 60, and stopping at a miss.
- **`play-cheap-moves`:** Flower Trick's sure crit, Shell Smash's boosts with White Herb, and Ice Fang.

Each runs with `python3 -m champions play --case NAME`.

## Contracts

- **`teams/regmd/`**: seven team files: the M-D tournament and replica teams these moves were wanted for. Each `name` gives its source: three
  replica teams with their in-game codes (01–03, e.g. "mattyivgc, GLYXPJELWF") and four tournament winners (04–07).
  07 is a Reg M-C team despite the folder name. 02 plays Stomping Tantrum, and 03 Flower Trick and Triple Axel. No
  test loads them.

## Non-goals

- The rest of the backlog: Perish Song, Hyper Beam, Imprison, Life Dew, Beat Up, Skill Swap, Strength Sap, Rage Fist,
  Phantom Force, Terrain Pulse, Ice Spinner, Foul Play, Dragon Darts, Electro Ball, Steel Beam and the moves used
  less. Each needs a new rule, not a table entry.
- Temper Flare: not in the Champions move list.
- Loaded Dice: not a Champions item.
