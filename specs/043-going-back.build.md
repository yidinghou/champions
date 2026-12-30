# 043 build

## Plan

The dice that can be told a Trace, then the server's steps back (`real.py`) and the file (`saved.py`), then the page
(`new.js`): one Esc for each thing submitted, the Trace question, Back on the typed line, the download.

## Choices

- **Trace is asked inside the turn, not at its end:** a traced Intimidate changes what the next line's damage says.
- **On a closed sheet the tile shows their ability only if I have seen it.** Otherwise it would be the guess.
- **What a wrong lead's lines showed goes with it:** the sheets forget what was logged on turn 1.
- **Esc goes back past text that is only what the box put there:** a line that just came back, or the name of the last one
  left to move. Once I change it, Esc does nothing (Ctrl U clears it).
- **A turn's typed lines are kept in the browser tab** (`sessionStorage`), so a reopened turn has them to step back through.
  In another tab it falls back to the old steps.
- **"mega-a" was offered for a plain Mega** beside a Z one (Garchompite); it now reads "mega", and `mega` alone picks it.
- **A long typed line wraps** instead of running over the tiles.
- **"Then turn 3 opens" was one too many** on the send-in question; fixed. The log now writes "Rough Skin", not
  "roughskin", for a traced ability.

## Tasks

1. One commit: `engine/rng.py`, `engine/handlers/abilities.py`, `explore/real.py`, `explore/saved.py`, the page,
   `tests/test_going_back.py`, the case and its opponent, decision 063, `docs/ENGINE.md`, this spec and build file.

## Measures

- 937 tests pass; Rust parity 1,400 games, 0 mismatches (no Rust change).
- Walked in the browser at 1440x900 on Dusk, on the closed sheet: every step of the case, with no page errors. The
  downloaded file reads back with `champions games`.

## Gaps

- Only this case has a walk. The older ones are still walked by hand.
- A file downloaded against the engine names its back two before they are seen: it holds both teams in full.
- A downloaded closed-sheet game replays its turns, but `champions games --replay` can't rerun its searches (as for any
  closed-sheet game).
