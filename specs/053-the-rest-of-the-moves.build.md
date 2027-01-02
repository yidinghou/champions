# 053 build notes

## Plan

All three steps are built.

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

## Choices (step 3)

- **One small file for each new thing a turn can do:** `locked.py` (Outrage, Uproar), `future.py` (Future Sight), `calls.py` (Sleep
  Talk, Copycat, Instruct). In Rust they are all in `turns.rs`.
- **A called move runs through the same stages as a chosen one,** and knows which move called it.
- **Struggle is offered by the engine, not listed in the data.** So no team can carry it and no search for a set finds it.
- **Outrage has no target in play, and one in a real game's log:** everyone saw whom it hit.
- **Found by the tests:** a move with no type was strengthened by any item and by Blaze and the like. A game that reached the
  100-turn limit couldn't be saved.
- **Found while walking the case:** Future Sight's damage was called "Confusion", and two lines ended in the engine's "(P2)".

## Measures (step 3)

- Rust parity 2,250 games and restore parity 143, 0 mismatches and 0 errors; restore parity on the 053 rule sets, 586 games cut
  partway, 0 mismatches.
- In 240 random Python games all 22 moves were used, with no error.
- Speed, three runs each against the commit before: Python 0.37 ms a turn against 0.35, about 5% slower. Rust about 7,800 games a
  second against 8,500, about 8% fewer.
- Catalogue: `turn-rules`, 12 runs.

## Choices (Imposter)

- **Called as a Pokémon comes in, not through the ability hook,** which Skill Swap fires too.
- **A copy of a Mega is now the Mega's picture and weight.** Transform in step 3 took the base form's.
- **Battle Bond no longer works on a copy.** Disguise, Stance Change and Hunger Switch already didn't, as in Showdown.

## Gaps

- Attract works on a species that can be either gender, since a team doesn't say which.
- Defog counts a screen or hazard removed as success, so it fails only if nothing changed.

- Counter, Belch and the like stay choosable when they will fail, as Showdown has it for all but Belch.
- Power Trick isn't passed on by Baton Pass; Showdown passes it.
- Curse is offered at foes only.
- "Across" follows the board as this app draws it, and Showdown's rule as it draws it. Not checked in Champions itself.
- My Ditto's four moves are all on the screen in a real game. The log takes them one at a time, as Ditto uses them.
- The board shows no sign that a Pokémon is confused. That was so before; Outrage makes it matter more.
- Two runs of the same two-a-side game at a very small search can differ. That was so before step 3 too; the cause isn't known. A
  saved game still replays exactly.
- The numbers are Showdown's. None was checked in Champions itself.
