# Specs

Each spec says **what** the work delivers and **why**, and how a person can watch it work. It does not say how to
build it. For each spec `NNN-name.md`, the builder writes a companion `NNN-name.build.md` beside it, holding the plan,
the tasks, the measures and any gaps, then builds; `docs/FOLLOW_ME.md` is the
loop. Every spec obeys [constitution.md](constitution.md).

Specs contain no code. Contracts are described as data shapes and roles: which fields a request carries, what a
command-line flag does, what a file holds. Function and module names are the builder's choice, except where a spec
names a command, flag, endpoint, file or field, because other specs or the user depend on it.

"Today", "the original build" and "the audit" refer to the branch these specs were written from
(`explore/rust-engine` at `39bf69c`), never to your clone. A problem described as "today" is one the spec asks you
not to repeat.

## Order

The explorer comes first, so every later spec has a place to be watched.

| Spec | Title | Depends on |
|---|---|---|
| [001](001-tidy-base.md) | Tidy the base | — |
| [002](002-explorer-core.md) | Explorer core: study a position by hand | 001 |
| [003](003-how-we-got-here.md) | How we got here: Field animation, Path, weather and terrain | 002 |
| [004](004-set-editor.md) | Set editor and usage-drawn sets | 002 |
| [005](005-blocked-moves.md) | The solver knows which moves are blocked | 002 |
| [006](006-charge-moves.md) | Charge moves | 002, 003 |
| [007](007-fake-out-rule.md) | No Fake Out that can only fail | 002 |
| [008](008-rust-engine.md) | Rust engine, matching Python draw for draw | 006, 007 |
| [009](009-rust-search.md) | Rust search behind the explorer's Analyze | 008 |
| [010](010-tournaments-saved-games.md) | Tournaments and saved games in the explorer | 009 |
| [011](011-play-vs-engine.md) | Play against the engine | 003, 004, 009 |
| [012](012-common-sets.md) | Flare Blitz, Rough Skin and the common moves the engine already knows | 004, 008 |
| [013](013-choose-replacement.md) | I choose who comes in after a faint; the turn panel over the field | 011 |
| [014](014-knock-off-trick-unburden.md) | Knock Off, Trick, Unburden and the rest of the owner's sand team | 008, 012 |
| [015](015-hint-while-choosing.md) | A hint while I choose: MCTS's best play for me, and its score on each of my moves | 011, 013 |

## Template

Every spec has these sections, in this order. Leave a section out only by writing "None".

1. **Why.** The problem, with the evidence and numbers that show it.
2. **Behaviour.** What a person can do or see when it's done, as short user stories ("Studying a position, I can …").
3. **Acceptance.**
   - **Cases:** one or more seeded cases. For each, give its name, title, the teams as a table (species, ability,
     item, moves), the seed and any pre-played turns, and the numbered look-for lines with exact text and damage
     ranges. The builder writes them to `cases/NAME.json` and walks them before hand-off.
   - **Automated:** checks the gate runs, such as a parity run with 0 mismatches or a fuzz with its invariants.
4. **Contracts.** Anything another spec or the user depends on: commands and flags, endpoints with their request and
   reply fields, file formats, and shared engine decisions (named by role).
5. **Constraints.** Rules from the constitution and the audit that bind this spec in particular.
6. **Non-goals.** What this spec deliberately leaves out.
7. **Measures.** Numbers to record, each with the value the original build measured ("expect about").
8. **Open questions.** Choices left to the builder or to the user, each with a default.
