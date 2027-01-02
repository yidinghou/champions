# 053 build notes

## Plan

Step 1 is built. Steps 2 and 3 wait for the owner's word.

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

## Gaps

- Counter, Belch and the like stay choosable when they will fail, as Showdown has it for all but Belch.
- Power Trick isn't passed on by Baton Pass; Showdown passes it.
- Curse is offered at foes only.
- The numbers are Showdown's. None was checked in Champions itself.
