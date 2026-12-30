# 043 Going back: a wrong lead, a wrong send-in, whose ability Trace copied, and the game as a file

Depends on 024, 040 and 042. The owner's ask, 2026-12-30: the turn-entry items that were left over; then `me` and
`op` for the sides, from checking them.

## What

In a watched game:

- **Esc takes back the last thing I submitted,** one at a time, on the typed line: a line (it comes back as typed), a Trace
  answer, who came in, Next turn, or a lead. Pressed again, it takes back the one before.
- **A wrong lead:** with nothing logged on turn 1, Esc asks for my last lead again, then the one before it, back to theirs.
- **A wrong send-in:** Esc on the turn after a faint asks who came in again. The one I had said is unseen again, if that was
  its first time out. Esc again reopens the turn before, with no question.
- **Trace is asked.** When either foe could have given its ability, the page asks whose it was: for the leads and a
  send-in as the turn opens, and for a switch or a Mega right after its line. The board and the log wait for the answer.
- **Back is on the typed line too,** and says what it will do. Esc there did nothing before, once no line was left.

In any game's typed line:

- **`me` and `op` say which side** (`my`, `opp` and `their` still do). `me` is still Mega right after a name; after a move it
  is my side when one of mine is named next: `op char flare blitz me char`.
- **The same Pokémon on both sides is named by its side:** "My Charizard" and "Opp Charizard", in the tiles, the line and the
  turn log. Picking a tile puts the side in. A bare `char` for who moved asks which; as a target it is the one facing who moved.

In any game:

- **⤓ Game** downloads the game so far, once a turn has been played. The game goes on.

## Why

- These were the parts of turn entry still missing. A wrong lead meant starting over, a wrong send-in meant redoing the
  turn before it, and Trace was whichever foe the engine picked.
- With a Garchomp on each side the page offered "Garchomp" twice, `op` was skipped as a word it didn't know, and a bare name
  as a target took mine without saying so.

## Default

No new setting. Nothing is asked when only one foe has an ability Trace can copy.

## Case

- **`play-going-back`** (`python3 -m champions play --case play-going-back`): all four, on the closed sheet.

- **`--walk` plays the case for me:** it types each step, pauses longer at each check and marks it ✓, or stops with ✕ and what
  it didn't find. Space pauses; normal, slow (a second between keys) and fast; Stop gives me the page.

## Contracts

- **A case's `walk`:** a list of steps, {type}, {draft}, {press, times, ctrl}, {click} or {check, see, not}, each with an
  optional `note`. `static/walk.js` says what each does.

- **`now.back`** on an open watched turn: {kind: trace | send | leads | turn, label}, and `now.traces`, the questions
  still open.
- **`POST /api/play/relead`** {} → {game, leads}; **`/unsend`** {} → {game}; **`/trace`** {key, slot or null} → {game};
  **`/download`** {} → {name, data}.
- **The record:** `told` beside `turns` holds what I told of the leads' Trace; a turn's own is in its `real.told`, as
  `trace|holder|n`: the foe's slot. Files without it replay as before.

## Non-goals

- Going back against the engine: a turn it has seen stays played.
- Opening a downloaded file in the page. `champions games --dir FOLDER` reads it.
