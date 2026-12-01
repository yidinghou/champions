# 015 A hint while I choose: build file

## Plan

The search already has everything a hint needs: its row mix for Player 1, and a matrix that scores each of my pairs
against its own mix. What was missing was a way to read it while it runs, and somewhere to show it.

1. **Rust peek** (stop mode, 038). A "peek" line on standard input raises a request counter. Each worker, at its next
   iteration boundary, hands over a copy of its root's statistics. The last one in assembles the reply with the same
   code as the final reply, and writes it with `stopped_by` "peek". Nothing touches a random stream or the tree. The
   per-slot spike's single tree does the same.
2. **Python plumbing.** `rustbin.Session.peek` and `native.Search.peek`. The peek and the stop take turns on one lock,
   so their replies never interleave. A final reply that arrives instead of a peek is kept for `stop()`.
3. **Server.** `POST /api/play/hint` reads the running search (after the floor), or runs a case's fixed search once
   and keeps it for lock-in. It replies with `rows`: every scored pair as option indexes into the turn's menu, with
   its share and score. The score is the explorer's Analyze row score, now one function, `api.row_scores`, used by
   Analyze, the reveal and the hint.
4. **Page.** `static/hint.js` holds the definitions as four pure functions. `play.js`:
   - a Hint control;
   - "MCTS would play for you" (top 3) and "Best reply to its mix", as buttons that fill in both picks;
   - each button's numbers, for pairing with the partner's pick once there is one;
   - the pair's numbers on the summary line;
   - a "hint" tag on the battle log's turn, and `hints` in the game record.
5. **Case** `play-hint`, walked through the real page in node, both layouts.

## Choices

- **Two live layouts instead of static mock-ups (§8).** The owner asked to build and test straight away, so both
  candidate layouts are in the real page, on the real field and panel:
  - **strip** (the default): Hint in the panel's tab row, and the hint as a strip at the top of the panel;
  - **tab** (`/play?hint=tab`): Hint is a third tab beside Fight and Switch, and the panel doesn't grow.

  Both share one set of button numbers. The owner picks one and the other is deleted. This keeps §8's "the owner
  picks before it stays", with real components rather than re-drawn ones.
- **The page adds up the numbers; the server only lists the pairs.** The rows are the search's own, indexed into the
  menu the page already has, so the hint carries no labels. Definitions live once, in `hint.js`.
- **Spec defaults taken:** best-of-pairs option score; numbers for pairing with the partner's pick; clicking a pair
  fills the picks; one hint per press, per turn; the battle log tag only; the hint waits for the floor.
- **"cap" covers the time budget too.** A search that ended at its 120 s budget reads "cap", as lock-in already
  labels it. The 2 GB cap comes first, at about 8 s.
- **`rows` keeps every pair the search has,** including pairs a per-slot root never tried. See Gaps.

## Tasks

1. Rust peek in `main.rs`, `mcts.rs`, `slots.rs` and `search.rs`; `Session.peek` and `Search.peek`; 8 new tests in
   `tests/test_stop_mode.py`. These cover exactness at several counts, peeking 0, 1 and 5 times then stopping, a
   peek after the cap, two workers and per-slot.
2. `api.row_scores`, `play.hint_rows`, `Game.hint`, the shared `_running` check, and a case's fixed search run once.
   Route `/api/play/hint`, and serve `hint.js`.
3. `static/hint.js`; the hint in `play.js` (both layouts) and `play.css`.
4. `cases/play-hint.json`; `tests/test_play_hint.py` (7 tests).
5. Walk `play-hint` through the real `play.js` in node (`.tmp/spec015/page/walk.mjs`), strip and tab. Every number
   in its look-for lines checks.
6. Decision 042; the gate. The gate had been red since spec 014: `state.rs`'s test fixture had no species weights.
   It now has Garchomp's and Torkoal's.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Hint to reply, after the floor | under 50 ms | 0.6 ms median through the server (Rust peek alone 0.47 ms); 6.7 ms under per-slot |
| Search rate with a hint every second | unchanged within noise, about 9,300/s | 8,548–8,599/s, against 8,636–8,988/s without (inside the ~4% spread) |
| Pairs the hint scores out of my legal pairs | 18 of 158, then 8 of 126 | 18 of 158, then 8 of 126 |
| Turns where the best reply isn't the top pick | 1 of 2 in `play-hint` | 1 of 2; record the owner's games |
| The hint's top pick at 4k against 64k iterations | 37% at 4k | not yet recorded |
| The owner's results with and without hints | record them | not yet: hint turns are tagged in the log and the record |
| Gate | green | green: cargo tests, the three parity runs, and 703 Python tests (15 new) |

## Gaps

- **Static mock-ups (§8)** were replaced by two live layouts, at the owner's request to build and test now. Delete the
  one not picked.
- **Per-slot spike:** the hint works and scores every option, but `rows` includes pairs its root never tried. Their
  score is the root's average result, not their own. Their share is a product of the slots' averages, so they can
  still look sensible. A later spec that adopts per-slot should drop untried pairs (the search's counts have them)
  or mark them.
- **The case's Charizard line at turn 2** first gave the numbers for any pairing (43%). The panel only asks for
  Charizard after Grimmsnarl's pick, so the line now picks Grimmsnarl ⇄ Basculegion Male first and reads 44%.
- **Not checked by a person yet:** the real game walk (`champions play mine.json --vs ayushxd`).
- **The first hint overflowed the field** (owner, 2026-12-01, a won position on turn 12). Its full-size chips, and a
  separate best-reply line that repeated the top bar, made the panel taller than the field's fixed 390 px box, so
  the panel's title and tabs were cut off at the top. The fix:
  - one bar per pair, in the explorer Matrix's compact labels (`miniCombo`, now exported);
  - the best reply as a tag on its bar;
  - the panel capped at the field's height, scrolling inside itself if it ever would overflow.

  `miniCombo` now marks a Mega Evolution and a pivot's switch-in, so the explorer's Matrix headers show Mega too.
