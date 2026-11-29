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

## Tasks

1. **Engine: charge moves,** with the unit tests per ruling. The two tests that pinned Solar Beam as unsupported now
   pin Dig.
2. **Catalogue: the `charge-moves` mechanic,** 13 cases.
3. **The fuzz,** as a test, and its counts.
4. **Cases, docs, measures:** the three cases, decision 031, `ENGINE.md`, the issue draft.

## Gaps

None so far.
