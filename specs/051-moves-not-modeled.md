# 051 The moves and abilities still missing, and three that were wrong

Depends on 037 and 042. The owner's ask, 2027-01-01: "there are a bunch of moves not modeled yet, final gambit, thunder
etc.", then "go ahead" to these four steps, in this order.

## What

In both engines, by Showdown's rules:

1. **Three the engine played wrongly, without saying so:**
   - **Good as Gold** (Gholdengo): another Pokémon's status moves do nothing to it. An ally's count too (Helping Hand,
     Coaching, Life Dew, Heal Bell), and so does Perish Song. Mold Breaker gets through; hazards still land on its side.
   - **Cursed Body** (Froslass, Gengar, Dragapult, Banette): each hit it takes has a 30% chance to disable that move.
   - **Body Slam** paralyzes 30% of the time.
2. **The cheap moves:** an effect the engine already has, with new numbers. Discharge, Sludge Wave, Lava Plume, Pyro Ball,
   Torch Song, Acid Spray, the fangs, Flame Charge, Slack Off, Agility, Amnesia, Screech, Glare, Giga Impact, Temper
   Flare and the others like them: 88 in all. With them, two more rules the engine got wrong: a powder move does nothing
   to a Grass type or Overcoat, and Flame Charge speeds its user up even into a Substitute.
3. **Moves that knock out their user:** Final Gambit, Explosion, Self-Destruct, Misty Explosion, Memento and Healing Wish.
   Damp then has something to stop, so it stops being listed as doing nothing. If both sides' last Pokémon faint, the
   side whose Pokémon fainted last wins; the engine had called it a draw.
4. **Moves one Pokémon is built on,** 27 in all: Glaive Rush, Double Shock, Burn Up, Aura Wheel (with Hunger Switch),
   Gigaton Hammer, Revival Blessing, Doodle, Terrain Pulse, Steel Roller, Poltergeist, High Jump Kick, Axe Kick,
   Supercell Slam, Steel Beam, Clangorous Soul, Belly Drum, Speed Swap, Soak, Bug Bite, Pluck, After You, Quash, Salt
   Cure, Stone Axe, Ceaseless Edge, Spirit Shackle and Snipe Shot. With them, an ability taken by Trace or Skill Swap
   goes when its holder leaves the field; the engine had kept it for the whole game.

Thunder was there already: 30% to paralyze, never missing in rain, 50% accurate in sun.

## Why

- **Step 1 gave wrong answers, where a missing move gives a refusal.** Gholdengo is on 17.6% of teams, always with Good
  as Gold. Froslass is on 15.1%, 83% of them with Cursed Body. Regigigas runs Body Slam on 28% of its sets.
- **Steps 2 to 4 are breadth.** 236 of the 520 moves a legal Pokémon can learn are refused, but they are 0.7% of M-D
  move usage (Pikalytics, 2026-12-07; species with a usage figure, weighted by it).

## Default

No new setting. The numbers are Showdown's, at the commit our move data comes from (362d3972f0).

## Case

- **`play-quiet-abilities`** (`python3 -m champions play --case play-quiet-abilities`): step 1. Taunt and Perish Song do
  nothing to Gholdengo, Cursed Body disables Knock Off, and Body Slam paralyzes.
- **`play-cheap-moves-2`**: step 2. Sleep Powder does nothing to Rillaboom; Flame Charge, Torch Song, Discharge, Decorate
  and First Impression.
- **`play-self-knockouts`**: step 3. Damp, Memento, Final Gambit and Explosion, then Healing Wish, which you play.
- **`play-signature-moves`**: step 4. Glaive Rush, Double Shock, Salt Cure, Gigaton Hammer, Revival Blessing and Doodle.
- **`play-revival-blessing`**: step 4. My own Revival Blessing, which asks whom to bring back.

## Contracts

- **Events:** `immune` {mon, move, ability} names `goodasgold`. A Cursed Body disable is the `volatile` event Disable logs.
- **Self-knock-out:** the user logs `faint` with no `damage`, so a watched game doesn't ask what HP it has left.
- **Side condition `healingwish`:** the places it waits at, 1 left, 2 right, 3 both. It counts no turns.
- **Borrowed things** sit in volatiles until the holder leaves: `retyped`, `speedswap`, `own_ability`. A faint keeps them.
- **`pivot_to` on Revival Blessing** names the party member to bring back.
- **A watched game** offers "Disabled by Cursed Body" after a hit, as it does "Burned by Flame Body".

## Non-goals

- Pressure, Quick Feet, Merciless and Anger Point: still listed as doing nothing, though they do something.
- The 82 abilities the engine refuses (0.3% of usage; Cloud Nine and Soundproof the most used).
- Destiny Bond, Sticky Web, Stockpile, Instruct, Avalanche, Electro Ball and the others nobody leans on much.
- Moves that need a large new rule: one-hit knockouts, Counter and Mirror Coat, Future Sight, Transform, Gravity, Dig
  and Fly.
