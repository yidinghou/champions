# 025 A watched turn is logged in three tabs, and picked by typing a name

Depends on 023 and 024, and replaces 024's "Before anyone moved". The owner, 2026-12-08: "3 tabs, premove, mega, the
moves … select a pokemon, then it should start logging in the game log", "if I type C then it's selecting charizard",
and then "it should maybe eliminate the rest … and let me press enter".

## What

- **Pre-move, Mega, Moves.** Pre-move and Mega show only the Pokémon on the field. A click starts one entry: for a
  switch, then who came in. Clicking one already entered takes it back.
- **A switch or a Mega is confirmed on its entry in the game log;** then it plays on the field. One entry at a time.
- **Moves is 023's flow:** who moved, what it used, at whom, and its panes. Its last pane's button is Confirm, and the
  game log shows the entry as it is being filled in.
- **A tab with nothing to ask is greyed and skipped.** Mega goes on to Moves once everyone who could has (one a side);
  while someone still could, Enter goes on.
- **Typing picks:** the letters that tell a name apart show as a key cap. Typing outlines the first match and fades the
  rest; arrows or Tab move between matches; Enter picks. With nothing typed, Enter does the next step, as before.
- A click on a switch or Mega in the log reopens its tab. A change there asks the move cards again.

## Why

- One page mixed switches and Megas, with a button for each beside every Pokémon.
- A number says nothing about which Pokémon it is.

## Default

None.

## Case

`play-real`: `python3 -m champions play --case play-real`. Look-for lines in `cases/play-real.json`.

## Contracts

None: the server's endpoints and the record's body are as in 024.

## Non-goals

- Typing to set a card's HP, crit or effects: its keys are 023's.
- Picking by name when playing against MCTS.
