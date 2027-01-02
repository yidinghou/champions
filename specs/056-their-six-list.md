# 056 Their six from a list, and turns told apart

Depends on 033 and 040. The owner, 2027-01-02: "sometimes I don't know the Pokémon but only the typing, and I want to scroll the list, so I
think if we filter there it should allow us to see the list. And maybe some more space." And of the turn log: "alternate between slightly darker and slightly
lighter background so we're really sure which turn is which turn".

## What

- **The closed sheet's picker lists every Pokémon that fits,** the most used first, and the list scrolls. With no filter it is the whole roster.
  - Above it: how many fit, and the types and letters they fit.
  - Each has its picture, its name, its types and its share.
- **The type buttons carry their names.**
- **While I enter their six, both sixes show only the Pokémon:** picture, name and types. The list takes the room. With the sixth in, the likely
  items, abilities, natures and moves show for all of them, and mine come back. (The owner, 2027-01-02: "just show the Pokémon, and after
  entering the entire team show their potential moves, to save space".)
  - My four waits in a narrow box at the side, which widens when Best four has an answer.
- **The whole screen changes shade each turn:** darker on an even turn, lighter on an odd one, the same shade the open turn has in the log.
- **In the turn log, each turn's background is a shade apart from the next:** even turns darker, odd ones lighter, edge to edge, folded or
  open. A turn keeps its shade when it closes.
- **Who came in for a knocked-out Pokémon belongs to the next turn:** it is asked on that turn, in its shade, and is the first thing under its
  Pre-move. A replay of that turn starts with it. If the game ends there, it stays with the last turn.

## Why

- One type alone fits far more than twelve: 29 are Fire. The picker said "29 fit · type more" and showed none of them, so a Pokémon I
  knew only by its types couldn't be found.
- Only a hairline stood between two turns in the log.

## Default

None.

## Case

`play-their-six-list` (`python3 -m champions play --case play-their-six-list --closed-sheet`, and `--walk` to watch it).

## Contracts

- **This replaces** 040's twelve at most, and 045's send-ins under Post-move.
- A saved game is unchanged: who came in is still kept with the turn before.

## Non-goals

- The line typed during a turn is unchanged.
