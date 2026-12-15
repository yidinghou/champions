# 037 The M-D moves and abilities left: Emergency Exit to Super Fang

Depends on 034 (the backlog it left) and 036 (the "can't be hit" stage Phantom Force shares). The owner's ask,
2026-12-09: "can we model remaining things", then "go ahead" to this list.

## What

Each of these plays, in both engines, by Showdown's rules:

- **Moves that heal:** Life Dew (the user and its ally, 1/4 each), Heal Pulse (any one Pokémon, 1/2, 3/4 with Mega
  Launcher; it is offered at my ally too), Strength Sap (heals the target's current Attack and lowers it by 1; Big
  Root boosts it).
- **Moves with a new rule:**
  - **Hyper Beam:** after it hits, the user must recharge next turn and has no choice then.
  - **Rage Fist:** 50 power plus 50 for each time the user has been hit by an attack this game, up to 350.
  - **Beat Up:** one hit per healthy party member (the user always), each 5 + its base Attack / 10 power.
  - **Imprison:** foes can't choose or use any move the user knows.
  - **Perish Song:** every Pokémon on the field faints at the end of the third turn after, unless it switches out.
  - **Phantom Force:** vanishes on the first turn (nothing hits it, No Guard aside), hits on the second, through
    Protect.
  - **Dragon Darts:** two hits; with two foes, one at each, both at one if the other can't be hit.
  - **Skill Swap:** the user and the target trade abilities, which then start.
  - **Foul Play** uses the target's Attack and its stages. **Super Fang** takes half the target's HP.
  - **Ice Spinner** ends the terrain after it hits. **Scale Shot:** 2 to 5 hits, then the user's Defense -1, Speed +1.
- **Abilities:**
  - **Emergency Exit:** at half HP or below after a hit (or end-of-turn damage) that took it from above half, it
    switches out.
  - **Moody:** at the end of each turn a random stat +2, another -1.
  - **Synchronize:** a burn, paralysis or poison another Pokémon gives it, that Pokémon gets too.
  - **Leaf Guard:** no status and no Yawn in sun. **Magma Armor:** never frozen.
  - **Telepathy:** an ally's attacks don't touch it. **Magician:** steals the item of the first Pokémon its attack
    hits, if it holds none. **Marvel Scale:** Defense x1.5 with a status. **Illuminate:** ignores evasion, and others
    can't lower its accuracy. **Analytic:** x1.3 power when it moves last.
  - **Damp** is listed as doing nothing: it only stops explosion moves, which aren't modeled.

## Why

- These are the most used moves and abilities the engine still refused: 1.6% of M-D move usage and 1.4% of ability
  usage (Pikalytics, 2026-12-07). Emergency Exit (Golisopod, 98%) is the largest one.
- After this, the engine plays 99.4% of M-D move and of ability usage (species with 1% or more); Toxic Debris (038)
  is the largest left.

## Default

No new setting. Where an effect needs a choice the engine doesn't ask for (who Emergency Exit sends in), the first
Pokémon on the bench comes in, as an Eject Button's does.

## Case

- **`play-backlog-moves`** (`python3 -m champions play --case play-backlog-moves`): Perish Song's count, Hyper Beam's
  recharge turn, Rage Fist's power rising, and Emergency Exit switching out mid-turn.

## Contracts

- **State:** a Pokémon's `times_attacked` (Rage Fist) is in a state dump, kept on switching out. New volatiles:
  `mustrecharge`, `perishsong` (turns left), `imprison`, and a hiding Phantom Force's `charging` (as charge moves).
- **Two new target kinds,** `allies` (Life Dew) and Heal Pulse aimed at an ally.

## Non-goals

- Cute Charm: the engine has no genders and no Attract.
- The rest of the backlog, each under 0.035% of move usage: Upper Hand, Steel Roller, Terrain Pulse, Ally Switch,
  Electro Ball, Doodle, Outrage and the moves used less; Opportunist, Static, Vital Spirit, Reckless.
- Keen Eye stays inert, though it also ignores evasion.
