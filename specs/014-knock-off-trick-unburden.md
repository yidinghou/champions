# 014 Knock Off, Trick, Unburden and the rest of the owner's sand team

Depends on 008 (Rust matches Python draw for draw) and 012 (a move or ability that needs a new rule gets its own
spec). It lets the engine play nine moves and two abilities that each need a rule the engine doesn't have yet:
- **moves:** Knock Off, Low Kick, Expanding Force, Trick, Power Trip, Bulk Up, Roost, Dire Claw and Coaching;
- **abilities:** Mirror Armor and Unburden.

With them, the owner's team (Excadrill, Salamence, Tyranitar, Indeedee, Corviknight and Sneasler) plays as written.

## Why

**The owner's team can't start a game.** `champions play mine.json` refuses it with "move not modeled: knockoff".
That's only the first refusal. Ten parts of four of its six sets aren't played:

| Pokémon | Not played today |
|---|---|
| Tyranitar | Knock Off, Low Kick |
| Indeedee | Expanding Force, Trick |
| Corviknight | Power Trip, Bulk Up, Roost, Mirror Armor |
| Sneasler | Dire Claw, Coaching, Unburden |

Excadrill, Salamence and all six items, Mega Stones included, play today.

**Spec 012 left these out on purpose.** Its rule was that a move whose effects the engine already has gets listed,
and one that needs a new rule waits for its own spec. All 11 need a new rule:
- **power that depends on something:** the target's weight (Low Kick), the user's raised stats (Power Trip), the
  terrain (Expanding Force), or whether the target holds an item (Knock Off);
- **items that move:** knocked off (Knock Off) or swapped (Trick);
- **a reaction to losing an item:** Unburden;
- **raising stats:** your own (Bulk Up) or only your partner's (Coaching);
- **healing, and losing a type for the turn:** Roost;
- **a random choice of status:** Dire Claw;
- **sending a foe's stat drop back:** Mirror Armor.

012's Non-goals list Dire Claw, Expanding Force, Knock Off, Low Kick and Roost among the most used moves still left
out, and Unburden among the abilities.

**Measured the way 012 measured.** Each species' MunchStats move and ability shares are weighted by its Pikalytics
usage, from the explorer's catalog:

| | Today | After |
|---|---|---|
| Common move slots the engine plays | 79.3% | 84.2% |
| Common ability picks it plays | 70.7% | 76.0% |
| Species whose usual set plays (top 4 moves and top ability), usage-weighted | 32.9% | 45.2% |

The biggest single gains are Unburden (4.8% of all ability picks: Slurpuff 90%, Sneasler 88%, Thievul 77%), Dire
Claw (1.3% of move slots: Sneasler 98%) and Expanding Force (1.3%: Indeedee, Meowstic and Armarouge, all 100%).
Sneasler alone has about 30% usage, and its usual set doesn't play today.

**The game's rules come from Showdown's source.** Each rule was read on 2026-12-01: `data/moves.ts`,
`data/abilities.ts`, `data/items.ts`, `data/conditions.ts`, `sim/pokemon.ts`, `sim/battle-actions.ts` and the
Champions mods. The Champions mod changes only one of the 11: Dire Claw's status chance is 30%, not the main
game's 50%. `docs/CHAMPIONS_ASSUMPTIONS.md` already lists that.

**Low Kick needs data the engine doesn't have.** Its power comes from the target's weight, and the species data has
no weights. Showdown's `data/pokedex.ts` has `weightkg` for all 380 species in the game. A Mega weighs differently
from its base form: Tyranitar is 202 kg and Mega Tyranitar 255 kg.

## Behaviour

**Building a set** (the set editor, a team file, the play screen)
- Each of the 11 can be picked by any species that learns it. The count behind "Show the N moves the engine can't
  simulate yet" drops by nine.
- `champions play mine.json`, with the owner's team as saved on 2026-12-01, opens and starts a game.
- Anything still not played is refused by name, as before.

**Watching a turn**
- **Knock Off** hits for 1.5× power when the target holds an item it can lose, then knocks the item off. A Mega
  Stone held by its own species can't be lost: no 1.5×, and the stone stays. The item comes off only if Knock Off's
  user is still standing after the hit.
- **Low Kick** gets its power from the target's weight. A Mega uses its own weight once it has Mega Evolved.

  | Target weight | Power |
  |---|---|
  | 200 kg or more | 120 |
  | 100 to 199.9 kg | 100 |
  | 50 to 99.9 kg | 80 |
  | 25 to 49.9 kg | 60 |
  | 10 to 24.9 kg | 40 |
  | under 10 kg | 20 |

- **Expanding Force,** used by a grounded Pokémon in Psychic Terrain, gets 1.5× power and hits both foes, with the
  spread move's 0.75. The terrain's own 1.3× for a grounded user's Psychic move applies as well. Anywhere else, it's
  an 80-power single-target move.
- **Trick** swaps the user's item with the target's. It fails if:
  - neither holds an item;
  - either item can't be lost (a Mega Stone held by its own species);
  - either item can't go to its new holder (a Mega Stone going to its own species).

  Protect and a Substitute block it. A Pokémon that gets a Choice Scarf locks into the next move it uses. One that
  loses its Scarf is free to pick any move.
- **Power Trip** has 20 power plus 20 for each stage its user has raised, counting every stat, accuracy and evasion.
  Lowered stages don't count.
- **Bulk Up** raises the user's Attack and Defense by 1.
- **Coaching** raises the user's partner's Attack and Defense by 1, not the user's. It fails with no partner, and it
  goes through the partner's Protect.
- **Roost** heals half the user's max HP, rounded, and fails at full HP. For the rest of that turn the user loses its
  Flying type, so a Ground move can hit it. A pure Flying type is Normal for the turn.
- **Dire Claw** has a 30% chance of a status, picked evenly among poison, paralysis and sleep. It's blocked as any
  status is: by a type that can't have it, an existing status, Misty Terrain, Electric Terrain (for sleep) and
  Safeguard.
- **Mirror Armor:** a stat drop that another Pokémon would cause its holder goes to that Pokémon instead. That covers
  Intimidate and the drops a move causes (Snarl, Icy Wind). Mirror Armor doesn't send back:
  - a drop the holder causes itself (Close Combat);
  - a drop that another Mirror Armor already sent back;
  - a drop on a stat already at −6.

  If the drop's source has fainted, the drop just doesn't happen. Mold Breaker ignores Mirror Armor.
- **Unburden** doubles its holder's Speed once its item is used up (White Herb, Focus Sash, a berry) or taken (Knock
  Off, Tricked away). The doubling lasts while it holds nothing, stops if it gets an item back, and ends when it
  switches out. Speed is re-read after every action, as today, so the doubling can change who moves next in the
  same turn.
- MCTS considers every newly playable move like any other.

## Acceptance

The damage ranges below come from today's damage calculator, at default spreads (no stat points, neutral nature),
with the new rules applied by hand. The builder walks every line and writes in the numbers it sees. At default
spreads, Speed is:
- Sneasler 140 (280 with Unburden);
- Salamence 120;
- Indeedee 115 (172 with a Choice Scarf);
- Excadrill 108 (216 with Sand Rush in sand);
- Corviknight 87;
- Tyranitar 81.

### Case: `knock-off-unburden`

Title: "Knock Off, Low Kick and Unburden: an item knocked off or used up doubles Sneasler's Speed". Seed 1, no
pre-played turns. Each side brings two.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1, left | Tyranitar | Sand Stream | — | Knock Off, Low Kick |
| Player 1, right | Excadrill | Sand Rush | — | Iron Head, Protect |
| Player 2, left | Sneasler | Unburden | White Herb | Close Combat, Protect |
| Player 2, right | Salamence | Intimidate | Salamencite | Draco Meteor, Protect |

1. State 0: sand from Tyranitar; Salamence's Intimidate lowers both Player 1 Attacks. Analyze: Tyranitar offers
   Knock Off and Low Kick at either foe. Before this spec the case didn't open: "move not modeled: knockoff".
2. Open a cell where Tyranitar uses Knock Off at Sneasler, and Sneasler doesn't Protect.
   - Knock Off hits for 1.5× (97.5 power), and Sneasler's White Herb is knocked off.
   - Sneasler's Unburden doubles its Speed from then on, and its card shows it.
3. Open a cell where Tyranitar uses Knock Off at Salamence. The hit is 65 power, and the Salamencite stays: no
   "knocked off" line. In State 1, Salamence can still Mega Evolve.
4. Low Kick at Sneasler (43 kg) has 60 power. At Salamence (102.6 kg) it has 100, and still 100 at Mega Salamence
   (112.6 kg). Fighting is resisted by both, so the hits are small, but the two powers differ.
5. Open a cell where Sneasler uses Close Combat and Tyranitar doesn't Knock Off.
   - Sneasler's Defense and Sp. Def fall, then White Herb restores them and is used up, and Unburden doubles its
     Speed.
   - In State 0, Excadrill moved before Sneasler: 216 against 140 in the sand. Go to State 1 and Analyze. Now Sneasler
     moves first, 280 against 216.

### Case: `psychic-terrain-trick`

Title: "Expanding Force in Psychic Terrain, and Trick passing a Choice Scarf". Seed 1, no pre-played turns.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1, left | Indeedee (male) | Psychic Surge | Choice Scarf | Expanding Force, Trick |
| Player 1, right | Corviknight | Mirror Armor | — | Bulk Up, Roost |
| Player 2, left | Excadrill | Sand Rush | Focus Sash | Iron Head, Protect |
| Player 2, right | Sneasler | Unburden | White Herb | Close Combat, Protect |

Corviknight has no Intimidate on purpose. An Intimidate on Player 1's side would lower Sneasler's Attack at State 0,
and its White Herb would be used up then, before Trick could take it.

1. State 0: Psychic Terrain is up. Analyze: Expanding Force is one option with no target. Trick is offered at
   either foe.
2. Open a cell where Indeedee uses Expanding Force and neither foe Protects. It hits both foes, with 1.5× power, the
   terrain's 1.3× and the spread move's 0.75. Sneasler takes four times the damage (Fighting and Poison), and
   Excadrill resists.
3. Open a cell where Indeedee uses Trick at Excadrill. Indeedee is faster (172 against 108), so the swap happens
   first: Indeedee holds the Focus Sash and Excadrill the Choice Scarf. Excadrill then uses Iron Head.
   - In State 1, Excadrill can only pick Iron Head: it's locked by the Scarf.
   - Indeedee, no longer holding the Scarf, can pick either move.
4. Open a cell where Indeedee uses Trick at Sneasler. Sneasler loses its White Herb and gets the Choice Scarf. Its
   card shows no Unburden doubling, because it holds an item again.

### Case: `corviknight-coaching`

Title: "Mirror Armor, Bulk Up, Coaching, Power Trip, Roost and Dire Claw". Seed 1, no pre-played turns. Corviknight
starts at half its HP (a case-only `hp` field).

| Side | Species | Ability | Item | Moves | Starts |
|---|---|---|---|---|---|
| Player 1, left | Corviknight | Mirror Armor | — | Bulk Up, Power Trip, Roost | half HP |
| Player 1, right | Sneasler | Unburden | — | Dire Claw, Coaching | |
| Player 2, left | Salamence | Intimidate | — | Draco Meteor, Protect | |
| Player 2, right | Tyranitar | Sand Stream | — | Earthquake, Rock Slide | |

1. State 0: Salamence's Intimidate lowers Sneasler's Attack. Corviknight's doesn't fall: a "Mirror Armor" line
   lowers Salamence's Attack instead.
2. Open a cell where Corviknight uses Bulk Up and Sneasler uses Coaching. Corviknight ends the turn at +2 Attack and
   +2 Defense, and Sneasler's own stats don't change. In State 1, Power Trip shows 100 power: 20 plus 20 × 4.
3. Open a cell where Corviknight uses Roost and Tyranitar uses Earthquake.
   - Corviknight is faster (87 against 81), so Roost comes first. It heals half its max HP and loses its Flying type
     for the turn.
   - Earthquake then hits it, super effective on Steel.
   - In a cell without Roost, Earthquake doesn't affect Corviknight.
4. Open a cell where Sneasler uses Dire Claw at Salamence. Over the cell's rolls, about 30% end with a status, split
   about evenly among poison, paralysis and sleep.

### Case: `play-sand-team` (a play case)

Title: "Play the owner's sand team". It opens with `python3 -m champions play --case play-sand-team`: the owner's
six as saved in `mine.json` on 2026-12-01, against AyushXD (`teams/meta/03-ayushxd.json`), with the engine fixed
at 4,000 iterations.
1. The team screen shows the six with no set problems.
2. Bring Tyranitar and Indeedee to lead, then Sneasler and Corviknight. Start. The game starts, and turn 1's menu
   offers Knock Off, Low Kick, Expanding Force and Trick.
3. The builder plays two turns and writes what they show.

### Automated

1. **Every new move and ability plays in both engines, with the same event log.** The parity fuzz draws from the
   larger pool and finds 0 mismatches.
2. **Knock Off:**
   - it has 1.5× power exactly when the target holds an item it can lose;
   - a Mega Stone held by its own species can't be lost, before or after Mega Evolution;
   - the item comes off only if the user is still standing after the hit (Rocky Helmet or Rough Skin can KO it
     first);
   - a knocked-off Choice Scarf frees the lock;
   - a knocked-off item starts Unburden.
3. **Low Kick:** each weight band's power, at the band edges. A Mega's weight counts once it has Mega Evolved.
4. **Expanding Force:**
   - with a grounded user in Psychic Terrain, it has 1.5× power and hits both foes with the 0.75;
   - with no terrain, or an ungrounded user (Flying type, Levitate, Air Balloon), it's 80 power at one target.
5. **Trick:**
   - the items swap;
   - each failure listed under Behaviour fails;
   - Protect and a Substitute block it;
   - a Scarf given locks its new holder's next move, and a Scarf taken frees its old holder;
   - Unburden starts when its holder loses its item, and its doubling stops when it gets one back.
6. **Power Trip:** its power counts raised stages of every stat, accuracy and evasion, and ignores lowered ones.
7. **Bulk Up and Coaching:**
   - Bulk Up raises the user's two stats;
   - Coaching raises only the partner's, fails with no partner, and goes through the partner's Protect and
     Substitute;
   - Contrary inverts either;
   - at +6 the stat doesn't rise further.
8. **Roost:**
   - it heals half the max HP, rounded, and fails at full HP;
   - the Flying type is gone until the end of the turn, and back the next;
   - a pure Flying type is Normal for the turn.
9. **Dire Claw:**
   - a 30% chance;
   - the status picked evenly among poison, paralysis and sleep;
   - each status block applies.
10. **Mirror Armor:**
    - it sends back Intimidate and a move's stat drop;
    - it doesn't send back a self-caused drop or a drop already sent back;
    - a drop from a fainted source just doesn't happen;
    - at −6 the drop fails;
    - Mold Breaker ignores it.
11. **Unburden:**
    - it starts when an item is used up or taken;
    - Speed doubles while its holder holds nothing;
    - an item regained stops the doubling;
    - switching out clears it.
12. **Spec 004's catalog checks move again.** Since 012, Unburden has been their "can't be picked" example: three uses
    in `tests/test_edit.py`. This spec makes it playable, so they move to an ability that is still not played
    (Golisopod's Emergency Exit).
13. **The gate passes,** including `champions catalogue status`.

## Contracts

- **The newly played moves and abilities:** the 11 above. Each is described in the effects table with the keys it
  needs, and implemented in both engines.
- **Species weight.** Every species in the species data carries its weight in kg, from Showdown's `pokedex.ts`
  `weightkg`. A Mega carries its own weight. The Rust export carries it too.
- **New rules, by role:**
  - **power from the target's weight:** Low Kick;
  - **power from the user's raised stages:** Power Trip;
  - **power and spread from the terrain:** Expanding Force. Its target in the menu depends on the terrain and the
    user when the turn is chosen;
  - **power from the target's item, and knocking it off:** Knock Off;
  - **swapping items:** Trick;
  - **a stat raise on the user:** Bulk Up;
  - **a stat raise on the partner only:** Coaching;
  - **a heal, and losing the Flying type until the end of the turn:** Roost;
  - **a secondary effect that picks one status at random:** Dire Claw;
  - **sending a foe-caused drop back to its source:** Mirror Armor, hooked where Clear Body is;
  - **doubling Speed after the item is lost:** Unburden, started from the one place items are used up and from the
    two places items are taken.

  Which item can be lost, and which can go to which holder, is decided in one place that Knock Off and Trick share.
- **The Rust engine** implements every rule above, draw for draw with Python. Dire Claw's two draws (the 30% chance,
  then the status) come in the same order in both.
- **Case files.** A case's Pokémon may carry `hp` and start the case with it, as play cases already do. The builder
  checks the explorer's loader passes it.
- **The catalogue** (`data/mechanics.json`) gains an entry for each new rule, with its `verify` items resolved
  against Showdown.
- **Docs:**
  - `docs/DECISIONS.md` gains entry 041: the rules above, the weight data, and Dire Claw's Champions chance;
  - `docs/ENGINE.md`'s "Modeled" section lists the 11;
  - `docs/CHAMPIONS_ASSUMPTIONS.md` records Dire Claw's 30% as modelled.

## Constraints

- **One copy of every rule (§1).**
  - Knock Off and Trick ask the same question about whether an item can be lost.
  - Unburden reacts to the item event the engine already logs, not to a list of causes.
  - Low Kick reads the species data's weight.
  - Expanding Force uses the existing grounded check and terrain boost.
  - Mirror Armor uses the stat-change hook that Clear Body and Guard Dog use.
- **Rust matches Python draw for draw (§2).**
- **Inert means inert.** None of the 11 goes on the inert list so that a team loads.
- **Refuse by name (§7).** Whatever is still not played refuses as today, naming the move or ability.
- **Cases stay clickable (§4).** If a cell a line needs isn't among the top 6, the builder trims the movesets and
  keeps the numbers the line checks.
- **The owner's per-slot experiment** (uncommitted Rust search work on 2026-12-01) is in other files. The builder
  doesn't fold it in, and doesn't overwrite it.

## Non-goals

- **Other moves on the same rules:**
  - Grass Knot (Low Kick's weight table);
  - Stored Power (Power Trip's formula);
  - Switcheroo (Trick);
  - Thief and Covet (taking an item).

  See Open questions.
- **Abilities and items that change weight** (Heavy Metal, Light Metal, Float Stone) and **Sticky Hold.** None is
  played, and a set that uses one is refused by name. So no Pokémon in a game can have one, and Knock Off and
  Trick don't need to check for them yet.
- **Choice Band and Choice Specs.** Only the Choice Scarf is played today. Trick passes whatever items the engine
  plays.
- **The engine choosing whom to Trick, or what to Knock Off, any differently from any other move.** MCTS sees them
  as moves.

## Measures

| Measure | How | Expect about |
|---|---|---|
| Moves the engine plays | the effects table | 192 before, 201 after |
| Abilities it plays (modelled or inert) | the same | 100 before, 102 after |
| Common move slots it plays | each species' MunchStats move shares, weighted by its Pikalytics usage | 79.3% before, 84.2% after |
| Common ability picks it plays | the same, for abilities | 70.7% before, 76.0% after |
| Species whose usual set plays | top 4 moves and top ability, weighted by usage | 32.9% before, 45.2% after |
| Species with a weight | the species data | 0 before, 380 after |
| Rust parity | the gate's parity run and fuzz | 0 mismatches |
| Playout speed | spec 008's speed measure | unchanged within noise |

## Open questions

The owner took every default below on 2026-12-01.

- **Expanding Force's menu.** Default: when the turn is chosen in Psychic Terrain with a grounded user, it's one
  option that hits both foes, like Hyper Voice. Otherwise it's one option per foe. If the terrain or the user's
  grounding changes before it moves, Showdown's rule decides when it moves, and the builder records how.
- **Knock Off into a Substitute.** Default: follow Showdown. As best understood, a hit that lands on the Substitute
  removes nothing. The builder reads `sim/battle-actions.ts` to confirm and records it in decision 041.
- **A sent-back drop and the source's Defiant or Competitive.** Default: follow Showdown's `onAfterEachBoost`. The
  builder records whether a drop Mirror Armor sends back sets off its source's Defiant.
- **Include the other moves on the same rules** (Grass Knot, Stored Power, Switcheroo)? Default: no, so this spec
  stays the owner's team. Each would be one listing once its rule exists, so a later spec can add them cheaply.
- **The play case's opponent.** A meta team: AyushXD, the one seed 1 draws. It brings Gengar, Archaludon, Politoed
  and Incineroar. Incineroar's Intimidate meets Mirror Armor, Politoed's rain fights Tyranitar's sand, and Gengar is
  a Ghost that Low Kick, Close Combat and Power Trip can't touch.
