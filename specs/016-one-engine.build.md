# 016 One engine in play: build file

## Plan

Rust: `slot.rs`, the per-slot search, beside the joint search (`mcts.rs`, untouched except for two items made `pub`).
Each side's slots hold their own options (`policy::slot_choices`, the engine's legal choices, the same list the
playouts use) and learn by regret matching over them; a turn plays one pick per slot, the result is credited to the
four picks, and each slot's regrets move on what its options average, whoever its partner chose. Nodes are shared by
position (`node_key`) as in the joint search. The root also keeps a sparse table of how often each pair of mine met
each pair of its (at most 148 × 103 cells), because a pair's score and the Matrix come from it. One worker, one tree.
The reply carries each slot's options and mix, every legal pair with its share (the slots' mixes multiplied over the
legal pairs), and the cells. `engine: "slot"` in a search item selects it; stop mode and peek are the joint search's
own (`mcts::STOP`, `PEEKS`), with the deposit kept by `slot.rs`.

Python: `solver/native.py` gets `solve_slot` and `start_slot` (a `SlotResult` with `rows`, `cols`, `cells`).
`explore/play.py` uses them for think, lock and hint, with one definition of what the engine plays
(`solver/slot.py`: the top pair, or a draw among the pairs with at least half its share). The menu loses `expected`;
the hint becomes `options`/`best`; a turn's analysis gains `table`. Page: no numbers on buttons, the hint shows up to six
rows, the turn card shows the Matrix, and a pivot is labelled "sending in".

Risks: the pair share being a product of slot mixes (a pair's share is not a count of how often it was played); the
tree cap, since a node here is smaller than a joint node; the case look-for lines, which need walking.

## Choices

- **A pair's share** is the product of its slots' mixes over the legal pairs, normalised. A slot's mix is its summed
  strategy over every visit. A pair's **score** is the mean result over the iterations that played it.
- **The search's value** is the mean result over its root's iterations.
- **`contenders`** is how many pairs the engine drew among (1 when its top pair stood alone).
- The hint also carries `table`, so the Matrix can be read while the search runs.

## Tasks

1. Rust per-slot search, its reply, stop and peek (`slot.rs`) and its tests.
2. Python bridge: `solve_slot`, `start_slot`, the play rule, and tests of the search's own properties.
3. The play server: think, lock, hint, analysis and table; `--engine` and `--workers` gone.
4. The page: no numbers on buttons, six hint rows, the Matrix, "sending in".
5. Cases: `pivot-rain`, `pivot-every-attack`, the three older cases at 20,000 iterations.
6. Decision 043 and the docs.

## Measures

## Gaps
