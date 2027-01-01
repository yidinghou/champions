# 049 Click a square, and watch what tends to follow

Depends on 041, 046 and 048. The owner, 2027-01-01: "in the matrix search, if I click on a cell I want an overlay small replayer of
expected turns and action and outcomes."

## What

- **Clicking a square of the matrix opens a small replayer over it.** The turn is played with that square's two choices, and then
  MCTS plays both sides to the end of the game.
- **It does this 16 times, each with different luck.** The top line counts them: "I win 7, it wins 9", beside the square's own
  score and tries.
- **It opens on the most typical game:** of the commoner result, the one of middling length. The other 15 are numbered buttons, green
  where I win and red where MCTS does.
- **A turn at a time:** the board plays it, the lines beside it say what happened, and above them are both sides' choices and what
  MCTS read before the turn. The next turn follows by itself.
- **Keys:** ← → the turn before or after · Space to the turn's end, or again · [ ] another game · Esc back to the matrix.
- **Watched games too** (077). On a closed sheet each of the 16 games draws their sets from the guess, always ones that can make the
  square's choices. A line says which Pokémon are guesses, not seen yet.
- **Any square opens,** also one MCTS never tried, and those of a past turn.

## Why

- A square is one number, from games finished with random moves. This shows what stands behind it, with sensible moves instead, and
  where the two disagree.

## Case

`play-coin-flip`: ⌃M, then click the top left square.

## Contracts

- **`POST /api/play/play_on`** `{row, col, view}` → `{games: [{winner, over, turns}], first, won, lost, iterations,
  guesses: [my names, theirs] not seen yet, drawn: whether their sets were drawn}`.
- The same square of the same position gives the same 16 games. Their luck is never my game's own, so they can't tell me how my
  turn will roll. My game and its search don't change.

## Non-goals

- Changing the search or the square's score.
