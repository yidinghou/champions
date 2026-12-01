# 015 A hint while I choose: build file

## Plan

Rust: a `peek` line in the stop mode (`mcts.rs` deposits per worker, `main.rs` watcher, `search::line`). Python:
`Session.peek`, `Search.peek`, `Play.hint` (`POST /api/play/hint`). Page: a Hint button in the turn panel, the hint block
(top three, best reply, click to fill), numbers on every button from the server's `rows`, the summary line and the `hint`
tag in the log. `cases/play-hint.json`.

## Choices

- The owner's defaults for every open question: an option's score is the best of its pairs; numbers after a partner pick
  are for pairing with it; clicking a pair fills the picks (Lock in stays manual); no hint every turn; the battle log only
  carries the tag; a hint waits for the floor.
- The static mock-ups (§8) were skipped, as for spec 013 (the owner asked to go straight to the build).
- The hint is refused for a gone search in the words "that search has gone: open the turn again" (the lock says the same).

## Tasks

1. Rust peek and its tests (exact, changes nothing, ends, several workers).
2. `Play.hint` and its tests (rows are the scored pairs, equals the drawer in a case, the engine never sees a hint, the floor,
   the cap, refusals).
3. The page: Hint, bars, numbers, summary, log tag; `play-hint` walked in a real browser.
4. Decision 042.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Pairs scored out of my legal pairs, `play-hint` turn 1 | 18 of 158 | 18 of 158 |
| Turn 1 top three | 37% / 36% / 7.8% | 37% (+0.37), 36% (+0.32), 7.8% (+0.29); value +0.32 |
| Buttons (turn 1) | Fake Out 90% · +0.37, Basculegion Male 9.4% · +0.33, Archaludon 0.5% · −0.15, targets 88% / 2.4% | the same; after the Fake Out pick Protect 42% · +0.37, Flamethrower 1.9% · +0.21; Mega armed Flamethrower 6.1% · +0.26 |
| Turn 2 | 43% / 32% / 14% (best reply +0.15) | 43% (+0.03), 32% (+0.05), 14% (+0.15, best reply); clicking the best reply fills Grimmsnarl ⇄ Basculegion Male + Charizard ⇄ Archaludon and the summary reads 14% · +0.15 |
| Hint to reply after the floor | under 50 ms | about 1 ms for a peek (the search is not stopped) |
| Search rate with hints | unchanged | not rebenched: a peek copies one root's tables |

## Gaps

1. The per-slot spike (`--engine per-slot`) is not in this checkout, so the hint on it is untested.
2. Real-game numbers (a hint at about 5 s, the search running on) were checked by the automated floor test, not a long human game.
3. The page was driven in a real browser for `play-hint`'s turns 1 and 2; the layout with a long hint on a small window wants the owner's eyes.
