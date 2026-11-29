# 001 Tidy the base

The first spec. It starts from `origin/feature/mcts` at `875daf5` and changes no behaviour. Every later spec builds on
the tree it leaves.

## Why

The base carries three kinds of clutter. A builder who doesn't know the history can't tell which copy of a doc is
current, which script still matters, or which catalogue note is still true.

- **Two copies of the docs.** `docs/recovery/` holds nine files saved from another computer:
  - its own `README.md`;
  - `DECISIONS.md` and `ENGINE.md`;
  - the issue drafts for the damage estimate, charge moves and the root filter;
  - the shortlist spike;
  - the charge-moves decision form;
  - `explorer_template.html`.

  They are copies of the working papers this rebuild produces. The recovered `DECISIONS.md` is the final one exactly:
  030 plus decision 031, charge moves. The recovered `ENGINE.md` differs from the final one by two lines (the old
  `sim view` page and the viewer folder's description). The other papers match their final copies. The template is
  a design snapshot of the explorer's page, with its data removed. Keeping both copies breaks "one copy" in spirit,
  and `docs/ISSUE_DRAFT_damage_estimate.md` already exists in an older shorthand version next to its recovered
  rewrite.
- **Finished experiments in `scripts/`.** Twelve files measured the old depth-limited search solver while it was being
  tuned (2026-11-15 and 16):
  - `solver_spike.py`, `solver_bench.py`;
  - `solver_demo.py`, `solver_demo.html`, `solver_demo_template.html`;
  - `solver_demo_doubles.py`, `solver_demo_doubles.html`, `solver_demo_doubles_template.html`;
  - `budget_audit.py`, `budget_sweep.py`, `eval_audit.py`, `variant_audit.py`.

  No doc or test runs them, and the demos' generated pages are about 2.6 MB. `scripts/replay_demo.py` and
  `scripts/replay_demo_template.html` build an auto-played MCTS-vs-greedy replay page. The explorer (spec 002)
  replaces it, and nothing imports it. Two comments in solver code cite the deleted audits.
- **Stale notes.**
  - `docs/ENGINE.md` gives the pipeline order as can_move, targets, Protect, terrain, immunity, accuracy, then the
    hits. The engine also runs screens, Magic Bounce, absorb and Substitute stages, in this order: can_move, targets,
    Protect, terrain, screens, bounce, absorb, immunity, accuracy, Substitute, then per hit damage and on-hit
    effects, then after-all-hits.
  - In the original build the command table ended with the explore command listed twice. The older line also
    misdescribed it as "step through a replay". The rebuilt table must list each command once.
  - In `data/mechanics.json`, the weather mechanic's open note lists Mega Sol and Solar Power as "not modeled yet".
    The engine models both: a Mega Sol user's moves see sun, and Solar Power is in the damage calc and the weather
    residuals.
  - The Mega Evolution mechanic's open note says Megas with Mega Sol and 16 other abilities are "rejected at start".
    In fact a test asserts that every Mega form's ability is modelled.

**Not clutter: the old 2-turn search** (`solver/search.py`). The live page's Solve and `champions recommend` call it.
MCTS and the rollouts import its result type and its worker pool. It stays. Retiring it is a roadmap item, not this
spec.

## Behaviour

- Reading `docs/`, I find one copy of each document and no `recovery/` folder. The living docs (`DECISIONS.md`,
  `ENGINE.md`) describe only what the code does today.
- Listing `scripts/`, I see four tools, each still used: `gate.sh`, `compare_solvers.py`, `position_audit.py` and
  `compare_sources.py`.
- Reading `ENGINE.md`, the pipeline order is the engine's, and each command in the table appears once.
- Running `python3 -m champions catalogue status`, nothing the engine models is listed as missing.
- Running `python3 -m champions`, I get the same list of tools as before.

## Acceptance

**Cases.** None. This spec changes no behaviour and no page, so there is nothing to watch in the explorer (which
doesn't exist yet). That is honest: its acceptance is the checks below.

**Automated.**
1. `scripts/gate.sh` passes with the same number of tests as the base. Expect about 463 on Python 3.12.
2. `python3 -m champions` lists the same eight tools as the base: sources, catalogue, sim, live, belief, recommend,
   check-roster and fetch.
3. `python3 -m champions catalogue status` exits 0 with the same coverage totals as the base. Expect about 861 stubs,
   612 running.
4. `scripts/compare_solvers.py --help` still runs (it imports its positions from `position_audit.py`).
5. Tracked files under `scripts/` are exactly the four kept ones, and `docs/recovery/` has no tracked files.
6. Searching `src`, `tests` and `docs` for the twelve deleted names and `replay_demo` finds nothing.
7. `.gitignore` ignores `.tmp/` and `runs/`.

## Contracts

- **`scripts/` keeps four files:**
  - `gate.sh`: the gate;
  - `compare_solvers.py`: head-to-head matches, whose runs decision 030 cites;
  - `position_audit.py`: `compare_solvers.py` imports its random positions, and the spike in spec 005 uses them;
  - `compare_sources.py`: rebuilds `sources/comparison.md`.
- **Where the recovered files go.**

  | Recovered file | Lands as |
  |---|---|
  | `ISSUE_DRAFT_damage_estimate.md` | replaces `docs/ISSUE_DRAFT_damage_estimate.md` (the plain-language rewrite) |
  | `ISSUE_DRAFT_root_filter_switches.md`, `ISSUE_DRAFT_charge_moves.md`, `SPIKE_mcts_no_shortlist.md`, `charge-moves-decisions.html` | the same names in `docs/` |
  | `explorer_template.html` | `docs/explorer-snapshot.html`, a design reference for spec 002 (static, no data, not served) |
  | `DECISIONS.md`, `ENGINE.md` | not copied. `docs/DECISIONS.md` and `docs/ENGINE.md` stay the base versions. Their newer sections arrive with the specs that build them: decision 031 and the charge-moves paragraph with 006, the explore command and "seed a case" step with 002. The recovered text stays in git history (commit `efd3695`) for reference. |
  | `README.md` | deleted. It only explained the folder. |

- **Status lines.** Each moved working paper's status line names the spec that rebuilds its work:
  - the damage-estimate draft and the spike: spec 005;
  - the charge-moves draft and form: spec 006;
  - the root-filter draft: not started, a roadmap item.

  Its measured numbers stay as the original build's record.
- **Decision numbers.** 031 stays reserved for charge moves (spec 006), because the recovered papers already cite it.
  Any spec that lands earlier and adds a decision takes the next free number after 031.

## Constraints

- **Living docs describe today's code (§10).** A living doc never describes code that isn't in the tree yet. That is
  why the recovered `DECISIONS.md` and `ENGINE.md` sections wait for their specs.
- **Generated files stay out of git (§9).** `.tmp/` holds scratch scripts and `runs/` holds tournament output. Both
  are ignored, and nothing under them is tracked.
- **No behaviour change.** No engine, solver or page file changes, except:
  - the two comments that cite deleted audits. The position-scoring docstring drops its pointer to the eval audit.
    The comment above the 2-turn search's live setting names the commit that holds the sweep ("Solver: static
    evaluation, parallel root, outcome collapse, solve_budget") and keeps only `scripts/position_audit.py`;
  - the catalogue notes;
  - `ENGINE.md`.
- **The old search stays.** `solver/search.py` and everything that imports it are untouched.

## Non-goals

- Retiring `solver/search.py`, the live page's Solve or `champions recommend`.
- The explorer, its cases and its command (spec 002), and dropping the old `sim view` page (002 or 003 decide).
- Rewriting the working papers. They move as they are, apart from their status lines.
- Filing the papers' follow-ups as GitHub issues. That happens when each paper's spec lands (§10).

## Measures

| Measure | Expect about |
|---|---|
| Tests in the gate, before and after | 463 and 463 |
| Catalogue totals, before and after | 861 stubs, 612 running, both times |
| Files deleted from `scripts/` | 14 (the 12 audit and demo files, plus the replay demo and its template) |
| Size removed from `scripts/` | about 710 lines of Python in 9 scripts, and about 2.7 MB of HTML (2.6 MB of it the two generated demo pages) |

## Open questions

- **Keep the explorer snapshot?** Default: keep it as `docs/explorer-snapshot.html` until spec 002 lands, then
  delete it if 002's page replaces it as the reference.
- **Fold decision 031 into `DECISIONS.md` now, ahead of its code?** Default: no. It arrives with spec 006 (see
  Constraints).
