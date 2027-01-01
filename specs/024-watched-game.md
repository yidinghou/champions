# 024 A real game is one I watch: two other players, no lock-in, HP in percent

Depends on 021 and 023, and replaces their view of a real game as mine against an opponent. The owner, 2026-12-07: "for a
real game, we don't know which team brought if we are a 3rd party observer … also maybe don't require player 1 to lock
in", and then: "replace real game. HP make it be % only not value. MCTS keep it on screen".

## What

- **Where Pokémon are picked, player 2 comes first** (leads, switches and Megas, send-ins), as in the game.
- **Start asks nothing but who each side led with.** Neither side's four is picked; each side's other two stay "?".
  **If I picked my four at team preview, my back two are known** (077): they show on my bench, and MCTS names who I switch to.
  Leading with one that isn't in it leaves my back two "?".
- **No lock-in.** A turn opens on its record. First "Before anyone moved": who switched out and who came in, and who
  Mega Evolved. Then, for either side, 023's questions: who moved, what it used, at whom, and its panes.
- **A move that switches its user out** (U-turn, Parting Shot) asks at whom, then, on its own screen, who came in.
- **A Pokémon not seen yet is named when it appears,** from that side's species not shown; the turn's record is kept.
- **Who came in for a fainted one opens the next turn,** for either side, not the turn it fainted in. The owner,
  2026-12-07: "should be beginning of next turn not end of first turn".
- **Each action I confirm plays on the field and joins the move list** to its right; there is no separate text log.
  Clicking a move in the list reopens it.
- **Any played turn can be redone** ("Redo turn N", or Esc on a fresh turn): it comes back as entered, and the turns
  after it are dropped. The owner, 2026-12-07: "later turns simpler is right".
- **Targets follow the field:** who stands there after the moves already confirmed, without the ones that have fainted.
- **A question with one answer isn't asked:** nothing to switch or Mega, the only Pokémon that could come in, the only
  move, a card with nothing to fill in. Going back to one shows it. The owner, 2026-12-07: "just default it for me".
- **A game that stops before the last faint** (a forfeit) is ended with "End game": who won, or no result. The finished
  turns are saved; "Back to the game" takes it back. The end screen shows the winner, the turns, the file, and redo.
- **HP is a percentage everywhere:** cards, field, move list and log.
- **The players are named "Me" and "Opp"** (player 1 and player 2) in the title, the leads question, the cards, the
  log and the end screen, whatever the team files call them (019).
- **MCTS stays on screen,** its rows and columns under the players' names.

## Why

- A watched game shows neither bring and has no "my turn": everything is seen as it happens.
- The screen watched shows HP as a percentage.

## Default

None.

## Case

`play-real`: `python3 -m champions play --case play-real`. Look-for lines in `cases/play-real.json`.

## Contracts

- **`start`** with `real: true` takes no `bring`; `now` is {`kind`: "leads"}. **`leads`** {`leads`: [two of side 1's six,
  two of side 2's], `four`?: up to four of my six, whose back ones are then never guesses} opens turn 1. The game's `unseen` is a list per side. `lock` and `unlock` don't apply.
- **`now`** in a turn is {`kind`: "record", `turn`, `menu`: per side, {slot: options}}. An option is {`choice`, `view`},
  with `reveal`: species when it names one not seen yet (its choice then lacks the team index).
- **`now`** after a faint is {`kind`: "sends", `turn`, `sends` [{`side`, `slot`, `for`, `options`}]}. **`send`**
  {`sends`: {"SIDE,SLOT": index}} plays the last turn again with them and opens the next.
- **`finish`** {`winner`: 0, 1 or null} ends and saves; {`resume`: true} takes it back and removes the file. A saved
  game adds `ended_early`, and its result may be "unfinished". Saving the same game again replaces its file.
- **`reopen`** {`turn`} replies {`game`, `record`: the body entered for that turn}. **`release`** {`keep`: team indexes
  per side} makes a guess again of any species named but never on the field and not kept.
- **`expect`** also replies `steps`, `before`, `arena_before`; each card's `upto` counts the steps up to it.
- **`reveal`** {`side`, `species`, `index`?} replies {`game`, `index`}: where that species now sits in the team.
- **`expect` and `record`** take `said` {"SIDE,SLOT": choice}, `mega` {"SIDE,SLOT": true}, `order`, `told`, `fixes` and
  `sends` {"SIDE,SLOT": index}. A release's aim is told as `aim|SIDE,SLOT`.
- **A saved turn's `real`** adds `both: true`, and its `sends` are keyed "SIDE,SLOT". Older turns still replay.

## Non-goals

- Choosing who a Roar, Dragon Tail or Red Card brings in: the engine picks, and only an unseen one can be renamed.
- Logging a game I'm playing myself.
