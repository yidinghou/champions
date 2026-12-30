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

## The turn screen and entry, from the recordings

- The owner's recordings of 2026-12-29 (three screen captures, read as frames with ffmpeg) are the target.
- The watched screen is new code: `watch.js` draws it from what new.js knows (`watchData`), and `watch.css` styles it
  under `body.wv` and `.w` only. The old field, player and step list are not used in a watched game, so none of
  their styles apply. vs Engine keeps them.
- The board shows the state after the confirmed lines: the engine's steps up to `confirmed()`, through `prepTurn`.
- `pick.js` became the prompt: words, each read as a tile; the reads under it; Backspace on an empty word presses the
  panel's Back. HP digits stay the card's (`hpKey`); the prompt only shows them.
- The record's stages: a turn starts on the moves. "Did what?" has switch (to the old pre-move path, which now
  confirms at once) and mega (sets the Mega, then asks the move again). Back takes a Mega, then a switch, off.
- Keys (the owner's word, 2026-12-29): Tab completes and confirms a part, Enter confirms or, with nothing typed, logs.
  Space is part of a name. The card opens on its HP; the before and after panes became the extras (`extrasHtml`),
  and `reclog` finishes the card at once. Backspace knows each part's place (who, menu, target, extra) and drops the
  parts the panel no longer holds.
- From the owner's guides (FOLLOW_ME_UI, 035, 059, 039), 2026-12-29: the whole line in one go and a move alone naming
  who (035) are in; the key log records 059's page state, with `scripts/clicks.py` to read it. 039's ▶ animations
  wait for the field that plays steps (vs Engine, M5). 035's "Enter commits a piece and clears the box" is left as the
  recordings show it: the prompt keeps the line, each part completed to its full name.
- 2026-12-29, the owner's comparison against their other computer's feature/mcts: the reader there wasn't pushed, so it
  was rebuilt here from the gap table (`static/reader.js`, tests in `tests/js/reader.test.mjs`). The owner chose local's
  way on all four of origin's earlier picks: Mega on the move line, extras on the line, the flinch on the flinched
  one's line, Esc with text does nothing. Not rebuilt: the "Sure?" on an HP no set gives (needs damage ranges), the
  berry-above-half check, and the mechanic asks of gap 18 (Trace, Emergency Exit, Follow Me, Ally Switch, Illusion),
  which wait for their engine merges; training lines go into the key log, not a separate typed.jsonl.
