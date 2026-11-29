# 002 Explorer core: build file

## Plan

**Approach.** A new package, `champions/explore/`: a stateless HTTP server over the engine and the existing Python
MCTS, and a page in plain scripts and styles served as they are.

| Module | Responsibility |
|---|---|
| `engine/labels.py` | the display names of abilities, field conditions and lasting effects, built on the engine's tables |
| `explore/board.py` | the one board builder, the field chips, a slot's view and who a move is aimed at, sprites |
| `explore/api.py` | the start state, `analyze` and `step`; every refusal is an `ApiError` with a 400 |
| `explore/cases.py` | load and check case and teams files, with errors that name the file |
| `explore/server.py` | routes, body limits, error replies, the start-up data, `GET /static/<file>` from a fixed list |
| `explore/cli.py` | the `explore` command |
| `explore/static/` | `styles.css`, `chips.js`, `matrix.js`, `board.js`, `preview.js`, `state.js` |

**Contracts and constraints.**
- The shared root filter is `solver.rollout.ROOT`, which already is that filter. The explorer imports it.
- The board builder works on a per-Pokemon record (`board.mon_record`) and adds the card-only fields from the live
  Pokemon. Spec 003's recorder takes over producing the record, so there is never a second builder.
- One lock covers the search and the turn, as the constraint asks.
- Rules stay in the engine: `legal_choices` and `validate` decide what is legal, and the page only draws.

**Risks.** The page can't be checked by unit tests. It is checked by loading it in a browser from this session, and
the owner's walk-through covers the look.

## Choices

- **Moving between states before 003:** a plain row of state-name buttons (default).
- **Module files:** `GET /static/<file>` from a fixed list (default).
- **A turn before 003:** the preview and the state show the turn's `log` lines as text (default). `steps` is `[]` and
  `arena_before` is `null` until 003.
- **Default teams:** unchanged (default).
- **The design snapshot** (`docs/explorer-snapshot.html`) is the reference for the page's look and layout, as spec 001
  set it up. Its code is split into the modules above, without the 003, 004 and 010 parts and without the audit's
  leftovers (inline `onclick`, shared globals, dead CSS, the second colour scale).
- **"Sprites travel once" with a stateless server:** the server keeps a cache of sprites it has read. A reply carries
  the sprites that entered the cache while it was being answered, and `GET /` embeds the whole cache, so a reload
  misses nothing. The cache holds no game state. A second open tab falls back to `GET /icon/<species>.png`.
- **A finished game** is one with a winner, or one that reached the engine's turn limit.
- **The snapshot stays** until spec 004: it is still the only reference for the Field animation (003) and the set
  editor (004).
- **Engine fix found while walking the case:** `replay.restore` shared dicts with the snapshot, so playing a restored
  battle changed the snapshot (PP, stat stages). It now copies them. Game behaviour is unchanged.
- **Tasks 2 and 3 landed as one commit,** because the server's tests check the page files it serves.

## Tasks

1. **Engine: display labels.** Toward the "labels come from the engine" check.
2. **Explorer: server and API.** Board builder, analyze, step, refusals, cases, command, `explorer-tour.json` lines
   1-7. Toward every automated check, with `tests/test_explore.py`.
3. **Explorer: the page.** The static modules. Toward case lines 1-7 and the Constraints' look.
4. **Docs:** `ENGINE.md` command line, layout and "seed a case" step; `DECISIONS.md` entry 032; measures. Decide
   whether the snapshot is still needed.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Analyze iterations at 3 s, explorer-tour State 0 (Python) | about 2,700 | 3,879 in the page, 3,902 by script |
| Analyze reply, built-in 4v4 | under half of 17,654 bytes | 6,690 bytes (38%) |
| Start node, built-in 4v4 | about 18.7 KB, 12.5 KB snapshot | 16.7 KB, 11.2 KB snapshot |
| `/api/step`, tour turn 1 | about 2 ms and 27 KB | 0.4 ms and 16.8 KB, with no `steps` yet (003 adds them) |
| The page's modules (lines) | one 1,870-line file before | styles.css 198, matrix.js 151, state.js 124, chips.js 109, preview.js 45, board.js 29, index.html 25 |
| explorer-tour State 0 shares | arbitrary with dummies (Rust figures) | rows 19.4% five times and 2.8%; Player 2's top column 87%, then 4.3% three times |
| `tests/test_explore.py` | 39 tests in the original | 26 tests, several with subtests |

**Walk of `explorer-tour`, lines 1-7.** Lines 1-4 by script, with the main view of each in a browser: the boards, 3,879
iterations, 6 rows by 4 columns with every cell +0.98 to +1.00, 1 row and 2 columns folded, one hover popup's wires
(looked at in a screenshot), the default pins and the "These two together" line. **Not tried in the browser:** line 1's
busy label, line 2's folding again, line 3's Protect row (no wire), line 4's re-pinning and unpinning, and line 7's
"Re-roll this turn" button. Line 5's ranges came from 400 rolls: with no missed
Snarl they match the spec exactly (Earthquake 29-34 and 64-76, Snarl 12-15 / 11-13 and 19-24 / 16-21, Dragon Claw
64-76, Earthquake crit 96-114), and every roll had four moves with no faint. Lines 6-7 in a browser: the re-roll
changes the seed, closing adds no state, a pair with a child reuses its roll, and State 1 shows the ghosts and PP.
**Check by eye:** the dark palette, the items not tried above, line 3's column-header popup, and line 4's tint colours.

**Line text changed from the spec** where the Python search or a 002 build differs: line 2's iteration count, and line
5 says the turn's log lines are what shows (the animation is 003).

## Gaps

None so far.
