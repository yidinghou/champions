# 023 A real game, one move at a time: build file

## Plan

`engine/told.py`: applying a fix, and `Cards`, called by `game.play_turn` after each action and after the residuals on a
recording copy only. `record_turn`, `api.play` and `play_recorded` pass `fixes` through; `explore/real.py` checks them
and builds the masked cards. Page: `static/card.js` draws and edits a card; `new.js` decides which question is next.

## Choices

- "Able to move?" is a draw keyed `able|REF` on the telling dice, so it saves and replays with the other answers.
- Untold, sleep and freeze hold until their last turn; paralysis and confusion let it move.
- What applies is read from the engine's move effects and from what changed; the page keeps no list of its own.
- A fix is applied after the action's own reactions, then reactions run once more (a berry my HP sets off is used on that
  card) and my HP is set again, so the number typed is the number kept.
- A fix is absolute, so it stands when an earlier card or a die changes.
- A fix to HP folds into the move's damage in the turn's step list; the log says "(as seen)".
- (Later, 5f76262.) "Did it happen?" is grouped by the Pokémon each roll is about, a row each with its picture, the
  move's name left out of the label and each roll's chance beside it. A spread move's rolls to hit used to read as
  identical "Hit (heatwave)" lines, and the checklist dropped the names; it now reads "Charizard hit · Grimmsnarl
  missed". The server already sent one roll per target; only the page changed (`card.js`). Styles: `.bgroup` and
  `.dpct` in `static/new.css` (lines 390–395). Screenshot to take: `specs/img/023-per-target-rows.png`
  ([docs/FOLLOW_ME_016.md](../docs/FOLLOW_ME_016.md), Screenshots).

  ![Opp's Garchomp's Rock Slide: "Did it hit" asks Charizard and Grimmsnarl each on its own row, "Hit 95%: yes", with the card's checklist above and the log line beside it](img/023-per-target-rows.png)

## Tasks

1. `told.py`, the hook, the checks, cards and tests.
2. The page: the one-at-a-time flow, the card and its keys.
3. The case, decision 049.

## Measures

None.

## Gaps

1. If a berry took them from under half back over it and the engine never reached half, setting the final HP doesn't use
   the berry: use "Something else", then `i`.
2. 021's "↑ priority" note is still not built; the order is exactly the one I say.
3. Walked in the browser: order, move, the damage and after panes, and Done. The miss pane was checked through the server's calls. Not walked: a send-in, a first
   time out, an aim and a multi-hit move.
