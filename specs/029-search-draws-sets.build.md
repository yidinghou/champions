# 029 In a closed-sheet game, MCTS draws the opponent's sets from the guess: build file

## Plan

- `rust/src/search.rs` reads `sets` (and `sets_side`, player 2 unless said): per Pokémon, weighted sets, each built and
  checked by the engine's own `build_mon` and `validate_mon`.
- `rust/src/slot.rs`: each iteration draws one set per Pokémon from its own stream (search seed and iteration) and
  `wear`s it: moves, item, ability, nature and stat points, HP kept as the same share; a Mega Evolution keeps its item
  and ability. The root's drawn slots take the options of every set. An option the draw can't play is not picked, not
  counted in the mix, and its regret is left as it was. The root counts, per option, the iterations whose draw held it.
- `explore/closed.py` `drawn_sets`: 256 sets a Pokémon sampled from the guess with its clues, seeded by the turn's seed.
  `play.py` passes them to the search in a closed-sheet game, and the Matrix's columns carry `in_set`.
- `scripts/screen_drawn_sets.py`: the 40-game screen (`--games`, `--iterations`, `--seed`, `--json`). It needs the Rust
  binary built.
- Styles: `table.mx .inset` in `static/new.css` (line 135). Screenshot to take: `specs/img/029-matrix-in-set.png`
  ([docs/FOLLOW_ME_016.md](../docs/FOLLOW_ME_016.md), Screenshots).

  ![The Matrix's columns for Opp, Charizard and Farigiraf leading: each with its share (12%, 8.2%…) and "in set" under each move, Charizard's Mega Weather Ball 97% in set, Farigiraf's Thunderbolt 25%, Psychic 82%, Hyper Voice 10%](img/029-matrix-in-set.png)

## Choices

- **The draw has its own stream**, seeded by the search's seed and the iteration, so the search's own random draws are
  untouched: one set at weight 1 equal to the stand-in gives the same table as no sets, value and shares (a test).
- **Sets come from Python as samples.** 256 draws from the guess, duplicates merged into weights. A sample is the guess
  in proportion, where the top sets alone would leave out its tail.
- **What was seen is in every set**: its moves, its item as the field has it now (one knocked off stays gone), its
  ability. A move, item or ability the engine can't play is left out (the inert ability stands in), as the stand-in
  already does.
- **A Mega Evolution's choice is held only by the sets with its stone**, so it reads less than 100% "in set" under a
  move every set has.
- **One tree.** Child nodes are keyed by the battle as drawn, so different sets grow different subtrees (Non-goals:
  no tree per draw).

## Tasks

1. Rust: `sets`, `Draws`, `wear`, the root's options, the mask, `in_set`. 2. Python: `drawn_sets`, the search's input,
the Matrix. 3. Page: "N% in set" under their choices. 4. Case `play-closed-mcts`, tests, screen, decision 054.

## Measures

- At the case's turn 1, 20,000 iterations: 1.80 s searching the stand-ins, 2.04 s drawing (235, 210, 137 and 253
  distinct sets for the four). Sampling the sets: 7 ms.
- **The screen** (`scripts/screen_drawn_sets.py --games 40 --iterations 10000`, 13 min): the draw 18, the likeliest
  set 22, no draws. Ten of 20 as player 1, 8 of 20 as player 2; 8.8 turns a game. Every set hidden, both sides' drawn
  from usage for two meta teams' bring; each engine learns the moves the other uses. It lost, so by the spec's Default
  the spec stops here for the owner: 18–22 is within a 40-game screen's noise (one standard deviation is about 3 games),
  and a confirm run, or keeping the likeliest set, is the owner's call. The draw is left on until then.

## Gaps

- The measures above ran on Reg M-C usage, before Reg M-D (030–032) was merged in. The case's numbers were read
  again after it, the same way (the server's endpoints), and again after 034, which changed them once more:
  - Thunderbolt 20% in set;
  - the first column a switch with Rock Slide, at 55%;
  - +0.18 on turn 1, +0.15 with Thunderbolt seen, +0.20 with Choice Scarf too.

  The 40-game screen was not rerun, so the 18–22 above is a Reg M-C result. Rerun on today's snapshot, it would play
  different sets.
- 034's change to `rust/src/mcts.rs` (`move_failed` in the position key) belongs to 034, not here. It changed the case's
  table, as any new state in the key will.
- A saved closed-sheet game's searches don't rerun from the record (`champions games` says "drifted"): the sets came
  from the guess as it stood that turn. As in 027, whose stand-ins change during a game.
- 47 of the 260 species with usage data have no ability the engine models as their likeliest (Stance Change, Cloud
  Nine…): 027's stand-in holds it, and the game can't start with them. The drawn sets use the inert ability.
- The page lines of `play-closed-mcts` were walked through the server's endpoints, not clicked in a browser.
- (Fixed in 27c8731.) The preview search's six tests (`tests/test_preview.py`) failed on this machine before and after
  this work: the subprocess's stdin was closed before `communicate()`. See 017's build file, Gaps 3.
