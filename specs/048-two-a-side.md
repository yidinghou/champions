# 048 Two against two, and a matrix I can page through

Depends on 016, 017 and 046. The owner, 2027-01-01: "I want to play against the MCTS and see the search for 2v2 games - this will
help me understand the implementation. Maybe we have hot keys to scroll down and right in the matrix in case it doesn't fit, or
page key to look at more options."

## What

- **`champions play TEAM.json --bring 2`** plays two against two, with nobody in the back. I pick my two from my six; the
  engine picks its two by the same search as before (017), from 15 pairs of leads instead of 180 brings.
- **The matrix pages.** It shows six of each side's options at a time, and the corner says which: "Rows 7–12 of 84".
  - **Space** or Page Down shows my next six, **⇧Space** or Page Up the six before.
  - **]** shows their next six, **[** the six before. Buttons in the corner do the same.
  - On a past turn, my pick and theirs stay in sight on every page.
- **The arrow keys always scroll it.** ← and → used to change the turn instead, once there was one; that is now **⇧←** and **⇧→**.
- **A search with a fixed count shows a bar,** over the matrix and under "Locked in" while I wait for it. From 100,000 iterations the
  matrix shows what it has so far (070).
- **Its keys are listed along its bottom.**

## Why

- The matrix stopped at six options a side, so an option MCTS had dismissed couldn't be seen at all, nor why. When this was written, a play in
  the case that scored +0.86 had 0.2% of the share, and the top play, at +0.85, had 55%. Decision 065 mended that.
- With two a side there are no switches, so the search is smaller and easier to follow.

## Default

- **Four a side, as before.** `--bring 2` is for studying the search.

## Case

`play-two-a-side`: `python3 -m champions play --case play-two-a-side`.

**Where the game stands,** from my seat: the search against itself, with 065's rule, at 3,000 iterations a move, 150 games each. All two a side.

| Case | Won – lost | What it's for |
|---|---|---|
| `play-coin-flip` | 67 – 83 | Close to even |
| `play-coin-flip-2` | 76 – 73 | Even |
| `play-behind` | 44 – 106 | I'm behind |
| `play-far-behind` | 13 – 137 | I'm far behind |
| `play-misread` | 47 – 103 | MCTS reads it as nearly even, and it isn't |

## Contracts

- **`--bring` {2, 4}**, and `bring_size` in a case.
- **The matrix (`table`)** holds up to 120 options a side while it searches and 30 in a played turn, biggest share first, plus
  `tried`: how many each side's search has tried.

## Non-goals

- Two a side in a watched or closed-sheet game: the command and the server refuse it.
- What the search does: the same search, and the same results.
