# 006 Charge moves

Depends on 002 (the explorer) and 003 (weather on the Field), so the weather skip can be watched. The working papers
for it are `docs/ISSUE_DRAFT_charge_moves.md` and the fill-in decision form `docs/charge-moves-decisions.html`. Both
are moved in by spec 001; the form holds every Showdown citation.

## Why

The engine refused every two-turn move: a team holding one failed with "move not modeled". Two of the most used
Pokémon depend on one:
- Electro Shot is on 96% of Archaludon sets, and Archaludon is on 21% of teams;
- Solar Beam is on 63% of Charizard sets (21% of teams), 27% of Torkoal's, 11% of Venusaur's and 97% of Meganium's.

Both are weather plays: Electro Shot in rain, Solar Beam in sun. These set shares are from MunchStats on 2026-10-06,
and the team shares are from Pikalytics.

So everything built on the engine played these Pokémon with the wrong sets. The explorer's set editor hid the move,
its randomizer never drew it, and the opponent belief deleted it from every set.

The 10 moves flagged as charging in `moves.json` split in two. Five charge in place, and they are this spec:
Electro Shot, Meteor Beam, Solar Beam, Solar Blade and Sky Attack. The other five go semi-invulnerable on the charge
turn: Dig, Fly, Dive, Bounce and Phantom Force. Earthquake hits Dig, Surf hits Dive, and Phantom Force breaks
Protect. That is a bigger change, and only Dragapult (38%) and Annihilape (22%) use one, so they come later.

## Behaviour

- **Studying a position,** I can give Archaludon Electro Shot, or Venusaur, Charizard or Torkoal Solar Beam, and play
  it.
- **On the charge turn,** the move is used but hits nothing:
  - it spends its PP;
  - the log shows the game's line, such as "Archaludon (P1) absorbed electricity!";
  - Electro Shot and Meteor Beam raise Sp. Atk by 1;
  - Protect and accuracy can't stop the charge.
- **In the right weather the move doesn't wait.** Rain skips Electro Shot's charge (it still gets its +1 Sp. Atk
  first). Sun skips Solar Beam's and Solar Blade's, and a Mega Sol user counts as being in sun. The weather is read
  when the move is used, so Mega Charizard Y's Drought, set by the Mega Evolution that same turn, lets its Solar Beam
  fire at once.
- **On the next turn the release is the slot's only legal choice:** the same move at the same slot, with no switch,
  no Mega Evolution and no PP spent. MCTS branches by 1 there, and an RL action mask has one action. Handing the
  engine anything else is refused with an error that says the Pokémon is charging.
- **The charge can be lost.** If the user can't move on the release turn (sleep, freeze, full paralysis, flinch,
  confusion), or leaves the field (fainting, Roar, Whirlwind, Dragon Tail, Red Card, Eject Button), the charge is
  gone. The PP stays spent and the boost stays.
- **Solar Beam and Solar Blade hit at half power in rain, sand or snow.**
- **Editing a set** (spec 004's editor, when present), Archaludon lists Electro Shot near the top, at about 95% of its
  sets, and a random Archaludon draws it.

## Acceptance

### Cases

All three cases use the same Player 1. Archaludon is on the left, Venusaur on the right, and each side brings two, so
nobody can switch. Player 1 has 3 × 2 = 6 joint options. No case uses items, a seed or pre-played turns.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1, left | Archaludon | Stalwart | — | Electro Shot, Protect |
| Player 1, right | Venusaur | Overgrow | — | Solar Beam |

**`charge-moves`**: "Charge moves: the charge turn and the forced release (clear weather)".

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 2, left | Whimsicott | Prankster | — | Giga Drain, Protect |
| Player 2, right | Meganium | Overgrow | — | Giga Drain, Protect |

1. The opponents are dummies: Whimsicott (left) and Meganium (right), each with Giga Drain (a quarter of normal
   damage to both of yours) and Protect.
2. State 0: Analyze. Player 1 has 6 options (Archaludon: Electro Shot at either foe or Protect; Venusaur: Solar Beam
   at either foe), all in the grid.
3. Open a cell where Archaludon uses Electro Shot. It shows "Archaludon used Electro Shot!" with no comet and no
   damage, then "absorbed electricity!" and "Sp. Atk rose by 1". Venusaur shows "absorbed light!" with no boost. A
   foe's Protect that turn changes nothing.
4. Go to State 1. Archaludon's card has Sp. Atk +1 and Electro Shot at 11 PP; Solar Beam is at 11 PP.
5. State 1: Analyze. Player 1 has 1 option: both charge moves at the targets picked on State 0. No Protect.
6. Open a cell where the targets don't Protect: both moves hit, and the PP stays at 11. Solar Beam does 42-51 to
   Whimsicott or 33-40 to Meganium (more on a critical hit). Where a target Protects, that move is blocked (Re-roll
   the luck if a second Protect in a row fails).
7. State 2: Analyze. All 6 options are back.

On line 6: when Electro Shot also hits Whimsicott, a critical Electro Shot can leave it with less HP than Solar Beam's
roll. Solar Beam then knocks it out for less, 36-37 in about 1 seed in 40. That is a KO, not a lower range.

**`charge-moves-rain`**: "Charge moves in rain: Electro Shot skips the charge, Solar Beam doesn't and hits at half
power".

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 2, left | Pelipper | Drizzle | — | Tailwind, Protect |
| Player 2, right | Whimsicott | Prankster | — | Giga Drain, Protect |

Tailwind is a status move, and MCTS's root drops status moves other than Protect, so Pelipper only Protects. That is
on purpose.

1. State 0: the opponent's Pelipper leads with Drizzle, so it is raining. Pelipper only Protects; Whimsicott has Giga
   Drain and Protect. Analyze.
2. Open a cell where Archaludon uses Electro Shot at Whimsicott. It shows "absorbed electricity!", "Sp. Atk rose by 1",
   then a comet and damage the same turn.
3. In the same turn Venusaur's Solar Beam shows "absorbed light!" and does no damage: rain doesn't skip it.
4. State 1: Analyze. Venusaur is locked into Solar Beam; Archaludon has its 3 options again.
5. Open a cell where the release's target doesn't Protect. Solar Beam does half its clear-weather damage: 21-26 to
   Whimsicott (42-51 in `cases/charge-moves.json`), 46-55 to Pelipper (91-108 in clear weather).

**`charge-moves-sun`**: "Charge moves in sun: Solar Beam skips the charge, Electro Shot doesn't".

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 2, left | Torkoal | Drought | — | Solar Beam, Protect |
| Player 2, right | Whimsicott | Prankster | — | Giga Drain, Protect |

1. State 0: the opponent's Torkoal leads with Drought, so the sunlight is harsh. Torkoal has Solar Beam too;
   Whimsicott has Giga Drain. Analyze.
2. Open a cell where Venusaur's target doesn't Protect. Venusaur's Solar Beam shows "absorbed light!", then a comet and
   full-power damage the same turn (42-51 to Whimsicott). So does Torkoal's, if it used Solar Beam.
3. If Archaludon used Electro Shot, it shows "absorbed electricity!" and "Sp. Atk rose by 1" but no damage: sun
   doesn't skip it.
4. State 1: Analyze. Archaludon is locked into Electro Shot; Venusaur can aim Solar Beam at either foe again.

### Automated

1. **A unit test per ruling.** The fixtures are:
   - Archaludon (Stalwart; Electro Shot, Draco Meteor, Protect);
   - Snorlax (Thick Fat; Body Slam, Protect, Roar);
   - a Garchomp faster than Archaludon (Sand Veil; Iron Head, Protect).

   Each starts at seed 1, with a forced-luck RNG where every chance succeeds, every roll is 100 and nothing crits.
   - **Charge turn.**
     - Electro Shot does no damage and gives Sp. Atk +1. The charge holds the move and the target slot. The log has
       one move event (the move is public) and one prepare event.
     - Meteor Beam gives +1. Solar Beam gives none and still charges.
     - A foe's Protect on the charge turn logs no "protected", and the charge still happens.
     - A fully paralysed user starts nothing: no PP spent, no boost, no charge, no prepare.
   - **Weather skip.**
     - Electro Shot in rain: +1, one hit, no charge, and more than one legal choice afterwards.
     - The boost comes before the hit: in rain, Stalwart's hit is bigger than Contrary's, because Contrary turns the
       boost into a drop.
     - Solar Beam hits in sun and charges in rain.
     - A Mega Sol user's Solar Blade hits at once with no weather.
     - Charizard Mega Evolving into Y uses Solar Beam: the weather is sun and the move hits that turn.
     - Solar Beam's base-power modifier in no weather, sun, rain, sand and snow is 4096, 4096, 2048, 2048 and 2048
       (in 4096ths).
   - **Release.** Archaludon has a Snorlax on the bench and faces a Snorlax, and one charge turn has been played.
     - The only legal choice is Electro Shot at the stored slot.
     - A switch, Draco Meteor and Protect are each refused, with "charging" in the message.
     - The release hits once. The PP is 11, the charge is gone, Sp. Atk is still +1, and the choices open up again.
     - A Protect on the release turn blocks it: one "protected", the charge gone, PP 11.
     - Falling asleep (3 turns): one failure with reason "asleep", the charge gone, PP 11, Sp. Atk +1.
     - A flinch from a faster Iron Head: one failure with reason "flinch", the charge gone.
     - With a Choice Scarf, the choice lock is Electro Shot after the charge turn.
   - **Leaving.** Snorlax's Roar (priority −6, so it acts after the charge) forces Archaludon out, which clears the
     charge and opens the choices. Fainting while charging clears it too.
   - **Targeting** (doubles):
     - If the targeted foe switches out on the release turn, the Pokémon that comes into the slot is hit once and the
       one that left isn't.
     - If the targeted foe faints and its slot is emptied, the release hits the other living foe.
     - Charizard charging Solar Beam without Mega Evolving: its only legal choice is the release, and a Mega release
       is refused.
   - **Sky Attack and Encore.**
     - Aerodactyl's Sky Attack against Snorlax's Body Slam: no flinch on the charge turn, a flinch on the release,
       and a 12.5% critical-hit chance.
     - Against a Prankster Whimsicott: charge, release, then Archaludon picks Draco Meteor but is Encored first. It
       charges Electro Shot again, and the release is again its only legal choice.
2. **The catalogue.** A `charge-moves` mechanic in `data/mechanics.json` with 13 scripted cases, all running. It
   is in the catalogue test's list of modelled mechanics, so coverage demands a positive, a control and an
   interaction case.

   | id | group, kind | Setup → expect |
   |---|---|---|
   | `charge-turn` | charge, positive | Archaludon Electro Shot at Snorlax → no damage; Sp. Atk +1; it holds the charge; 1 PP spent |
   | `release` | charge, positive | the turn after the charge → it hits; no more PP; the charge is gone |
   | `release-is-forced` | charge, positive | a charging Archaludon is given another move, then a switch → both refused ("charging") |
   | `rain-skips-electro-shot` | weather, control | Electro Shot in rain → Sp. Atk +1 and it hits the same turn; nothing held |
   | `sun-skips-solar-beam` | weather, control | Venusaur Solar Beam in sun → it hits the same turn |
   | `rain-does-not-skip-meteor-beam` | weather, control | Meteor Beam in rain → it still charges |
   | `protect-blocks-release` | protect, interaction | Snorlax Protects on the release turn → blocked, the charge used up, no PP spent again |
   | `protect-does-not-stop-charge` | protect, interaction | Snorlax Protects on the charge turn → the charge happens anyway |
   | `flinch-loses-charge` | interrupt, interaction | a faster Garchomp's Iron Head flinches Archaludon on the release turn → no release, the charge lost, no PP refund |
   | `mega-charizard-y-same-turn` | weather, interaction | Charizard Mega Evolves into Y and uses Solar Beam → Drought sets sun first, so it hits that turn |
   | `release-hits-the-slot` | target, edge | doubles: Snorlax switches out of the targeted slot → Incineroar, now in the slot, takes the hit |
   | `no-mega-on-release` | charge, edge | Charizard charges Solar Beam, then asks to Mega Evolve on the release → refused |
   | `forced-out-clears` | interrupt, edge | Snorlax Roars Archaludon out after it charged → the charge is gone |

3. **The fuzz.**
   - **The games:** 150 random self-play doubles games with seeded random choices for both sides, at most 60 turns
     each.
   - **The pool:** 10 sets, each with Protect:
     - Archaludon (Electro Shot, Meteor Beam);
     - Charizard with its Y stone (Solar Beam, Sunny Day);
     - Venusaur (Solar Beam, Sleep Powder);
     - a Choice Scarf Leafeon (Solar Blade);
     - Aerodactyl (Sky Attack, Roar);
     - Drizzle Pelipper;
     - Drought Torkoal (Solar Beam);
     - Incineroar (Fake Out, U-turn);
     - Garchomp (Dragon Tail);
     - Prankster Whimsicott (Encore).
   - **The invariants,** checked every turn:
     - a charging slot has exactly one legal choice, the stored move at the stored slot;
     - a Pokémon that starts charging spent exactly 1 PP, and one whose charge ended while it stayed on the field
       spent 0;
     - no charge outlives its release turn, unless the game just ended.
   - **Pass:** nothing raises, and there are more than 50 charges and more than 30 releases.
4. **The suite.** The tests that asserted Solar Beam is unsupported (in the items and weather tests) now assert it is
   supported and that Dig is not. The whole gate passes.

## Contracts

- **The charge effect entry.** Each of the five moves has a `charge` entry in the engine's effects table:
  - `boost`: the stat changes on the charge turn (Sp. Atk +1 for Electro Shot and Meteor Beam);
  - `skip`: the weather that skips the wait (rain for Electro Shot, sun for Solar Beam and Solar Blade);
  - the weathers that halve the move's power (rain, sand and snow for Solar Beam and Solar Blade).

  Sky Attack's entry also has a raised critical-hit stage and a 30% flinch on the hit. Its PP (8) and target kind
  ("any") come from `moves.json`. Spec 008's data export carries these entries to Rust, so Rust names no move.
- **The charge state.** It lives in the Pokémon's volatiles under `charging`, as {`move`: the move id, `target`:
  [side, slot] or null}. It isn't a volatile status in the game's sense. It lives there so that switching, fainting,
  cloning, snapshots and the search key handle it with no new code; a code comment says so. One engine decision,
  **locked move**, reads it as (move, target slot) or nothing.
- **Legal choices and validation.**
  - For a charging slot, the engine's legal choices list exactly one move choice: the stored move at the stored
    slot, with no Mega and no pivot target.
  - Validation refuses anything else, including a switch, a Mega, a pivot target or another move or target, with an
    error naming the Pokémon, the move and the slot, and containing "charging".
  - Encore keeps its quiet run-time swap; this spec doesn't change it.
- **The `prepare` event.** It is a new event kind, carrying `mon` and `move`. It is logged on the charge turn right
  after the move event, before the boost.
  - Its text comes from one engine table of the game's lines, from Showdown's move texts:
    - Electro Shot "absorbed electricity!";
    - Meteor Beam "is overflowing with space power!";
    - Solar Beam and Solar Blade "absorbed light!";
    - Sky Attack "became cloaked in a harsh light!".

    A move missing from the table falls back to "is charging \<Move\>".
  - The `charging` volatile's own add and remove events are hidden from the text log.
  - The charge-turn log reads: move, prepare, boost (where there is one), then the hidden charging add.
- **Where the charge runs.** After the move event, Protean, the Choice Scarf lock and the PP spend, and before every
  target stage. On the release turn no PP is spent and the charge is cleared before the move runs. If the user can't
  move, the charge is cleared and nothing else happens.
- **Half power.** A 0.5× base-power modifier for a move whose charge entry lists the current weather. It sits in the
  same base-power chain as terrain, Sand Force and items, so it chains and rounds with them.
- **The catalogue runner.** A scripted turn can expect an error (`expect_error` with "charging"), and a case can preset
  the weather. Both already exist.
- **Docs.**
  - `docs/DECISIONS.md` gains decision 031, "Charge moves: one forced release, Showdown's rules". It covers the
    choices below and the fuzz's measured size.
  - `docs/ENGINE.md` gains a "Charge moves" paragraph in its modelled list. Its Deferred list names the
    semi-invulnerable five, in place of "Solar Beam".
  - The issue draft gets an update line: the first batch is done; still open are the explorer's charging chip and
    the second batch.
  - The weather mechanic's open note no longer lists "Solar Beam's charge turn".

**The design choices** (made in the decision form; the user's answers):
1. Scope: the five here. The semi-invulnerable five are a later issue.
2. The release turn offers exactly one legal choice.
3. Validation refuses anything else, rather than quietly swapping it as Showdown does for a move choice (Showdown
   refuses a switch). Refusing makes a bug in a UI or an agent's action mask show up at once.
4. The state is the `charging` volatile plus the locked-move decision, not one generic lock shared with Encore.
5. No evaluator weight for a charging Pokémon. The +1 Sp. Atk already counts, and the search plays the release.
6. A new `prepare` event, rather than a plain volatile event.
7. The explorer's charging chip and "forced" tag (option b) wait on a static mock-up, so they are not in this spec.

**The 14 mechanics rulings**, all following Showdown (`smogon/pokemon-showdown` master, checked 2026-11-26; the form
cites the source lines):
1. PP is spent on the charge turn only. The release costs nothing.
2. The weather is read on the charge turn, when the move is used. Rain skips Electro Shot's wait, and sun skips
   Solar Beam's and Solar Blade's (Mega Sol counts as sun). Electro Shot still gets its +1 Sp. Atk first.
3. Electro Shot and Meteor Beam raise Sp. Atk by 1 on the charge turn, and keep it even if the release never lands.
4. Solar Beam and Solar Blade hit at half power in rain, sand or snow.
5. If the user can't move on the charge turn (sleep, freeze, full paralysis, flinch, a confusion self-hit), nothing
   starts: no charge, no PP, no boost.
6. If the user can't move on the release turn, the charge is lost. The PP stays spent and the boost stays.
7. The charge turn can't be blocked or miss. Protect and accuracy apply only on the turn it hits, and a Protect then
   blocks it and uses up the charge.
8. The release goes at the slot picked on turn 1, so a Pokémon that switched into that slot takes the hit. An empty or
   fainted slot retargets with the engine's existing rule, the first living foe. Showdown picks at random; every move
   already has that difference.
9. On the release turn the user can't switch and can't Mega Evolve.
10. Leaving the field clears the charge: a forced switch (Roar, Whirlwind, Dragon Tail, Red Card, Eject Button) or
    fainting.
11. A Choice Scarf locks on the charge turn, into the same move.
12. Charge moves can be Encored. While charging, the lock comes first; afterwards Encore forces the same move, which
    charges again.
13. Sky Attack has a raised critical-hit ratio, a 30% flinch on the hit, and target "any" (any foe, or the partner).
14. The charge turn reveals the move to the opponent's belief, because "X used Y!" is logged first.

## Constraints

- **One copy of every rule (§1).** The solar weakness is keyed by the move's charge entry, never by display name. The
  original build kept a list of move names in the field calc; this rebuild must not. The prepare lines are one engine
  table that the log, the explorer and the viewer all read.
- **The release lock is the engine's.** The solver, the explorer and the random playouts get the one forced choice
  from the engine's legal choices. None of them re-implements the lock.
- **Showdown's rules.** Every ruling follows Showdown, or the conflict is written down in a decision entry.
- **Deterministic (§3).** The fuzz is seeded, and the same seeds give the same counts.
- **Errors, not crashes (§7).** The semi-invulnerable five stay unsupported with "move not modeled: \<id\>", and a
  test pins that for Dig.
- **The catalogue (§4).** The three cases above ship with the mechanic, each walked through the explorer's own
  analyze and step before hand-off.

## Non-goals

- **Dig, Fly, Dive, Bounce and Phantom Force** (semi-invulnerable on the charge turn): a later issue.
- **The explorer's charging chip and "forced" tag.** They need a static mock-up first (§8). Until then the charge
  turn shows as a move with no target, with the game's line as a note.
- **Sheer Force's boost on Electro Shot.** Only Archaludon learns the move, and it can't have Sheer Force.
- **Power Herb.** It isn't in the Champions item list.
- **A `compare_solvers` match on Archaludon and Charizard teams** (check v4 in the form, left off).

## Measures

| Measure | How | Expect about |
|---|---|---|
| Fuzz size | the 150-game fuzz, counted with a scratch script | 2,119 turns, 1,194 charge turns (prepare events), 577 Protect blocks, 148 sleep and 89 flinch failures |
| Fuzz invariants | the three checks above | 0 violations, nothing raised |
| Charge unit tests | the charge test module | about 25 tests, under a second |
| Catalogue | the `charge-moves` mechanic | 13 cases, all running |
| Gate test count | the whole suite | the original went from about 509 to 534 |

## Open questions

- **How a refused choice reads.** Default: "\<species\> is charging \<move\> and must use it at \<slot\>". Tests match
  only on "charging".
- **The explorer's charging chip.** Default: not built. It waits for the user's pick among two or three static
  mock-ups (option b was the form's default).
