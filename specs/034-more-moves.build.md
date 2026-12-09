# 034 build

## Plan

The 18 table moves first, since both engines read the same table. Then three new effect keys: `failed_power`
(Stomping Tantrum), `multi_accuracy` (Triple Axel, Population Bomb) and `rising_power` (Triple Axel). Python first,
Rust beside it, then parity rule sets, the catalogue, tests and the three cases.

## Choices

- **What counts as failing** follows Showdown's `moveLastTurnResult === false` (decision 058):
  - a `fail` logged during the move (can't move, no target, Fake Out late, Protect last or chained, Recover at full
    HP...), or a target lost at the immunity or accuracy stage, and no damage dealt;
  - protected, absorbed, bounced, and a status move into a Substitute leave no failure.
- **The `fail` count lives on the battle** (`fails`), bumped in Python's `log_event` and Rust's `fail`, the one place
  each engine logs one. It counts with the log off, so search and play agree.
- **Two fields on each Pokémon:** `move_failed` for this turn, and `failed_last_turn`. The first becomes the second
  at the end of the residuals. Both clear on switching out. Only `failed_last_turn` is in a state dump, since
  `move_failed` is always false between turns. Both are in the transposition key.
- **Per-hit accuracy reuses the accuracy stage's roll** (`lands`, with the label `accuracy:<move>`), so a forced
  outcome in a test or case queues the first roll and the later ones together. Skill Link skips the later rolls.
- **Triple Axel's power** is the base power times the hit number, set per hit before the damage calc. Technician and
  the like see each hit's own power.
- **Shell Smash** lists its drops before its raises, Showdown's order, so White Herb restores them after.
- **The cases pre-play their turns** against JoeUX9. Charizard (Flying) gives the immunity, and Farigiraf the
  grounded target. The seeds were picked so the dice show the thing: seed 2 has Triple Axel miss its third hit on turn
  2, and seed 9 has Ice Fang freeze.
- **A multi-hit move's log ends in '... was hit N times'**, after the last hit's damage, as Showdown's does. It is
  read from the `hit` events the engines already log, so neither engine changes.

## Tasks

1. f7a648a: the table, the three keys in both engines, the state fields, parity sets, catalogue runs, tests,
   cases and decision 058.
2. 24d569d: a multi-hit move's log line, in `engine/pretty.py` only (Rust draws no log).
3. 8b02ba4: `teams/regmd/` committed with the moves back. The files existed only in the working tree when f7a648a
   changed them, so a rebuild from the specs needs this commit (or the Contracts above) to have them at all.

## Measures

- Share of M-D move usage the engine plays (Pikalytics, species with 1% or more): 97.1% to 98.2%.
- Moves modeled: 241 to 262.
- Catalogue: `failed-move-power` added (5 runs), 8 stubs given runs (Triple Axel, Population Bomb, Skill Link,
  Frost Breath, Flower Trick, Shell Armor). 663 of 663 runnable cases pass.
- Parity: 5 new rule sets. 750 rule games, 0 mismatches.

## Gaps

- Technician on Triple Axel (`technician-per-hit`) is still a catalogue stub to verify.
- **Only flinch has a test** among the "couldn't move" failures. Sleep, freeze, full paralysis and confusion take the
  same `fail` path in both engines, but no test drives them.
- **A status move bounced by Magic Bounce that then fails** logs its `fail` inside the original user's move, so that
  user's `move_failed` is set. Decision 058 says a bounced move leaves no failure. Both engines agree, so parity can't
  catch it.
- **The log line comes only for moves with a hit count** (`multihit` in the move data). Parental Bond's second hit gets
  no line, though Showdown prints "Hit 2 times" for it.
- The position-key change (`move_failed` in `rust/src/mcts.rs`'s `node_key`) changes any search's table. The closed
  cases (`play-closed-clues`, `play-closed-mcts`) were walked again after it (028 and 029 build files).
