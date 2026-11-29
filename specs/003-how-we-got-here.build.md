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
- **A second case, `sand-and-snow`.** The explorer offers each Player 2 slot at most two switches, ranked by how each
  benched Pokemon fares against Player 1's attacks. Keeping the leads that lines 1, 7 and 8 need, I found no arrangement of real
  setters that offers all four new looks in one case: with benched setters that only Protect, a fourth is never among
  the two offered once Pelipper is on the bench, and among the modeled spread moves they learn, neither sun setter
  outranks Pelipper. (I didn't try fixtures that set bench HP or force a faint.) So `weather-terrain` keeps the spec's story (Electric
  Terrain, sun, then rain again) with Pincurchin and Torkoal on the bench, and `sand-and-snow` shows the other two
  looks with Tyranitar and Alolan Ninetales. Giving setters moves they can't learn would have fitted one case, at the
  cost of attacks that disturb every turn.
- **`weather-terrain` lines 2-6** are rewritten for switch-ins. A switch-in's weather is its own note step, and the
  countdown lands on the turn's last step. Rain Dance's failure in the old line 5 is gone with the status moves.
- **The preview plays by itself** (spec 002), so "before you press play" in lines 2 and 7 reads as the first frame.
- **A step's `ability`** is the engine's display name, so the page needs no table of ability names.
- **The stat chips' short names** ("SpA") are `labels.STAT_SHORT`, sent with the page's start-up data.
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
| `/api/step`, tour turn 1 | about 1.0 ms after the cache | 0.54 ms |
| Recorder output, tour turn 1 | 17 frames, under 40 KB | 17 frames, 20.6 KB |
| `/api/step` reply, tour turn 1 | about 27 KB | 23.8 KB, 4 steps |
| A 4-move turn at 1x | 6.0 s | 6.0 s (4 move steps of 1500 ms) |
| Random-game step check | over 100 turns in 30 seeds, 0 failures | 270 turns, 0 failures |
| A 20-turn Path | 1 row of 21 tiles | 1 row of 21 tiles at 1280 and 700 px (made-up scores; scores hide at 700) |

**Walk of the cases.**
- **Through the explorer's analyze and step calls:** tour line 5's four steps and notes (its ranges are the engine's,
  unchanged since 002's 400 rolls); weather lines 2-7; the three `sand-and-snow` lines. Line 7 over 400 rolls: always
  the same four steps, Dragon Claw 39-46 (crit 87-103), Surf 84-100 (crit 127-150). Its column was listed at every
  iteration count tried from 500 to 2,500, sixth of six, under "view more".
- **In a browser** (clicks and keys sent by script, results read from the page and screenshots): the preview and "How
  we got here"; play, pause, step, a step row, speeds and the saved speed; re-roll and Go to; tour line 8's Path,
  hover text and Shift+arrows; weather line 2's looks step by step and line 8's reopen (same seed, no new request,
  rain from the first frame); sandstorm and snow; dark mode; reduced motion; a 700 px window (stacked, the badge
  clear of the plates).
- **Found and fixed in the browser:** wires were laid out on a closing preview, and stat chips were clipped on the
  plates.
- **Check by eye:** the movement itself (hop, comet, shake, HP drain and lag bar, switch and faint), the terrain
  pulse, dragging the scrub bar, the hover window's placement, and weather line 6 on screen.

## Gaps

None.

## Addendum: the opening (2026-11-29)

The owner asked, after trying 003, to watch the leads come in, and approved changing the spec. The spec's new parts are
marked with decision 033. Built on `spec/003-opening`.

**Tasks**
1. Engine: a switch-in ability's stat changes record their source, and ability steps use it. Fixes two Intimidates in a
   row showing as one step.
2. Engine: record the opening (`recorder.record_start`) and turn it into steps (`leads`).
3. Explorer: State 0 carries the opening; the page plays it. The `opening` case.

**Choices:** it plays once when the page opens; no Re-roll; a new team is a new game with its own opening (built with
004); what a set edit at State 0 does to the opening is 004's to settle.

**Walk of `opening`.** Lines 1-2 through the explorer's own start state: the five steps, each Intimidate's holder, and
the weather after each. In a browser (clicks sent by script, plus screenshots): the autoplay, the empty field, each
step's narration, the final plates and board chip, no Re-roll, one Path tile, returning to State 0 without a replay, and
rewinding to the empty field. **Check by eye:** how the four leads appear, and the Intimidate wires in motion.

**Fixed while walking:** the step list's first row wrapped badly.

