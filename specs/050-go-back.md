# 050 Go back to a turn, or let MCTS choose again

Depends on 020, 040 and 045. The owner, 2027-01-01: "I want to be able to visit a prior state and play from there. it should be in
the turn log maybe a button."

## What

- **Each finished turn in the turn log has a ↶ Back button.** It opens that turn again as it stood before anyone chose: the board,
  my choices, and MCTS thinking about it afresh. It works after the game has ended too.
- **Nothing is lost.** The turns I leave are set aside, in a row at the top of the log: "Set aside: turns 3–6 · MCTS won", with a
  **↷ Return** button. Returning sets aside the line I was on, so I can go between the two, or more.
- **Going back to a turn keeps its first dice.** So what changes comes from what I chose.
- **⚄ Reroll, beside it, plays that turn again: MCTS draws its choice again, on new dice** (075). (The owner, 2027-01-01: "there should be a reroll button for
  opponent choice to show there is a mix / randomness in addition to the back.") What I chose and what it thought stay. Under
  the turn are the choices it draws between, their odds, and how often each has been drawn; the one in play is outlined.
  - Under them, each move that can miss: how often it hit, of the times it was used on that target.
  - It draws as it does in play: between its top choice and any with at least half that share. Where only one is, a reroll
    still rolls new dice.
  - A reroll of the last turn replaces it. One of an earlier turn, or of the turn that ended the game, sets the line aside, as going
    back does.
  - Each turn of a saved game keeps its own seed, and replays from it.
- **Every line I finish is a saved game of its own,** and says which turns I went back to. `champions games` shows it.
- **A past turn's matrix marks what was played:** my row and its column are each a gold band, labelled "played", and cross at the
  square that happened. (The owner, 2027-01-01: "we should highlight both column and row of past matrix with the actual.")

## Why

- To see what one other choice would have led to, from the same position, without playing the game again up to it.

## Case

`play-coin-flip`: play two turns, then ↶ Back on turn 1.

## Contracts

- **`POST /api/play/go_back`** `{turn}` and **`/api/play/take_line`** `{line}` → `{game}`; so does **`/api/play/reroll`** `{turn}`.
- **A game's `lines`:** each line set aside, as `{from, last, over, winner}`. **A saved game's `went_back`:** the turns, in order.
- **A saved game never replaces another's file.** One that would have the same name gets `-2`.

## Non-goals

- Watched games: they keep their own Redo, which drops what came after.
- Lines set aside are kept while the game is open. A new game, or closing the program, ends them; finished ones are saved.
