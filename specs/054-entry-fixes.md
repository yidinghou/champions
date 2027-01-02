# 054 Typing a turn: three fixes

Depends on 036, 043, 044 and 052. The owner, 2027-01-01: "I can't log 'tatsugiri failed' after my Moonblast KO'd their Dondozo", "I want to
add an item (or ability) reveal for a Pokémon that has already moved", and "a stray key undoes work".

## What

- **The page doesn't wait for a Pokémon with no action this turn:** a Tatsugiri that began the turn inside Dondozo, even if Dondozo is
  knocked out and it comes out, or one recharging.
  - A line typed for it anyway ("tatsugiri failed") is kept as I wrote it, tagged *no action in the engine*. It changes nothing else.
- **An item or ability can be said for any active Pokémon,** one that has moved included: "dondozo leftovers", "prim item sitrus berry".
  - One that has moved is offered only its items and abilities. Moves and switches stay with those yet to act.
  - It goes with the last line logged. It isn't a move, and the order of the turn doesn't change.
- **Only the Back button goes back.** No key does: not ⌫, Esc, or Shift ←. (The owner, 2027-01-01: "maybe no key but manual button?")
  - It takes back one thing at a time within the open turn: a line, then who came in, a Trace answer, or a lead.
  - At the turn before it asks "Redo turn N?" first.
  - ⌫ and Esc never go past the line being typed. Inside it they work as before.
- **Add a line** opens a turn that closed itself. A letter no longer does.
- Playing against MCTS, the same: Back takes back a line of mine.

## Why

- In the key logs typed by hand, 35 of the 37 things taken back came from Esc or ⌫ on an empty box, and 11 were then logged again word for word.

## Case

`play-entry-fixes` (`python3 -m champions play --case play-entry-fixes --closed-sheet`).

## Contracts

- **This replaces** 043's Esc and ⌫ that go back, 024's Shift ←, 040's ⌫ on an empty box, and 052's turn that opens again when I type.
- **`notes`** in a record body and its `entered`: `[{side, slot, name, text}]`. A card's Pokémon have `inside`.
- **A note changes no replay:** a saved game plays to the same end with or without it.

## Non-goals

- The engine's Commander rule (036) is right, and stays: Tatsugiri gets no action on the turn Dondozo is knocked out.
