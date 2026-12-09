# 037 build

## Plan

Two batches, each Python first, then Rust line for line, then a parity rule set before the next batch.
- **A:** the moves and abilities that fit hooks the engine already had: Super Fang, Scale Shot, Foul Play, Ice Spinner,
  Strength Sap, Life Dew, Heal Pulse; Marvel Scale, Magma Armor, Leaf Guard, Illuminate, Telepathy, Synchronize,
  Analytic, Magician; Damp as inert.
- **B:** the ones that needed new state or a new rule: Hyper Beam, Rage Fist, Beat Up, Imprison, Perish Song, Phantom
  Force, Dragon Darts, Skill Swap; Emergency Exit, Moody.

Then the catalogue entries, the tests, the log words, the case and its walk.

## Choices

- **Hyper Beam's recharge turn drops the slot from the choices,** as Commander's did (`decisions.cannot_act`). The
  `mustrecharge` volatile holds the turn it was set and goes at the end of the next turn.
- **Phantom Force hides through the charge mechanism** (`charge.hide`). "Out of reach" is now one check,
  `decisions.out_of_reach` and Rust's `out_of_reach`, answering "commanding" or "vanished", for the move stage, Perish
  Song and the solver.
- **Rage Fist's count is a field on each Pokémon,** `times_attacked`, kept on switching, as Showdown keeps it. It is in
  the state dump, the digest and the search key. Every hit counts, a Substitute's included.
- **Dragon Darts sets `smart`** when the target has a partner. Each foe then takes one hit; once a stage drops one of
  them, the smart flag goes and the other takes both.
- **Emergency Exit switches the first bench Pokémon in,** as Eject Button does. After a move only the last target that
  qualifies goes, as Showdown's switch flags leave it, and the attacker's pivot is called off. After end-of-turn
  damage each one that crossed half goes, before faint replacements.
- **Heal Pulse is offered at the user's ally only** (`aims_at_ally`), or at the foes if the user stands alone. Aimed at
  an ally that has fainted, it fails, with no retarget.
- **Analytic reads the turn's choices and who has moved;** outside a turn's actions it is off.
- **Beat Up uses the hitters' current species and team order** (Showdown: the set's species and the party's current
  order), and the user's Attack for every hit, as in gen 5 on.
- **Perish Song's count starts at 4 and falls at the end of each turn;** it logs `perish` with the count and faints at 0.
  Showdown's residual order (24) is approximated per Pokémon, after Leech Seed and binding.
- **Moody draws twice with the label `moody`,** the up stat and then the down stat.

## Tasks

1. One commit: both engines, the rule sets, the catalogue entries `backlog-moves` and `backlog-abilities`,
   `tests/test_backlog_moves.py`, the tests that used Emergency Exit and Phantom Force as unmodeled examples (now
   Opportunist and the four moves that hide), the case `play-backlog-moves`, decision 060, `docs/ENGINE.md`, this spec
   and build file.

## Measures

- Parity: two rule sets for batch A and two for batch B, 40 games each, 0 mismatches. Gate: Rust parity
  (1,275 games), restore parity and MCTS parity all clean; 834 tests pass.
- Firing, 100 random games per rule set (Python, the parity policy): Strength Sap healed 299 times, Heal Pulse 588,
  Ice Spinner ended a terrain 78 times, Synchronize gave a status back 44 times, Magician took 105 items, Telepathy
  turned 14 attacks away, Leaf Guard 10, Illuminate 11. Hyper Beam set a recharge 128 times, Perish Song counted 1,203
  times and fainted 179 Pokémon, Imprison went up 106 times, Phantom Force made attacks miss 51 times, Emergency Exit
  went 506 times, Skill Swap swapped 484 times.
- Catalogue: `backlog-moves` (21 runs) and `backlog-abilities` (15 runs), all passing.
- M-D usage the engine plays (Pikalytics, species with 1% or more, weighted by use): moves 99.4%, abilities 99.4%.
  The largest one left is Toxic Debris (038).

## Gaps

- Not checked against Champions itself: every rule is Showdown's.
- The engine picks Emergency Exit's replacement, as it does Eject Button's.
- A move that brings an Emergency Exit holder to half and then has a berry heal it back above half still switches it
  out: the berry comes at the update after the action, and Showdown's comes first.
- Recoil, Life Orb and hazard damage don't set off Emergency Exit; hits and the end of the turn do.
- Baton Pass doesn't pass Perish Song's count.
- The recharging Pokémon's turn shows nothing on the page until the end of the turn, when "is no longer recharging"
  shows.
