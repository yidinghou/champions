# 051 build

## Plan

Four steps, in the spec's order, each Python first, then Rust, then a parity rule set, its tests, catalogue entry and case.
Step 1 is built. Steps 2 to 4 are not started.

## Choices (step 1)

- **Good as Gold is asked at the immunity stage,** so a move it stops counts as failed for Stomping Tantrum, as Showdown
  has it. Perish Song and Heal Bell ask it themselves: they reach Pokémon they aren't aimed at.
- **A hazard sent back by Magic Bounce** has Gholdengo as its target in our engine but lands on its side, so it isn't stopped.
- **Cursed Body's disable lasts 4 turns counting the one it lands on,** the engine's number for Disable. A move with no PP
  left isn't disabled, though the 30% is still drawn.
- **Old tests that used Body Slam as a plain attack** now say its paralysis doesn't come up (11 catalogue cases, 3 tests).
  Their checks are unchanged. Catalogue case `sheer-force-no-secondary-keeps-life-orb` rested on Body Slam having no
  extra effect, so it uses Hyper Voice now.
- **The log names the ability** ("Good as Gold keeps Taunt off it"); Limber, Telepathy and the others in that line too.

## Measures (step 1)

- Gate, run in parts side by side: Rust parity 1,450 games, restore parity 154 games, 0 mismatches each; 15 Rust tests.
- Body Slam paralyzed 184 of 600 hits; before, 0 of 600. Status moves at Gholdengo landed 0 of 500; before, about 9 in 10.
- Catalogue: `quiet-abilities`, 8 runs, all passing.
- Walked in the browser at 1440x900, against the engine. No page errors.

## Gaps

- Rules were read from Showdown's source, not checked against Champions itself.
- **The play page's plates don't show Disabled or a perish count;** the turn log does. That was so before this spec.
- The log says a move "is disabled" without naming Cursed Body, as it doesn't name Flame Body for a burn.
- Win rates weren't measured: MCTS plays by the new rules, and how much that changes its choices isn't known.
