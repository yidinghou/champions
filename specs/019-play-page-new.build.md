# 019 The play page at /new: build file

## Plan

A new page (`static/new.html`, `new.js`, `new.css`) that draws `GET /api/play` and sends the posts. It reuses the engine-fed
modules the old page had for the field and its turn player (`field.js`, `pose.js`, `player.js`, `weather.js`, `steplist.js`)
and the cards (`board.js`); everything else of the explorer, the old play page, the live tracker and their tests is deleted
(`champions explore`, `champions live`, `/api/analyze|step|edit|play/check|play/save`). The server computes what the page
shows: `eff` and `unusable` per slot (`decisions.type_multiplier`, `volatiles.refusal`), a `guard` on a Protect-like step.

## Choices

- The window I choose in sits under the field, not over its bottom right: it covers none of the Pokémon either way, and it
  does not move when the field animates.
- The two benches stay where the field draws them, not in a column at the field's left.
- Ratings keep to the browser's storage and to `.tmp/ui-feedback.md` through `/api/feedback`.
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
