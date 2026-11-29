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

## Tasks

1. **Explorer: the catalog.** Toward the catalog and Random-team-pool checks.
2. **Explorer: `/api/edit`,** with preview and the turn-0 opening. Toward the edit, refusal, server and preview checks.
3. **Page: the editor, the draft and the dice.** Toward case lines 10-12.
4. **Docs and cases:** the tour's lines 10-12, `ENGINE.md`, measures, and delete the design snapshot.

## Gaps

None so far.
