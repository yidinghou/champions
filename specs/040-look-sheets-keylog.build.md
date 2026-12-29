# 040 build

## Plan

Page first: the Looks as two more palettes in `styles.css` (`data-look`), with `data-theme` kept as light or dark under
them so every existing dark rule still applies to Dusk. A boot script in `new.html` sets them before the first paint.
The sheet switch and the Look switch go in the top bar. Load a saved team… goes in each six's side head. The server
gets `saved_teams`, `POST /api/play/team` and `POST /api/keys`. The key log is its own module, `keylog.js`.

## Choices

- **DD is `teams/dd.json`,** a copy of `teams/regmd/08-scraftita.json` (the same six) named DD. Its natures are the
  file's: Latios Modest and Farigiraf Calm. The 2026-12-29 screenshot shows Timid and Quiet. Left for the owner.
- **A new storage key, `newPageLook`,** so everyone starts on Dusk; the old `newPageTheme` is ignored.
- **Closed sheet stays its own URL** (`/closed-sheet`); the switch navigates there and back. Open sheet and vs Engine
  stay one page at `/`, as before.
- **One key log per game, its team screen included:** a new id on each page load and whenever a game is left
  (Restart, or Again). Letters typed into a box are logged as `typed`, not the letter.
- **The team screen shows the file's six when no game is open.** A closed-sheet game swaps in stand-ins and kept them
  until a non-closed game started; with the switch one click away, vs Engine showed "Noability" until then.
- **The board keeps the field's drawing hooks.** `Field` draws rows now, with the same slots, plates and bench, so
  the Player's step animation, the closed sheet's plate pop-ups and aiming at a slot work unchanged. It draws no
  wires between slots.
- **The Player's box is the turn screen:** board and logger in the first column, the step list as the Turn log in
  the second, for every game (the watched game's three columns are gone).
- **⌃M is caught first, in the capture phase,** so it works while typing in the logger's search; Esc closes the
  Matrix before the logger sees it.
- **The cards are restyled only on team preview** (`.prev .pvt`): a neutral body and a header in the side's colour,
  light chips on Dusk. The old maroon and blue tiles are gone from the page.
- **The closed sheet's column is split** into `nameBar`, `picker` and `sixTiles`, so the picker can sit in the middle.

## Tasks

1. One commit: the page, the server, `teams/dd.json`, `tests/test_page_setup.py`, the screenshots, this spec and build
   file.

## Measures

- Gate: 856 tests, Rust parity included, green (the full gate before the layout; the Python suite after it).
- Browser (Playwright, 1600×950): Dusk on first load; Soft paper and Classic switch the page and survive a reload. The
  switch moves through all three sheets. Loading Conner Pietrusinski on the closed sheet fills their six. Starting a
  game wrote `runs/keys/<id>.jsonl` with the Look, menu and Start clicks. No console errors.
- Layout (1920 wide): the closed preview with Conner Pietrusinski loaded and two of mine picked, and Start went
  straight to their leads; vs Engine preview with four brought; a watched turn; a vs Engine turn played to a faint
  and its replacement; ⌃M and Esc swapped the board and the Matrix.

## Gaps

- Nothing reads the key log yet.
