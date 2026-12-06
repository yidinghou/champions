# 018 The server holds the game: a page only draws it and sends my picks

Depends on 011 (play against the engine), 013 (who comes in), 016 (the hint and the Matrix) and 017 (team preview).
The owner's ask, 2026-12-04: "I want to separate the engine from the UI … basically I want to redo the UI". Asked
whether the turn loop and the record should move from the page into the server, they answered "yeah lets move it".

## What

- **Reload the play page at any point, and it opens where you were:** before a turn, while asked who comes in, after
  a hint, and at the end. The field, the last turn's card and the battle log come back as they were, and MCTS's
  search keeps running through the reload.
- **The record lives on the server.** A hint you read stays in it across a reload, so the log still tags that turn
  "hint". The hint's rows on screen are the page's, and a reload drops them.
- **Play again drops the game.** A reload then opens the team screen.
- **Any page can drive a game.** One request returns everything a page starts from. Each play request carries only
  what I chose: a pick is one option number per slot.

## Why

- **The page joined the engine to the UI (decision 038).** It held every state and sent each one back with every
  request, carried the search's key, and built the record that the server then checked turn by turn. A new page had
  to rebuild that protocol exactly.
- **Requests carried the whole state:** 11 KB at turn 1 and 24 KB by turn 8, for every lock-in and hint. Now a
  lock-in is 15 bytes.
- **A reload lost the game.**

## Default

None.

## Case

`play-resume`: `python3 -m champions play --case play-resume`. `play-back-order`'s team (Grimmsnarl starts at 1 HP and
poisoned) against JoeUX9, seed 1, at 20,000 iterations a turn. Its look-for lines are in `cases/play-resume.json`.
Watch:
- a reload before turn 1, a reload while asked who comes in for Grimmsnarl, and a reload after a hint;
- the turn the hint was read on still tagged "hint" in the log.

## Contracts

- **`GET /api/play`** returns what a page starts from: `team`, `vs`, `seed`, `think`, `preview`, `side_tags`,
  `sprites`, `typeicons`, `stats`, and `game`, which is null before Start. The play page embeds the same object.
- **The game** is {`at`, `nodes`, `now`, `seed`, `bring`, `preview`}. `nodes` are the states from `at` on; the page
  keeps the ones before.
- **A state** holds `board`, `field`, `before`, `arena_before`, `steps`, `log`, `winner` and `turn`. A turn's state
  adds `mine` and `engine` ({`choices`, `view`}; the engine's adds `p` and `contenders`), `thought`, `reveal`,
  `analysis`, `hinted` and `preplayed`, and `replaced` {`view`, `before`, `arena_before`, `steps`, `log`} when I chose
  who came in. It never holds the engine's state.
- **`now`** is {`kind`: "choose", `menu`, `pairs`, `refused`}, {`kind`: "replace", `slots`, `options`} or {`kind`:
  "over", `winner`}.
- **The play posts:**
  - `start` {`bring`, `seed`}, `lock` {`picks`: an option index per slot} and `replace` {`pick`: an index into
    `now.options`} each reply {`game`};
  - `hint` {} gives 016's reply, each row adding `picks`;
  - `value` {} reads the open turn's running search, as `hint` does, and replies `value` (from my side),
    `iterations`, `seconds`, `stopped_by`, the turn's `table` as it stands (016) and the best reply's `view`;
  - `preview` {`sets`} replies as 017 says;
  - `new` {} replies {`game`: null}.
- **A refusal is a 400 in words:** "no turn is open", "choose who comes in first", "nobody is waiting to come in", or
  the engine's reason for a refused pair.
- **Gone:** `think`, and the `search`, `state`, `row` and `seed` fields a page used to send.

## Non-goals

- More than one game or player per server.
- Keeping an unfinished game when the command stops.
- Sprites by URL: replies still carry new sprites inline.
- Keeping what is only the page's across a reload: the hint on screen, and picks not yet locked in.
