# 020 Saved games: build file

## Plan

`explore/saved.py`: `save` (writes the finished game, after checking its record plays again to the same end), `load`,
`surprises`, `drifted`, `report` and the `champions games` command. `Game` keeps `analysis` (per searched turn), `started` and
`saved`; `Play._finish` saves when a lock-in or a replacement ends the game; the page shows "Saved to ..." or the reason.

## Choices

- The saved format is mine (spec 010's isn't built here): the fields the spec lists, with `play.turns` the number of turns.
- A surprise judges the last turn against the game's end (+1, −1 or 0).
- `analysis.mine_label` (my pick in words) is added so the report can name it.

## Tasks

1. `saved.py` and the game's `analysis`, `saved`.
2. `champions games` and `--replay`.
3. Tests and the case `save-a-win`; decision 046.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| A saved game's replay | exactly | exactly (`--replay` says so; a 0.01 change names turn 1) |

## Gaps

1. `save-a-win` has no 13 pre-played turns: it starts with the engine's four hurt (`vs_hp`: two at 1 HP, two fainted), so one
   turn wins. Its value is +1.00 from the start, so the report shows "no surprises"; the surprise rule is tested on made-up
   values instead.
