# 005 The solver knows which moves are blocked

GitHub issue #30. Depends on 002, so the fix can be watched in the explorer. The working papers for it are
`docs/ISSUE_DRAFT_damage_estimate.md` and `docs/SPIKE_mcts_no_shortlist.md` (moved in by spec 001).

## Why

The solver can't simulate every move every time it decides. So it uses a quick estimate: how much of the target's HP
would this move remove? That estimate read only the **type chart**. When a move is really used, the engine also checks
abilities and items that stop it:
- some make the target immune (Levitate, Air Balloon, Bulletproof);
- some absorb the move (Volt Absorb, Water Absorb, Sap Sipper, Motor Drive);
- some pull it away from the Pokémon it was aimed at (Lightning Rod, Storm Drain).

The estimate knew none of these, so it rated blocked moves as strong. It also missed the cases that work the other
way, where a move hits although the type chart says it can't (Scrappy, Iron Ball), and rated those 0. Checked
against the engine:

| Attack | Old estimate | What really happens |
|---|---|---|
| Gyarados Earthquake → Rotom (Levitate) | removes 74% of Rotom's HP | 0 damage: Rotom is floating |
| Venusaur Sludge Bomb → Chesnaught (Bulletproof) | removes 86% | 0 damage: Bulletproof blocks it |
| Rotom Thunderbolt → Gyarados, whose partner Raichu has Lightning Rod | knocks Gyarados out | 0 damage: Raichu draws it, takes nothing and gets +1 Sp. Atk |
| Rotom Thunderbolt → Jolteon (Volt Absorb) | removes 19% | 0 damage: Jolteon heals instead |

The same estimate fed four things:
1. **Which attacks MCTS considers.** MCTS keeps a shortlist per Pokémon: the 2 attacks the estimate rates highest,
   Protect, and every switch. A blocked attack can take one of the two spots and push out a real option.
2. **The greedy test opponent.** It always uses its best-looking attack, so it repeated Earthquake into a Levitate
   Rotom every turn. That made "MCTS beats greedy" prove less than it seemed.
3. **Judging switches.** A switch scores the incoming Pokémon's best attack minus the best attack aimed at it. Rotom
   looked unsafe against an Earthquake user.
4. **Judging positions.** The "who threatens whom" term counted a blocked attack as a threat.

**Why not drop the shortlist instead?** With random playouts, the shortlist is MCTS's only use of the estimate, so a
spike tried searching every legal option (8 random positions, 5 s, one core):
- The first-turn table grew 31× (196 → 6,160 pairs). Only 11% of pairs were tried even once, against 70% with the
  shortlist.
- It lost 5–15 in 20 games to the shortlist version. A result that lopsided happens by chance only about 4% of the
  time.
- Keeping the top 3 attacks instead of 2 made no measurable difference: 19–21 in 40 games, and in 17 of 20 team pairs
  the same team won both games.

So MCTS needs a shortlist, and the shortlist has to be right.

**Why it happened.** Two pieces of code answered "does this move hit this target?" and disagreed. The engine's move
steps decided and acted at once: "Rotom has Levitate, so Earthquake misses" was mixed with writing the log, healing
Jolteon and boosting Raichu. Nothing outside the engine could ask the question without changing the battle, so the
solver went straight to the damage formula, which only knows the type chart, because in the engine it runs after the
blocking steps.

**What the original fix still got wrong** (an audit of its code; this rebuild must fix these, not copy them):
- **Four copies of the damage helper.** "The fraction of HP this hit removes, 0 if blocked, with the Scrappy and
  Iron Ball overrides" was written out four times: twice in the shortlist module (the move estimate and switch
  scoring), once in position scoring and once in the live scout. Constitution §1 exists because four copies of
  exactly this rule drifted apart.
- **Two copies of target picking.** The solver and the live page each had their own copy of the engine's target
  resolution, and both had drifted from it:
  - when the chosen target has fainted, the engine retargets to a living foe, but the copies don't;
  - the solver's copy skips the engine's single-target check before redirecting.
- **A copy per call.** The Mold Breaker check built a copy of the whole target Pokémon on every call, in the
  solver's hot path.
- **Its own list of target kinds.** Switch scoring spelled out which target kinds can hit a foe, instead of using the
  engine's.

## Behaviour

- **Studying a position in the explorer,** the Matrix offers the attacks that really land.
  - An Earthquake that only one foe can feel is offered at full value.
  - A Thunderbolt that a Lightning Rod will draw is rated 0. It is left out whenever the Pokémon has a better
    attack.
  - Playing a blocked move shows the engine's own lines, unchanged: Immune, the redirect note, the absorber's boost.
- **Tracking a real game on the live page,** the damage calc shows "no effect (immune)" for a move the target's
  ability or item blocks, instead of a damage range.
- **Watching the greedy opponent,** it stops repeating an attack the target is immune to.
- **Judging a switch,** a Levitate Rotom coming in against an Earthquake user scores as safer than a plain Rotom.
- **Adding an ability or item to the engine,** the solver, position scoring and the live calc pick it up with no
  change of their own. A sweep test checks every one automatically.
- **Reading a battle log,** nothing has changed. The engine's behaviour and logs are the same as before.

## Acceptance

### Case: `blocked-moves`

Title: "Blocked moves: the solver asks the engine who a move really hits (Air Balloon, Levitate, Lightning Rod)".
Seed 1 (the default), no pre-played turns. Each side brings two, so nobody can switch.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1, left | Garchomp | Sand Veil | — | Earthquake, Dragon Claw, Protect |
| Player 1, right | Rotom | Levitate | — | Thunderbolt |
| Player 2, left | Rhyperior | Lightning Rod | — | Weather Ball, Protect |
| Player 2, right | Metagross | Clear Body | Air Balloon | Weather Ball, Protect |

Player 1 has 3 × 2 = 6 joint options at every state the case visits. Look for:

1. The opponents are dummies: Rhyperior (Lightning Rod) on the left and Metagross (holding an Air Balloon) on the
   right, each with Weather Ball and Protect. With no weather, Weather Ball is Normal-type, so it can't touch Rotom
   (Ghost) and does 21-26 a hit to Garchomp (of 183; more on a critical hit).
2. State 0: Analyze. Player 1 has 6 options:
   - Garchomp's are Earthquake, Dragon Claw at Rhyperior and Protect.
   - Rotom's are Thunderbolt at either foe. It has no other attack, so both stay, though both are now rated 0.

   Before the fix, the estimate read only the type chart. It counted Earthquake as hitting your own Rotom and
   Metagross, with the spread cut, so it left Earthquake out and offered Dragon Claw at either foe instead.
3. Open a cell where Garchomp uses Earthquake and neither foe Protects.
   - Metagross shows Immune (Air Balloon), and so does your own Rotom (Levitate).
   - Rhyperior takes 116-138 of 190 (more on a critical hit). That is full power: only one Pokémon is really hit, so
     the spread cut doesn't apply. With the cut it would be 84-102.
   - A foe that Protects shows Protected instead.
4. Open a cell where Rotom uses Thunderbolt at Metagross and Rhyperior doesn't Protect. The step notes "Thunderbolt
   was drawn to Rhyperior (P2) (lightningrod)" and "Rhyperior (P2)'s Sp. Atk rose by 1 (stage +1)", and Rhyperior
   shows Immune.
   - Thunderbolt at Rhyperior shows the same Immune and boost, with no redirect note.
   - If Rhyperior Protects, the Thunderbolt is still drawn to it and shows Protected.
5. Go to State 1 from a cell where Rotom's Thunderbolt reached Rhyperior. Rhyperior's card shows Sp. Atk +1, and
   Metagross still holds its Air Balloon. Analyze: the same 6 options as State 0.

Line 2's "before" claim was checked against the base's shortlist code. The old estimate rated Earthquake 0.08,
Dragon Claw at Rhyperior 0.27 and at Metagross 0.16, and Thunderbolt at Metagross 0.37. The new one gives 0.66, 0.27,
0.16 and 0.

### The live page

`python3 -m champions live --team teams/sample.json`:
1. On step 1, type Rillaboom and Pelipper as their leads. Click Incineroar and Garchomp as your leads, plus any two
   more, then open the Board. Pelipper's Drizzle sets rain on its own.
2. On your Garchomp's card, click Earthquake. It is a spread move, so the target step is skipped, and a box lists
   what it hit. Beside Rillaboom it shows "calc 21–26%" (expect about this; the exact range depends on Rillaboom's
   usage set). Beside Pelipper it shows "no effect (immune)", from the type chart. Cancel.
3. On their Rillaboom's card, open the item tab and pick Air Balloon. Click Garchomp's Earthquake again: Rillaboom's
   row now shows "no effect (immune)".

The server side is checked by a unit test. On the default scout board, Earthquake into Rillaboom isn't immune. With
Rillaboom holding an Air Balloon it is immune, with a range of 0 to 0. The box itself is checked by eye.

### Automated

1. **The engine's decisions,** each on a small doubles board (seed 1):
   - Earthquake: it lands on a Thick Fat Snorlax. Against Levitate Rotom and an Air Balloon Snorlax the answer is
     "ungrounded", and against a Gyarados it is "type". It lands on an Iron Ball Skarmory.
   - Sludge Bomb into a Bulletproof Chesnaught: "bulletproof".
   - Body Slam into a Gengar lands from a Scrappy Kangaskhan, and is "type" from an Inner Focus one.
   - Thunderbolt into a Volt Absorb Jolteon: "absorbed".
   - A Mold Breaker Excadrill's Earthquake lands on a Levitate Rotom and its Thunderbolt on a Jolteon, but its
     Earthquake into an Air Balloon Snorlax is still "ungrounded".
   - A Pokémon never blocks its own move.
   - **Landing.** Extreme Speed into two grounded foes reaches both, but after Psychic Terrain starts it reaches only
     the airborne one. Earthquake into a Levitate Rotom and a Skarmory reaches neither.
   - **Redirect.** Thunderbolt at Gyarados, with a Lightning Rod Raichu as the other foe, is drawn to Raichu (cause
     Lightning Rod), and asking leaves the battle log unchanged. Shadow Ball isn't redirected.
   - **Targets.** With the chosen foe fainted, a single-target move retargets to the living foe, exactly as the
     engine's target stage does. This is new: the original copies got it wrong.
2. **Estimate vs engine, rule by rule.** The engine is the reference. Each case plays one turn of one move on a doubles
   board: the attacker plus a Dragonite partner, against the target plus a second foe (a Skarmory unless noted). The
   check compares who the engine really hit, and whether it applied the spread cut, with what the estimate says. Each
   case first asserts that the engine hit the expected set, so a case can't silently stop testing its rule.

   | Rule | Attacker → target (move) | Engine hits |
   |---|---|---|
   | Levitate | Gyarados → Rotom (Earthquake) | nobody |
   | Eelevate (Champions' Levitate-like ability) | Gyarados → Snorlax (Earthquake) | nobody |
   | Air Balloon | Gyarados → Snorlax @ Air Balloon (Earthquake) | nobody |
   | Iron Ball grounds a Flying type | Gyarados → Skarmory @ Iron Ball, Snorlax beside it (Earthquake) | Skarmory, Snorlax |
   | Iron Ball beats Levitate | Gyarados → Rotom @ Iron Ball (Earthquake) | Rotom |
   | Mold Breaker vs Levitate | Excadrill → Rotom (Earthquake) | Rotom |
   | Mold Breaker vs Air Balloon | Excadrill → Snorlax @ Air Balloon (Earthquake) | nobody |
   | Type chart: Flying | Gyarados → Gyarados (Earthquake) | nobody |
   | Type chart: lands | Gyarados → Snorlax (Earthquake) | Snorlax |
   | Bulletproof | Venusaur → Chesnaught (Sludge Bomb) | nobody |
   | Mold Breaker vs Bulletproof | Excadrill → Chesnaught (Sludge Bomb) | Chesnaught |
   | Scrappy, Normal | Kangaskhan → Gengar (Body Slam) | Gengar |
   | Scrappy, Fighting | Kangaskhan → Gengar (Close Combat) | Gengar |
   | No Scrappy | Inner Focus Kangaskhan → Gengar (Body Slam) | nobody |
   | Volt Absorb | Rotom → Jolteon (Thunderbolt) | nobody |
   | Motor Drive | Rotom → Emolga (Thunderbolt) | nobody |
   | Water Absorb | Gyarados → Vaporeon (Hydro Pump) | nobody |
   | Sap Sipper | Venusaur → Gogoat (Giga Drain) | nobody |
   | Mold Breaker through an absorb | Excadrill → Jolteon (Thunderbolt) | Jolteon |
   | Lightning Rod on the foe side | Rotom → Gyarados, Raichu as second foe (Thunderbolt) | nobody |
   | Lightning Rod on our own ally | Rotom → Gyarados, Raichu as Rotom's partner (Thunderbolt) | nobody |
   | Storm Drain | Gyarados → Snorlax, Storm Drain Skarmory beside it (Hydro Pump) | nobody |
   | Mold Breaker vs Lightning Rod | Excadrill → Gyarados, Raichu beside it (Thunderbolt) | Raichu (drawn, not absorbed) |
   | Stalwart ignores Lightning Rod | Archaludon → Gyarados, Raichu beside it (Thunderbolt) | Gyarados |
   | A spread move isn't redirected | Gyarados → Snorlax, Storm Drain Skarmory beside it (Surf) | Snorlax and Gyarados's own Dragonite |
   | Spread cut only when 2+ are hit | Gyarados → Levitate Rotom, Snorlax beside it (Earthquake) | Snorlax, with no spread cut |
   | Psychic Terrain stops priority | Snorlax → Snorlax, Psychic Surge Skarmory beside it (Extreme Speed) | nobody |
   | Pixilate | Sylveon → Gengar (Body Slam) | Gengar |
   | Weather Ball takes the weather's type | Drought Snorlax → Gengar (Weather Ball) | Gengar |
   | Weather Ball with no weather | Thick Fat Snorlax → Gengar (Weather Ball) | nobody |

3. **The sweep.**
   - **Moves:** 12 of them: Earthquake, Surf, Rock Slide, Thunderbolt, Hydro Pump, Giga Drain, Sludge Bomb, Shadow
     Ball, Body Slam, Close Combat, Extreme Speed, Weather Ball.
   - **Who uses them:** a Thick Fat Snorlax at a Cursed Body Gengar.
   - **What varies:** every modelled and inert ability, in turn, on the attacker, the target and the second foe, and
     every modelled item on the attacker and the target. Runs where the attacker never moves are skipped.
   - **Pass:** the estimate and the engine never disagree, and over 4,000 single turns are checked.

   A failure prints the first 15 disagreements. Expect about 5,000 turns and 0 disagreements.
4. **The test catches the bug.** A scratch mutation check undoes the fix in two ways: the estimate treats every
   listed target as reached, or it ignores redirection. Each must make check 2 or 3 fail.
5. **Scores.** These use a board of Snorlax and Dragonite (with a Rotom on the bench) against an Earthquake Gyarados
   and a Skarmory:
   - Gyarados's best attack into a Levitate Rotom is 0.
   - Switching in a Levitate Rotom scores higher than switching in a plain Rotom.
   - Incineroar's Fake Out into a Gengar is rated 0, with no priority bonus.
6. **Position scoring.**
   - Earthquake into a Levitate Rotom is no threat, and a Scrappy Body Slam into a Gengar is one.
   - The score cache tells apart a Levitate Rotom from a plain one, an Air Balloon Snorlax from a plain one, and a
     Life Orb attacker from an itemless one (the Life Orb one threatens more).
7. **Live scout.** Earthquake into Rillaboom is not immune. With Rillaboom holding an Air Balloon it is immune,
   with a range of 0 to 0.
8. **Nothing else changed.** Every existing test passes unedited, so the engine's behaviour and logs are as before.
   The explorer's seeded-case test opens `blocked-moves`.

## Contracts

**Shared engine decisions, by role.** Each is a pure function: it changes nothing, logs nothing and rolls nothing.
The engine's own move stages call it and then act (log, heal, boost) as before. The solver, the live page and
position scoring call the same function.
- **Blocked:** (the user, the move as it will be used, a target) → why the move does nothing to that target, or
  nothing:
  - "absorbed": an absorbing ability eats it, unless the user's Mold Breaker turns the ability off;
  - "bulletproof": a bullet move into Bulletproof, unless Mold Breaker;
  - "ungrounded": a Ground move into a target that isn't grounded and isn't Flying. Levitate counts unless Mold
    Breaker; Air Balloon counts even through Mold Breaker; Iron Ball grounds;
  - "type": the type chart, with Scrappy's and Iron Ball's overrides.

  The user never blocks its own move. Absorbing is checked before immunity, which is the engine's step order.
- **Absorbed by:** (the user, the move, a target) → the absorbing ability's effect (which stat it boosts, or the
  heal), or nothing.
- **Redirected to:** (the battle, the user, the move, the aimed-at target) → who really takes it, and why: Follow Me,
  Rage Powder, Lightning Rod, Storm Drain or nothing. Only in doubles, only single-target moves, never for a
  Stalwart user. The engine's rules apply: the latest Follow Me user wins; Rage Powder skips Grass types and Overcoat
  holders; the fastest Lightning Rod or Storm Drain holder wins, on either side.
- **Targets:** (the battle, the user, a move choice, the move as used) → the Pokémon the move is aimed at, by its
  target kind, after retargeting a fainted or empty choice to a living foe and after redirection. This is the
  engine's target stage as a decision. The stage calls it and then logs the redirect or the "no target" failure.
- **Landing:** (the battle, the user, the move as used, the Pokémon it is aimed at) → those it really reaches, in the
  engine's step order: Psychic Terrain (priority moves at grounded foes), then absorb, then immunity.
- **The move as used:** the move's data after -ate abilities and Weather Ball have set its type. This is the engine's
  existing adjustment, which the estimate also uses.
- **Hit damage:** (the user, a target, the move as used, the roll, whether the spread cut applies, plus the battle
  context the live calc passes: weather, doubles) → the damage one hit does, with the Scrappy and Iron Ball overrides
  applied, and 0 when Blocked says so. It is the one place the estimate, switch scoring, position scoring and the
  live calc get damage. The damage formula itself stays type-chart-only and engine-free, because the engine runs it
  after the blocking stages have already removed blocked targets.

**What each user does with them.**
- **The move estimate** (the MCTS shortlist and the greedy opponent). It takes Targets, then Landing. Each target
  really reached counts its fraction of HP removed (average roll, times accuracy, capped at 1), positive for a foe and
  negative for an ally. The spread cut (0.75×) applies only when 2 or more are really hit. The priority bonus applies
  only if something is hit. Status moves still return "no estimate", as before.
- **Switch scoring.** The incoming Pokémon's best attack at the foes, minus the foes' best attack at it. It skips
  blocked targets. It doesn't redirect, because the incoming Pokémon isn't on the field yet, so the holders would be
  wrong. It uses the engine's set of target kinds that can hit a chosen foe.
- **Position scoring.** It uses Blocked and the overrides, but doesn't look at the board, so redirection and terrain
  stay out. Its cache key includes the attacker's item and the target's ability and item. The cache has a fixed
  bound with an eviction rule. The original was a global table wiped whenever it passed 200,000 entries.
- **The live scout's calc,** `POST /api/scout`. The reply's shape is unchanged. A blocked move's calc entry has
  `immune: true`, `lo` and `hi` 0, and no KO chance. The page's text for it is "no effect (immune)". The live page's
  "who does this move hit" names come from Targets.

**Docs.**
- `docs/DECISIONS.md` gains a numbered entry, the next free number after 031, for the shared rulebook. It records:
  what the estimate, switch scoring, position scoring and the live calc each use; the spread-cut rule; the spike's
  conclusion; and the measures below.
- The issue draft is marked done. Its follow-ups are filed as issues, and its citations move into that entry (§10).
- `docs/ENGINE.md` says where the shared decisions live.

## Constraints

- **One copy of every rule (§1).** One hit-damage helper replaces all four copies. One target decision serves the
  engine, the solver and the live page. Switch scoring uses the engine's target kinds and defines none of its own.
- **Pure decisions.** None may log, heal, boost, roll or change any state, and asking one leaves the battle log
  byte-for-byte unchanged (a test asserts this for Redirect).
- **The hot path.** The shortlist is built at every new MCTS node. The Mold Breaker check must not copy the target
  Pokémon; it decides from the abilities and items directly.
- **The engine is the reference.** Where the estimate and the engine disagree, the estimate is wrong. The tests play
  the real engine rather than restating its rules.
- **No engine behaviour change.** Logs and outcomes are identical before and after, and the existing suite passes
  unedited.
- **The calc stays engine-free.** `calc/` never imports the engine, so the blocked check lives beside the engine's
  decisions, not in the damage formula.

## Non-goals

- **The root filter anticipating switches** (`docs/ISSUE_DRAFT_root_filter_switches.md`). A move that is good only
  against the Pokémon about to switch in is still cut. That is a separate roadmap item.
- **Mold Breaker vs Lightning Rod and Storm Drain.** The engine still redirects through Mold Breaker (a TODO in its
  redirect rules). The estimate follows the engine, so fixing the engine later fixes both.
- **The live scout's -ate abilities, Weather Ball typing and redirection.** It stays a one-attacker, one-target
  calculator.
- **Checking the engine's spread-cut rule against Showdown.** The catalogue's `spread-with-protect` case is still
  marked "verify".
- **Renaming the estimate** (it reads like the Pressure ability) and **making the greedy opponent smarter or
  repeatable.** Both are separate cleanups.
- **Removing or lengthening the shortlist.** The spike settled that (see Why).

## Measures

| Measure | How | Expect about |
|---|---|---|
| Parity sweep | check 3 | about 5,000 single turns, **0 disagreements** |
| The four examples (Why) | the estimate, before and after | 0.74, 0.86, 1.00 and 0.19 before; all 0 after |
| No-ability Rotom control (Gyarados Earthquake, Dragonite partners) | the estimate, before and after | 92 → 122 of 125 HP: the spread cut no longer applies when only Rotom can be hit |
| Shortlist build time | old vs new in one process, alternating runs, 8 random positions × 2 sides | 249 → 320 µs per call (+28%) |
| MCTS speed | 1,500 iterations on 3 positions, old vs new alternating | 517 → 474 iterations/s (−8%) |
| The spike (context, not rerun) | 8 positions, 5 s, one core | no shortlist: 31× the first-turn pairs, 11% tried, lost 5–15; top 3 vs top 2: 19–21 |

The speed numbers are from the original fix, which still had the copies above. Record what the rebuild measures. If
the single helper and the copy-free Mold Breaker check make it faster, say so.

## Open questions

- **Where the hit-damage helper lives.** Default: beside the engine's decisions, so the solver and the live scout
  both import it from the engine. The calc can't hold it, because it can't import the engine.
- **Should the live page's "who it hits" names show redirection?** Default: yes. They come from Targets, which
  includes Follow Me and Lightning Rod as the board stands.
- **Does the blocked-moves case need a Volt Absorb line?** Default: no. With Lightning Rod beside it, a redirect
  always comes first. Volt Absorb is covered by check 2.
