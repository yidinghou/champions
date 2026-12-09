# 027 A closed-sheet game: build file

Written after the build (aca33fc), from its commit, the code and the tests. The spec and its first build were one session;
this file records what the build chose, so a rebuild doesn't have to rediscover it.

## Plan

- `explore/closed.py`:
  - `ClosedSheet`: the six `Sheet`s, the events seen and the guess about each;
  - `ClosedMixin` on `Play`: starting a game, `seen`, and recomputing after each record, send or reopen;
  - `preview`, `species_list` and `mine_view`.
- Endpoints:
  - `POST /api/play/start` takes `closed`;
  - `POST /api/play/seen` and `POST /api/play/species` are new;
  - `record`, `send` and `reopen` run `_closed_after` in a closed-sheet game;
  - `server.py` serves `/closed-sheet` and `/itemicon/ID.png`.
- Page:
  - `static/closed.js` draws the guess;
  - `card.js` gets the "Item or ability" pane (`shown`);
  - `field.js` gets the plate's tags and popup, and the bench icon's title;
  - `steplist.js` gets the notes under a log line (`noteFor`);
  - `new.js` gets the start column and the wiring.
- Styles, in `static/new.css`:
  - lines 302–316: move-list chips, the "Item or ability" step, notes under log lines;
  - lines 397–430: the plate's tags, its popup and the stat panel in the training-screen style.
- Screenshots to take: `specs/img/027-move-list.png`, `027-item-ability.png` and `027-stat-panel.png`
  ([docs/FOLLOW_ME_016.md](../docs/FOLLOW_ME_016.md), Screenshots).

!["Who moved first?" with "g" typed: Enter picks Opp's Garchomp](img/027-who-moved.png)

!["What did Opp's Garchomp use?": Dragon Claw 68% first, ten likely moves with their chances, and "type to find any of the 49 more it can learn"](img/027-move-list.png)

![The card's last step, "Item or ability", for Garchomp's Rock Slide: Item chips as icons with their chances (33%, 29%, 28%, 5%) and "other item…", and an Ability row, Rough Skin 98% and Sand Veil 2%](img/027-item-ability.png)

![Garchomp's plate popup: the Item and Ability rows, then the stat panel in the training-screen style, Attack 182 (135–200) with Charizard left fainted rather than at 19%, and Stat alignment, Jolly 50% and Adamant 38%](img/027-stat-panel.png)

## Choices

- **Stand-ins stay steady.** A stand-in is built in this order: what was seen first, then the moves it already had, then
  the guess's likeliest. A new clue doesn't reshuffle moves nobody saw. Any change replays the game from the opening
  (`_closed_apply`, `view(0)`).
- **A seen move missing from the usage data is known, not conditioned on.** Conditioning on it would leave only the few
  sets the prior can bend to hold it: Dragon Tail left Garchomp's Protect at 100% and Earthquake near 0.
- **The sheet keeps one item and one ability, the newest seen, and at most four moves.** A later item or ability
  replaces the earlier one. A fifth move is refused, naming the four.
- **Abilities offered are the ones from before Mega Evolution** (`_base_abilities`). Usage data gives a Mega's sets
  the Mega's ability, which only shows once it evolves.
- **A nature that clashes with its spread keeps 0.5%** (`fits`, the play page's rule for drawn sets in `usage.js`).
- **The stat bars show the likeliest whole set**, so its points add to 66. Each range beside them covers the natures
  and spreads at 1% or more.
- **My own plates show my fixed stats** (`mine_view`).
- **`/closed-sheet` is always a real game:** the page sets real mode there.
- **The players are named Me and Opp** (019, 95aca37). The typed name shows nowhere on screen; it goes into
  `closed.who` and the saved file's title.

## Tasks

1. `closed.py`, the endpoints and `ClosedSheetTest`.
2. The page: the move list, the "Item or ability" pane, the plate, the bench icon and the notes.
3. Turn order as a speed clue (028's first half, built here).

## Measures

- `tests/test_closed.py`: 12 tests for 027 when built. Now 24, with 028, 029 and 033.
- The Case's numbers on Reg M-D, after 034 (walked through the server's endpoints, 2026-12-09):
  - Garchomp's list: Dragon Claw 68% first, ten moves shown.
  - "Life Orb: was 33% likely".
  - On Reg M-C they were Protect 88% and 23%.

## Gaps

- **Until 029, MCTS searched the stand-ins**, not the guess.
- **Never walked in a browser.** The page lines were checked through the server's endpoints and the page source.
- **A saved closed-sheet game is never reopened as one.** `closed` is written to the record, but nothing reads it back,
  and its searches can't be re-run (029 Gaps).
- **Some species can't start a game.** If a species' likeliest ability is one the engine doesn't model, its stand-in
  holds that ability, and the game won't start (029 Gaps: 47 of 260 species).
