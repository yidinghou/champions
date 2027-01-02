# 053 build notes

## Plan

Steps 1 and 2 are built. Step 3 waits for the owner's word.

## Choices (step 1)

- **Facts of the turn** (`Mon.facts`): hurt, raised, dropped, hit by whom. They sit outside the saved state because nothing
  reads them between turns. Both engines clear them as the turn ends.
- **HP given up isn't damage taken:** Substitute, Belly Drum, a Ghost's Curse and Pain Split don't double Assurance.
- **Raw stats share one volatile,** `own_stats`, in place of Speed Swap's own. Whichever move came first saves all five.
- **The weather is stored as it is and asked through `arena.weather`,** so Cloud Nine needed one line and the countdown goes on.
- **Counter and the like take no target from the player,** as on the cartridge. Follow Me and Rage Powder can still draw them.
- **Acupressure is the first "ally or self" move.** The option list offers both.
- **Found while walking the case:** the type badge beside a set-damage move (Counter, Night Shade, Super Fang) said "×4"; it now
  says ×1, or ×0 on an immune foe. The turn log named a Pokémon twice when its stage fell at the end of a turn.

## Measures (step 1)

- Rust parity 1,875 games and restore parity 163, 0 mismatches and 0 errors; restore parity on the five new rule sets, 185
  games cut partway, 0 mismatches.
- In 200 games of the new rule sets every one of the 44 moves lands at least 5 times.
- Catalogue: `situations`, 10 runs.

## Choices (step 2)

- **Rooms mark each Pokémon on the field** (`rooms.py`), and whoever comes in, so a rule about one Pokémon asks only that Pokémon.
- **`calc.field.using(mon)` is the item that works, `mon.item` the one that is held.** Magic Room parts the two.
- **Gastro Acid leaves `noability`,** the same value a team without an ability has. So Role Play and the like fail on a target
  under Gastro Acid, and for a user under it.
- **Found while walking the case:** the log named who a wish healed twice. It now says "The wish came true" above the heal.

## Measures (step 2)

- Rust parity 2,100 games and restore parity 169, 0 mismatches and 0 errors; restore parity on the 053 rule sets, 427 games
  cut partway, 0 mismatches.
- In 390 random Python games every one of the 50 moves was used, with no error.
- Speed, three runs each against the commit before: Python 0.38 ms a turn against 0.34, about 14% slower. Rust 7,300 to 8,700
  games a second against 7,600 to 9,300, about 9% fewer on average, within the spread of the runs.
- Catalogue: `field-and-conditions`, 11 runs.

## Gaps

- Attract works on a species that can be either gender, since a team doesn't say which.
- Torment together with a Choice item can leave no move to choose. Struggle comes in step 3.
- Defog counts a screen or hazard removed as success, so it fails only if nothing changed.

- Counter, Belch and the like stay choosable when they will fail, as Showdown has it for all but Belch.
- Power Trick isn't passed on by Baton Pass; Showdown passes it.
- Curse is offered at foes only.
- The numbers are Showdown's. None was checked in Champions itself.
