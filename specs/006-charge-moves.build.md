# 006 Charge moves: build file

## Plan

**Approach.** A `charge` entry in the engine's effects table for the five moves. A new `engine/charge.py` runs the
charge turn inside the move pipeline, after the PP spend and before the target stages. The release lock is read by one
decision (`decisions.locked_move`) that legal choices and validation use.

| Module | Change |
|---|---|
| `engine/effects_table.py` | the five moves, each with its `charge` entry |
| `engine/charge.py` | the game's lines; the charge turn |
| `engine/pipeline/__init__.py` | release spends no PP and clears the charge; a user that can't move loses it |
| `engine/decisions.py`, `engine/game.py` | locked move; one legal choice; refusals |
| `engine/arena.py`, `calc/field.py` | half power in the weathers the move's entry lists |
| `engine/pretty.py`, `engine/events.py` | the `prepare` event and its line; the hidden volatile |

**Contracts and constraints.** As written: the lock is the engine's, the half power is keyed by the entry and never by
name, and the semi-invulnerable five stay "move not modeled".

**Risks.** The move pipeline is shared by every move. The existing tests and catalogue guard it.

## Choices

- **A refused choice reads** "<Species> is charging <Move> and must use it at <slot>" (default).
- **No charging chip** in the explorer (default).
- **The half power travels on the move as used:** `arena.adjust_move` marks the move with the weathers its entry
  lists, and the calc reads that mark. So the calc needs no engine import and no move names.

- **The fuzz picks 8 of the 10 sets** a game, four a side. When a move has no PP left (the engine lets any move be used
  then), its charge has none to spend, and the PP check allows for that.
- **Case lines** are reworded to what the page shows (the game's lines as step notes), and add two things the walk met:
  line 6's low-HP knockout, and in rain, a knocked-out Pelipper sending Solar Beam to Whimsicott.

## Tasks

1. **Engine: charge moves,** with the unit tests per ruling. The two tests that pinned Solar Beam as unsupported now
   pin Dig.
2. **Catalogue: the `charge-moves` mechanic,** 13 cases.
3. **The fuzz,** as a test, and its counts.
4. **Cases, docs, measures:** the three cases, decision 031, `ENGINE.md`, the issue draft.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Fuzz size | 2,119 turns, 1,194 charge turns, 577 Protect blocks, 148 sleep and 89 flinch failures | 4,464 turns, 3,193 charge turns, 1,103 blocks, 469 sleep and 110 flinch; 1,610 charges, 1,497 releases. Games run longer than the original's: how it picked teams isn't recorded |
| Fuzz invariants | 0 violations, nothing raised | 0, once the PP check allows an empty move. Before that, 19 breaks, all at 0 PP |
| Charge unit tests | about 25, under a second | 28, under 0.1 s |
| Catalogue | 13 cases, all running | 13, all running; 874 stubs, 625 running |
| Gate test count | about 509 -> 534 | 548 -> 577 |
| Games without charge moves | - | 8,138 seeded turns hash the same as before |

**Walk.** All three cases, line by line through the explorer's analyze and step calls. Ranges over 600 rolls each match:
Solar Beam 42-51 to Whimsicott and 33-40 to Meganium in clear weather; 21-26 and 46-55 to Pelipper in rain (91-108
there in clear weather); 42-51 in sun. A low-HP knockout showed in 11 of 600 clear-weather rolls. In a browser, one
rain turn: Venusaur's charge step draws no wire and shows its line; Electro Shot charges and hits in one step.
Electro Shot is on 96% of Archaludon sets in the editor's data.
**Check by eye:** the clear and sun cases on screen.

## Gaps

None so far.
