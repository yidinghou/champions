# Battle engine

A deterministic doubles/singles battle engine and calculator, built from the mechanic catalogue in
`data/mechanics.json`. Design and tradeoffs: issue #25. Build checklist and gates: `docs/BUILD_PLAN.md`.
Status: initial stubs; the mechanics listed under "Modeled" work, everything else raises `Unsupported`.

## Idea

A game is a function of (teams, seed, choices). Same inputs, same event log. Everything else is derived.
All randomness goes through `engine/rng.py`; ordering never depends on dict or set iteration.

## Layout

```
src/champions/
  calc/        typechart.py damage.py field.py items.py   pure functions, never import engine/ (field.py: grounded, weather and terrain
               modifiers; items.py: type boosts, Life Orb, Expert Belt, resist berries, Light Ball;
               abilities.py: Huge Power, Tough Claws, -ate, Thick Fat, Multiscale and the other damage abilities)
  engine/
    state.py       Mon, Side, Battle; mutators log events
    actions.py     Move, Switch (frozen, serialisable)
    rng.py         Rng, ForcedRng, LabeledRng (tests force outcomes by label)
    events.py      Event; EVENT_KINDS and HOOK_NAMES (single source of truth)
    teams.py       build teams from specs + data/champions.json + stats.level50
    labels.py      display names a UI shows: abilities, field conditions, lasting effects
    effects_table.py  hand-written effects per move/ability (moves.json only has prose)
    hooks.py       registry: @on(hook, "effect:<key>" | "ability:<id>")
    stages.py      change_stat(): stat changes go through on_try_boost
    turn.py        order_actions (kind, priority, Speed, seeded ties), residuals
    game.py        start, play_turn, validate, run_to_end
    pipeline/      one move as fixed stages; each logs why it stopped a target
    volatiles.py   confusion, Taunt, Encore, Disable, Leech Seed, trapping
    handlers/substitute.py + pipeline/substitute.py   Substitute and Shed Tail (the decoy is mon.volatiles["substitute"] = {hp})
    pivot.py       pivot moves (U-turn, Baton Pass...) and forced switches (Dragon Tail, Roar...)
    mega.py        Mega Evolution: stone -> form, once-per-side rule, the form change
    items.py       held items: which are modeled, consume(), Update checks, Focus Sash/Band
    redirect.py    Follow Me, Rage Powder, Lightning Rod, Storm Drain redirection; type-absorbing abilities
    (handlers/protect.py, pipeline/protect.py: Protect family, Wide Guard, Quick Guard; screens.py also holds Safeguard)
    screens.py     side conditions: Reflect, Light Screen, Aurora Veil, Tailwind (state in side.conditions)
    arena.py       weather and terrain: state in battle.arena, setting, residuals, speed, blocks
    status.py      major status: apply, immunities, sleep/freeze before a move, residual damage
    handlers/      items (berries, herbs, seeds, Leftovers, Rocky Helmet, Life Orb, Eject Button, Red Card...), self_drop, secondary, recoil/drain, protect, entry (Intimidate), foe_drop, status, volatile
    replay.py      save/load/play replays; snapshot/restore
    decisions.py   who a move really hits and what stops it, as pure functions: the move stages, the solver, position
                   scoring and the live page all ask these (decision 034)
    recorder.py    play one turn, or a battle's opening, and capture the engine's state after every event of it
    steps.py       turn those frames into the explorer's animation steps; the board and arena shapes
  explore/     the explorer: a stateless server (server.py, api.py), the one board builder (board.py), seeded cases
               (cases.py), the set editor's rules (edit.py: every one of them; the page only asks) and what it can
               offer (catalog.py), and the page's modules (static/)
  catalogue/   load.py (checks) cases.py runner.py report.py cli.py
  rustbin.py   the Rust engine's data export, build and run
rust/          champions-rs: the same engine again in Rust, standard library only (below)
teams/meta/    eight tournament teams (parity and benchmarks use the four each one brings)
```

The pipeline order is `can_move -> targets -> protect -> terrain -> screens -> bounce -> absorb -> immunity ->
accuracy -> substitute -> per hit: damage, then on-hit effects -> after all hits`. A target removed by a stage gets no later stage, so an immune, protected or
missed target takes no damage, effects or self-drop.

## The Rust engine and search

`rust/` plays the same games as the Python engine, draw for draw: the same events, every random draw included, and the
same state after every turn. **Python is the reference.** A difference is a bug, never a tolerance. It needs Python 3.12
or newer and, to build, `cargo`; without `cargo` the gate skips Rust and says so.

- **No data of its own.** `champions/rustbin.py` exports the Python tables to `engine_data.json` beside the binary at
  every build. The binary finds the file from its own location. Neither is in git.
- **A new move or effect** needs no data step. If Rust doesn't model it yet, only the games that use it fail, naming
  it, and parity reports them as mismatches. So a change to the Python engine's behaviour is finished when
  `rust/src` does the same and the gate passes.
- **Where things are:** `rules.rs` holds what `decisions.py`, `arena.py`, `status.py`, `volatiles.py`, `screens.py`,
  `stages.py`, `items.py` and `mega.py` hold; `effects.rs` holds `handlers/`, dispatched in the order the Python hooks
  fire; `moves.rs` is `pipeline/`, `charge.py` and `pivot.py`; `game.rs` is `teams.py`, `game.py` and `turn.py`.
- **The state digest** has one definition, `engine/replay.digest`. `state.rs` writes the same structure.
- **`champions-rs run FILE`** (`-` for standard input) plays a list of `{teams, seed, policy_seed, max_turns, format}`
  with random choices; a `state` (an engine snapshot, its random stream included) may replace `teams` and `seed`.
  `--record` prints a line per game (`events`, `states`, `error`); `--repeat N` is for timing.
- **The searches** live in Rust alone (constitution 2): `slot.rs`, the per-slot search play uses, and `preview.rs`, the
  team-preview search. `mcts.rs` holds what they share (settings, stop and peek, which positions share a node, the
  playouts), and `prior.rs` the greedy playout's estimate of a move.
- **`champions-rs mcts FILE`** runs the searches in the list; each names its `engine`, `slot` or `preview`. Python
  reaches them through `solver/native.py` and `solver/preview.py`.

## Commands

```
scripts/gate.sh                                   Rust build, tests and parity (with cargo), then the full test suite
python3 -m champions.rustbin                      export the engine's tables and build champions-rs
python3 rust/compare.py parity [--meta N --random N --seed S --dump FILE | --file FILE]   same games in both engines
python3 rust/compare.py restore-parity            both engines play on from a snapshot
python3 rust/compare.py bench                     time both engines
python3 -m champions catalogue status [--verify]  coverage per mechanic; exit 1 if a case fails
python3 -m champions sim replay <file>            play a replay and print the event log
python3 -m champions explore [--case NAME | --teams FILE]  study a position by hand in the browser
python3 -m champions live --team FILE            serve the live-game tracker page (docs/live-ui.md)
CHAMPIONS_CASE=self-drop python3 -m unittest tests.test_catalogue_cases -v     one mechanic
CHAMPIONS_CASE=self-drop::immune-no-drop python3 -m unittest tests.test_catalogue_cases    one case
CHAMPIONS_INCLUDE_VERIFY=1 ...                    also run `status: verify` stubs
```

## Catalogue cases

A stub becomes runnable when it has a `run` block:

```json
"run": {"format": "singles",
        "teams": [[{"species": "incineroar", "ability": "intimidate", "moves": []}],
                  [{"species": "garchomp", "ability": "sandveil", "moves": []}]],
        "turns": [[{"side": 0, "slot": 0, "move": "fakeout", "target": [1, 0]}]],
        "rolls": {"accuracy": [false], "crit": [true]},      // forced outcomes, by label prefix
        "stages": {"p2:garchomp": {"eva": 6}}, "arena": {"trick_room": 4},
        "check": [{"mon": "p2:garchomp", "stage": "atk", "eq": -1}]}
```

Checks: `stage`, `hp` (full/damaged/fainted), `hp_eq`, `volatile`, `event` (+`where`, `count`/`min`),
`no_event`, `order`, `recoil`/`heal` (fraction of damage dealt), `holds` (the held item, null = none or used), `pp_eq`, `arena` (+`eq`: `weather`, `weather_turns`, `terrain`, `terrain_turns`, `trick_room`; null = absent). A case may preset `"arena"` after the leads enter, so ability setters need their own case. A case with no checks fails. Team specs
may carry `"hp"` to start a mon damaged. A failure prints the stub's setup and expect, each failing
check with its actual value, the event log, and which upstream mechanics also fail.

## Adding a mechanic

1. In `data/mechanics.json`, resolve the stub's `verify` items against Showdown source and note the source.
2. Add `run` blocks: at least one positive, one control (the effect must be absent) and one interaction.
3. Run the cases: they fail. Add the move to `effects_table.py` if it is new.
4. Write the handler in `engine/handlers/` with `@on("<hook>", "effect:<key>")`; import it in
   `handlers/__init__.py`. Stages that stop a target must log `fail`, `immune`, `protected` or `missed`.
5. Add unit tests in `tests/test_engine_pipeline.py` for pure helpers.
6. Seed an explorer case in `cases/<mechanic>.json` so a person can check it by eye. It is JSON with `title`,
   `look_for` (numbered lines saying what to click and the exact text or damage range to expect), `teams`
   (doubles, Player 1 first), and optionally `seed` (default 1) and `turns`. Open it with
   `python3 -m champions explore --case <mechanic>`. Rules for writing one:
   - Player 1 has 6 or fewer joint options at every state the case visits;
   - the opponents are dummies, with Protect and a damaging move that barely hurts;
   - weather comes from a lead's ability, so it comes back after an edit at State 0;
   - no line asks for a cell that uses a status move other than Protect, since the root filter doesn't offer one;
   - every line is walked through the explorer's own analyze and step calls before hand-off.

   `tests/test_explore.py` checks that every case opens.
7. `scripts/gate.sh` and `champions catalogue status` must be clean.

## Modeled (initial)

Type immunity (Scrappy override), Protect (1/3 chain), stat stages with blockers (Clear Body, White Smoke,
Hyper Cutter, Guard Dog), Intimidate and its blockers, first-turn-only, flinch, priority and Trick Room
ordering, self-drops, 100%/chance secondaries (flinch and stat drops), recoil and drain, accuracy and
evasion stages, crits and crit stages, multi-hit counts, spread damage and target resolution.

Major status (30 of 38 stubs): burn, poison, Toxic, paralysis speed, sleep and freeze applied by status moves
and secondaries, Rest, Heal Bell, Yawn, Guts (Attack x1.5, ignores the burn halving), Magic Guard, type immunities, one status at a time, persistence through switching, end-of-turn damage,
burn halving physical damage, and sleep/freeze stopping the move. The numbers in `engine/status.py`
(sleep 1-3 turns, 20% thaw) are Showdown's, not yet checked against Champions.

Spec 012 added: Rough Skin (a contact hit costs the attacker 1/8 of its max HP, at least 1, on every hit; the
item and then the ability run, as on a Rocky Helmet hit), Rock Head and Magic Guard (no recoil), recoil rounded as the
game rounds (`round(dealt × n / d)`, at least 1, "33%" moves use 33/100), a move with the `defrost` flag thawing its
own frozen user with no roll, a damaging Fire hit thawing a frozen target, and Darkest Lariat ignoring the target's
Defense and evasion stages (the `ignore_stages` effect). 96 more moves are listed, all with effects the engine already had.

Spec 014 added Knock Off, Low Kick, Expanding Force, Trick, Power Trip, Bulk Up, Coaching, Roost and Dire Claw, and
the abilities Mirror Armor and Unburden: items taken, swapped and lost in one place (`items.take`, `consume`,
`can_lose`), Unburden's Speed doubling, power that depends on the target's weight or the user's raised stages, Expanding
Force's terrain spread, Roost's one-turn type loss and Mirror Armor's bounce (see decision 041).

Volatile status (20 of 34 stubs): confusion (2-5 turns, 1/3 self-hit, 40-power typeless), Taunt, Encore,
Disable, Leech Seed (Grass immune), Fire Spin and Mean Look trapping (Ghost immune), cleared on switch or
faint, several at once, and a repeat application changes nothing. Timers and chances live in
`engine/volatiles.py`, again Showdown's values pending a Champions check.

Weather and terrain (114 of 131 stubs): see `engine/arena.py`. Sun, rain, sand, snow and Electric, Grassy, Misty,
Psychic Terrain, set by moves and entry abilities (slower setter wins), 5 turns or 8 with the matching rock or Terrain
Extender, one of each at a time. The weather ends before its residual effect on its last turn; the terrain ends after
everything, so Grassy Terrain still heals on its last turn. Effects: Sun/Rain damage, Sand Sp. Def and Snow Def for
Rock/Ice, sand chip and its immunities, Rain Dish, Ice Body, the four speed abilities and Surge Surfer, Sand Force,
Sand Veil and Snow Cloak, no freezing in sun, Thunder/Hurricane/Blizzard accuracy, Weather Ball, Moonlight-style healing,
terrain base-power boosts, Grassy healing, Electric (no sleep, Rest, Yawn), Misty (no status, no confusion), Psychic
(priority moves blocked). Damage and accuracy numbers are checked in `tests/test_weather.py`, not as replay cases.
The numbers (5 turns, x1.3 terrain, 1/16) are Showdown's gen 9, not yet checked against Champions.

Held items (91 of 103 stubs run): see `engine/items.py` and `handlers/items.py`. A team spec's `item` is checked
at `start()`: modeled items run, Mega Stones are carried inert, and Leek, Metronome, Normal Gem and
anything unknown raise `Unsupported`. After every action and at the end of the turn each active mon gets an Update
(berries, herbs, seeds), in Speed order. Modeled: Sitrus, Oran, the five status berries, Lum, Persim, Leppa, the
17 resist berries and Chilan, White and Mental Herb, the four terrain seeds, Leftovers, Life Orb, Shell Bell, Rocky
Helmet, Focus Sash and Band, King's Rock, Air Balloon, Iron Ball (grounding, Speed), Eject Button, Red Card, Binding
Band, Shed Shell, Big Root, Choice Scarf (Speed and the move lock), Scope Lens, Wide and Zoom Lens, Bright Powder,
Light Ball, Expert Belt, Muscle Band, Wise Glasses, the 18 type items, the weather rocks and Terrain Extender. Unnerve
now stops foes eating berries, and Levitate and Air Balloon now make a mon immune to Ground moves. A mon switched out
mid-turn (Eject Button, Red Card) loses its queued action. Damage numbers are checked in `tests/test_items.py`.
The Eject Button holder's replacement is the first living bench mon (TODO: let the policy choose).

Screens and Tailwind (30 of 40 stubs run; 20 + 10): see `engine/screens.py`. Reflect, Light Screen, Aurora Veil (snow only)
and Tailwind live in `side.conditions` as turns left; 5 turns (8 with Light Clay) for screens, 4 for Tailwind, the
turn they are used counts. A screen takes damage x0.5 in singles and x2732/4096 in doubles, not on a crit, never
stacking, chained with Life Orb and berries. Brick Break and Psychic Fangs remove the target side's screens before the
hit (not if the target is immune or Protected). Speed is now re-read after every action (gen 8+), so Tailwind, Trick
Room or paralysis set mid-turn reorders the actions still to come. `side` checks: `condition`; `sides` presets
conditions. Damage numbers are in `tests/test_screens.py`.

Redirection and absorbing abilities (30 of 31 stubs; one is `verify`): see `engine/redirect.py`. In doubles a
single-target move ("normal"/"any") is redirected while targets are chosen: Follow Me and Rage Powder (a volatile for
the turn, the latest user wins, Rage Powder skips Grass and Overcoat), then Lightning Rod (Electric) and Storm Drain
(Water) on any other mon, the fastest first. Spread moves and singles are never redirected. A new `absorb` stage
(after Protect) lets Volt Absorb, Water Absorb, Lightning Rod, Storm Drain, Sap Sipper and Motor Drive eat their type
and heal 1/4 or boost. The log has a `redirect` event. Numbers in `tests/test_redirect.py`.

Mega Evolution (19 stubs, all run): see `engine/mega.py`. A Move choice with `mega=True` is legal for a mon holding
the Mega Stone for its species, once per side per battle (`ValueError` otherwise). The `mega` action runs before any
move, in Speed order; the mon takes the form's types, ability and stats (HP kept, the rest recomputed with its own
nature and Stat Points, so `Mon` now stores `nature` and `sp`), the new ability starts at once, and Speed is re-read.
`state_key` and snapshots include the changed fields. All 82 Mega forms are playable (a test asserts it); a team
whose stone leads to an unmodeled ability is still rejected at `start()`. Abilities added with Mega Evolution: Huge
Power, Pure Power, Tough Claws, Adaptability, Mega Launcher, Strong Jaw, Iron Fist, Sharpness, Technician, Pixilate,
Aerilate, Refrigerate, Dragonize, Thick Fat (was inert), Multiscale, Filter, Shell Armor, No Guard, Skill Link, Speed
Boost, Unseen Fist, Piercing Drill, Infiltrator, Stalwart, Bulletproof, Eelevate, Regenerator, Contrary, Defiant,
Competitive, Solar Power. Numbers in `tests/test_mega.py`.

Mega-form abilities (66 stubs, 58 run; the rest are numbers in `tests/test_abilities.py`): Prankster (+1 priority on
status moves, re-read after a Mega Evolution; Dark foes immune), Shadow Tag (`is_trapped` now takes the battle),
Magic Bounce (a `bounce` stage after Protect; the reflected move runs as `run_bounced`, once), Trace (copies a random
foe's ability and starts it, also when a Mega form gets it), Mold Breaker (`calc.abilities.breaks`: ignores Levitate,
the absorbing abilities, Clear Body and friends, Shell Armor, Thick Fat, Multiscale, Filter, Magic Bounce, Sand Veil),
Sheer Force (secondary effects dropped, x1.3, no Life Orb recoil), Parental Bond (second hit at 1/4 power; not for
status, spread, multi-hit, charge or `noparentalbond` moves), Healer, Thermal Exchange, Spicy Spray, Berserk, Innards
Out, Protean (first move after entering; undone on switch-out), Aura Guard, Fire Mane, Fairy Aura, Mega Sol.

Pivot moves and forced switches (36 stubs, all run): see `engine/pivot.py`. After U-turn, Volt Switch, Flip Turn, Parting
Shot, Chilly Reception or Baton Pass has done its work (it hit, the user is alive, a bench exists) the user switches out.
The player names the replacement in the choice (`Move.pivot_to`, a team index; `legal_choices` lists each option),
otherwise the first living bench mon comes in. Parting Shot switches only if a stat actually dropped, Chilly Reception
only if snow started, Baton Pass hands over stages, confusion and Leech Seed before the entry effects. Dragon Tail,
Circle Throw, Roar and Whirlwind swap the surviving target for a random bench mon (rng label `forceswitch`) before any
Eject Button reacts. A mon pulled out mid-turn loses its queued action. The `switch` event now carries `cause`.

Substitute and Shed Tail (39 stubs, all run): the decoy is the volatile `substitute` = `{hp}`. Using it costs max HP // 4
(fails at or below that, or if one is up). A damaging hit goes to the decoy (damage worked out as usual, capped at its
HP, no overflow, later hits of a multi-hit move reach the mon) and then nothing else reaches the target: no secondary,
flinch, stat drop, Rocky Helmet or Eject Button. `ctx.dealt_total()` counts decoy damage, so recoil, drain, Shell Bell
and Life Orb still work, and the user's self-drop and pivot still happen. Status moves fail with reason `substitute`
(a stage after accuracy) unless the move has the `bypasssub` flag or the user has Infiltrator. Intimidate skips the
holder. Baton Pass keeps the decoy (copied); Shed Tail costs half max HP rounded up and gives the replacement half of that.
New `substitute` event. Numbers in `tests/test_substitute.py`.

Guard moves (46 stubs, 45 run): `handlers/protect.py` and `pipeline/protect.py`. Protect, Detect, King's Shield (damaging
moves only; contact -1 Atk), Spiky Shield (contact: 1/8 max HP), Baneful Bunker (contact: poison), Endure (left on 1
HP) and Wide and Quick Guard (side conditions that last the turn) share the 1/3 stalling chain, and any of them fails
if nothing is left to act after it (`arena["pending"]`, set per action in `play_turn`, counts the actions still to
come; a Mega is not one). Wide Guard stops spread moves aimed at its side, Quick Guard moves with natural positive
priority (so not a Prankster-boosted one). Safeguard is a 5-turn side condition in `screens.py`: it stops status and
confusion another mon inflicts (not Rest, not a Yawn already applied, not Infiltrator). The Protect volatile's value is
the shield kind; `protected` events carry `by`. Numbers in `tests/test_guards.py`.

Charge moves (13 catalogue cases): Electro Shot, Meteor Beam, Solar Beam, Solar Blade and Sky Attack charge on one
turn (`charge.py`: the game's line, any boost, the weather skip) and hit on the next. The held charge is
`volatiles["charging"]`, read by `decisions.locked_move`: the release is the only legal choice, and anything else is
refused. A user that can't move or leaves the field loses it. Solar Beam and Solar Blade are half power in rain, sand
and snow (`weak_in` on the move as used). Decision 031. Numbers in `tests/test_charge.py`.

The two tournament teams of 2026-12-07 (decision 050) added: Swords Dance, Ancient Power (its 10% boost is the user's),
Freeze-Dry (super effective on Water), Grassy Glide (+1 priority on Grassy Terrain), Sucker Punch (fails unless the
target is still to attack), Helping Hand, Throat Chop and Psychic Noise (two turns without sound moves, or without
healing), Last Respects (+50 power per fainted ally), Flame Body (30% burn on contact), Solid Rock (as Filter) and Armor
Tail (stops priority moves at its side). The numbers are the main games' gen 9, not checked in Champions. Tests:
`tests/test_tournament_teams.py`.

Spec 036 added Commander and Order Up (`commander.py`, decision 059): a Tatsugiri beside a Dondozo goes in on the
first update after both are out (`commanding`, `commanded`; Dondozo +2 to five stats), has no choice while inside,
and every move aimed at it misses (the `commanding` move stage). Neither can switch or be forced out. Order Up raises
Attack, Defense or Speed by the inside Tatsugiri's form. Showdown's rules. Tests: `tests/test_commander.py`.

Spec 037 added the M-D moves and abilities left (decision 060). Most are handlers in `handlers/backlog.py`. Hyper Beam
leaves the user with no choice the next turn (`mustrecharge`; `decisions.cannot_act`). Phantom Force hides on its
charge turn (`charge.hide`), and the first move stage is now "out of reach" (`decisions.out_of_reach`: commanding or
vanished). Rage Fist reads each Pokémon's `times_attacked`, kept on switching. Dragon Darts splits its hits over both
foes (`ctx.smart`), and Beat Up hits once per healthy party member (`ctx.hitters`). Perish Song counts down at the end
of the turn (`turn.perish_count`). Imprison filters choices and stops moves at the can-move stage. Emergency Exit
switches out after a hit or end-of-turn damage (`pivot.exits`). Moody acts at the end of each turn. Life Dew's target
kind is `allies`, and Heal Pulse is offered at the ally (`aims_at_ally`). Tests: `tests/test_backlog_moves.py`.

Spec 038 added entry hazards (`hazards.py`, decision 061). Stealth Rock, Spikes and Toxic Spikes are layers in
`side.conditions` (they don't count down), laid by a `hazard` effect with the new `foeSide` target kind (the user is
the only target, so Protect doesn't stop it; Magic Bounce sends it back). `send_in` runs `hazards.on_entry` before the
ability, which doesn't start if the hazard knocked the Pokémon out; a replacement that faints that way is replaced
again. Toxic Debris lays Toxic Spikes from `on_damaging_hit`; Mortal Spin clears the user's side after all hits.
Tests: `tests/test_hazards.py`.

Spec 042 added what changes who or what a Pokémon is mid-battle (`forms.py`, decision 062): Disguise and Stance Change
(`Mon.form`), and Illusion (`Side.order`, the `illusion` volatile). Disguise is asked for each hit in `pipeline/hit.py`;
Stance Change runs just before the `move` event. Ally Switch swaps `side.active` and marks the side in `arena.swapped`
until the turn ends. Upper Hand is a `needs_priority` condition beside Sucker Punch's; Psych Up a handler in
`handlers/field.py`; Limber a row in `status.py`. A spread move's ×0.75 is now set in `targets.resolve` and stays when a
target is spared. Tests: `tests/test_mechanics_042.py`, `tests/test_mechanics_042_page.py`.

Spec 043 lets a watched game say whose ability Trace copied (decision 063): with two foes that could give one, the handler
asks `rng.traced`, which only `TellingRng` and `OpeningRng` have. Every other battle draws as before, so Rust is
unchanged. Tests: `tests/test_going_back.py`.

Spec 051, step 1, gave Good as Gold, Cursed Body and Body Slam their effects (decision 080). `decisions.good_as_gold` is
asked by `decisions.immunity`, Perish Song and Heal Bell; Cursed Body is an `on_damaging_hit` handler in
`handlers/abilities.py`. Tests: `tests/test_quiet_abilities.py`.
Step 2 added 88 moves as table entries (decision 081), powder immunity in `decisions.immunity`, and the `on_user_boost` hook for a
hit that goes into a Substitute. Tests: `tests/test_cheap_moves.py`.
Step 3 added moves that knock out their user (decision 082): `Mon.faint`, `decisions.damped`, and Healing Wish in `engine/wish.py`.
`game.check_winner` gives a double knock-out to the side that fainted last. Tests: `tests/test_self_knockouts.py`.
Step 4 added moves one Pokémon is built on (decision 083), in `handlers/signature.py`; what they need is checked in
`pipeline/condition.py`, and what a miss costs in `pipeline.fell_short`. `state.BORROWED` names what a Pokémon gives back when it
leaves: types, Speed, ability. Tests: `tests/test_signature_moves.py`.
Spec 053, step 1, added moves that read the situation (decision 085). `Mon.facts` holds what happened to a Pokémon this turn and is
cleared as it ends. Power by the situation is in `arena` (`_user_power`, `against`), set damage in `calc.damage.fixed_damage`, the
rest in `handlers/situations.py`. Ask for the weather through `arena.weather`: it is none under Cloud Nine.
Tests: `tests/test_situations.py`.
Step 2 added abilities, types, items and the field (decision 089): `handlers/changes.py`, `handlers/held.py`, `handlers/conditions.py`
and `engine/rooms.py` (Gravity, Magic Room, Wonder Room, Fairy Lock). Ask `calc.field.using(mon)` for an item's effect and read
`mon.item` only for who holds what: Magic Room takes the first away, not the second. `pipeline.spent` is what a move uses up even
when it misses. A wish waits in `conditions["wish0"]` or `["wish1"]`, by its place. Tests: `tests/test_field_and_conditions.py`.
Step 3 added new turn rules (decision 090), and with them every learnable move is modeled. `engine/locked.py`: Outrage and Uproar
(`volatiles["rampage"]`, `["uproar"]`), which `decisions.locked_move` reads with the charge. `engine/future.py`: Future Sight, in
`conditions["future0"]` or `["future1"]`, by its place. `engine/calls.py`: Sleep Talk, Copycat and Instruct; a called move runs through
`pipeline._run_move` with its `caller`. `handlers/turns.py`: Transform, Instruct, Struggle. `decisions.hidden` says where a charging
Pokémon is, and a move's `reaches` which of those it gets to. Struggle is in `teams.moves_data`, not in the data files. Tests:
`tests/test_turn_rules.py`.
Imposter (decision 091) is called from `game.send_in`, not through `on_switch_in`: Skill Swap fires that too, and doesn't set it
off. Transform and Imposter share `forms.become`. A board says whom a Pokémon `became`; `movesOf` in `new.js` finds the closed sheet
its moves are on.

## Deferred

volatile-status leftovers (the 14 `verify` stubs), major-status leftovers (the 8 `verify` stubs: full paralysis, freeze applies/thaw, sleep wake,
counters on switch, Corrosion, Substitute interaction), Air Lock, Hydration, Dry Skin, Forecast, Teleport, Spotlight, Flash Fire, Dry Skin, Earth Eater, Mist, Silk Trap, Burning Bulwark, Obstruct, the items in the catalogue's open lists (Metronome, Normal Gem, Leek), Tera (out of scope), Mirror Armor, Triple Axel per-hit
accuracy, real residual effects, `verify` stubs that need a
source check. Each `TODO(...)` comment in `src/` names the mechanic it belongs to.
