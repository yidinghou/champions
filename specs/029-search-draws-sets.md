# 029 In a closed-sheet game, MCTS draws the opponent's sets from the guess

Depends on 016, 027 and 028. The owner, 2026-12-08: "update MCTS search to use the likelihood of moves and items
somehow". Asked how, the owner chose a fresh draw each iteration.

## What

- **Every search iteration draws each opposing set from the current guess**: moves, item, ability, nature and spread,
  together, in proportion to their chance. What is seen is always in the draw. A likely set is searched often and an
  unlikely one rarely, so the table weighs a threat by how likely it is.
- **The draw is seeded from the turn's seed and the iteration**, so the same record, guess and iteration count give
  the same table (constitution: determinism).
- **The opponent's options at the root are their moves across the drawn sets.** A move in only some sets is searched
  in those iterations and has the visits to show it. The MCTS table shows each of the opponent's moves with how often
  it was in the set, beside its share.
- **My side searches as today:** my sets are known.
- **The field, the replay and the log still play 027's likeliest set.** The draw is for the search only.
- **Vs MCTS and the watched game don't change.**

## Why

- 027 searches as if the likeliest set were the truth. At the median species, that set has 17% for its nature and
  spread alone, so the table is built on a guess that is usually wrong somewhere.
- A Pokémon with a 40% Choice Scarf is a different threat from one without it, and only a search that sees both
  weighs them.

## Default

- **The draw, each iteration**, is in force whenever a closed-sheet game's search runs. Before it is built, the
  likeliest set is used. In a 40-game screen against the likeliest-set search, with sets hidden on both sides and drawn
  from usage, the draw should win at least as often. The builder records the result under Measures, and if it loses,
  the spec stops for the owner.

## Case

`play-closed-mcts`: `python3 -m champions play --case play-closed-mcts`. Look-for lines in
`cases/play-closed-mcts.json`. Watch:
- Turn 1, an opposing Pokémon whose Protect is in about half its sets: the MCTS table lists Protect with about 50% "in
  set" beside its share.
- Log Protect as seen: the next turn's table has it at 100% "in set".
- Log Choice Scarf: the opponent's predicted speed order in the table changes.

## Contracts

- **The MCTS table** gains, for each of the opponent's moves in a closed-sheet game, `in_set`: the share of iterations
  whose drawn set held it.
- **The search's input** takes, per opposing Pokémon, a list of weighted sets in place of one set. One set at weight 1
  is today's search, exactly (the Rust parity check covers it).

## Non-goals

- A separate tree for each draw, or a belief that changes inside the tree from what the search itself reveals.
- Drawing which four the opponent brought: those not yet seen stay as 024 has them.
- The engine's bring at team preview in a closed-sheet game.
