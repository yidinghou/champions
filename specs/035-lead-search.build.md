# 035 A closed sheet's start screen searches my best bring against their six: build file

**Since 076** it judges by short turn searches and shows its results while it goes on: see 035 and DECISIONS 076. What follows is
the first build.

## Plan

- **`explore/closed.py`:**
  - `ClosedMixin.lead_search` starts 017's `PreviewSearch` with my team file's six as side 0, against the stand-ins a
    `ClosedSheet` of the named six makes (`specs()`), for `LEAD_SECONDS` (30) or the case's `lead_iterations`. It
    keeps one search, keyed by the names; other names stop it and start another. It replies at once: `left`, or `result`
    once the process has ended.
  - `lead_result` turns a `PreviewResult` into the page's shape: my top `LEAD_MINE` (5) rows by share, with `value` the
    row's mean playout value (side 0's, so mine); their lead pairs summed over the brings that lead with them, top
    `LEAD_THEIRS` (3).
  - `_lead_stop` kills it. `_closed_start` calls it, so Start stops the search.
- **`explore/play.py`:** `post` routes `lead-search`.
- **`static/new.js`:**
  - `leadBox()` draws the button and the results in `#leadbox`, under the start bar in my column. `paintLead()`
    repaints only that box, so the picker keeps focus.
  - `leadSearch()` asks once a second until `result`; a `G.lead` replaced or dropped ends its loop.
  - `closedScreen` drops `G.lead` (and stops a running search) when their six no longer match its key.
  - `begin` puts the chosen bring's two leads in `G.leads[0]`: the leads panel asks for theirs first, then shows mine
    picked.
- **`static/new.css`:** `.lbar`, `.lres`, `.lrow` (outlined with `--me` when used), `.ltheirs`.
- **`cases/play-closed-leads.json`:** Scraftita (`teams/regmd/08-scraftita.json`) against lorcylovesyou's six
  (`teams/regmd/05`), filled in, `lead_iterations` 100,000.
- **`tests/test_closed.py`:** `LeadSearchTest`, 4 tests.

## Choices

- **No new Rust.** The search is 017's as is; only the seat changes: my team is side 0, so a row's value is mine.
- **The share orders my brings,** as 017 plays the engine's by share; the value is shown beside it.
- **Their leads as unordered pairs,** in slot order: which of their two stands left or right isn't something I choose
  against.

## Measures

- 3,000 iterations: 0.1 s. 100,000 (the case): 4.6 s. 30 s is several hundred thousand games.
- The case, twice: the same five brings and three pairs.
- `tests/test_closed.py`: 29 tests (25 before), 3.0 s.

## Gaps

- **Their stand-ins hold no item until one is seen** (027), except a Mega Stone at 10% or more. So the lead search
  plays them without the Life Orb, Choice Scarf or Assault Vest they likely carry, and my values come out high: about
  +0.6 for every top bring in the case. Holding each one's likeliest item in the lead search only would fix it; that is
  the owner's call, since the spec says "as Start would make it".
- **Layout, hover and focus** (the box under the start bar in the 30% column, whether the start screen still fits one
  window with the results showing) are for the owner to walk; the server walk can't see them.
