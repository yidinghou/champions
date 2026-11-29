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

## Tasks

1. **Engine: display labels.** Toward the "labels come from the engine" check.
2. **Explorer: server and API.** Board builder, analyze, step, refusals, cases, command, `explorer-tour.json` lines
   1-7. Toward every automated check, with `tests/test_explore.py`.
3. **Explorer: the page.** The static modules. Toward case lines 1-7 and the Constraints' look.
4. **Docs:** `ENGINE.md` command line, layout and "seed a case" step; `DECISIONS.md` entry 032; measures. Decide
   whether the snapshot is still needed.

## Measures

Filled in after the build.

## Gaps

None so far.
