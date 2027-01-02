# 051 build

## Plan

Four steps, in the spec's order, each Python first, then Rust, then a parity rule set, its tests, catalogue entry and case.
All four are built.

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

## Choices (step 2)

- **The entries were generated** from Showdown's move definitions at our pinned commit, with the Champions changes over them
  (Toxic Thread takes 2 Speed stages there), not typed from the short descriptions. Seven needed a hand: Temper Flare, Heat
  Crash, Hard Press, Switcheroo, First Impression, Grav Apple and Block.
- **Powder is asked at the immunity stage,** before the status-move exemption. Sleep Powder had been landing on Rillaboom.
- **The user's own boost into a Substitute** has its own hook, `on_user_boost`; Meteor Mash and the like gain it too.
- **Decorate is offered at the ally only,** as Heal Pulse is.
- **A test reads each move's description:** one that promises "N% chance" must have that effect in the table.

## Choices (step 3)

- **Explosion's user faints before the move has a target,** once Damp has been asked. An ally's Helping Hand still counts.
- **Who fainted last** is kept as an order, not in the saved state: the winner is settled in the turn it happens.
- **Healing Wish is a side condition,** so saved games, search keys and the page carry it with no new field. Ally Switch can
  bring someone to it.

## Choices (step 4)

- **Chosen by how much one Pokémon leans on the move** (20% of its sets or more), then by what the engine could carry.
- **What a Pokémon gives back when it leaves** is kept through a faint, since Revival Blessing may return it.
- **Someone revived in its own place** comes in at once, abilities and hazards included, and has no move that turn.
- **The option list** dropped a move that takes no target as a duplicate even when it named someone else to bring in. So
  Shed Tail, Baton Pass and Chilly Reception offered only the first on the bench. Now all of them are offered.
- **After You is offered at the ally only,** as Heal Pulse is.

## Measures (step 1)

- Gate, run in parts side by side: Rust parity 1,450 games, restore parity 154 games, 0 mismatches each; 15 Rust tests.
- Body Slam paralyzed 184 of 600 hits; before, 0 of 600. Status moves at Gholdengo landed 0 of 500; before, about 9 in 10.
- Catalogue: `quiet-abilities`, 8 runs, all passing.
- Walked in the browser at 1440x900, against the engine. No page errors.

## Measures (step 2)

- Rust parity 1,550 games, 0 mismatches. In the four new rule sets, 40 games each, every new move lands at least 12 times.
- Refused moves: 148 of 520 learnable, from 236. By M-D usage 0.56%, from 0.68%.
- Sleep Powder at Rillaboom: never lands; before, 81 of 100.
- Catalogue: `cheap-moves-2`, 6 runs, all passing.

## Measures (step 3)

- Rust parity 1,625 games, 0 mismatches. In 120 games of the three new rule sets: 315 hits by the five moves and Healing Wish's
  59 uses, 198 stopped by Damp, 12 wishes that healed, and 22 double knock-outs, each with a winner.
- Catalogue: `self-knockouts`, 6 runs.

## Measures (step 4)

- Rust parity 1,750 games and restore parity 161, 0 mismatches. In 200 games of the five new rule sets every one of the 27
  moves lands at least 19 times.
- Catalogue: `signature-moves`, 8 runs.

## Gaps

- Rules were read from Showdown's source, not checked against Champions itself.
- **The play page's plates don't show Disabled or a perish count;** the turn log does. That was so before this spec.
- The log says a move "is disabled" without naming Cursed Body, as it doesn't name Flame Body for a burn.
- Milk Drink (Gogoat only) is left: it needs a target kind, "ally or self", the engine doesn't have.
- Struggle isn't there: a Pokémon with no move it may use (Gigaton Hammer with a Choice item) passes its turn.
- Last Respects counts who is down now, so a revived Pokémon no longer counts; Showdown keeps counting it.
- In a watched game, whom a foe's Revival Blessing brought back wasn't tried.
- Grav Apple's extra power in Gravity isn't there, as Gravity isn't.
- Decorate and Spicy Extract can be aimed at anyone in the game; here the first goes to the ally, the second to a foe.
- Win rates weren't measured: MCTS plays by the new rules, and how much that changes its choices isn't known.
