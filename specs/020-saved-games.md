# 020 Every game I play is saved, and a report lists where MCTS was surprised

Depends on 016 (the Matrix), 017 (team preview) and 018 (the server holds the game). The owner, 2026-12-02: "when I
beat the computer we should write the history of moves and teams", to find MCTS's weaknesses systematically.

## What

- **Every game is saved when it ends, won or lost, by the server.** It writes to `runs/play/`: both teams and
  brings, every turn's choices, and what MCTS thought each turn, with its Matrix. The end of the game says where, for
  example "Saved to runs/play/2026-12-02-1405-mine-vs-joeux9-won.json", or why it couldn't.
- **A game saves only once its record plays again to the same end,** so a saved file always replays.
- **`champions games` reads every saved game.** It prints the games won and lost, then each game's **surprises**:
  turns after which MCTS's value moved toward me by 0.3 or more. Games I won come first.
- **`champions games --replay`** also replays every game, reruns each turn's search at its count, and names the first
  turn of any that has drifted.

## Why

- **A game I win is the best evidence of a weakness in MCTS,** and it was thrown away: closing the tab lost it.
- **A swing toward me is the moment MCTS was surprised.** The value is its own estimate. When the next turn's search
  says I'm much better off than this turn's did, it didn't see my move coming.
- **One flag, not four.** Under the per-slot search (016) nothing goes unsearched, and each turn's Matrix covers what
  the other flags tried to say.

## Default

| Setting | Default | Why |
|---|---|---|
| Saving a game | Every finished game, to `runs/play/`, which git ignores | The owner, 2026-12-02: "when I beat the computer we should write the history". |
| A surprise | The value moved toward me by 0.3 or more over one turn | The report's one flag; a game is the owner's to read. |

## Case

`save-a-win`: `python3 -m champions play --case save-a-win`. Seed 1, 20,000 iterations, and `play-hint`'s teams, with
13 pre-played turns that leave the engine one knockout from losing. Its look-for lines are in `cases/save-a-win.json`.
Watch:
- Hurricane wins the game, and the end says "Saved to runs/play/…-case-save-a-win-won.json";
- `champions games` lists it first, with its surprises;
- `champions games --replay` says it replays exactly.

## Contracts

- **`runs/play/NAME.json`** is named for when the game started, the two teams, a case's name and the result.
  - It has 010's saved-game fields: `version`, `format`, `seed`, `teams`, `turns`, `title`, `look_for` and
    `analysis`.
  - And `play`: `me` (0), `team`, `team_file`, `vs`, `case`, `sixes`, `bring`, `engine` ("per-slot"), `preview`
    (017), `floor`, `cap_mb`, `iterations`, `commit`, `started`, `ended`, `winner`, `result` and `turns`.
  - `play.each_turn`, per turn: `replace` (013), `hints`, `preplayed` and `log`.
- **Each turn's `analysis`:** `turn`, `value`, `iterations`, `seconds`, `stopped_by`, `played_p`; `p1` and `p2`, each
  side's top 3 as [label, share]; `played`; `mine`, my pick's share and score, or null when the search never tried
  it; `best`, the best reply and its score; and 016's `table`.
- **The game** (018) adds `saved`: {`at`}, {`error`} or null.
- **A surprise** counts only the turns the game searched itself, not a case's pre-played turns.
- **`champions games [--dir DIR] [--replay]`.** A game another engine played is listed as "not rerun".
- **`runs/` is ignored by git:** a game is the owner's own data.

## Non-goals

- Saving an unfinished game, or resuming one.
- Acting on the report, or learning from saved games.
- Opening a saved game on the page.
