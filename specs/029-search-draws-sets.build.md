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

## Rebuilt on 2026-12-09 (this line)

Built again from this file on `spec/029-mcts-draws-sets`, on Reg M-D, after 028:
- Rust: `slot::Draws`, `wear`, `Node::rooted` (the root's union of options), the per-iteration `Mask` and `held`
  (`in_set` on the drawn side's slots only); `search.rs` reads `sets` and `sets_side`; `game::validate_mon` pulled out
  of `validate_teams` to check each set.
- Python: `ClosedSheet.drawn_sets`, `ClosedMixin._search_sets` (seeded by the turn's seed), `native.solve_slot` and
  `start_slot` take `sets` (and `sets_side`), `SlotPair.in_set`, the Matrix's columns carry `in_set`.
- Page: "N% in set" under each of their choices (`table.mx .inset`).
- Tests: `tests/test_drawn_sets.py` (5, the binary with the real data: one set at weight 1 is the search without sets,
  shares, the same seed the same draws, a bad set named, the result reads `in_set`) and `DrawnSetsTest` in
  `tests/test_closed.py` (4). The checks are in Python and not `cargo test`: the Rust tests share one loaded data
  table, and state.rs's small one wins.
- Measured again, through the server and in a browser (Playwright):
  - Turn 1, 20,000 iterations: 1.46 s on the stand-ins, 1.62 s drawing (99, 217, 206 and 237 distinct sets for the four); sampling 5 ms.
  - The table: first column M Weather Ball 96% in set with Psychic 84% (60%); Thunderbolt 25% in set (13%).
    Thunderbolt seen: 100% in set and it leads (50%). Choice Scarf on Garchomp too: Thunderbolt still leads (37%);
    the spec's case had the lead pass to Psychic, and here it doesn't.
  - Walked again after 034 (`move_failed` in the position key, 21 more moves in their sets): first column M Heat Wave
    97% in set with Thunderbolt 25% (22%), then M Heat Wave with Psychic 84% (15%). Thunderbolt seen: it leads, with
    M Heat Wave (61%). Choice Scarf on Garchomp too: the lead passes to Psychic (Protect with Psychic, 23%), as the
    spec's case had it. The case's lines were updated to these.
  - **The screen** (`scripts/screen_drawn_sets.py --games 40 --iterations 10000`, 4.1 min): **the draw 17, the
    likeliest set 23**, none without a winner; the draw won 10 of 20 as player 1 and 7 of 20 as player 2; 8.0 turns a
    game. It lost again, by the same margin as the Reg M-C run (18–22), within a 40-game screen's noise (one standard
    deviation is about 3 games). By the Default the spec stops for the owner; the draw is left on until then.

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
- (2026-12-09) The screen plays both engines on the true battle with the foe's sets worn over it by the search, so a
  Pokémon that has Mega Evolved keeps its true item and ability, and a true set's options sit at the root with no
  share (the mask never lets the draw pick them). Each engine learns only the moves the other uses, not items.
- (2026-12-09) Logging an item on one of theirs still on the bench (the case's Choice Scarf on Garchomp) was walked
  through `POST /api/play/seen`; the page has no place for it before it comes in.
