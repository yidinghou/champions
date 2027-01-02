# 053 The rest of the moves

Depends on 051. The owner's ask, 2027-01-01: "What moves aren't modeled yet? Can we do that", then a yes to these three steps
as a new spec. Number 052 is taken by another branch.

## What

In both engines, by Showdown's rules with Champions' numbers, the 115 learnable moves still refused:

1. **Damage and stats,** 44 moves, and the two missing abilities seen most, **Cloud Nine** and **Soundproof**:
   - **Power by the situation:** Round, Electro Ball, Gyro Ball, Avalanche, Assurance, Payback, Hex, Infernal Parade, Barb
     Barrage, Venoshock, Lash Out, Flail, Reversal, Fickle Beam, Last Resort, Belch.
   - **Fixed damage or HP:** Night Shade, Seismic Toss, Endeavor, Pain Split.
   - **Hitting back:** Counter, Mirror Coat, Metal Burst, Comeuppance, at whoever hit their user this turn.
   - **Stages and critical hits:** Curse, Clear Smog, Dragon Cheer, Focus Energy, Topsy-Turvy, Growth, Acupressure, Power
     Swap, Guard Swap, Fell Stinger, Alluring Voice, Burning Jealousy, No Retreat, Octolock, Syrup Bomb, Minimize, and
     Magnetic Flux (with Plus and Minus).
   - **The stats themselves:** Power Split, Guard Split, Power Trick. They last until the Pokémon leaves.
2. **Abilities, types, items and the field,** 50 moves: Worry Seed, Simple Beam, Entrainment, Role Play, Gastro Acid,
   Conversion, Conversion 2, Reflect Type, Magic Powder, Trick-or-Treat, Forest's Curse, Electrify, Flying Press, Raging
   Bull; Thief, Covet, Fling, Recycle, Corrosive Gas, Teatime, Stuff Cheeks; Wish, Aqua Ring, Ingrain, Milk Drink, Pollen
   Puff, Sparkling Aria, Stockpile, Swallow, Spit Up, Charge, Lock-On, Magnet Rise, Smack Down, Spite, Eerie Spell,
   Torment, Attract, Jaw Lock, Shell Side Arm, Destiny Bond; Sticky Web, Rapid Spin, Defog, Tidy Up, Court Change,
   Gravity, Magic Room, Wonder Room, Fairy Lock.
3. **New turn rules,** 21 moves and Struggle: Outrage, Thrash, Petal Dance, Raging Fury, Uproar, Dig, Dive, Fly, Bounce,
   Future Sight, Focus Punch, Beak Blast; Sleep Talk, Snore, Copycat, Instruct, Transform; Fissure, Guillotine, Horn
   Drill, Sheer Cold.

All three steps are approved and built.

## Why

- **Breadth.** The 115 are 0.24% of M-D move usage (Pikalytics, 2026-12-07; species with a usage figure, weighted by it), but
  a set with one of them can't be played or entered at all. The most used are Round, Electro Ball, Outrage, Mirror Coat,
  Avalanche, Worry Seed and Curse; step 1 has five of those seven.
- **Cloud Nine and Soundproof** are the two refused abilities with the most usage, 0.14% and 0.10%.

## Default

No new setting. The numbers are Showdown's, at the commit our move data comes from (362d3972f0).

## Case

- **`play-situations`** (`python3 -m champions play --case play-situations`): step 1. Cloud Nine, Soundproof, Curse, Pain
  Split, Payback and Counter, then a Syrup Bomb that you play.
- **`play-field-and-conditions`**: step 2. Gravity, Sticky Web, Wish, Stockpile and Court Change, then an Earthquake that you play
  at a Corviknight held down by Gravity.
- **`play-turn-rules`**: step 3. Future Sight, Outrage, Fly, Rest with Sleep Talk, and Transform, then a turn that you play with a
  Ditto that has Snorlax's moves.
- **`play-ditto`**: Imposter, asked for after step 3. There is a Ditto on each side, and mine comes in twice, as two different foes.

## Contracts

- What happened to a Pokémon **this turn** (hurt, hit, raised, dropped) is forgotten as the turn ends, and is in
  neither the saved state nor the search key: between turns nothing reads it.
- A stat changed by Power Split, Guard Split, Power Trick or Speed Swap is given back when its holder leaves the field.
- An ability or a type given by a move goes when its holder leaves. Gastro Acid goes on with Baton Pass.
- In Magic Room an item does nothing, but it is still held: it can be knocked off, stolen or swapped.
- A Pokémon that transformed gives back its moves and their PP, its stats, types and ability when it leaves. Its HP, item and name
  in the log stay its own throughout.
- Struggle can be chosen only when no move of its own can.
- The two engines play draw for draw and event for event.

## Non-goals

- Asking, in a real game's log, which move a Sleep Talk used.
- The refused abilities beyond Cloud Nine, Soundproof, Plus and Minus.
- Showing in the option list that a Counter or a Belch will fail.
