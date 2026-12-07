# 024 build

## Plan

Point the fetchers at M-D and rerun them, rewrite the Pikalytics parser for its new pages, then the balance changes
in Python and Rust.

## Choices

- `new_in_md` replaces `new_in_mc`; nothing read the old tag but `check-roster`.
- Flash Fire's boost is a volatile named `flashfire`. The page shows no volatiles, so there's no badge for it.
- Water Compaction and Special Order came forward from 026: the gate requires every Mega to be playable.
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
- Showdown commit used: `20923d4372` (2026-12-07).

## Gaps

- MunchStats is still Reg M-C. Switch `PRIMARY` back (`belief/prior.py`) once it shows M-D, if its data is preferred.
- Battle Bond Greninja has no sprite at either source. Pikalytics files its usage under Greninja.
- The 8 new items raise "not modeled" until 025.
