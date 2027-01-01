# 048 Two against two, and a matrix I can page through: build file

## Plan

- **`solver/preview.py`:** `brings` takes `size`; with 2 a bring is the two leads. The Rust search already takes any list of brings.
- **`explore/play.py`:** `Play.size`; `_table` takes how many options to keep (`TABLED` 120, `KEPT` 30). A saved game's `preview`
  keeps its `size`, so it replays; one without it brought four.
- **`static/new.js`:** the page cuts the table it was sent into pages of six, so paging asks the server nothing.

## Measures

- Two a side, turn 1 of the case: 84 pairs for me and 70 for them.
- The first 60 × 60 of them came to 122 KB a reading, once a second, on this machine only. A played turn keeps 30 × 30.
- The case's lines were walked in the browser at 1280 × 640, where the matrix doesn't fit either way.
- **The even and losing cases:** 690 matchups of two a side searched for 2,500 iterations each; 38 of them (24 read as about even, 14
  as behind) played 50 times by the search against itself; the five chosen played 150 times more on fresh seeds. The
  counts in the spec are 150 games each replayed with 065's rule. An even one is known only to about 8 points either way.
- MCTS's own reading is a poor guide to the result: of matchups it read within 0.1 of even, one came out 42 – 7 and another
  12 – 38.

## Gaps

- A played turn can be paged only as far as the 30 options kept, though the corner counts all that were tried.
