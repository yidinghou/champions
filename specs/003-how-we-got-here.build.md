# 003 How we got here: build file

## Plan

**Approach.** Move the turn recorder out of `engine/viewer/` to `engine/recorder.py`, put the frames-to-steps
conversion beside it in `engine/steps.py`, and fill `steps` and `arena_before` in the explorer's one step reply. The
page's player is ported from the design snapshot and split into modules.

| Module | Responsibility |
|---|---|
| `engine/recorder.py` | play one turn on a recording copy; frames, groups and the per-Pokemon record |
| `engine/steps.py` | the board shape, the arena, and frames to steps |
| `engine/labels.py` | adds the words for a damage or heal cause and the short stat names |
| `explore/api.py` | `play` records the turn and replies with its steps |
| `explore/static/pose.js` | timing: what every Pokemon looks like at a moment of the turn |
| `explore/static/field.js`, `weather.js` | the battle field, its wires and banner; weather, terrain and badges |
| `explore/static/steplist.js`, `player.js` | the step list; controls, scrub bar, speed |
| `explore/static/path.js` | the Path's tiles, legend and hover window |

**Contracts and constraints.** The step contract and the recorder's contract are built as written. Each step's board
is the one board builder's (002), less the card-only fields. The page tweens only between boards the server sent.

**Risks.**
- The conversion must name every HP change. The random-game check covers it.
- The page's drawing can't be unit-tested. It is checked in a browser from this session, and the owner's walk covers
  the look.

## Choices

- **`weather-terrain`:** rewritten so every weather and terrain change is a Player 2 switch-in of an ability holder,
  keeping lines 1, 7 and 8 (default).
- **Branches without a saved game:** the Path shows only the line you're on (default).
- **The recorder keeps wrapping engine functions** (default). It records only the battle it is playing, so a battle
  in another thread is never captured.
- **`champions sim view` is removed now.** Spec 001 left it to 002 or 003, and spec 010 requires it gone. Its page read
  the fields the recorder must no longer carry. `sim replay` stays.
- **The engine names the cause of damage and healing.** Leftovers, Life Orb, Rocky Helmet, Leech Seed, trapping and
  Grassy Terrain log no event of their own, so their cause can't be read off the log. `take` and `heal` now accept a
  `cause`, added to the event only when given. Nothing about how a battle plays changes.
- **Ability steps** are made for stat changes whose cause is a switch-in ability (Intimidate is the only one
  modeled). Weather and terrain setters are notes ("field effects").
- **The 002 build file** is corrected: some of lines 1-4 had not been tried in the browser.

## Tasks

1. **Engine: the turn recorder.** Moved, trimmed to the contract, move data read once; `sim view` removed.
2. **Engine: frames to steps,** with causes on damage and healing. Toward the automated step checks.
3. **Explorer: steps in the reply.** Toward the arena-before check and the random games.
4. **Page: the Field player,** weather and terrain, keys, "How we got here" and the preview. Toward tour lines 5, 7, 9.
5. **Page: the Path.** Toward tour line 8.
6. **Cases and docs:** `weather-terrain`, the tour's lines, `ENGINE.md`, measures.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| `/api/step`, tour turn 1 | about 1.0 ms after the cache | |
| Recorder output, tour turn 1 | 17 frames, under 40 KB | |
| `/api/step` reply, tour turn 1 | about 27 KB | |
| A 4-move turn at 1× | 6.0 s | |
| Random-game step check | over 100 turns in 30 seeds, 0 failures | |
| A 20-turn Path | 1 row of 21 tiles | |

## Gaps

None so far.
