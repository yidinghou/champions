# 012 Flare Blitz, Rough Skin and the common moves the engine already knows: build file

## Plan

**Approach.** Each new rule goes into both engines in the same commit, with its tests and catalogue cases. After
the rules are in, the 94 listing-only moves go into the effects table in one step. The Rust export carries effects
tables over, so Rust only needs code for the new rules.

**Modules.**
- `engine/effects_table.py`: the new moves, and Rough Skin and Rock Head among the modelled abilities. Recoil
  fractions move to the game's `[33, 100]` for "33%" moves. One new effect key, `ignore_stages`, for Darkest Lariat.
- `engine/handlers/recoil.py` and Rust `effects.rs` (after all hits): recoil rounds as the game does, and Rock Head
  stops it.
- `engine/status.py` and Rust `rules.rs` (before a move): a move with the `defrost` flag thaws its frozen user, with
  no thaw roll and no tick of the freeze counter.
- `engine/pipeline/hit.py` and Rust `moves.rs` (after damage lands): a damaging Fire hit thaws a frozen target. The
  type is the move's type as used, so Weather Ball in sun counts.
- `engine/handlers/abilities.py` and Rust `effects.rs` (on a damaging hit): Rough Skin.
- `engine/arena.py` (`with_weakness`, which marks the move as used for the calc), `calc/damage.py`,
  `engine/pipeline/accuracy.py` and their Rust twins (`calc.rs`, the `Used` move): Darkest Lariat ignores the
  target's Defense, Sp. Def and evasion stages. The solver's estimate takes the move as used through
  `decisions.move_used`, so it gets the same mark.
- `data/mechanics.json`: new and updated catalogue entries. `catalogue/runner.py`: its recoil check rounds like the
  engine.
- `cases/`: the four cases.

**Contracts and constraints.**
- Thawing reads the `defrost` flag from the move data, so there's no list of names (§1).
- The parity fuzz already draws its moves from the effects table, so it covers the new moves with no change (§2).
- A case's `status` already reaches the engine through `build_mon`. I'll check that the explorer's card shows it.

**Risks.**
- **Changing recoil rounding** moves the recoil of Double-Edge, Wood Hammer and Head Smash on some rolls. Saved
  searches and any test pinned to a recoil number may move.
- **A larger move pool** changes random team draws (spec 004) and random fuzz games. Parity is what matters, not the
  specific games.
- **Showdown's source is partly unreachable.** The GitHub API limit is shared across this network.
  `data/conditions.ts` and the Champions mod's `conditions.ts` and `abilities.ts` were read. `sim/battle-actions.ts`
  (recoil), `data/abilities.ts` and `data/items.ts` (handler order) were not, so those two are built from memory and
  re-checked before the merge. Afterwards: recoil and Rocky Helmet were confirmed; Rough Skin's order still isn't
  (Gaps).

## Choices

- **Recoil rounding:** `Math.round(dealt × n / d)`, at least 1. "33%" moves use `[33, 100]`, as Showdown does, so
  rounding a third and rounding 33% don't drift apart. This was confirmed in `applyRecoilDamage` after the build.
- **Rough Skin and Rocky Helmet:** the engine's order stays as it is, the item and then the ability, in both engines.
  From memory, Showdown runs Rough Skin first (`onDamagingHitOrder` 1 against Rocky Helmet's 2). Moving the ability
  first would reorder every item and ability pair on a hit, not just this one, and the attacker loses the same HP
  either way. Only the order of the two log lines can differ. See Gaps.
- **Magic Guard stops recoil too.** It wasn't in the spec. Neither engine stopped it before, though the catalogue's
  `magic-guard-recoil` stub said it should. The fix is one condition next to Rock Head's.
- **The `flare-blitz-rough-skin` control is Dragonite (Inner Focus),** not a second Garchomp. The grid names targets
  by species, so two Garchomps can't be told apart. The set editor also refuses a side with the same species twice,
  and line 4 opens it. Flare Blitz does 39-47 to either.
- **`arena.with_weakness` is now `arena.marked`.** It marks the move as used with both the weathers that halve it and
  `ignore_stages`.
- **Rust team specs read `status`,** as Python's do. That lets the parity tests start a Pokémon frozen.
- **The live solver's tests share one solve** with a 90 s budget, because the same board now takes about 25 s with no
  workers.
- **A Fire hit thaws in Champions:** yes. The Champions mod's `frz` inherits the main game's `onDamagingHit`
  (checked).
- **Meta teams:** not refitted (default).
- **Low-usage moves are included** (default).
- **Darkest Lariat ignores Sp. Def stages too.** Showdown's `ignoreDefensive` covers the defending stat. Darkest
  Lariat is physical, so only Defense matters in play.

## Tasks

1. **Recoil follows the game; Rock Head.** Both engines: rounding, `[33, 100]` fractions, Rock Head. Catalogue:
   recoil's rounding item resolved, plus Rock Head cases. Toward automated checks 3 and 4.
2. **Freeze: thawing by move and by Fire.** Both engines. Flare Blitz is listed, since it's the first move with the
   flag. Catalogue: major status. Toward automated check 5 and `thaw`.
3. **Rough Skin.** Both engines. Catalogue: a contact-damage abilities entry. Toward automated check 2.
4. **Darkest Lariat ignores the target's stages.** Calc and accuracy, both engines. Catalogue: stat stages. Toward
   automated check 6.
5. **The 94 moves whose effects the engine has.** Effects table, sound-through-Substitute checks, and spec 004's
   catalog test moved to Unburden. Toward automated checks 1, 7 and 8.
6. **Cases.** `flare-blitz-rough-skin`, `darkest-lariat`, `thaw` and `common-moves`, each walked through the
   explorer's analyze and step calls.
   Spec 011's `play-tour` and `play-back-order` are walked again too. Recoil rounding moves their MCTS numbers
   (Basculegion's Head Smash and Double-Edge), and `play-tour` line 2 lists Wave Crash and Aqua Jet as hidden.
7. **Docs and measures.** Decision 039, `docs/ENGINE.md`, `docs/CHAMPIONS_ASSUMPTIONS.md`, Measures and Gaps.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Moves the engine plays | 96 before, 192 after | 96 → 192 |
| Abilities it plays (modelled or inert) | 98 before, 100 after | 98 → 100 |
| Common move slots it plays | 54% before, 80% after | 54.3% → 79.6% |
| Common ability picks it plays | 66% before, 71% after | 66.1% → 70.8% |
| Species whose usual set plays | 4% before, 33% after | 4.0% → 32.9% |
| Meta sets whose usual moves play | 3 before, 27 after | 3 → 27 |
| Rust parity | 0 mismatches | 0 in the gate's parity (400 games), restore parity (156) and MCTS parity (20 positions). Also 0 in the new rule games (7 rule sets × 25 seeds) and the per-move games (96) |
| Playout speed | unchanged within noise | the base commit and this branch, benched back to back on the same 400 meta games (6,454 turns each): Python 0.228 → 0.213 ms a turn, Rust 0.0042 → 0.0045 ms |
| Gate | — | 638 → 655 tests |
| Catalogue | — | 625 → 648 runnable cases, all passing: recoil 15, major status 36, the new contact-abilities 7, stat stages 6 |
| The live solver (not a spec measure) | — | the test board's 2-turn search with no workers: 1.6 s → 26 s. Its 1-turn fallback: 0.27 s → 1.02 s |

**Walks.** Each line was walked through the explorer's analyze (3 s) and step calls, 200 rolls a cell.
- **`flare-blitz-rough-skin`:** as the spec says, except the control is Dragonite (166 HP; Flare Blitz still does
  39-47). Line 1 adds that Inner Focus blocks Intimidate. Recoil is 13-16, up to 23 after a crit. Rough Skin cost 21
  on every roll.
- **`darkest-lariat`:** every number in the spec matched: Fire Lash 36-42, Darkest Lariat 54-64 after the drop, Night
  Slash 66-78 after it and 45-53 without it, Poison Jab 26-31, Rough Skin 17 and 21. Line 4 now gives Ice Beam's 17-20
  to Salazzle and Fire Lash's 11-13 to Azumarill.
- **`thaw`:**
  - Flare Blitz thawed Incineroar on 200 of 200 rolls, and it never failed to move.
  - When Garchomp couldn't move, Houndoom's Flamethrower thawed it on every roll it hit (144 of 200).
  - In Protect cells Incineroar couldn't move on 144 of 200 rolls. Garchomp's Flamethrower can then thaw it, which
    line 3 now says.
  - The recoil into Azumarill is 8-9.
- **`common-moves`:** matched. Line 2 adds what a miss does (32-39 to Garchomp, up to 138 to Meganium). Hyper Voice
  can only take what Meganium has left.
- **`play-tour` and `play-back-order` (spec 011):**
  - Lines 2 and 7-9 of `play-tour`, and 3-5 of `play-back-order`, were rewritten with the new draws, mixes and damage.
  - Their tests' pins moved with them.
  - Each case still shows what it was built to show: the menu tags in `play-tour` lines 5-6 didn't change, and a
    swapped bring order still brings Basculegion Male in instead of Archaludon.
- **Not checkable without a browser:** `flare-blitz-rough-skin` line 4 and `common-moves` line 3 (the editor), and
  `thaw` lines 1 and 5 (the cards showing frozen). The data behind them was checked: the catalog offers Rough Skin,
  Flare Blitz, Darkest Lariat, Hyper Voice and Quick Attack, not Hyper Beam, and the board cards carry `frz`. They
  need the owner's walk.

## Gaps

1. **Rough Skin's place beside Rocky Helmet is unconfirmed.** The other rules were read in Showdown's source after
   the build:
   - recoil (`sim/battle-actions.ts#applyRecoilDamage`, `Math.round`, at least 1), which matches;
   - the freeze rules (`data/conditions.ts` and the Champions mod's);
   - Rocky Helmet's `onDamagingHitOrder: 2` (`data/items.ts`).

   `data/abilities.ts` still couldn't be fetched: the GitHub API limit is shared on this network and kept running
   out. So Rough Skin's order value is unread. If it's 1, as remembered, Showdown chips Rough Skin first while the
   engine runs the item first. The HP lost is the same either way; only the order of the two log lines differs.
   TODO: read `roughskin` in `data/abilities.ts`. If it's 1, put the ability first for this pair, in both engines.
   The `rough-skin-rocky-helmet` catalogue stub stays `verify` until then.
2. **The spec said only spec 004's catalog test would change.** Rough Skin and Power Gem were the tests' usual
   examples of things the engine can't play. These now use Unburden and Swords Dance, with the same checks:
   - `test_edit` (3 places), `test_rust`, `test_engine_turn`, `test_play` (2) and `test_play_server`;
   - `test_belief_belief` and `test_belief_prior`'s Garchomp fixture;
   - `test_recommend` (2).

   Recoil rounding also moved spec 011's play-case pins (`test_play`).
3. **The live solver's 1-turn fallback can run out of time.** `solve_budget` holds back 0.7 s for a fallback that
   now takes 1.0 s with one worker on the test board, so it answers "the solver ran out of time on that board"
   where it used to answer. With the usual 10 workers it fits. TODO: size the reserve from the board, or catch the
   fallback's timeout. That is outside this spec.
4. **Moonblast and Iron Head follow the data, not the Smogon thread.** The Champions mod's data gives 30% for both.
   The research thread in `docs/CHAMPIONS_ASSUMPTIONS.md` reports 10% and 20%. Both are modeled at 30%, as Iron Head
   already was. TODO: settle it when a better source turns up.
5. **The inert-ability list is still wrong** (the spec's first non-goal). Good as Gold, Blaze, Overgrow, Justified,
   Unaware and others are carried as having no effect. Spec 013 has since been taken by "I choose who comes in after
   a faint", so this would be 014.
6. **Not mine, seen while building:** another session is writing `specs/013-choose-replacement.md` in this checkout.
   It edited `specs/011-play-vs-engine.md` and `specs/README.md`, and the README now repeats the 011 and 012 rows.
   This branch's commits leave those files alone.

## Rebuild notes (second build, from the spec)

- **Measured:** moves 96 → 192; abilities 98 → 100; common move slots 53.8% → 79.3%; common ability picks 66.0% → 70.7%.
  Rust parity: 0 mismatches over 575 games (400 meta/random plus 175 rule games for the new rules, added to
  `rust/compare.py parity`), restore parity 156, MCTS parity 20. Catalogue 625 → 636 runnable cases, all passing.
- Rust team specs now read `status` and `status_turns`, as Python's do.
- Spec 011's play cases were walked again: recoil rounding moved their MCTS numbers, so their `look_for` lines carry the
  new draws (`play-tour`: 42.2%, `play-back-order`: 76.2%, value +0.17).
- The `flare-blitz-rough-skin` control is Dragonite, for the reason in the first build.
- Tests that used Rough Skin or Power Gem as "the engine can't play this" now use Unburden or Swords Dance (belief,
  recommend, edit, engine turn, Rust errors).
