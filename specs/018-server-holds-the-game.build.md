# 018 The server holds the game: build file

## Plan

`explore/play.py` gains `Game` (the states a page draws, the engine's own snapshots, the open turn's search and menu or the
question of who comes in, and the record) and `Play` drives it: `start`, `lock`, `replace`, `hint`, `value`, `preview`,
`new`, and `start_data` for `GET /api/play`. `think`, `check`, `save` and the `search`, `state`, `row` and `seed` fields are
gone. The server (`server.py`) answers `GET /api/play` and carries sprites for the nodes it sends.

## Choices

- A reply carries the nodes from `at` on: a lock-in replies with the turn just played, a replacement with that turn updated
  (`replaced`), a reload with all of them.
- A turn's node holds both `reveal` (what MCTS thought, with the engine's options) and `analysis` (the hint-shaped value, best
  reply and table), as the spec lists both.
- `hint` rows carry `picks` beside 016's `combo` (the same list).
- `new_game` is the method behind `/api/play/new` (`new` was taken by an attribute).

## Tasks

1. `Game`, the endpoints, `GET /api/play`, the server's sprites.
2. Tests: the game's contents, refusals in words, a reload mid-question, the engine never seeing a hint, `/api/play`.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| A lock-in's request | 15 bytes | `{"picks":[3,1]}`: 15 bytes |

## Gaps

1. The spec's case `play-resume` is walked on the new page (019), since this spec's own commit leaves the old page without
   the endpoints it called.
