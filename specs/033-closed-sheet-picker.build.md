# 033 A closed sheet's opponent is picked by one search, by name or by the types I can see: build file

## Plan

- **`explore/closed.py`:**
  - `species_list()` replaces `species_names()`. It holds every species in the usage book (283, no Megas), each
    `{id, name, types, use}`, with `use` from the catalog's tournament share, sorted most used first. `server.py` sends
    it as `closed_page.species`.
  - `preview()` gives a tile its types, six moves, three items with ids, and the usual ability from
    `_base_abilities`, the same pre-Mega weighting the in-game sheet uses.
- **`explore/play.py` `page_data`:** the case's `blank` flag goes out with its title and look-for lines.
- **`static/closed.js`:** the picker.
  - A module-level `pick` state: the query, the types, the highlighted match, and the slot to fill next.
  - `startColumn(form, list)` draws the heading with the name box, the search bar, and the six tiles (`foeTile`, a
    `.pvt.foe` team-sheet tile).
  - `paintPicker()` redraws only the type row and the matches, so the box keeps focus while typing.
  - `pickerKey`, `pickerInput` and `pickerClick` return what changed: `render`, `full` (the sixth went in), `paint`,
    or nothing.
- **`static/new.js`:**
  - their six start empty unless a case fills them;
  - `closedPicked` redraws, and keeps the search focused until the sixth is in;
  - `closedScreen` drops the heading and its sentence, and puts mine in a `.cmine` column.
- **`static/new.css`:** the start screen's 30 / 70 split. Mine are squeezed `.pvt` tiles in one column. The search bar is
  a grid: the box and 18 icons, then one row of four matches that snap-scrolls by rows. Their tiles are `.copp`.
- **Styles:** `static/new.css` lines 317–388 (the start screen's split, my squeezed tiles, the search bar, the four
  matches, their tiles with item icons). Screenshots to take: `specs/img/033-start-empty.png`, `033-start-gar.png` and
  `033-start-fire-flying.png` ([docs/FOLLOW_ME_016.md](../docs/FOLLOW_ME_016.md), Screenshots).
- **`cases/play-closed-pick.json`:** play-closed-clues' teams with `blank: true`.

![The start screen with their six empty: mine as one column, the search bar over six empty slots, slot 1 next, and the four most used matches](img/033-start-empty.png)

!["gar" typed: Garchomp first among four matches, highlighted, over the six empty slots](img/033-start-gar.png)

![Fire and Flying picked: the matches narrowed to Charizard and Talonflame](img/033-start-fire-flying.png)

## Choices

- **The list carries types and share from the server,** not joined on the page from the catalog: the server already
  decides which species have usage data.
- **Slots hold names,** as Start already sends. "In a slot" matches a slot's name, or the species its usual set resolved
  to, so a case's file names also count. Those species are left out of the list.
- **No match is highlighted on an empty search.** Otherwise an Enter just after a pick, with the search cleared, added
  the most used species. Found by the page walk.
- **Four matches, one row, snap-scrolled.** The owner wanted the bar at about a tenth of the window. ↑↓ moves through
  every match, and `scrollIntoView` brings its row of four in.
- **Their tile reuses my tile's classes** (`.pvt.foe`, `.tl-head`, `.tm`, `.ti`, `.tl-pic`), with `.copp` sizes, so the
  two sides read alike.
- **The help line moved into the box's placeholder** ("↑↓ · Enter adds · Esc clears"), and the counts went, to keep the
  bar to two lines.
- **Mock-ups:** `tools/closed_poc/` (untracked). `fit_a` to `fit_d` load the real CSS and a script-wrapped copy of
  `chips.js` and `closed.js` (`snapshot_fit.py`), with a "fits the window" readout.

## Tasks

- [x] `species_list()` and the page data
- [x] The case's `blank` flag
- [x] The picker in `closed.js`, its hooks in `new.js`, its styles
- [x] The one-window start screen: mine 30%, theirs 70%, the short search bar, their tiles like mine
- [x] `preview()`: six moves, three items with ids, types, the pre-Mega ability
- [x] `cases/play-closed-pick.json`
- [x] Tests:
  - the list's order and types, and no Megas;
  - a name from it with a space (Rotom Wash) starts a game;
  - a blank case says so;
  - the tile's six moves and three items;
  - Charizard's usual ability isn't Drought.

## Measures

- `tests/test_closed.py`: 24 tests pass.
- A page walk of the real `closed.js` against `champions play --case play-closed-pick --closed-sheet`, through a
  stand-in DOM: 23 checks, covering every look-for line (Garchomp's tile: six moves, Life Orb, Garchompite Z and Choice
  Scarf, Rough Skin), then Start with the six in slot order.
- The full suite had 6 errors, all in `test_preview`, unrelated to this spec: the preview search called
  `communicate()` after closing stdin, which Python 3.12 refuses. Fixed in 27c8731 (017's build file, Gaps 3).

## Rebuilt on 2026-12-09 (this line)

Built again from this file on `spec/033-closed-picker`, after 029:
- `closed.species_list()` (from the catalog's usage, 283, no Megas) replaces `species_names()`; `preview()` gives
  types, six moves, three items with ids, and the pre-Mega ability, a tie going to the species' first listed ability
  (Charizard: Blaze over Solar Power, 50% each, as nearly all its sets Mega Evolve).
- `page_data`'s `case` carries `blank`. A blank case, or no case, names the opponent "Opp".
- The picker in `closed.js` (`pick`, `startColumn`, `paintPicker`, `pickerInput`, `pickerKey`, `pickerClick`), its
  hooks in `new.js` (`closedPicked`, the 30 / 70 `closedScreen`), its styles at the end of `new.css`.
- `cases/play-closed-pick.json`; `PickerTest` in `tests/test_closed.py` (5 tests; the file has 25).
- **Walked in a real browser** (Playwright, 1920 × 1080), driving `new.js` itself, not a stand-in DOM:
  - the empty screen fits the window (the page is 1080 tall), and matches `033-start-empty.png`: Rillaboom 48%,
    Heatran 33%, Sneasler 29%, Regidrago 26%, nothing highlighted, and Enter adds nothing;
  - "gar": Garchomp highlighted (16%), then Gardevoir, Garbodor, Garganacl; Enter puts it in slot 1 with Rough Skin,
    six moves and Life Orb, Garchompite Z, Choice Scarf; the search stays focused, slot 2 next;
  - Fire and Flying: Charizard 12% and Talonflame 3%, seven types dimmed; Enter adds Charizard, Blaze;
  - a species in a slot leaves the matches; ✕ on slot 2 leaves the others where they are, slot 2 next;
  - with the sixth in, the search lets go, and Enter starts the game.

## Gaps

- The walk drives `closed.js` with the page's redraw rules copied into the harness, not `new.js` itself. `new.js` only
  passed a syntax check.
- Whether the screen fits is measured only in the mock-ups' readout. The owner's walk in a browser covers fitting, focus,
  and Enter starting the game.
- (2026-12-09) Picking a type highlights the first match (the spec counts a type pick), so Enter after Fire and
  Flying adds Charizard at once; the case's line says so.
- (2026-12-09) With all six in, the matches row still shows the four most used (the box is disabled).
