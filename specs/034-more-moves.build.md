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
- **The cases pre-play their turns** against JoeUX9, whose Charizard (Flying) gives the immunity and Farigiraf the
  grounded target. Mine come from `teams/regmd/`: LenVGC's Garchomp (Stomping Tantrum), SplashPlate's Meowscarada
  (Triple Axel, Flower Trick), and for the cheap moves a mix with a White Herb Torkoal. The seeds were picked so the
  dice show the thing: seed 1 for Stomping Tantrum (every seed shows it), seed 20 for Triple Axel missing its third
  hit on turn 2, seed 5 for Ice Fang's freeze. Torkoal has Shell Armor, not Drought: nothing freezes in sun.
- **Battle Armor is modeled.** Both engines already stopped crits for it, but it wasn't on either list of modeled
  abilities, so a team with it was refused. Mold Breaker ignores it, as Showdown has it.
- **A multi-hit move's log ends in '... was hit N times'**, after the last hit's damage, as Showdown's does. It is
  read from the `hit` events the engines already log, so neither engine changes.

## Tasks

1. e13b200: the table, the three keys in both engines, the state fields, Battle Armor, parity sets, catalogue runs,
   tests, the cases `play-stomping-tantrum` and `play-cheap-moves`, and decision 058.
2. 93c3534: a multi-hit move's log line, in `engine/pretty.py` only (Rust draws no log), and the case
   `play-triple-axel`.
3. The next commit: `teams/regmd/` committed with the moves in (they were already in the files), this build file, and
   `play-closed-mcts` walked again after the key change.

## Measures

- Share of M-D move usage the engine plays (Pikalytics, species with 1% or more, weighted by use): 97.1% to 98.2%.
- Moves modeled: 241 to 262.
- Catalogue: `failed-move-power` added (5 runs). Nine stubs given runs: fixed-three, fixed-ten, per-hit-accuracy,
  miss-first-hit and skill-link-fixed (Triple Axel, Population Bomb, Skill Link), always-crit and
  always-crit-flower-trick (Frost Breath, Flower Trick), shell-armor and battle-armor. Runnable cases: 650 to 664,
  all passing.
- Parity: 5 new rule sets. 750 rule games at the gate's 25 a set (1150 games in all), 0 errors, 0 mismatches.
  Restore parity 166 games and MCTS parity 20 positions, 0 mismatches.
- Python tests: 770 to 789 (`tests/test_more_moves.py`, 19).

## Gaps

- Technician on Triple Axel (`technician-per-hit`) is still a catalogue stub to verify.
- **Only flinch has a test** among the "couldn't move" failures. Sleep, freeze, full paralysis and confusion take the
  same `fail` path in both engines, but no test drives them.
- **A status move bounced by Magic Bounce that then fails** logs its `fail` inside the original user's move, so that
  user's `move_failed` is set. Decision 058 says a bounced move leaves no failure. Both engines agree, so parity can't
  catch it.
- **The log line comes only for moves with a hit count** (`multihit` in the move data). Parental Bond's second hit gets
  no line, though Showdown prints "Hit 2 times" for it.
- The position-key change (`move_failed` in `rust/src/mcts.rs`'s `node_key`) changes any search's table.
  `play-closed-mcts` was walked again and its lines updated (029 build file). `play-closed-clues` reads no search
  table; its notes are held by `tests/test_closed.py`, which passes unchanged.
- **`teams/regmd/` has eight files, not the Contract's seven.** 08 (Scraftita, a Reg M-D Mega Blaziken replica) was
  in the working tree with the rest; it loads with no set problems and is committed with them.
