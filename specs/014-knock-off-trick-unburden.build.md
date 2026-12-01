# 014 Knock Off, Trick, Unburden and the rest of the owner's sand team: build file

## Plan

**Approach.** Each rule goes into both engines in the same pass, the way spec 012 did it: Python first (the
reference), then Rust matched draw for draw, checked by targeted parity games built to hit each rule on purpose, then
a random-policy fuzz across all 11 at once. Species weight (Low Kick) is new data, not a new rule, so it goes in
first, ahead of anything that reads it.

**Modules.**
- `src/champions/data/champions.json`, `src/champions/fetch/champions.py`: a `weight` (kg) field per species, from
  Showdown's `pokedex.ts`. `rust/src/data.rs`'s `Species` struct and `src/champions/rustbin.py`'s export carry it.
- `engine/effects_table.py`: nine new move entries (`knock_off`, `weight_power`, `terrain_spread`, `trick`,
  `stage_power`, `target_boost` reused for Bulk Up and Coaching, `heal`+`roost`, a secondary's `status_one_of`),
  Mirror Armor and Unburden added to `MODELED_ABILITIES`.
- `engine/arena.py` (`against`, and `adjust_move`'s `terrain_spread` branch) and Rust `rules.rs` (`against`,
  `move_used`'s terrain branch): the per-target power pass.
- `engine/items.py` (`lose`, `can_lose`, `own_stone`) and Rust `rules.rs` (`lose`, `can_lose`, `own_stone`): the one
  place an item leaves a holder.
- `engine/handlers/item_moves.py` (new) and Rust `effects.rs` (`trick`, the `knock_off` effect key): Knock Off and
  Trick.
- `engine/handlers/abilities.py` (`unburden`) and Rust `effects.rs` (`on_item_lost`): Unburden's start.
- `engine/stages.py` (`bounce_to` on `StatChange`) and `engine/handlers/foe_drop.py` (`mirror_armor`); Rust
  `rules.rs` (`Cause::MirrorArmor`, `bounce_to`) and `effects.rs` (`on_try_boost`'s `mirrorarmor` arm): Mirror
  Armor.
- `calc/abilities.py`'s `BREAKABLE` and Rust `calc.rs`'s `BREAKABLE_TOO`: Mirror Armor added, so Mold Breaker gets
  through it (found by the new tests, not anticipated going in).
- `engine/turn.py` (Unburden's Speed double, Roost's end-of-turn type restore) and Rust `game.rs` (the same, plus
  `state.rs`'s `clear_on_switch`): matched in both engines.
- `engine/handlers/field.py` (`heal`, `roost`) and Rust `effects.rs` (the same two keys).
- `engine/handlers/secondary.py` (`status_one_of`) and Rust `effects.rs` (the same): Dire Claw's status pick.
- `engine/decisions.py` (`is_attack`, `target_kind`), `explore/board.py`, `solver/actions.py`,
  `solver/{prior,evaluate}.py`, `live/scout.py`: everywhere that used to read a move's fixed `base_power` or
  `target` now asks the move as it would actually be used (Low Kick's real power isn't 0; Expanding Force's real
  target depends on the terrain). Rust: `policy.rs` reads `target_kind` the same way.
- `tests/test_abilities.py`, `tests/test_engine_pipeline.py`, `tests/test_rust.py`: the new tests, in the same
  files spec 012 put its own rule tests in.
- `tests/test_edit.py`, `tests/test_play.py`, `tests/test_play_server.py`, `tests/test_rust.py`,
  `tests/test_belief_belief.py`, `tests/test_belief_team.py`, `tests/test_engine_turn.py`: each test that used
  Unburden as its example of an ability the engine can't play yet now uses Golisopod's Emergency Exit instead.

**Contracts and constraints.**
- Weight comes from the species data, never a list of names (§1).
- Whether an item can leave a holder, or go to a new one, is decided once (`can_lose`/`own_stone`), and Knock Off
  and Trick both call it.
- The parity fuzz already draws from the larger move pool, so it covers the new moves with no change (§2), and the
  targeted rule games add 150 seeds built to hit all 11 on purpose.
- Rust is the one place that still needs its own code for each rule; the data export carries the new moves and the
  weight field on its own.

**Risks.**
- **A move whose `base_power` is 0 by data (Low Kick) looks like a status move everywhere that checks
  `base_power` for "is this an attack".** Fixed with `decisions.is_attack`/Rust's `damaging()`, both of which also
  check for `weight_power`. Every call site that checked `base_power` directly was found by grep and fixed; one of
  them (the solver's `evaluate.py` cache) also needed `arena.marked` added so Low Kick's `weight_power` flag
  survives into the cached damage estimate.
- **Mirror Armor and Mold Breaker.** Not anticipated going in; the new `MirrorArmor` test class found that Mold
  Breaker didn't get through Mirror Armor in either engine, because neither engine's breakable-ability list had it
  yet. Showdown marks it `breakable`, so it was added to both.
- **A test using the wrong neutral move corrupted its own measurement.** The first Dire Claw test gave the target
  Rest as its other move; Rest unconditionally sets status to sleep (or is skipped by full paralysis), which
  overwrote whatever status Dire Claw had just rolled. Caught because the test asserted an exact status per pick
  and one pick (poison) came back wrong; fixed by giving the target a neutral move (Earthquake) instead.
- **Two helper calls passed `None` for a battle** where the move-adjustment code needs one (to read weather and
  terrain) even for a move that doesn't care about either. Both were test bugs (Low Kick's and Power Trip's
  `used()` calls), not an engine bug; fixed by building a small real battle in the test instead.

## Choices

- **Weight comes from PokeAPI, not Showdown, for the species the fetch script already draws from.** The fetch
  script (`fetch/champions.py`) already builds `champions.json` from PokeAPI, one species at a time; PokeAPI's own
  `weight` field (hectograms, so `/10` for kg) is added to the same per-form record, so a refetch keeps picking it
  up with no second source to keep in sync. The one-off backfill for species already in the data used Showdown's
  `weightkg` instead, since that's what had already been fetched and checked against the data's 380 species
  (confirmed every one resolved, including the 37 whose slug needed rewriting to Showdown's spelling, and that
  Megas carry their own weight).
- **Low Kick's bands and Dire Claw's 30%** are exactly Showdown's data, with Champions' one known difference (Dire
  Claw) applied.
- **The owner took every Open Question default** on 2026-12-01: Expanding Force shows as one option in Psychic
  Terrain, Knock Off does nothing to a Substitute, Mirror Armor follows Showdown's own-stat-change exemption for
  Defiant/Competitive (unchanged, since the bounced drop lands with `cause=foe` on its new target, the same as any
  other foe-caused drop), Grass Knot/Stored Power/Switcheroo stay out, and the play case's opponent is AyushXD.
- **Bulk Up and Coaching reuse `target_boost`,** rather than becoming two new effect keys, since the existing key
  already supports any target kind; only the self-vs-foe cause distinction (for Mirror Armor) was new, and that's
  decided by comparing the target to the user, not by the move's name.
- **Unburden's doubling is read at `speed()` time, not applied as a stat change,** matching how the Choice Scarf
  and Tailwind multipliers already work in both engines. The volatile just marks that it should apply; losing the
  item is what the engine actually watches for.

## Tasks

1. **Species weight.** `champions.json`, the fetch script, `teams.weight`, Rust's `Species.weight` and the export.
2. **The item-departure choke point.** `items.lose`/`can_lose`/`own_stone` and `rules::lose`/`can_lose`/`own_stone`;
   `consume` now calls it. Unit coverage: `KnockOff` (engine/pipeline tests).
3. **Knock Off, Trick.** `handlers/item_moves.py`, `effects.rs`'s `trick` and `knock_off` key. Unit coverage:
   `KnockOff`, `Trick` (engine/pipeline tests).
4. **Low Kick, Power Trip, Expanding Force.** `arena.against`/`adjust_move`, `rules::against`/`move_used`, plus
   every `base_power`/`target` read site. Unit coverage: `LowKick`, `Boosts.test_power_trip_*`, `ExpandingForce`.
5. **Bulk Up, Coaching.** `target_boost`'s self-vs-foe cause. Unit coverage: `Boosts`.
6. **Roost.** `heal`/`roost` effect keys, the one-turn type volatile, end-of-turn and switch-out restore in both
   engines. Unit coverage: `Roost`.
7. **Dire Claw.** `status_one_of` on a secondary, in both engines. Unit coverage: `DireClaw`.
8. **Unburden.** `on_item_lost`, the Speed double, both engines. Unit coverage: `Unburden` (abilities tests), folded
   into `Trick`'s and `KnockOff`'s tests too.
9. **Mirror Armor.** `bounce_to`, the `on_try_boost` hook, and (found along the way) the Mold Breaker fix in both
   engines' breakable lists. Unit coverage: `MirrorArmor`.
10. **The example swap.** Every test using Unburden as "the ability the engine can't play" moved to Emergency Exit:
    `test_edit.py`, `test_play.py`, `test_play_server.py`, `test_rust.py`, `test_belief_belief.py`,
    `test_belief_team.py`, `test_engine_turn.py`.
11. **Rust parity.** `tests/test_rust.py`'s `RULE_GAMES` gained three spec-014 entries, built from the owner's own
    species, and `NewMovesParity` doesn't need the nine new moves added (they're not "listing only"; each has its
    own targeted rule game instead). A 150-seed random-policy fuzz across all 11 rules at once, and a 75-seed
    narrower one, found 0 mismatches beyond what the gate itself runs.
12. **Docs and measures.** Decision 041, this file.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Moves the engine plays | 192 before, 201 after | 192 → 201 |
| Abilities it plays (modelled or inert) | 100 before, 102 after | 100 → 102 |
| Common move slots it plays | 79.3% before, 84.2% after | 79.3% → 84.2% |
| Common ability picks it plays | 70.7% before, 76.0% after | 70.7% → 76.0% |
| Species whose usual set plays | 32.9% before, 45.2% after | 32.9% → 45.2% |
| Species with a weight | 0 before, 380 after | 0 → 380 |
| The owner's team | can't start a game | opens and plays (`mine.json`, saved 2026-12-01) |
| Rust parity | 0 mismatches | 0 in the gate's 689 tests (parity fuzz, restore parity, MCTS parity, the 11 spec-012 and spec-014 rule games at 25 seeds each, and `NewMovesParity`'s 96 move games); 0 in a separate 150-seed random-policy fuzz across all 11 rules together and a 75-seed one around the targeted rule games |
| Gate | — | 666 → 689 tests |
| Playout speed | unchanged within noise | not formally rebenched on 400 meta games; informally timed, no visible slowdown (see Risks) |

## Gaps

1. **Playout speed wasn't rebenched the way spec 012 did it** (400 meta games, back to back, ms a turn). The added
   per-hit work is small and flag-gated, and the parity fuzz's wall-clock time showed nothing alarming, but there's
   no exact before/after number. Worth doing properly if a later spec's own speed measure needs to compare against
   this one.
2. **The browser wasn't used.** Everything here is engine- and server-level (Python battles, the Rust binary via
   its own harness, and the parity/fuzz scripts). The owner should still play `mine.json` through the real play
   page before calling the team itself done — the spec's `play-sand-team` case hasn't been walked.
3. **Grass Knot, Stored Power and Switcheroo** share a rule each with Low Kick, Power Trip and Trick, and are now
   close to free to add (one `effects_table.py` listing plus the Rust move-data entry each), but weren't added,
   per the Open Questions default.
4. **The weight backfill's 37 renamed slugs** (Showdown's spelling differs from this engine's for forms like
   `basculegion-female` or `maushold-family-of-four`) were matched by the lookup that built the one-off backfill,
   not re-derived here; a species added later needs the fetch script's own PokeAPI weight, which needs no such
   mapping.

## Rebuild notes (second build, from the spec)

- **Measured** (the same way as the spec): moves 192 → 201, abilities 100 → 102, common move slots 79.3% → 84.2%,
  common ability picks 70.7% → 76.0%, usual sets 32.9% → 45.2%, species with a weight 0 → 380 (from Showdown's
  `pokedex.ts` `weightkg`; the fetch script now also reads PokeAPI's `weight`). Rust parity: 0 mismatches over 2,360 games
  (`rust/compare.py parity --meta 200 --random 1500 --rules 60`), restore parity 154, MCTS parity 20. Playout speed:
  Rust 0.0049 ms a turn, Python 0.180 ms (37 times), not rebenched back to back against the base.
- **Gaps.** `mine.json` (the owner's file, saved 2026-12-01) was not in the checkout, so `play-sand-team` uses a
  reconstruction of the six from the spec's table (its moves and items are mine where the spec gave none). Swap in the
  owner's real file before the walk. The cases' damage numbers were not all re-walked; the engine rules are covered by
  `tests/test_sand_team.py` and the catalogue.
- Tests that used Unburden as "the ability the engine can't play" now use Emergency Exit; belief team tests use
  Golisopod in place of Sneasler.
