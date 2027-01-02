# 052 Log anything I saw, save their teams, and learn from the log

Depends on 027, 040 and 044. The owner, 2027-01-01: "when the engine doesn't have the move or thing, I should be able to log
'failed' and then update conditions and HP and such. In addition I think it should be easier to log items: any Pokémon can hold
any item technically."

## What

- **A move the engine doesn't have logs under its own name,** tagged *not modeled*. In the engine it does nothing; what I type after it
  is what happened: `toxtricity uproar blaziken 40 par`. `something` stands for a move I can't name.
  (Since 053 the engine has every move, so the tag is left for `something` and for a move outside a set I know.)
- **`failed` works after any move,** with no target needed.
- **After a move, or at the end of the turn, I can also say** an item and the field: `rain`, `sun`, `sand`, `snow`, the four terrains,
  `trick room`, `tailwind`, the screens, `safeguard` and the hazards. `gone` or `over` after one ends it. A side's own effect goes to
  the mover's side, a hazard to the other one; `my` or `opp` before it says otherwise.
- **Any item can be typed for any Pokémon:** before a move, after it, or at the end of the turn. Its likely items come first; another
  takes three letters of its name. `item gone` and `item leftovers` say what it holds now.
  - An item the engine can't play is noted on the sheet only.
- **A word it can't read doesn't stop a line that is otherwise whole.** It logs, and a warning names the word until the next line.
- **A turn that closed itself opens again when I type,** so an item at its end can still be logged.
- **⌫ takes back the last term, with all its words:** `drag dragon darts` becomes `drag`. ⇧⌫ takes one letter. On an empty box it still
  opens the last line again. (The owner, 2027-01-01: "delete should delete the last term we wrote".) This replaces 040's ⌫, which took a
  letter and opened a chip as it was typed. An effect typed in full shows its chip at once.
- **Their six are kept** when a closed-sheet game starts, with each move, item and ability they show, and how the game ended. They are
  under *Teams I entered* in the closed sheet's Load a team… menu. A case keeps none.
- **The key log also holds** every refused line with its reason, the words skipped, the moves not modeled, and the seconds a line took.

## Why

- A real game doesn't wait for the engine to have the move, and a turn logged wrong makes every later turn wrong.

## Case

`play-log-anything` (`python3 -m champions play --case play-log-anything --closed-sheet`, and `--walk` to watch it).

## Contracts

- **A recorded turn's `fixes`** may hold, per action, `move` `{id, failed}` (the engine played it as nothing; `id` null: unnamed) and
  `field` `{weather, terrain, room, sides}`. A Pokémon's `item` may be an item's id, as well as false; `flinched` is new.
- **`teams/regmd/entered/<the six species, sorted>.json`:** `{name, regulation, partial: true, team, games}`, committed to git. The same
  six add a game to their file. They aren't team files: `teams/meta` and vs Engine don't read them.
- **`scripts/clicks.py --all`** reads every key log and ranks what went wrong.

## Non-goals

- MCTS doesn't know a move the engine doesn't have: it never expects one.
- The engine isn't taught any new move here.
