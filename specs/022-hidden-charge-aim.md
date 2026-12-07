# 022 Nobody sees where a charge is aimed: not MCTS, and not my record of a real game

Depends on 006 (charge moves), 016 (the per-slot search), 019 (the live Matrix) and 021 (a real game). The owner's
ask, 2026-12-06, of "search reads the full state, so on that turn it probably knows exactly which slot is getting
hit. In the real game, the opponent sees the charge but not where it's aimed": "can we solve" it, then "yes write it
and then implement".

## What

- **MCTS can't read where a charge is aimed.** On the turn a Pokémon releases Electro Shot, Meteor Beam, Solar Beam,
  Solar Blade or Sky Attack, MCTS's choice is the same whichever foe the charge was aimed at: its play, its live
  table and the hint. Each iteration of its search draws the aim at random among the foes' two slots, and the hit
  goes where that draw says, so the value counts both aims.
- **In a real game, their charge asks no target.** On the charge turn you say only the move, and it reads "Electro
  Shot (aim unseen)" on its card, in the turn's log and in the last turn's card.
- **You say the aim when it hits.** On the release turn, its card asks "Aimed at", first on the damage line, between
  your two on the field. It starts dashed and aimed at the left one; ←→ or a click aims it, and the damage moves with
  it. The turn is played and saved aimed there, so the game replays the same way.

## Why

- **MCTS dodged an aim it couldn't have seen.** In the case below, with Electro Shot charged at Charizard, MCTS moved
  Charizard out of the way (a switch or Protect) in 97% of its mix; with the same charge aimed at Farigiraf, only 52%.
  With the aim drawn, it's 75% for Charizard and 85% for Farigiraf whichever way the charge is aimed, number for
  number.
- **The record asked for something the game doesn't show.** Their charge's target was a question you couldn't answer
  until the move hit.

## Default

| Setting | Default | Why |
|---|---|---|
| Where a charge pending at the search's root is aimed | Drawn at random among the foes' slots, each iteration, when two foes stand | The aim was chosen by the other side, unseen; there's nothing better to go on. |

## Case

- **`play-hidden-aim`:** `python3 -m champions play --case play-hidden-aim`. The Rain team against JoeUX9, seed 1,
  with turn 1 pre-played: Archaludon charges Electro Shot at Charizard. On turn 2, read MCTS's live table; the
  look-for lines say how to aim the charge at Farigiraf instead and see the same table.
- **`play-real-aim`:** `python3 -m champions play --case play-real-aim`. A real game against LexiconVGC, whose
  Archaludon has Electro Shot. Turn 1: their Electro Shot asks no target. Turn 2: its card asks "Aimed at", and →
  moves the hit to your Archaludon.

Their look-for lines are in `cases/`.

## Contracts

- **The search's settings are unchanged.** The draw happens at the root only, when a Pokémon there is charging at a
  foe and two foes stand. A search with no pending charge draws nothing extra, so every other case's numbers hold.
- **A real game's menu of theirs:** an option whose move starts a charge this turn has `charges: true` in its view.
- **`expect`'s draws** start with one pick per release of theirs with two of mine to choose from: {`key`:
  "aim|THEIR SLOT", `kind`: "pick", `text`: "Aimed at", `value`: my slot, `options`: my slots with names, `told`}.
- **`expect` and `record` accept** `told` entries "aim|THEIR SLOT": MY SLOT; anything else under "aim|" is refused in
  words. The saved turn keeps the aim in their choice's target, not in `told`.
- **A real turn's view of theirs** has no target and `charges: true` for a charge that started that turn.

## Non-goals

- A charge MCTS plans inside its tree still has an aim it can see. Hiding it there too changed every walked case's
  numbers, for a look two turns ahead.
- A smarter guess at the aim than a coin flip.
- Hiding where MCTS's own charge is aimed from you when playing it: its last turn's card still names it.
- Aims at an ally, and a release with one foe left: nothing to hide or to ask.
