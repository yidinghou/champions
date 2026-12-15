# 025 A watched turn is logged in three tabs, and picked by typing a name

Depends on 023 and 024, and replaces 024's "Before anyone moved". The owner, 2026-12-08: "3 tabs, premove, mega, the
moves … select a pokemon, then it should start logging in the game log", "if I type C then it's selecting charizard",
and then "it should maybe eliminate the rest … and let me press enter". After a first build: "not have the exaggerated
first letter", "4 in one row", "a clear move between states like a back button", and "shift ->".

## What

- **Pre-move, Mega, Moves.** All three show only the four Pokémon on the field, in one row and the same places: player
  2's two, then player 1's. A click starts one entry: for a switch, then who came in. Clicking one entered takes it back.
- **One entry at a time,** shown in the game log as it is written. Confirmed, it plays on the field.
- **A switch and a Mega each have a mark, on the Pokémon** (the owner: "that should be PER pokemon, not on the tab"): on
  Pre-move and Mega, on each one that could; on every tab, on each one that has; and on their lines in the log.
- **Moves is 023's flow:** who moved (the expected one outlined), what it used, at whom, and its panes.
- **Once a move is picked, a checklist beside it names the move** (in its type's colour, and who used it) **and the steps
  that move needs:** Target when it could be more than one, Did it hit, Damage, After effects, and Came in for a switch it
  causes, and, in a closed-sheet game, Item or ability (027). Each is ticked with what was entered, by Pokémon where
  a step asks of each ("Did it hit: Charizard hit · Grimmsnarl missed", 023); at the end it reads "Ready · Shift Enter
  confirms". The owner, 2026-12-08:
  "something … that persists so we know this workflow is all for Parting Shot", and "it checklists after selecting a move".
- **A watched game is laid out in three columns:** the field, the logger beside it, and the turn's log beside that, as
  tall as the field and scrolling past it; the MCTS table keeps the full width below. The logger's controls are a size
  down, and the log's rows are tight. Measured over 2,671 engine turns, a turn's log is 5 entries typically, 10 at the
  99th percentile and 13 at most, so the log column is sized for about 12. Playing against MCTS keeps its layout. The
  owner, 2026-12-08, picking it from mock-ups: the log overlaid on the field "feels busy", and the logger "can be
  smaller buttons".
- **The log reads one line an entry:** an icon for its kind (⇄ switch, a yellow M for a Mega Evolution, ✦ ability,
  ✕ faint, ◷ end of turn), the sprite and name of who acted, the move, its targets with their HP lost, then effects
  after a dot, stat changes short ("Charizard Atk −1"). A move by one that Mega Evolved this turn carries the yellow M,
  as the MCTS table marks it. The row of four in the logger shows each Pokémon's sprite alone, in its side's outline;
  its name still answers type search. The owner, 2026-12-08.
- **A Pokémon not yet said plays a stand-in that never switches anyone or Mega Evolves**, so a switch or Mega shows in
  the log only when I say it happened. The owner: "when I make no switches there should be no switches in the log,
  same with no Megas".
- **Every switch a move or item causes is asked the same way, after its panes:** "Who came in for …?", the same row of
  Pokémon with the switch mark. U-turn, Parting Shot and the rest ask it only when the move landed; Roar, Dragon Tail,
  Circle Throw and Whirlwind ask it for their target, Red Card for the attacker and Eject Button for its holder. Until
  it is answered, the engine's own pick stands in. The owner, 2026-12-08: "U-turn and Parting Shot should have the same
  switch UI … same with Roar".
- **A tab with nothing to ask is greyed and skipped.** Mega goes on to Moves once everyone who could has (one a side);
  while someone still could, Enter goes on.
- **Typing picks:** a tinted search box at the top left of the window shows what's typed, and
  beside it whom Enter would take. Typing marks the letters that
  match, outlines the first and fades the rest; arrows or Tab move between matches. Nothing is marked before typing.
- **Forward is Shift Enter** (the owner, 2026-12-08, replacing Shift →): Enter picks, Shift Enter confirms.
- **Two ways to move, each a button that says what it will do:** forward (Shift Enter: Confirm, Next, Finalize turn) and
  back (Shift ←), which rejects one thing: what's typed, a half-made choice, then the last entry, reopened first and
  discarded on a second press. Enter only picks. Esc and Backspace only edit what's typed.
- A click on a switch or Mega in the log reopens its tab. A change there asks the move cards again.

## Why

- One page mixed switches and Megas, with a button for each beside every Pokémon.
- A number says nothing about which Pokémon it is.

## Default

None.

## Case

`play-real`: `python3 -m champions play --case play-real`. Look-for lines in `cases/play-real.json`.

## Contracts

- **A card's draws** may hold one of `kind` "switch": {`key` "switch|REF|n", `side`, `target` (the one leaving), `value`
  (a team index once told, else null), `options` (as a send-in's: `to`, or `reveal`)}. It is told in `told` like any
  draw. A pivot's choice in `said` may leave out `pivot_to`; the saved turn's choice holds who came in.

## Non-goals

- Typing to set a card's HP, crit or effects: its keys are 023's, but HP moves by 10 with [ and ], since Shift with an
  arrow goes back or on.
- Picking by name when playing against MCTS.
- Asking who comes in when playing against MCTS: a pivot there still names it in the choice, and a forced switch is still
  the engine's draw.
