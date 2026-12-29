# 040 Looks, the sheet switch, saved teams and the key log

Depends on 033 and 035. The owner's ask, 2026-12-29: build the features of `FOLLOW_ME_REBUILD.md` on main, in six
merges, with a human check on each. This is the first of them. It changes how the page looks and how a game is
set up, not how a game is played.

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

## Why

- The owner played every game of 12-25 to 12-29 on Dusk, and changed the default to it on the P1 walk.
- With three ways to start a game hidden in two places (a URL and a switch at the foot of the page), the sheet is
  easy to get wrong. One switch at the top shows which one I'm on.
- DD was loaded by hand from a command line each time. A menu makes changing teams a click.
- The key log is how the guide's cuts were decided (what's never clicked). Logging from this merge on means the
  later merges can be checked against what's actually used.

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

- Their item or ability shown as it is revealed: the closed sheet's cards already do this (027).
- Anything that reads the key log back: that's for later specs.
