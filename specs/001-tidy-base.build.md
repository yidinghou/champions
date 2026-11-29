# 001 Tidy the base: build file

## Plan

**Approach.** File moves, deletions and doc edits. No engine, solver or page behaviour changes. Each stale-note claim
was checked against the code before editing: the pipeline order against `pipeline.STAGES`, Mega Sol and Solar Power
against `arena.py` and `calc/abilities.py`, and the Mega claim against
`tests/test_mega.py::test_report_which_mega_forms_the_engine_can_play`.

**Touched.**
- `docs/`: the recovered papers move up one level, `docs/recovery/` goes, `ENGINE.md` is corrected.
- `scripts/`: 14 files deleted.
- `solver/evaluate.py` and `solver/search.py`: one comment each.
- `data/mechanics.json`: two open notes.
- `.gitignore`: adds `.tmp/` and `runs/`.

**Contracts and constraints.** The recovered files land as the spec's table says. `DECISIONS.md` is untouched, and
the recovered `DECISIONS.md` and `ENGINE.md` stay in history at `efd3695`. `solver/search.py` changes only in its
comment.

**Risks.** A doc or test could still name a deleted file. Acceptance check 6 searches for that.

**Baseline.** 463 tests pass; the catalogue has 861 stubs and 612 running; `python3 -m champions` lists eight tools.

## Choices

- **Explorer snapshot:** kept as `docs/explorer-snapshot.html` (the spec's default).
- **Decision 031:** not added now (the spec's default).
- **More stale notes in `ENGINE.md`:** its Deferred list names Stalwart, Defiant, Competitive, Contrary and the U-turn
  pivot, all of which the engine models. The spec doesn't list these, but its Behaviour says the living docs describe
  only what the code does today, so they are removed from that list. For the same reason "Aurora Veil in snow" and
  "Auroras" leave the weather note's unmodelled list (`engine/screens.py` models Aurora Veil).
- **Status lines for the HTML form:** it had none, so one is added under its title.

## Tasks

1. **Docs: one copy of each working paper.** Move the recovered files, set status lines, delete `docs/recovery/`.
   Toward checks 5 and 6.
2. **Scripts: drop the finished experiments.** Delete the 14 files, fix the two comments, ignore `.tmp/` and `runs/`.
   Toward checks 1, 4, 5, 6 and 7.
3. **Docs: correct the stale notes.** `ENGINE.md` and `data/mechanics.json`. Toward checks 1 to 3.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Tests in the gate, before and after | 463 and 463 | 463 and 463 (Python 3.14.5) |
| Catalogue totals, before and after | 861 stubs, 612 running | the same, both times |
| Files deleted from `scripts/` | 14 | 14 |
| Size removed from `scripts/` | about 710 lines of Python in 9 scripts; about 2.7 MB of HTML, 2.6 MB of it generated | 710 lines in 9 scripts; 2.84 million bytes of HTML (2.7 MiB), 2.78 million of it in the two generated pages (2.65 MiB) |

**Acceptance.** Checks 1 to 7 pass. `compare_solvers.py --help` runs, `catalogue status` exits 0, and
`python3 -m champions` lists the same eight tools (`cli.py` is unchanged). The only remaining mention of
`docs/recovery` is the commit-coverage table in `docs/FOLLOW_ME.md`, which describes history.

## Gaps

None so far.
