# 007 No Fake Out that can only fail

Depends on 002: the bug was found in the explorer, and the fix is watched there.

## Why

In the explorer, MCTS picked Incineroar's Fake Out on its second turn out, and the cell showed "couldn't move ·
first_turn_only". The engine is right to fail it, because Fake Out works only on the user's first turn out. The
solver was wrong to offer it:
1. **The engine's legal choices still list Fake Out after the first turn.** That matches the game: you can select
   it, and it fails.
2. **The shortlist ranks moves by the damage estimate,** which never asks whether a move can work this turn. A
   turn-2 Fake Out scores as a real hit, its damage plus the priority bonus. When the user's other attacks are
   resisted, it makes the top 2.
3. **MCTS can't tell "do nothing" from a weak attack** in a few seconds of search. Random playouts waste turns on it
   too.

**Measured** (the original reproduction):
- **The teams.** Player 1: Incineroar (Intimidate; Fake Out, Night Slash, Parting Shot, Will-O-Wisp), Aerodactyl
  (Pressure; Rock Slide, Protect) and Garchomp on the bench (Sand Veil; Earthquake). Player 2: Tyranitar (Sand Stream;
  Rock Slide, Protect), Golisopod (Shell Armor; Iron Head, Protect) and Gengar on the bench (Levitate; Shadow Ball).
- **Turn 1:** Incineroar Fake Outs Golisopod, and the other three Protect.
- **The shortlist then:** Night Slash at Golisopod (0.26) and Fake Out at Golisopod (0.20) make it, ahead of Night
  Slash at Tyranitar (0.13).
- **MCTS, 3 s:** about 92% of the mix on joint actions with the failing Fake Out. Its best Fake Out row scored about
  +0.21 over 1,700 playouts, against the Night Slash row's +0.14 over 89, which is inside the noise.

The original fix also copied the engine's first-turn check into the solver. That is the kind of copy constitution §1
forbids: if the engine's rule changes (a new first-turn-only move, a new way to reset the counter), the copy drifts.

## Behaviour

- **Studying a position,** on a Pokémon's first turn out Fake Out is among its options. From its second turn out it
  isn't, so the grid never offers a move that can only fail.
- **If Fake Out is the slot's only choice** (no other move, no one on the bench), it stays, so the slot isn't left
  with nothing to do.
- **Asking the engine directly,** its legal choices are unchanged. An RL agent, a scripted turn or the live page can
  still choose a turn-2 Fake Out, and it fails with "first_turn_only" as in the game.
- **Watching MCTS** in that position, its mix moves to the attacks that can land.

## Acceptance

### Case: `fakeout-second-turn`

Title: "Fake Out on the second turn: offered on Incineroar's first turn out, gone from MCTS's options after it". Seed 1
(the default), no pre-played turns. Each side brings two, so nobody can switch.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1, left | Incineroar | Intimidate | — | Fake Out, Snarl, Protect |
| Player 1, right | Houndoom | Unnerve | — | Snarl, Protect |
| Player 2, left | Whimsicott | Prankster | — | Giga Drain, Protect |
| Player 2, right | Meganium | Overgrow | — | Giga Drain, Protect |

1. State 0: Analyze. Player 1 has 6 options. Incineroar's are Fake Out at Whimsicott, Fake Out at Meganium, and
   Protect. Snarl is left out because Fake Out at either foe outranks it on the first turn. The dummies can't win, so
   every cell is about +1.00 and the mix is even.
2. Open a cell where Incineroar uses Fake Out at a foe that doesn't Protect. Fake Out goes first and does 20-24 to
   Whimsicott (of 135) or 17-21 to Meganium (of 155), more on a crit. The target then shows "couldn't move ·
   flinch". A foe that Protects shows "Protected" instead.
3. Go to State 1 from any cell (even one where Incineroar Protected) and Analyze. Fake Out is gone: Incineroar's
   options are Snarl and Protect, and Player 1 has 4 options.
4. Before the fix, State 1 still offered Fake Out at Whimsicott (6 options), and its cells showed Incineroar
   "couldn't move · first_turn_only". Open a few State 1 cells: no step shows that line now.

Notes from walking the case on the original build:
- On line 1, "even" is approximate. At half a second of search, five options had about 19% each and one about 4%.
- On line 4, the shortlist before the fix (checked after a Protect turn) offered Fake Out at both foes and dropped
  Snarl, which still gives 6 options.

### Automated

1. **Offered only on the first turn out.** Singles, seed 1: Incineroar (Intimidate; Fake Out, Flamethrower) against
   Garchomp (Dragon Claw).
   - Fake Out is among the solver's options for the slot.
   - After one turn of Flamethrower and Dragon Claw, the moves offered are exactly Flamethrower.
   - The engine's legal choices still include Fake Out.
2. **Kept when it is the only choice.** Incineroar knows only Fake Out. After one turn of Fake Out and Dragon Claw,
   the moves offered are still exactly Fake Out.
3. **The case's shortlists.** On `fakeout-second-turn`:
   - at State 0, Incineroar's shortlist is Fake Out, Fake Out, Protect;
   - after a turn where both of Player 1's Pokémon Protect, it is Snarl, Protect.
4. **The solver and the engine agree.** For every move the solver leaves out as sure to fail, playing it through the
   engine logs a failure with reason "first_turn_only", and for every one it keeps, it doesn't. This holds for each
   first-turn-only move the engine models (today only Fake Out), so a new one is covered without a new test.
5. **The gate.** It passes with no existing test edited.

## Contracts

- **The engine decision "fails as not the first turn",** by role: (the user, the move) → true when the move works only
  on its user's first turn out and the user has already been out a full turn. It is pure. The engine's can-move stage
  calls it and logs the failure with reason `first_turn_only`. The solver calls the same function. Which moves count
  comes from the engine's effects table (the first-turn-only effect), not from a list of move names.
- **The solver's per-slot options.** They are the engine's legal choices:
  - without duplicate choices for moves that don't take a chosen target;
  - without any move the decision above says is sure to fail, unless that leaves the slot with nothing, in which
    case the slot keeps all its choices.

  Every solver path reads its options from here: MCTS's shortlist, the unfiltered joint actions, random playouts and
  the greedy opponent. Spec 008 ports the same rule to Rust and spec 009's parity checks it.
- **The engine's legal choices are unchanged.** So is the explorer's step call, which plays whatever choices it is
  given.
- **Docs.** `docs/DECISIONS.md` gains a short numbered entry (the next free number after 031): the solver leaves out
  moves the engine says are sure to fail, while the engine still lists them. It records the measures below.

## Constraints

- **One copy of every rule (§1).** The solver asks the engine's own first-turn decision. It doesn't re-check the
  effect flag and the turn counter itself.
- **Legal choices stay the game's.** Only the solver's options shrink. The RL action space and the engine's
  validation are untouched.
- **Never leave a slot empty.** A slot whose only choices are sure to fail keeps them.

## Non-goals

- **Other moves that fail for sure** (a status move into a Pokémon that already has that status, Protect's 1-in-3
  chain, and so on). Only the first-turn rule is in scope; see Open questions.
- **The damage estimate's handling of Fake Out.** The move is removed before ranking, so its score doesn't matter.
- **Changing what the engine offers, or the live page.**

## Measures

| Measure | How | Expect about |
|---|---|---|
| MCTS mix on the failing Fake Out, before | the reproduction above, 3 s | about 92% of the mix on joint actions with the Fake Out |
| MCTS mix after | the same | about 90% on Night Slash rows, no Fake Out offered |
| Shortlist before | the same | Night Slash at Golisopod 0.26, Fake Out at Golisopod 0.20, Night Slash at Tyranitar 0.13 |
| Gate test count | the whole suite | the original went from about 536 to 538 |

## Open questions

- **Extend "sure to fail" to other deterministic failures?** Default: no. Each would need its own engine decision
  and measure, and constitution §5 prefers letting the search decide.
- **Should the explorer mark a legal choice the solver left out?** Default: no. The Matrix shows the solver's
  options; the engine's full list isn't a UI element today.
