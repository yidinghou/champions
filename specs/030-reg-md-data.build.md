# 030 build

## Plan

Point the fetchers at M-D and rerun them, rewrite the Pikalytics parser for its new pages, then the balance changes
in Python and Rust.

## Choices

- `new_in_md` replaces `new_in_mc`; nothing read the old tag but `check-roster`.
- Flash Fire's boost is a volatile named `flashfire`.
- Water Compaction and Special Order came forward from 032: the gate requires every Mega to be playable.
- A scrape treats a repeated server error as a miss, and `sources icons NAME...` adds to `index.json` instead of
  replacing it.
- Item icons are PokeAPI's item sprites.
- A sampled opposing set leaves off an item the engine doesn't model, as it already drops such moves. Before, it
  raised, and M-D's usage data names such items.

## Tasks

1. One commit: the data, usage and sprites; the Pikalytics parser; the Champions overrides read whole; the balance
   changes, the two Mega abilities and the Rust Encore fix; the case and docs. The refreshed data fails the gate
   without the code beside it, so it isn't split.

## Measures

- 254 species, 411 forms, 520 moves, 177 items, 228 abilities. `check-roster`: no mismatch.
- Showdown commit used: `20923d4372` (2026-12-07), the head when fetched. Two other hashes say other things:
  - the data files' `learnsets_source_commit`, `362d3972f0` (2026-12-02), is the last commit that touched
    `data/mods/champions/learnsets.ts`, as `fetch/moves.py` asks GitHub for it;
  - `roster_check.MD_COMMIT`, `273d6e7…` ("Implement Champions v1.3.0 data"), is the commit that added M-D, which
    `check-roster` diffs against its parent.

## Gaps

- MunchStats is still Reg M-C. Switch `PRIMARY` back (`belief/prior.py`) once it shows M-D, if its data is preferred.
- Battle Bond Greninja has no sprite at either source. Pikalytics files its usage under Greninja.
- (Closed by 031.) The 8 new items raised "not modeled" until 031.
- `NEW_IN_MD` (`fetch/champions.py`) and `MD_COMMIT` (`fetch/roster_check.py`) are kept by hand. The next regulation
  means editing both, and switching `PRIMARY` if the preferred source changes.
- `sources/README.md` still ranks MunchStats first and quotes its comparison numbers from Reg M-C. The comparison
  (`comparison.md`) wasn't regenerated for M-D.
