# 040 Looks, the sheet switch, saved teams, the key log, and the new team preview and turn screen

Depends on 033 and 035. The owner's ask, 2026-12-29: build the features of `FOLLOW_ME_REBUILD.md` on main, in six
merges, with a human check on each. This is the first of them. It changes how the page looks and how a game is
set up, not the rules of a game. On the walk of 2026-12-29 the owner asked for the team preview and the turn screen of
their screenshots (1.13.49 and 1.14.06) in this merge too, for every game, with the Matrix behind ⌃M.

## What

- **Three Looks:** Classic, Soft paper and **Dusk**, picked from the top bar on every screen. Dusk is the default.
  Whichever one I pick is remembered by the browser until I pick another. The old ☀ Light / 🌙 Dark toggle goes.
  - Classic is today's light page.
  - Soft paper is a warm cream page.
  - Dusk is a warm dark page: my side blue, theirs pink (the screenshots of 2026-12-29).
- **The sheet switch**, in the top bar when no game is open: **Closed sheet · Open sheet · vs Engine**.
  - Closed sheet is `/closed-sheet` (027, 033).
  - Open sheet is a watched game where both sixes are known (024).
  - vs Engine is a game against MCTS (011).
  - It replaces the "vs MCTS / A real game" switch at the bottom of the team screen.
- **Load a saved team…**, a menu above my six and above theirs on every team screen.
  - It lists the team files under `teams/`, with DD (`teams/dd.json`) first.
  - Picking one of mine makes it my six.
  - Picking one of theirs makes it their six. On the closed sheet it fills in their name and the six species, and
    nothing else: their sets are still guessed.
  - Loading a team ends any open game, and any bring or lead search under way.
- **The key log.** Every key I press and every button I click on the page is written to a file in `runs/keys/`
  (git-ignored), one file per game. Each event has its time, the screen it was on (team or battle), the sheet, and
  either the key with its modifiers or the button's action and label. Text typed into a search box is not logged,
  only that a letter was typed. The log changes nothing on the page.
- **Team preview, one layout for all three sheets:** My six | the middle | Their six.
  - Each card has a header in its side's colour (name and types), then its picture with its item, its ability and
    nature (with the stats it raises and lowers), and four moves two by two.
  - The middle on the closed sheet: "Adding to · Their six", their name, **Find** with the type filters and matches.
    On vs Engine it says what MCTS brings; on the open sheet that both sixes are known.
  - At the foot of the middle: **My four** as lead · lead · back · back, then **Start ▸**. On vs Engine it's the four
    I bring (required). In a watched game it's optional, picked by clicking my cards or pressing 1 to 6, and the
    first two are my leads at turn 0. On the closed sheet, ★ Best four (035's lead search) fills it.
  - Their empty slots say "+ adding here · find one in the middle" and "+ empty · click to add here".
- **The turn screen, every game:** the board is a row a side ("Their side", "My side"). Each active shows its
  sprite, name, HP bar and boosts, and the row ends with its back ("Back · 2 unseen, could be"). The logger, or the
  move picker against the engine, sits under the board, and the **Turn log** runs down the right. Steps still play
  in place: HP drains, a fainted Pokémon fades.
- **Ask the engine ⌃M,** in the top bar during a game: the Matrix takes the board's place; ⌃M again or Esc puts the
  board back. The Matrix is no longer always under the board.

## Why

- The owner played every game of 12-25 to 12-29 on Dusk, and changed the default to it on the P1 walk.
- With three ways to start a game hidden in two places (a URL and a switch at the foot of the page), the sheet is
  easy to get wrong. One switch at the top shows which one I'm on.
- DD was loaded by hand from a command line each time. A menu makes changing teams a click.
- The key log is how the guide's cuts were decided (what's never clicked). Logging from this merge on means the
  later merges can be checked against what's actually used.
- The owner, 2026-12-29: "I don't like the original look", with screenshots of the preview and turn screen to match.
- The key log: ⌃M board↔Matrix was pressed 1,284 times. The Matrix is a thing asked for, not always shown.

## Default

- The Look: Dusk.
- The sheet: as before. `/closed-sheet` is the closed sheet; at `/` the browser keeps the last choice.
- The key log: on.

## Check

- `champions play teams/dd.json --vs teams/conner-pietrusinski.json`. The page opens on Dusk with DD as my six.
  Clicking Classic, then Soft paper, changes the whole page, and a reload keeps the Look.
- The switch moves between the three sheets. Load a saved team… changes either six. On the closed sheet it fills in
  their six species.
- After a game is started, `runs/keys/` holds a file for it, with the keys and clicks just made.

## Contracts

- `POST /api/play/team {side: 0 or 1, path}` loads a team file under `teams/` as that side's six and replies with
  what the page starts from. A path outside `teams/` is refused.
- The page's start data gains `saved`: `[{path, name}]`.
- `POST /api/keys {log, events: [...]}` appends the events to `runs/keys/<log>.jsonl`, one JSON object a line. `log`
  is the page's id for the game: letters, digits and dashes.

## Non-goals

- The turn entry as the screenshot types it (the `>` prompt, "who moved?", "Yet to act, fastest first") and the turn
  log's Before anyone moved / Moves / End of turn sections: the next merge, turn entry.
- ✎ Edit and ✕ on my cards, adding to my six from Find, and Clear my/their six (never clicked in the key log).
- Their item or ability shown as it is revealed: the closed sheet's cards already do this (027).
- Anything that reads the key log back: that's for later specs.
