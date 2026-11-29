# 004 Set editor: build file

## Plan

**Approach.** The server owns every edit rule: one `/api/edit` that either makes the new state or previews the draft.
The page keeps a draft of sets, draws its draft only from the preview, and draws random values from a catalog built
once per process. The editor's design and most of its page code come from the design snapshot, which is deleted when
this lands.

| Module | Responsibility |
|---|---|
| `explore/catalog.py` | what can be picked and how common it is, from the engine's tables and the usage priors |
| `explore/edit.py` | the edit rules: start over at turn 0, rebuild in place later, refusals, preview |
| `explore/static/usage.js` | drawing by usage (the dice, common sets, the random-team pool) |
| `explore/static/draft.js` | the draft: sets, its preview, the changes listed, the pending bar |
| `explore/static/rows.js`, `editor.js` | the browser's rows, and the editor window |

**Contracts and constraints.** The page reimplements no edit rule: max HP, HP share, kept PP and legality come from
the preview. Only `can` is pickable.

**Risks.** The window is large and can't be unit-tested. It is checked in a browser, and the owner walks the look.

## Choices

- **Preview** is a `preview` flag on `/api/edit` (default); **draws** run on the page (default); the **pool** is 1% of
  tournament teams and 2 playable common moves (default); the editor offers no Mega form's set (default).
- **An edit at turn 0 replays the opening** with the new sets (owner, 2026-11-29). The spec is updated.
- **The learnset rule applies to what an edit brings in.** A move the same species already has is left alone. Cases may
  carry made-up movesets (`weather-terrain` and `sand-and-snow` do), and refusing those would stop any edit to them,
  even of an item.

- **The random-team pool** is sent in the catalog (`pool`), so the rule lives in one place and the pool can be tested.
  The nature table includes the neutral natures (as null) for the editor's list.
- **A species with no icon file** (Indeedee-female) shows a blank sprite.
- **The design snapshot** is deleted: the editor was its last user.

## Tasks

1. **Explorer: the catalog.** Toward the catalog and Random-team-pool checks.
2. **Explorer: `/api/edit`,** with preview and the turn-0 opening. Toward the edit, refusal, server and preview checks.
3. **Page: the editor, the draft and the dice.** Toward case lines 10-12.
4. **Docs and cases:** the tour's lines 10-12, `ENGINE.md`, measures, and delete the design snapshot.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| The catalog | about 683 KB, 0.25 s; 298 species, 260 with usage | 619 KB, under 0.3 s; 298 species, 260 with usage, all from MunchStats |
| Moves / abilities / items the engine simulates | 96 / 95 + "No ability" / 81 of 510 / 216 / 165 | 91 / 95 + "No ability" / 81 of 510 / 216 / 165. The engine's effects table holds 91 moves on this branch |
| Garchomp, Dragonite: playable of learned | 21 of 59; 35 of 83 | 21 of 59; 35 of 83 |
| Random-team pool | 95 species; 30 need the fallback pools; smallest 11 playable moves | 115; 37; 10. The written rule gives 115 on this snapshot; why the original counted 95 isn't known |
| `/api/edit` | about 0.2 ms | 0.17-0.37 ms (preview and real, turns 0 and 1) |
| Random team on the tour's Player 2, 6 draws | Player 1 kept 6 options; State 0′ from -0.89 to +0.96 | from -0.80 to +0.94; 2-3 rows unfolded, 6 with the fold open (opened on one) |

**Walk of the tour's lines 10-12,** in a browser (clicks and keys sent by script, read back from the page, with
screenshots).
- Line 10 as written. Rock Slide reads 43%, not the spec's 42%: it is this build's prior marginal, and the case says 43%.
- Line 11: 25 Common sets filled all 100 move slots, with nothing blocking. Done, the one chip and Discard worked.
- Line 12 with six draws. Also tried: State 0′ plays its opening with the new team; a species swap leads on to the
  first move it can't learn and keeps Done disabled; search, a category filter, the hidden entries, the arrow keys,
  each slot's browser; a draft left and returned to; and the "Drop the changes" question.
- **Check by eye:** the window's look, the dice on their own slots, Esc and Enter from a real keyboard, a Mega Evolved
  card's tooltip and the finished game's bar (both covered by tests on the server only).

## Gaps

None so far.
