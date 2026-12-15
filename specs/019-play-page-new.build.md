# 019 The play page at /new: build file

## Plan

A new page (`static/new.html`, `new.js`, `new.css`) that draws `GET /api/play` and sends the posts. It reuses the engine-fed
modules the old page had for the field and its turn player (`field.js`, `pose.js`, `player.js`, `weather.js`, `steplist.js`)
and the cards (`board.js`); everything else of the explorer, the old play page, the live tracker and their tests is deleted
(`champions explore`, `champions live`, `/api/analyze|step|edit|play/check|play/save`). The server computes what the page
shows: `eff` and `unusable` per slot (`decisions.type_multiplier`, `volatiles.refusal`), a `guard` on a Protect-like step.

Styles: every rule is in `static/new.css`. Screenshots to take: `specs/img/019-battle.png` and `019-feedback.png`
([docs/FOLLOW_ME_016.md](../docs/FOLLOW_ME_016.md), Screenshots).

![The play page in a turn: the top bar, the evaluation bar, the field with both strips of six, the step list, and the choose window under the field](img/019-battle.png)

## Choices

- The window I choose in sits under the field, not over its bottom right: it covers none of the Pokémon either way, and it
  does not move when the field animates.
- The two benches stay where the field draws them, not in a column at the field's left.
- Ratings are points kept by the server, in `.tmp/ui-feedback.json` and `.tmp/ui-feedback.md`. (Later, 7906cc0: they
  were one point per part, kept in the browser, and each save sent the tab's whole list, so a second point on a part
  replaced the first and two tabs erased each other's. Now each point is added on the server, which replies with all of
  them; the turn log is a part of its own; an older file of one point per part still loads. `tests/test_feedback.py`.)
- (Later, 95aca37.) The page names the players "Me" and "Opp", from `page_data`, whatever the team files call them:
  the owner reads the page as their own game. Look-for lines that quoted the file names were changed to match.
- A case can pre-play turns (`preplay`), for the one `bring` it names.

## Tasks

1. The server's menu (`eff`, `unusable`), the `guard`, the feedback endpoints, the redirects.
2. The page: the team screen, the top bar with the arc and the thinking line, the field with the evaluation bar, the window,
   the side column (hint, last turn, Matrix, log), keys and ratings.
3. Delete the explorer, the old page and the live tracker with their tests.
4. Cases `play-moves` and `play-resume`, and the older cases' lines for this page.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Test suite after the explorer and live tracker go | about a third less time | 649 tests in 48 s (708 in 149 s before) |
| Lines removed | about 7,600 | see `git diff --stat` |

## Gaps

1. The look-for lines were walked on the page for `play-hint`, `play-moves` and `play-preview`; `pivot-rain`, `play-tour`,
   `play-back-order` and `play-resume` through the server's calls, and the animation, layout and the ratings widget want the
   owner's eyes.
2. `play-moves`' turn-3 labels were read from the page; the keys after it (Tab, F, S, M) were pressed on `play-hint`.
3. **Cases written for the first layout are stale.** After this build, the owner's feedback rounds (c9f1e03 to 60604ff)
   removed the Hint button, its H key and the hint card. The Matrix panel below the field shows the same table, live.
   They also removed the side column's last-turn and battle-log cards, in favour of the step list under the field.
   `POST /api/play/hint` still answers, and `new.js` still has its code, but nothing on the page calls it. Look-for
   lines that press Hint or read "the side column" no longer hold, and need walking again on today's page:
   - `play-hint` (1–3, 5, 6);
   - `play-resume` (2);
   - `pivot-rain` (2, 4);
   - `pivot-every-attack` (3, 5);
   - `play-hidden-aim` (2);
   - `play-tour` (9, the battle log).
