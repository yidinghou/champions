# 035 A closed sheet's start screen searches my best bring against their six

Depends on 017 (the preview search), 027 (the closed-sheet path) and 033 (the picker). The owner, 2026-12-09: "I want to
add a MCTS engine that gives me the best leads into a team once I finalize, maybe a button on the front page". Asked
three things, they chose:
- their six play their likeliest sets, the stand-ins the game starts with, over drawing sets each iteration;
- 30 seconds, as the engine's own bring gets;
- the results shown, and a click on one of mine uses it.

## What

- **A "Best leads" button on the closed-sheet start screen,** in the start bar beside Start. It is enabled once four to
  six of theirs are in, and runs the preview search (017) for 30 seconds:
  - my six from the team file, against their six as stand-ins: each one's likeliest set, as Start would make it (027);
  - my 180 brings against their 180, each pairing played out from its opening.
- **While it searches,** the button reads "Searching… 23 s" and the rest of the screen still works. Start stays
  enabled; starting stops the search, and nothing is used.
- **The results, under the start bar:**
  - **My top 5 brings,** each its two leads, then the two in the back in the order they come in, its share of the
    search, and its value from -1 to +1 (mine winning is +1);
  - **Their likeliest leads:** the top 3 lead pairs, each with its share, summed over the brings that lead with it.
- **A click on one of my brings uses it:** it is outlined, and once the game starts the leads panel has my two leads
  picked. A second click takes it back. Their leads are still mine to say, as in 024.
- **Changing their six** (adding, removing or replacing one) drops the results and stops a search, so what is shown
  always matches the six in the slots.

## Why

- At team preview I have 90 seconds to choose my four and leads against six I may never have faced. The engine already
  learns its own bring this way (017); the same search can answer for my side.
- The stand-ins are what the game itself plays, so the leads it suggests are judged against the same sets the turn
  search will see once it starts.

## Default

- **Their sets in the search: the likeliest set each.** The owner, 2026-12-09, over drawing sets each iteration, which
  the preview search doesn't do yet.
- **30 seconds,** as the engine's bring (017).

Both get a row in the README's Defaults.

## Case

`play-closed-leads`: `python3 -m champions play --case play-closed-leads --closed-sheet`. My team is
`teams/regmd/08-scraftita.json`; their six are filled in by the case, and its preview search is fixed in iterations so
the look-for lines hold. Watch:
- "Best leads" enabled with their six in, and disabled after ✕ leaves three;
- after the search, five brings of mine with shares and values, and three lead pairs of theirs;
- a click on my top bring, then Start: the leads panel has those two picked on my side;
- adding one of theirs back drops the results.

## Contracts

- **`POST /api/play/lead-search`** {`species`: their four to six names} starts the search on my team file's six
  against those six's stand-ins, or keeps the one already running on the same six. It replies at once:
  - `left`: seconds left, or 0 once done;
  - once done, `result`: {`iterations`, `seconds`, `mine`: the top 5 as [{`bring`, `p`, `value`}], `theirs`: the top 3
    lead pairs as [{`leads`, `p`}]}. A `bring` is four indexes into my six, leads first; `leads` are two indexes into
    their six, in slot order.
  The page asks again each second until `result` comes.
- **`POST /api/play/lead-search`** {`stop`: true} stops it.
- **The search is 017's,** with my side in the seat the engine takes there. Nothing new in Rust.
- **A case** fixes its count with `lead_iterations`.

## Non-goals

- Drawing their sets each iteration (029's way) in the preview search.
- A lead search outside the closed-sheet path: vs MCTS hides the engine's bring on purpose (017), and a watched game
  has the sheets open.
- Using a suggestion to bring only four: a closed-sheet game is a real game, and the two in the back still come in
  only when logged.
