# 016 One engine in play: it searches every move, slot by slot, and plays its top pair unless its search can't tell

Depends on 011 (play against the engine) and 015 (the hint). The owner's line the engine never looked at
(2026-11-30), and the owner's picks of 2026-12-03, of "I feel like this is too complicated. Can we simplify?": one
engine in play, and the hint as Matrix rows.

## What

- **Playing against the engine, its search looks at every legal option of each slot, for both sides:** every move
  on every target, each Pokémon a pivot move can send in, every switch, and Mega Evolution.
- **Each slot learns on its own** (the per-slot search). What Grimmsnarl learns about Parting Shot is shared across
  all of its partner's choices. It is the only engine in play.
- **It plays its top pair.** When other pairs have at least half the top pair's share, those are its contenders,
  and it draws among them by share, with the turn's seed.
- **One view of what MCTS thought: the Matrix.**
  - Pressing Hint shows this turn's Matrix rows for me: up to 6 pairs it tried, biggest share first, each with its
    share and score, and the best reply starred.
  - Move, target and switch buttons carry no numbers.
  - The turn's Matrix, my top 6 rows against its top 6 columns, can be read while the search runs, and each turn
    keeps its own once locked in, with my pick's row and its played column marked, and added after the 6 when they
    fall outside them.
- **The best reply is the best of those rows,** wherever it shows: the hint, the turn's card and the saved turn.
- **A pivot move's send-in is labelled in the Matrix** as it is on the buttons, so "Parting Shot → Charizard, sending
  in Pelipper" and "…sending in Charizard" don't look the same.
- **Nothing in the search knows about Parting Shot, weather or pivots.** It finds the owner's line by searching every
  move.

## Why

- **The owner plays a line 015's search never looked at.** Grimmsnarl's Prankster Parting Shot sends in Pelipper, its
  Drizzle turns Mega Charizard Y's sun to rain, and Archaludon's Electro Shot fires without charging and knocks
  Charizard out. The search kept only 2 attacks, Protect and the switches per slot.
- **A table of pairs multiplies; per-slot adds.** With every move as pairs, `play-hint`'s turn 1 has 148 × 103 =
  15,244 cells, and 66% were never tried in 5 s. Per-slot finds the owner's line in `pivot-rain` at 65% of its mix
  for me after 20,000 iterations.
- **Drawing from the whole mix plays its leftovers.** Per-slot's mix is flat: at 4,000 iterations its draws in
  `pivot-rain` were pairs under 2% on 5 of 8 seeds. Solving the table exactly gave a pure answer in 1 of 24 runs.
- **015 showed what MCTS thought twice, and defined the best reply twice.** Its button numbers needed definitions
  of their own, and taking the best of every row starred a pair played 0.0% of the time, at +0.87 from a few samples.

## Default

- **Per-slot is the engine.** Two 40-game screens against the joint search, at 20,000 iterations a decision, didn't
  show it losing. With seats swapped it was even, per-slot 19 and joint 20. With one team on both sides, per-slot won
  26–12. So per-slot is the only engine in play.
- **The play rule:** its top pair, or a draw among the pairs with at least half its share.
- **A play case's search:** 20,000 iterations a turn, fixed. At 4,000 the per-slot search drew among its top 5 to 13
  pairs.

## Case

- **`pivot-rain`:** `python3 -m champions play --case pivot-rain`. Seed 3, 20,000 iterations, `play-hint`'s teams.
  Watch the hint's top row be the owner's line, and the best reply; then the field plays sun, Parting Shot, rain, and
  Electro Shot without charging, and Charizard faints.
- **`pivot-every-attack`:** the same teams, with Basculegion Male and Archaludon leading. Head Smash → Charizard and
  Flip Turn → Farigiraf have rows of their own.
- **`play-hint`, `play-tour` and `play-back-order`** are walked again at 20,000 iterations. In `play-hint`, Hint shows
  six rows, one starred, and no button carries a number.

Their look-for lines are in `cases/`.

## Contracts

- **What the engine plays** is defined once. Play, replay, the preview (017) and the measuring scripts use it.
- **Lock-in's reply:** `engine` has `p` (the played pair's share of the whole mix) and `contenders` (1 when it played
  its top pair).
- **`/api/play/hint`** replies `iterations`, `seconds`, `stopped_by`, `value`, `options` and `best`. `options` holds
  up to 6 of my tried rows (`combo`, `choices`, `p`, `score`), biggest share first; `best` is the best reply's index
  among them: the highest score, then the higher share, then the search's order.
- **A turn's analysis** adds `table`: the value, my rows, and {`cols`, `cells`, `tries`}, with `played` saying where
  my row and its column sit.
- **A slot's view** has `pivot` and `pivot_to` for a pivot move that sends someone in.
- **The per-slot search lives in Rust only** (constitution §2). It runs one tree, with one worker.
- **Gone:** `champions play --engine` and `--workers`; `expected` on each menu option and its "not expected"; 015's
  share and score on each button, and its second view of my side's mix.

## Non-goals

- Pruning clearly worse moves inside the search: early noise could prune a line, such as the owner's, before its
  partner half is found.
- Changing how the search samples, the playouts or the evaluation.
- Removing the joint search or its Python reference (009). Nothing in play uses it; the gate still checks it.
