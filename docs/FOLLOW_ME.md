# Follow me: rebuild the work since `feature/mcts` from its specs

> **Changes for this run (the owner's decisions, 2026-11-29).** Where these differ from the text below, they win.
> - **Where:** the work is built in the original checkout, not a fresh clone (replaces rule 1 and the clone steps
>   under Setup). It is still built from the specs, not from earlier session logs. The specs were copied into
>   `specs/`. `teams/meta/` wasn't supplied, so spec 010 writes it from its appendix.
> - **GitHub:** rule 2 holds while building. At the end, after the walk-through and the owner's approval,
>   `feature/mcts` is pushed, #30 and #23–#27 are closed, and leftover items are filed as issues. #29 stays open.

This guide rebuilds, from `origin/feature/mcts`, everything the `explore/rust-engine` branch delivered between
2026-11-24 and 2026-11-29:
- the blocked-move fix, charge moves and the Fake Out rule;
- the MCTS explorer;
- saved games and tournaments;
- a Rust engine and search that match Python draw for draw.

It is **spec-driven**. The `specs/` folder says what each piece does, why, and how a person can watch it work. It
doesn't say how to build it. You write the plan and the tasks yourself, then build. If the specs are good enough,
the rebuild matches. If they aren't, the gaps you hit are the most useful thing this rebuild produces.

What you're given:
- `specs/constitution.md`: the principles every spec obeys;
- `specs/README.md`: the order and the spec template;
- ten specs, `specs/001-tidy-base.md` to `specs/010-tournaments-saved-games.md`;
- `teams/meta/`, the eight meta teams spec 010 plays. They are data, not code, and a fresh clone can't rebuild them
  because their usage cache isn't in git;
- this guide;
- `docs/ROADMAP.md`, optional background.

## Rules

1. **Work only in the fresh clone below.** Don't read the original checkout or its history; the rebuild must come
   from the specs alone.
2. **Local only.** Never push, and never open PRs or issues. Merges are local `git merge --no-ff`.
3. **The constitution wins.** If a spec, a plan or a task conflicts with it, the constitution is right.
4. **Decide what the spec leaves open; stop on what it gets wrong.**
   - *Open choices* (module names, internal layout, anything under "Open questions"): make the call and record it
     under Choices in the spec's build file.
   - *A real gap* (the spec contradicts itself or the constitution, or an acceptance line can't be made true without
     changing behaviour the spec fixes): write it under Gaps in the build file and stop. Don't move on to the next
     spec, because each builds on the one before.
5. **One commit per task.** Use the repo's subject style ("Area: what changed"), a short body saying what and why,
   and the trailer `Co-Authored-By: Claude Code`. A task that changes behaviour adds its tests in the same commit.
6. **Your gate, before every commit:**
   - the task's targeted tests, then `scripts/gate.sh`;
   - from spec 008 on, the gate also builds the Rust crate and runs parity.

   The gate is for you. It doesn't replace the user's walk-through.
7. **Scratch goes in `.tmp/`.** That covers measurement scripts, probes and mock-ups. Never commit them.
8. **Numbers marked "expect about"** are what the original build measured. Measure your own and record them in the
   spec's build file, under Measures. If your conclusion differs, say so.

## Setup

```
git clone -b feature/mcts https://github.com/yidinghou/champions.git ~/Documents/champions-repro
cd ~/Documents/champions-repro
git log --oneline -1        # tip: 875daf5 "Docs: drop the unused explorer data sample"
cp -R <the specs folder you were given> specs
mkdir -p teams && cp -R <the teams/meta folder you were given> teams/meta
git add specs teams/meta && git commit -m "Specs: the ten specs, the constitution and the meta teams for the rebuild"
scripts/gate.sh             # baseline: every test passes
```

If the tip is different, `feature/mcts` has moved since the specs were written. Stop and say so.

You need Python 3.12 or newer, and from spec 008 on, a Rust toolchain (`cargo`). The project has no other
dependencies.

## The loop, for each spec in order

Each spec gets its own branch, stacked on the previous one, the way stacked PRs would be. So every merge is
conflict-free and `git log --first-parent feature/mcts` ends with one merge per spec.

```
git switch -c spec/NNN-name <previous spec's branch, or feature/mcts for 001>
```

Each spec `specs/NNN-name.md` gets one companion, `specs/NNN-name.build.md`, which you write. Its sections are
**Plan**, **Choices**, **Tasks**, **Measures** and **Gaps**. The spec itself you never edit.

1. **Read.** Read the constitution, the spec, and the specs it depends on (their Contracts sections).
2. **Plan.** Start the build file with its Plan:
   - the approach;
   - the modules you'll touch or add, and what each is responsible for;
   - how you meet each Contract and Constraint;
   - the risks.

   Then its Choices: your answers to the open questions. Keep both short; a page is plenty.
3. **Tasks.** Add the Tasks as an ordered list. Each task is one commit, and names the acceptance lines (case and line
   number, or the automated check) it moves toward. Commit the build file so far: `Spec NNN: plan and tasks`.
4. **Build.** One commit per task, with your gate green before each.
5. **Write the acceptance cases.** The spec gives each case's title, teams, seed, turns and numbered look-for lines.
   Write them to `cases/NAME.json` in the format spec 002 defines. Before spec 002 is built there is no explorer, so
   spec 001 has no cases.
6. **Walk every line yourself.** Use the explorer's own analyze and step calls from a scratch script. A line that
   isn't true means one of three things:
   - your build is wrong: fix it;
   - the spec's number was measured on a different seed or roll: adjust the line, and note it under Measures;
   - the spec is wrong: that's a gap (Rule 4).
7. **Measure.** Fill in Measures, giving each of the spec's Measures with your value next to the expected one.
8. **Merge.**
   ```
   scripts/gate.sh
   git switch feature/mcts && git merge --no-ff spec/NNN-name -m "Merge spec NNN: <title>"
   ```

UI can't be checked headlessly here. For anything a script can't confirm (hover, layout, animation), check the page
source against the spec and leave the line for the user's walk-through.

## Coverage: where each original commit went

Every commit of the original work maps to a spec, or was deliberately dropped. The rebuild builds the final shape,
so several commits fold into one spec, and work that a later commit undid isn't rebuilt at all.

| Spec | Original commits |
|---|---|
| 001 Tidy the base | 07ade38 (old search scripts), 530ad0c (drop the auto-played replay page), and origin's efd3695 and 875daf5 (`docs/recovery`) |
| 002 Explorer core | 9e91721, 3586626, a828de9, ea9f0cf, 21e017c, d98c421, 0980718, 1ba08f3 |
| 003 How we got here | 4ca6e82, 9f06353, 5eea8e8 |
| 004 Set editor | 61ad03f, 9e1a5d4 |
| 005 Blocked moves | f47384d, a163f6d, 86f3f70, 2051fba, c1c0370, e011fb9, 8b20e7e, aa3b855 |
| 006 Charge moves | 6f44d92, 1d8b3b2, f0b6c5e, 034533e |
| 007 Fake Out rule | 788c50e, e10c332 |
| 008 Rust engine | 8b69b02 |
| 009 Rust search | e35479d, 39bf69c |
| 010 Tournaments and saved games | 9a2fc97, b70914b |
| Dropped | 318d1d6, eed633a: the old step-by-step follow-me guide, replaced by these specs |

Not rebuilt, because the final shape never has them:
- the Choices card (built in 3586626, folded into the Matrix by 0980718);
- the explorer living in `scripts/` (moved into the package by 1ba08f3);
- the tournament played in Python (moved to Rust by b70914b).

## The walk-through, for the user

When the last merge is in, hand this list to the user to walk in a browser. Each command prints the case's
look-for lines in the terminal, and the page opens on State 0.

| After spec | Command | What it shows |
|---|---|---|
| 002–004 | `python3 -m champions explore --case explorer-tour` | the Matrix, hover and pin, preview, Re-roll and Go to, the Path, the Field animation, set edits, Common set and Random team |
| 003 | `python3 -m champions explore --case weather-terrain` | weather tint and icons, the terrain border, badges counting down |
| 005 | `python3 -m champions explore --case blocked-moves` | Earthquake offered again (the old estimate cut it), a redirected Thunderbolt rated 0, and the engine's immune and Lightning Rod lines |
| 005 | `champions live`, as spec 005 describes | the live calc showing a blocked move as immune |
| 006 | `python3 -m champions explore --case charge-moves` (then `charge-moves-rain`, `charge-moves-sun`) | charge turn, forced release, weather skips, solar weakness |
| 007 | `python3 -m champions explore --case fakeout-second-turn` | Fake Out offered on turn 1 only |
| 009 | the cases above, again | every line still holds with the Rust search, and Analyze answers far faster |
| 010 | the tournament run and Games list, as spec 010 describes | every turn of a Rust-played game reads "matches the game" |

## Hand-off report

End with a short report:
1. The ten merge commits and the final gate result.
2. Each build file's Measures table, with your number beside the expected one.
3. Every build file's Gaps, and the choices you made that you think the spec should have fixed.
4. The walk-through table above, with any line you couldn't confirm by script marked "check by eye".
