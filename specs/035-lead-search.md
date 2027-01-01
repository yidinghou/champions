# 035 A closed sheet's start screen searches my best bring against their six

Depends on 017 (the preview search), 027 (the closed-sheet path) and 033 (the picker). The owner, 2026-12-09: "I want to
add a MCTS engine that gives me the best leads into a team once I finalize, maybe a button on the front page". Asked
three things, they chose:
- their six play their likeliest sets, the stand-ins the game starts with, over drawing sets each iteration;
- 30 seconds, as the engine's own bring gets;
- the results shown, and a click on one of mine uses it.

## What

- **A "★ Best four" button on the closed-sheet start screen.** It is enabled once four to six of theirs are in, and searches my six
  from the team file against their six as stand-ins: each one's likeliest set, as Start would make it (027).
- **It starts by itself once all six of theirs are in** (079): the sixth is picked, a saved team is loaded, or the page opens with six.
  The button is for four or five of theirs, and for after a new game with the same six.
- **It judges pairings by short turn searches** (076), not quick games. My 180 brings against their 180 are too many, so quick games
  choose 10 a side; then every other bring is tried against the other side's likeliest three, and those that do better join.
  It goes round again, searching the likeliest pairings for longer.
- **A bar fills for 15 seconds,** with how many short searches are done. Start and the rest of the screen still work.
- **From 15 seconds the results show, and go on improving** for up to 90 s, the length of team preview. On a busy computer they wait until
  every bring has been tried once.
- **Starting the game stops it,** and a bring I chose is used.
- **The results:**
  - **My top 5 brings,** each its two leads, then the two in the back in the order they come in, its share of the
    mix, and my result with it against their mix, from -1 to +1 (mine winning is +1);
  - **Their likeliest leads:** the top 3 lead pairs, each with its share, summed over the brings that lead with it.
- **The bring I chose stays chosen** as the list moves on, and stays listed once it is out of the top 5.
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
- **Shown from 15 seconds, then improving up to 90.** The owner, 2027-01-01: "15 s minimum and keep going if we have more time".

Both get a row in the README's Defaults.

## Case

`play-closed-leads`: `python3 -m champions play --case play-closed-leads --closed-sheet`. My team is
`teams/regmd/08-scraftita.json`; their six are filled in by the case. It runs as in a real game, so its numbers depend on how
far it got. Watch:
- the search starting by itself with their six in; "★ Best four" disabled after ✕ leaves three;
- the bar, then from 15 s five brings of mine with shares and values, and three lead pairs of theirs, changing as it goes on;
- a click on my top bring, then Start: the leads panel has those two picked on my side;
- changing one of theirs drops the results, and the sixth going in starts a new search.

## Contracts

- **`POST /api/play/lead-search`** {`species`: their four to six names} starts the search on my team file's six
  against those six's stand-ins, or keeps the one already running on the same sixes. It replies at once:
  - `done`, 0 to 1, 1 once it has ended; `part`, 0 to 1, how near it is to showing; `searches`, the short searches done;
  - once it shows, `result` as it stands: {`iterations`, `seconds`, `mine`: the top 5 as [{`bring`, `p`, `value`}], `theirs`: the top 3
    lead pairs as [{`leads`, `p`}]}. A `bring` is four indexes into my six, leads first; `leads` are two indexes into
    their six, in slot order.
  The page asks again until `done` is 1.
- **`POST /api/play/lead-search`** {`stop`: true} stops it.
- **The search is 017's,** with my side in the seat the engine takes there, and its `judge` is "grow" (076). The same seed and count of searches give
  the same answer.
- **A case** may fix its count of short searches with `lead_iterations`; its results then show only at the end.

## Non-goals

- Drawing their sets each iteration (029's way) in the preview search.
- A lead search outside the closed-sheet path: vs MCTS hides the engine's bring on purpose (017), and a watched game
  has the sheets open.
- Using a suggestion to bring only four: a closed-sheet game is a real game, and the two in the back still come in
  only when logged.
