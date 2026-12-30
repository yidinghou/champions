# 042 build

## Plan

Python first: `engine/forms.py` (Disguise, Stance Change, Illusion, the picture to draw), then Ally Switch, Upper Hand,
Psych Up, Limber and the spread cut in the pipeline. Rust beside it (`forms.rs`), with parity rule sets. Then the solver's
estimate, the boards, the closed sheet (typed Megas, "chomp illusion"), the catalogue entry, tests, two cases and the walk.

## Choices

- **The species never changes; `Mon.form` does** (decision 062). The page draws `look` and says `form`.
- **Ally Switch keeps each choice on the slot it was made from** and works out where that Pokémon stands now.
- **The spread cut moved to `targets.resolve`.** Old tests that expected full damage beside a protected target were
  changed: the rule they pinned was wrong. Catalogue case `spread-with-protect` is now confirmed.
- **"chomp illusion" replays the stay as Zoroark's.** A move it can't learn, or an open line it can't have used, refuses
  it in words and changes nothing.
- **In a watched game the plate doesn't say whom Zoroark copies:** the walk showed "looks like Farigiraf" for a Pokémon
  I had typed as Garchomp, which was the engine's guess at their back two.
- **Learnsets:** Showdown keys the female forms `indeedeef` and `meowsticf`; the fetch looked for longer names and fell
  back to the male's list. Only those entries were refreshed, from the same pinned commit.

## Tasks

1. One commit: both engines, the rule sets, solver and pages, the learnset fix, the catalogue entry `forms-and-places`,
   `tests/test_mechanics_042.py`, `tests/test_mechanics_042_page.py`, the cases `play-mechanics-1` and `-2`, decision
   062, `docs/ENGINE.md`, this spec and build file.

## Measures

- Gate: Rust parity 1,400 games, restore parity 154 games and MCTS parity 20 positions, 0 mismatches each; all 915
  tests pass.
- Catalogue: `forms-and-places`, 14 runs, all passing.
- Walked in the browser at 1440x900 on Dusk: both cases against the engine, and a closed-sheet turn with a typed Mega,
  "chomp illusion", its refusal and taking the refused line back. No page errors.

## Gaps

- Rules were read from Showdown's source, not checked against Champions itself.
- A Pokémon that gains Limber while paralysed stays paralysed (Showdown cures it).
- Against the engine my own page names their Zoroark, and the engine doesn't play around the bluff.
- "chomp illusion" can't be taken back with Esc.
- Trace facing two foes still isn't asked about on a closed sheet (left from M2).
