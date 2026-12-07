# 021 A real game: build file

## Plan

`engine/rng.TellingRng` (told dice, keyed and kept), `turn.py` (a told order), `game.request_replacements_for` (told sends),
`recorder.record_turn(rng, order, sends)`. `explore/real.py` is the server's half, a mixin of `Play`: `leads`, `reveal`,
`unlock`, `expect`, `record`, the masking of their unseen Pokémon, and `play_recorded` (used by replay and by saving).
Page: the opponent toggle, "Who did they lead with?", and a record panel that asks one question at a time.

## Choices

- A chance draw's key is `label|user ref|target ref|n`; a damage roll's slider is built by running the turn once per roll
  (`expect {slider}`), so the HP it shows is the engine's own.
- Their Mega choice is a toggle per slot; their option list shows 'a Pokémon not seen yet' for a switch to a guess.
- My own replacement after a faint is still my choice (013); theirs is told through `sends`.

## Tasks

1. The told dice, order and sends in the Python engine; `record_turn` takes them.
2. `real.py`, the endpoints, the mask, replay and saving through `play_recorded`.
3. The page's opponent toggle, leads panel and record panel; `play-real`; decision 047.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| An untold draw | the likely way | a chance of 50% or more happens, roll 93, 3 hits |
| A slider | 16 stops | 85 to 100, HP left per roll from the engine |

## Gaps

1. The record panel asks every question in one panel in order; it does not put "↑ priority +4" on a move placed ahead by
   itself, and a Pokémon placed by me can be out of the engine's priority order without a note.
2. A Pokémon of theirs coming in through a pivot, Roar or Red Card is not asked about (the spec's non-goal).
3. The real game's look-for lines were walked through the page for the start, leads, mega, order, moves, cards, crit and Done;
   the HP slider, a send-in and a first-time-out were only run through the server's calls (`tests/test_real.py`).
4. Their column of all six with the seen ones in full colour is not drawn: the leads window and the first-time-out window
   list their six, and the field shows '?' for the unseen.
