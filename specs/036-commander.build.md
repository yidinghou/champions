# 036 build

## Plan

Python first: `engine/commander.py` (the update, `inside`, `held`, Order Up's stat), called first in `update_all`;
then the places that read it (legal choices, validation, the turn queue, trapping, pivots and forced switches, Eject
Button and Red Card, a `commanding` move stage, `decisions.blocked`), Order Up's `order_up` effect key, and the log
words. Rust beside it, line for line. Then the stand-ins removed, a parity rule set, the catalogue entry, tests, the
case, and the walks.

## Choices

- **Two volatiles holding team indexes** rather than new fields on each Pokémon: they ride in every state dump, the
  Rust restore reads them as integers, and the search's position key already covers volatiles (decision 059).
- **The slot drops out of the choices** instead of a "pass" choice. A side down to one Pokémon already looks like this
  to the solver, the play page and a real game's cards, so none of them changed.
- **The update runs side 0 then side 1, slot order**, not by Speed: only the boosts' log order could differ, and the
  two engines must agree.
- **Dondozo's boosts log with cause `commander`**, in Showdown's order (Attack, Sp. Atk, Speed, Defense, Sp. Def). They
  count as raised stats, so a foe's Mirror Herb copies them, as in Showdown.
- **Red Card is used up** when its holder is hit by a Dondozo with a Tatsugiri inside, and the switch doesn't happen
  (Showdown uses the card, then refuses the drag). Eject Button is kept (Showdown checks first).
- **Pages:** the step list marks a miss "Missed · inside Dondozo" (`steps._why`). The field plates show no marker for
  being inside: they show no volatile at all today (Taunt and Substitute neither), so one would be new UI for the
  owner to rate.

## Tasks

1. One commit: both engines, the stand-ins removed (`belief/team.py`, the closed sheet, `rust/compare.py`), the rule
   set, the catalogue entry, `tests/test_commander.py`, the updated closed-sheet and M-D tests, the case
   `play-commander`, decision 059, `docs/ENGINE.md`, this spec and build file.

## Measures

- Parity: the new rule set "036: commander, order up, red card, eject button", 40 games, 0 mismatches. In 200 random
  games of it (Python, the parity policy) Tatsugiri went in 200 times and came out 82 times after Dondozo fainted;
  moves into it missed 1,740 times; Order Up raised Speed 712 times; Red Card was used 157 times with no switch.
- Gate: 806 tests, Rust parity, restore parity and MCTS parity all clean.
- Catalogue: `commander` added, 4 runs (two positive, a control, an interaction), all passing.
- M-D usage the engine plays (Pikalytics, species with 1% or more, weighted by use): moves 98.1%, abilities 98.2%,
  items 99.9%.

## Gaps

- Not checked against Champions itself: every rule is Showdown's.
- A Tatsugiri holding Tatsugirinite (88% of them) that goes in can't Mega Evolve while inside, as in Showdown.
- The play page's Switch tab says "Nobody to switch to." for a Dondozo with Tatsugiri inside, the same words it uses
  for any trapped Pokémon.
- Eject Button: the owner asked whether Champions has it. The item data has it and Pikalytics shows it held, so its
  rule stays.
