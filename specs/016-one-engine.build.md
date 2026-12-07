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

All at `pivot-rain`'s turn 1 (`play-hint`'s teams, Grimmsnarl and Archaludon leading), the search seeds 0 to 7.

| Measure | Expected | Measured |
|---|---|---|
| Owner's line (Parting Shot sending in Pelipper + Electro Shot) at 20,000 iterations, seed 3 | 65% of my mix | 98% (97.6%); on top in 7 of 8 search seeds at both 4,000 and 20,000 |
| My top pair's share, 8 seeds | flat (pairs under 2% drawn on 5 of 8 at 4,000) | 4,000: 41% to 92%; 20,000: 35% to 98%. The engine's played pair was under 2% on 0 of 8 |
| Pairs for me, `play-hint` turn 1 | 148 | 158 legal pairs, each searched |
| Search speed, turn 1 | not given | 4,000 iterations 0.35 s; 20,000 iterations 1.7 s (about 11,500 a second) |
| Node size | not given | 12.0 KB at most (130k nodes = 1.57 GB); cap 2,000 MB is about 160,000 nodes |
| Gate | 0 mismatches | parity 675 games, 0 mismatches; 708 tests pass |

The 40-game screens against the joint search (default section of the spec) were not rerun: the spec gives them as the
reason for the default, and the joint search is not in play to compare with here.

## Gaps

1. **`pivot-rain`'s field doesn't play the spec's line.** The spec says the field plays sun, Parting Shot, rain, Electro
   Shot without charging, and Charizard faints. Here the engine's top pair is Charizard ⇄ Incineroar (69.7%): a Dark type
   blocks Prankster Parting Shot, so nobody is sent in, Electro Shot charges, and nothing faints. The hint's top row is the
   owner's line, as the spec asks. Its mix is much less flat than the spec's (see Measures), which is why the engine
   answers the line instead of drawing a loose pair. The case's lines say what happens.
2. **`play-back-order` needed a lower Charizard.** At 20,000 iterations the engine no longer hits Grimmsnarl (1 HP) on turn
   1 with full-HP Charizard; the case gives my Charizard 100 HP, and the engine then plays Flamethrower and Thunderbolt at
   Grimmsnarl (50.1%).
3. **The page was walked in a real browser for `pivot-rain` and `play-hint`** (hint, Matrix, best-reply fill, lock, card);
   `play-tour`, `play-back-order` and `pivot-every-attack` were walked through the server's calls, their lines about
   animation and layout want the owner's eyes.
4. **`pivot-every-attack`'s "Flip Turn → Farigiraf" row** is not among the six the hint shows (Flip Turn → Charizard,
   sending in Charizard, is), so the case says that.
