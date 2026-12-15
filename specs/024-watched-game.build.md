# 024 A watched game: build file

## Plan

`explore/real.py`: both sides masked, named and told; the open turn is the record; `play.py` needs no bring and holds no
replacement. `game.request_replacements_for` takes told send-ins for either side. Page: both leads, "before anyone
moved", reveal in place, percentages (`D.pct`).

## Choices

- Switches are asked first, since they happen first: asked later, they would change cards already confirmed.
- A choice is sent as itself, not as a menu number, so naming a species can't shift it.
- The unseen are guessed as before (the team file's `bring`, else the first of the six that didn't lead), for both sides.
- (Later, 95aca37.) The players read "Me" and "Opp" everywhere the page names them, not the team files' names
  (019). The look-for lines of `play-real`, `play-real-aim` and the 034 cases were changed to match.

## Tasks

1. Server, engine and tests. 2. Page. 3. Cases, decision 051.

## Measures

None.

## Gaps

1. MCTS reads a guessed bench on both sides, so early values are weaker.
