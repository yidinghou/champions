# 012 Flare Blitz, Rough Skin and the common moves the engine already knows

Depends on 004 (the set editor offers only what the engine plays) and 008 (Rust matches Python draw for draw). It
lets the engine play Flare Blitz, Darkest Lariat, Rough Skin, Rock Head and 94 more moves whose effects it already
has. It also fixes two freeze rules found on the way.

## Why

**Incineroar can't pick Flare Blitz and Garchomp can't pick Rough Skin.** That isn't about secondary effects.
Flare Blitz's 10% burn is a secondary effect, and those already work (Flamethrower). Its recoil already works
too (Double-Edge). Rough Skin means "a contact hit costs the attacker 1/8 of its max HP", and Rocky Helmet already
does the same thing at 1/6. They're missing for a simpler reason: the engine plays only the moves and abilities its
effects table lists, and these two were never added. Anything else is refused by name ("move not modeled:
flareblitz", "ability not modeled: roughskin"), and the set editor hides it (spec 004).

**The list grew one test case at a time, not by usage.** Each species' MunchStats move and ability shares,
weighted by its Pikalytics usage:

| | Today |
|---|---|
| Moves the engine plays | 96 of 510 |
| Common move slots it can play | 54% |
| Common ability picks it can play | 66% |
| Species whose usual set plays (top 4 moves and top ability), usage-weighted | 4% |

**The meta teams show what it costs.** Spec 010's 48 meta sets were fitted to what the engine played. Only 3 of the
48 use their usual moves.
- **Incineroar** (3 teams) runs Snarl and Protect instead of Flare Blitz and Darkest Lariat.
- **Garchomp** (5 teams) runs Sand Veil instead of Rough Skin. It also runs Flamethrower, Draco Meteor and Dragon
  Tail, because its usual Power Gem isn't played.
- **Sylveon** (3 teams) runs Weather Ball, Body Slam and Yawn instead of Hyper Voice and Quick Attack.

**93 of the missing common moves need no new rule.** Their effects are ones the engine already has: plain damage,
priority, a chance of a status or a stat drop, flinch, recoil, drain, self-drops, high crit, fixed multi-hit and
never-miss. The most used are Hyper Voice (Sylveon 100%), Heat Wave (Charizard 93%), Dragon Pulse, Psychic, High
Horsepower, Flash Cannon, Moonblast, Leech Life, Earth Power, Kowtow Cleave, Dazzling Gleam and Power Gem. Hyper
Voice also needs nothing new, because a sound move already goes through a Substitute.

**Two freeze rules are wrong today, and Flare Blitz would expose both:**
- **No move can thaw its own frozen user.** Python's freeze check looks for a move field that nothing sets. The data
  calls it the `defrost` flag. The Rust engine has no check at all. That's harmless only because no move the engine
  plays has the flag. Flare Blitz has it, and Rust would then draw a thaw roll that Python skips.
- **A Fire attack doesn't thaw a frozen target.** In the game it does. Today a frozen Pokémon hit by Flamethrower
  stays frozen.

Only Ice types are immune to freezing, so a frozen Incineroar can happen in a real game.

**Recoil rounding is an open item.** The catalogue's recoil entry asks whether recoil is floored or rounded. The
engine takes "33%" as a floored third. If Showdown rounds 33/100 of the damage instead, some rolls change: a 47 hit
gives 16 recoil, not 15.

## Behaviour

**Building a set** (the set editor, a team file, the play screen)
- Incineroar can pick Flare Blitz and Darkest Lariat. Garchomp can pick Rough Skin and Power Gem. Sylveon can pick
  Hyper Voice and Quick Attack. The "Show the N moves the engine can't simulate yet" count drops to match.
- A set using anything the engine still doesn't play is refused by name, as before.

**Watching a turn**
- Flare Blitz shows its damage, then the recoil. The recoil is a third of the damage dealt, rounded as the game
  rounds it. Into a Rough Skin holder, a "Rough Skin" line costs the attacker 1/8 of its max HP before the recoil.
- A Rock Head user takes no recoil.
- Darkest Lariat does the same damage whatever the target's Defense stage.
- A frozen Pokémon that uses Flare Blitz thaws and attacks. A frozen Pokémon hit by a damaging Fire move thaws.
- MCTS considers every newly playable move like any other.

## Acceptance

The damage ranges below come from today's damage calculator, at default spreads (no stat points, neutral nature).
The builder walks every line and corrects any that isn't true.

### Case: `flare-blitz-rough-skin`

Title: "Flare Blitz and Rough Skin: recoil, the contact chip, and Rock Head". Seed 1, no pre-played turns. Each side
brings two, so nobody can switch. The two Garchomps differ only in their ability.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1, left | Incineroar | Intimidate | — | Flare Blitz, Protect |
| Player 1, right | Arcanine-Hisui | Rock Head | — | Flare Blitz, Protect |
| Player 2, left | Garchomp | Rough Skin | — | Flamethrower, Protect |
| Player 2, right | Garchomp | Sand Veil | — | Flamethrower, Protect |

1. State 0: Analyze. Each Player 1 Pokémon offers Flare Blitz at either Garchomp, and Protect. Before this spec the
   case didn't open: "move not modeled: flareblitz".
2. Open a cell where both Player 1 Pokémon use Flare Blitz at the left Garchomp (Rough Skin), and it doesn't
   Protect.
   - The Garchomps move first. Flamethrower does 16-19 to Incineroar (of 170) or 8-10 to Arcanine (of 170), and
     can't burn either.
   - Arcanine (110 Speed against Incineroar's 80) hits next: 39-47 to Garchomp (of 183), more on a crit. Then
     "Rough Skin" costs Arcanine 21 HP. There's no recoil line, because of Rock Head.
   - Incineroar's Flare Blitz does 39-47, Rough Skin costs it 21, and then recoil costs it 13-16.
3. Open a cell where Incineroar uses Flare Blitz at the right Garchomp (Sand Veil). It does 39-47 and Incineroar
   takes 13-16 recoil, with no Rough Skin line.
4. Click the left Garchomp's ability. Sand Veil and Rough Skin can both be picked. Click one of Incineroar's moves:
   Flare Blitz and Darkest Lariat are offered.

### Case: `darkest-lariat`

Title: "Darkest Lariat ignores the target's stat stages". Seed 1, no pre-played turns. Fire Lash always lowers
Defense, so a single turn shows the drop and Darkest Lariat ignoring it. Azumarill resists Dark and Fire, and Thick
Fat halves Fire again, so the top cells aim at Sharpedo.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1, left | Incineroar | Intimidate | — | Darkest Lariat, Night Slash |
| Player 1, right | Salazzle | Oblivious | — | Fire Lash, Protect |
| Player 2, left | Sharpedo | Rough Skin | — | Poison Jab, Protect |
| Player 2, right | Azumarill | Thick Fat | — | Ice Beam, Protect |

1. State 0: Analyze. Intimidate lowered both foes' Attack on entry.
2. Open a cell where Salazzle uses Fire Lash and Incineroar uses Darkest Lariat, both at Sharpedo, and Sharpedo
   doesn't Protect.
   - Salazzle moves first. Fire Lash does 36-42 to Sharpedo (of 145), and Sharpedo's Defense falls 1. Rough Skin
     costs Salazzle 17 (of 143).
   - Darkest Lariat then does 54-64, the same as at full Defense, and Rough Skin costs Incineroar 21 (of 170).
3. Open the cell that has Night Slash instead of Darkest Lariat. After the drop, Night Slash does 66-78; without the
   drop it does 45-53. If Darkest Lariat didn't ignore the drop, line 2 would read 81-96.
4. In any cell, Poison Jab does 26-31 to Incineroar or 17-21 to Salazzle. Salazzle can't be poisoned.

### Case: `thaw`

Title: "Thawing: Flare Blitz thaws its frozen user, and a Fire hit thaws a frozen target". Seed 1, no pre-played
turns. Incineroar and Garchomp start the case frozen.

| Side | Species | Ability | Item | Moves | Starts |
|---|---|---|---|---|---|
| Player 1, left | Incineroar | Intimidate | — | Flare Blitz, Protect | frozen |
| Player 1, right | Houndoom | Unnerve | — | Flamethrower, Protect | |
| Player 2, left | Garchomp | Sand Veil | — | Flamethrower, Protect | frozen |
| Player 2, right | Azumarill | Thick Fat | — | Ice Beam, Protect | |

1. State 0: the cards show Incineroar and Garchomp frozen.
2. Open a cell where Incineroar uses Flare Blitz. Its step shows it thawing by its own move, and then the hit lands:
   39-47 to Garchomp (of 183) or 23-27 to Azumarill (of 175), followed by recoil. No Flare Blitz cell shows
   "couldn't move · frozen".
3. Open a cell where Incineroar Protects. It stays frozen ("couldn't move · frozen") unless it wins the 25% thaw
   roll, as before.
4. Open a cell where Houndoom uses Flamethrower at Garchomp, and Garchomp "couldn't move · frozen" earlier in the
   turn. Flamethrower does 32-38 (of 183), and Garchomp thaws. Before this spec, Garchomp stayed frozen.
5. Go to State 1 from that cell. Garchomp's card no longer shows it frozen.

### Case: `common-moves`

Title: "The two most used moves the engine didn't play: Hyper Voice and Heat Wave". Seed 1, no pre-played turns.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1, left | Sylveon | Pixilate | — | Hyper Voice, Protect |
| Player 1, right | Charizard | Blaze | — | Heat Wave, Protect |
| Player 2, left | Garchomp | Sand Veil | — | Flamethrower, Protect |
| Player 2, right | Meganium | Overgrow | — | Giga Drain, Protect |

1. State 0: Analyze. Both moves hit both foes, so each is one option with no target. Before this spec the case didn't
   open: "move not modeled: hypervoice".
2. Open a cell where neither foe Protects.
   - Heat Wave (Charizard moves before Sylveon) does 24-29 to Garchomp (of 183) and 84-102 to Meganium (of 155). Each foe has
     a 10% chance of a burn. If Heat Wave misses one foe (it has 90% accuracy), the other takes more, because a
     spread move that hits one target isn't reduced.
   - Hyper Voice (Fairy through Pixilate) does 114-134 to Garchomp and 49-58 to Meganium.
3. Click one of Sylveon's moves. Hyper Voice and Quick Attack are offered. Hyper Beam is still behind "Show the N
   moves the engine can't simulate yet".

### Automated

1. **Every listed move plays.** Each move in the list under Contracts plays a turn in both engines with the same
   event log. The parity fuzz draws from the larger move pool and finds 0 mismatches.
2. **Rough Skin:**
   - it takes 1/8 of the attacker's max HP, at least 1, for each contact hit, so every hit of a multi-hit move
     counts;
   - it does nothing on a non-contact hit (Earthquake), to a Magic Guard attacker, or when the hit lands on a
     Substitute;
   - it still triggers when the hit knocks the holder out;
   - it runs before or after Rocky Helmet in the game's order (see Open questions).
3. **Rock Head:** no recoil from any recoil move. Life Orb still costs HP, because that isn't recoil.
4. **Recoil:** every recoil move uses the game's fraction and rounding, at least 1, from the damage actually dealt.
   A Double-Edge, Wave Crash or Flare Blitz hit of 47 gives the recoil the decision records.
5. **Thaw:**
   - a frozen user of a move with the `defrost` flag thaws and draws no thaw roll, in both engines;
   - a damaging Fire move that hits a frozen target thaws it;
   - Will-O-Wisp, a missed Fire move and a Fire move blocked by Protect don't.
6. **Darkest Lariat:**
   - its damage is the same at any Defense stage from −6 to +6;
   - the user's own Attack stage still counts;
   - the target's evasion stage is ignored.
7. **Sound through a Substitute.** Hyper Voice, Boomburst and Clanging Scales hit the Pokémon behind a Substitute,
   which stays up. This works today through the existing rule; the check keeps it from regressing.
8. **Spec 004's catalog check moves.** Its line "Rough Skin can't be picked" moves to an ability the engine still
   doesn't play (Sneasler's Unburden). That is the one test this spec edits, apart from any recoil expectation the
   rounding decision changes.
9. **The gate passes,** including `champions catalogue status`.

## Contracts

- **The newly played moves:** the 93 common ones, plus Fire Lash for the `darkest-lariat` case. Each is described
  in the effects table only with effects the engine already has.
  - **Plain damage:** Hyper Voice, Dragon Pulse, High Horsepower, Dazzling Gleam, Power Gem, X-Scissor, Power Whip,
    Drill Peck, Boomburst, Seed Bomb, Megahorn.
  - **Never miss:** Kowtow Cleave, Aura Sphere, Shadow Punch.
  - **Priority:** Aqua Jet, Quick Attack, Ice Shard, Bullet Punch, Shadow Sneak, Vacuum Wave, Mach Punch,
    Accelerock, Jet Punch.
  - **A chance of a status:** Heat Wave, Zap Cannon, Ice Punch, Thunder Punch, Fire Punch, Gunk Shot, Fire Blast,
    Nuzzle, Poison Fang.
  - **A chance of a stat drop:** Psychic, Flash Cannon, Moonblast, Earth Power, Focus Blast, Spirit Break, Mystical
    Fire, Liquidation, Icy Wind, Struggle Bug, Energy Ball, Play Rough, Bug Buzz, Rock Tomb, Crunch, Electroweb,
    Drum Beating, Bitter Malice, Trop Kick, Razor Shell, Low Sweep, Lunge, Apple Acid, Iron Tail, Fire Lash.
  - **A chance to flinch:** Dark Pulse, Icicle Crash, Air Slash, Waterfall, Extrasensory, Zen Headbutt, Bite,
    Mountain Gale, Dragon Rush.
  - **Drain:** Leech Life, Drain Punch, Draining Kiss, Bitter Blade, Horn Leech.
  - **Recoil:** Wave Crash, Brave Bird, Light of Ruin, Wild Charge.
  - **Drops the user's own stats:** Overheat, Armor Cannon, Clanging Scales, Leaf Storm, Superpower, Headlong Rush,
    Hammer Arm, Ice Hammer.
  - **High crit:** Drill Run, Shadow Claw, Psycho Cut, Leaf Blade, Aqua Cutter, Crabhammer, Cross Chop, Slash.
  - **Fixed multi-hit:** Dual Wingbeat, Twin Beam, Icicle Spear.

  If checking a move against Showdown shows it needs something the engine lacks, it leaves the list. The builder
  records it under Gaps.
- **New rules, by role:**
  - **Flare Blitz:** recoil, a 10% burn, and the thaw by its own move;
  - **Darkest Lariat:** the damage calculation ignores the target's Defense and evasion stages. The solver's damage
    estimate gets this from the same calculator;
  - **Rough Skin:** a modelled ability, hooked where Rocky Helmet is;
  - **Rock Head:** a modelled ability that stops recoil;
  - **thawing its own user:** read from the move data's `defrost` flag, not from a list of names;
  - **thawing a target:** any damaging Fire move that hits.
- **The Rust engine.** The data export carries the new moves on its own. Rust implements Rough Skin, Rock Head, both
  thaw rules, the recoil rounding and the stage-ignoring calculation, draw for draw with Python.
- **Case files.** A case's Pokémon may carry `status` (`brn`, `par`, `psn`, `tox`, `slp` or `frz`) and start the
  case with it. The loader already passes it to the engine. The explorer's card shows it.
- **The catalogue** (`data/mechanics.json`):
  - a new entry for abilities that hurt a contact attacker (Rough Skin), with its `verify` items resolved against
    Showdown;
  - recoil: the rounding open item resolved, and Rock Head cases added;
  - major status: the two thaw rules;
  - stat stages: moves that ignore the target's stages.
- **Docs.**
  - `docs/DECISIONS.md` gains entry 039: recoil follows the game's rounding, both thaw rules, and the rule for this
    list (a common move whose effects the engine already has gets listed, and a move that needs a new rule waits
    for its own spec). It records the measures below.
  - `docs/ENGINE.md`'s "Modeled" section gains Rough Skin, Rock Head, the thaw rules and stage-ignoring.

## Constraints

- **One copy of every rule (§1).** The freeze check and the thaw-by-move rule read the same move flag. Rough Skin
  uses the same hit hook as Rocky Helmet. Darkest Lariat's rule lives in the one damage calculator.
- **Rust matches Python draw for draw (§2).** A defrost move draws no thaw roll in either engine, and recoil rounds
  the same in both.
- **Inert means inert.** No ability is added to the inert list so that a team loads. Rough Skin and Rock Head are
  modelled.
- **Refuse by name (§7).** Whatever is still unplayed refuses as today, naming the move or ability.
- **Cases stay clickable (§4).** If a cell a line needs isn't among the top 6, the builder trims the movesets and
  keeps the numbers the line checks.

## Non-goals

- **The inert list is wrong too, which is a separate problem:** a wrong answer, not a refusal. 10 of its 13
  abilities do something the engine already models:
  - Good as Gold (Gholdengo, 14% usage) should block Parting Shot, Will-O-Wisp and Taunt;
  - Blaze and Overgrow should power up their moves at 1/3 HP or less;
  - Justified should raise Attack when a Dark move hits;
  - Unaware should ignore stat stages;
  - Quick Feet, Merciless, Anger Point, Cursed Body and Pressure also have effects.

  Spec 013 should fix those. Unaware shares Darkest Lariat's rule.
- **Moves that need a new rule**, most used first: Helping Hand, Sucker Punch, Grassy Glide, Dire Claw, Expanding
  Force, Knock Off, Swords Dance, Nasty Plot, Calm Mind, Last Respects, Low Kick, Throat Chop, Perish Song, Eruption,
  Hyper Beam and Roost. Also left out:
  - Scald and Matcha Gotcha, which thaw a target with a non-Fire move;
  - Muddy Water and Night Daze, whose accuracy drop would make Keen Eye's place on the inert list wrong;
  - Parabolic Charge, whose spread drain is an open catalogue item.
- **Abilities that need a new rule:** Unburden, Emergency Exit, Armor Tail, Stamina, Flame Body, Flower Veil,
  Hospitality, Flash Fire and others.
- **Iron Barbs.** It's the same rule as Rough Skin, but no species in this game has it.
- **Refitting the meta teams' sets.** See Open questions.

## Measures

| Measure | How | Expect about |
|---|---|---|
| Moves the engine plays | the effects table | 96 before, 192 after |
| Abilities it plays (modelled or inert) | the same | 98 before, 100 after |
| Common move slots it plays | each species' MunchStats move shares, weighted by its Pikalytics usage | 54% before, 80% after |
| Common ability picks it plays | the same, for abilities | 66% before, 71% after |
| Species whose usual set plays | top 4 moves and top ability, weighted by usage | 4% before, 33% after |
| Meta sets whose usual moves play | spec 010's 48 sets | 3 before, 27 after |
| Rust parity | the gate's parity run and fuzz | 0 mismatches |
| Playout speed | spec 008's speed measure | unchanged within noise |

## Open questions

- **Recoil rounding.** Default: follow Showdown's source for the recoil calculation, as best remembered "33/100 of
  the damage, rounded, at least 1". Change every recoil move, in both engines, and record the result in decision
  039. A 47 hit then gives 16, not 15.
- **Rough Skin and Rocky Helmet on the same hit.** Default: Showdown's handler order. As best remembered, the ability
  runs first. Today both engines run the item first.
- **Does a Fire hit thaw in Champions?** Default: yes, as in the main games, unless the Champions mod or
  `docs/CHAMPIONS_ASSUMPTIONS.md` says otherwise. Add a row there either way.
- **Refit the meta teams to their usual sets?** Default: no. Spec 010 isn't built, and its table of sets is its own
  contract. Record the count (27 of 48) so the owner can decide when 010 is built.
- **Include moves with almost no usage** (Fire Lash, Shadow Punch, Horn Leech and others)? Default: yes. They need
  the same check as the rest, and the `darkest-lariat` case needs Fire Lash.
