# 045 build

## Choices

- **Hover, not click, for what is hidden** (the mock-up said click): a click on a row already opens it or replays the turn.
- **A folded knock-out keeps its row in the page, hidden:** the player counts a row for each step.
- **Names stay in the page for screen readers,** and the walks read them.
- **On the three areas of PR #43** (rebased 2026-12-31): the page around the log, Replay, Matrix and the reveals are its; the
  rows, the three parts and the field's columns are these. What a refused line showed goes back off the sheet.

## Measures

- 941 tests pass. Walked at 1440x900: `play-line-order` (10 checks) and `play-going-back` (21), no page errors. Looked at a
  watched game on Dusk and Soft paper, and a game against the engine.

## Gaps

- Recoil in an open turn is worked out from the expected damage, not what I typed, so it can be a few percent off until the
  turn is played (the engine's, there before this).
- A flinch shows on the flinched one's own row, not on the hit: the steps don't say which hit caused it.
- The details need a pointer: on a touch screen they can't be seen.
