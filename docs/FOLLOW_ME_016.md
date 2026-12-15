# Follow me: rebuild specs 016–034 from their specs

This guide picks up where [FOLLOW_ME.md](FOLLOW_ME.md) (specs 001–010) stops. It rebuilds the MVP from its specs:
- play against MCTS on one page;
- a real game, logged as I watch it;
- a closed-sheet game, where the opponent's sets are guessed;
- Regulation M-D's data and moves.

Every spec obeys [specs/constitution.md](../specs/constitution.md). [specs/README.md](../specs/README.md) gives the order,
the template and the Defaults table. Specs 016–034 were brought up to date with the code on 2026-12-09: each describes
the final shape, and its build file says what changed after it was first built ("Later", with the commit).

The **Lessons** section is what this work learned the hard way. Read it before you start.

## Rules

[FOLLOW_ME.md](FOLLOW_ME.md)'s rules hold, with these changes:
1. **Start from spec 015's merge, `f998af3`** ("Merge spec 015: a hint while I choose"), on a branch of its own.
2. **Stacked branches, one per spec,** as before. The history has two lines: the Reg M-D work (030–032) was first
   built as 024–026 on a branch of its own, then merged into 029 (a63dac9). Build in the README's Order, which already
   has the final numbers.
3. **Specs aren't edited while building.** A gap goes under Gaps and you stop. The owner edits a spec once the gap is
   settled, as the 2026-12-09 pass did.
4. **Scratch goes in `.tmp/`**, never committed: walk scripts, probes, mock-ups.

## Setup

- **Tools.**
  - Python 3.12 or newer. `scripts/gate.sh` refuses older ones, because Rust parity reproduces 3.12's float sums.
  - A Rust toolchain (`cargo`).
  - Nothing else: no pip installs.
- **Build.** `python3 -m champions.rustbin` builds `rust/target/release/champions-rs` and exports `engine_data.json`
  beside it. Run it after any change to `rust/src/` or the data: a stale binary gives stale tables without an error.
- **The gate.** `scripts/gate.sh` builds the binary, runs `cargo test`, the three parity checks and the whole Python
  suite. Run it before every commit.
- **The page.**
  - `python3 -m champions play --case NAME` serves `http://127.0.0.1:8003/` (`--port` to change it).
  - `--closed-sheet` opens `/closed-sheet` instead.
  - The page is always at both addresses.
- **What comes from the network**, and what's committed instead:

  | Source | Fetched by | Committed copy |
  |---|---|---|
  | PokeAPI (roster, forms, item sprites) | `champions fetch champions` (no command fetches the item sprites: they were fetched once, in 030) | `src/champions/data/*.json`, `sources/itemicons/` |
  | Showdown's `data/mods/champions` (moves, learnsets, overrides) | `champions fetch moves`, with `api.github.com` for the last commit | `src/champions/data/moves.json`, `learnsets.json` (commit `362d3972f0`) |
  | Showdown's commit that added M-D | `champions check-roster` (`roster_check.MD_COMMIT`) | none: a check only |
  | Pikalytics, Reg M-D usage | `champions sources pikalytics` | `sources/snapshots/pikalytics-doubles.json`, fetched 2026-12-07 |
  | MunchStats, still Reg M-C | `champions sources munchstats` | `sources/snapshots/munchstats-doubles.json`, fetched 2026-11-11 |
  | Sprites | `champions sources icons NAME…` | `sources/icons/` |

  - `sources/cache/` is gitignored, so a fresh clone downloads everything again, and the pages will have moved on.
  - **Use the committed snapshots.** A refetch changes every number in the closed-sheet cases (Lesson 4).
  - If `raw.githubusercontent.com` is blocked, use the GitHub contents API.
- **Lists kept by hand,** for the next regulation:
  - `NEW_IN_MD` in `fetch/champions.py`;
  - `MD_COMMIT` in `fetch/roster_check.py`;
  - `PRIMARY` / `FALLBACK` in `belief/prior.py`: Pikalytics first while MunchStats still shows Reg M-C.

## The loop, for each spec

As in [FOLLOW_ME.md](FOLLOW_ME.md):
1. Read the spec and the Contracts of the specs it depends on.
2. Write the build file's Plan and Choices.
3. Add its Tasks. Commit that.
4. Build one task a commit, with the gate green before each.
5. Write the case in `cases/NAME.json`, from the spec's Case.
6. Walk every look-for line yourself.
7. Fill in Measures.
8. Merge with `--no-ff`.

From 016 on there is one difference: **the walk is through the server**. A scratch script in `.tmp/` makes a `Play`,
posts what the page would post (`/api/play/start`, `/leads`, `/record`, `/seen`, `/value`…) and reads what the page
would draw. Layout, hover, focus and animation can't be checked that way. Leave those lines to the owner, and say so
under Gaps (Lesson 1). `tests/test_closed.py`'s `started()` and the walk scripts of the 2026-12-09 pass are the
pattern: one `Play` a run, `floor` 0, and `drop()` at the end.

## Coverage: where each commit went

Every commit from `f998af3` to `24d569d` maps to a spec. The ones with no spec of their own, mostly the owner's
feedback rounds on the page, are folded into the spec they changed, under "Later" in its build file.

| Spec | Commits |
|---|---|
| 016 One engine | 450604a, 5492167, f6c49c4 |
| 017 Preview bring | bb11ea3, b80a31e (30 s by default; every status move at the root), 27c8731 (the closed-stdin fix) |
| 018 The server holds the game | 276f96f |
| 019 The play page | 96abac6. The owner's rounds: c9f1e03, abae3a9, b2ead4e, 5b36d1d, d0bd084, f7b7006 and 60604ff. Then de7bdcc (`/` not `/new`), 7906cc0 (feedback points are added) and 95aca37 (Me and Opp) |
| 020 Saved games | 1535d12 |
| 021 Real game | 0a02696 |
| 022 Hidden charge aim | 32c8fc4 |
| 023 Real-game cards | 79c604c, 7d4c96c, 5f76262 ("Did it hit", a row a target) |
| 024 Watched game | 272075f, 3f71a8b, 9bc5ac2, e3086e8, b403ffc, 68be5af, 86c98d6, e6b4d9d, 9329992, 7e6c5c7 |
| 025 Turn tabs | 31b134b, 2956590, 7b49f04, 6a52fca, 56d49b3, 39f46dc, c3d8686, 9e3df3a |
| 027 Closed sheet | 8577827 (027–029's specs), aca33fc |
| 028 Spreads from play | 5d3b7c7 |
| 029 Search draws sets | 9875e16 |
| 030 Reg M-D data | dcb3564 |
| 031 Reg M-D items | 3316ee2 |
| 032 Reg M-D meta | 50ac7e2, c3764fb (the decisions renumbered) |
| (merge) | a63dac9: Reg M-D, built as 024–026, merged into 029 as 030–032 |
| 033 Closed-sheet picker | 8df8ad7, af61e44 |
| 034 More moves | b870022, f7a648a, 24d569d (the multi-hit log line), 8b02ba4 (`teams/regmd/`) |

**Not rebuilt.** Other branches and worktrees hold earlier tries at the same work. Their designs were replaced, so
don't merge them:

| Where | What it was | Replaced by |
|---|---|---|
| `spec016-rust-blind` (`.claude/worktrees/agent-…`) | The first "016 ladder": play from guesses of the opponent's sets, two ways to search them (decision 043) | 027–029: one tree, a set drawn each iteration. Its head-to-head of the two search methods is not in this line |
| `spike/per-slot-mcts` (`.tmp/wt-per-slot`) | A spike of the per-slot search, uncommitted `rust/src/slots.rs` | 016 (`rust/src/slot.rs`) |
| `spec/mvp` (`.tmp/wt-spec-mvp`) | Specs 016–022 without build files | these specs and their build files |
| `mvp/trim` (`.tmp/wt-mvp-trim`) | The first build of the MVP, trimming the old pages down to `/new` | 016–019, built again from the specs |
| `spec/014-knock-off-trick-unburden` (`.tmp/wt-014`) | 014, plus uncommitted per-slot wiring and a `mine.json` | 014 on this line, and 016 |
| `stash@{0}` | "spec/022-simplify WIP": an old-numbered 025 real-game record, `real.py`, `new/app.js` | probably 021–025. Not checked file by file |

## Lessons

What went wrong, or nearly did, in building 016–034, with where each is written up.

1. **The page was never clicked through.** 021, 023, 028, 029 and 033 walked their lines through the server's
   endpoints or a stand-in DOM, and 033's `new.js` only passed a syntax check. Expect bugs in what a person sees that
   no script caught. Plan a browser walk with the owner for every UI spec, and take the screenshots below.
2. **New engine state goes in three places,** or search and play disagree without an error:
   - the transposition key (`node_key`, `MON_KEYED`);
   - the saved state (state dump and restore);
   - a count kept with the log off.

   034 did this for Stomping Tantrum (decision 058, 034 Choices). A new key also changes every search's table, so the
   closed cases had to be walked again after it.
3. **The case a spec names can be impossible.**
   - 022's rain team skips the charge, so the case swapped a Pokémon (022 Gaps 1).
   - 020's `save-a-win` can't show a surprise (020 Gaps 1).
   - After the Reg M-D data, `play-closed-clues`' redo had Garchomp's Rock Slide knock Charizard out before
     Flamethrower. Now Charizard moves first (028 build file, Measures).

   When a line can't be made true, change the case, write why under Gaps, and tell the owner.
4. **A data swap moves every number.** The switch from MunchStats (Reg M-C) to Pikalytics (Reg M-D) changed the
   closed-sheet cases, the 027 and 028 Why figures (17% → 18%, 84% → 96%) and the tests. The cases' look-for lines
   kept the old numbers for a day.
   - After any change to the usage snapshot or the engine, walk again every case whose lines quote a guess or a
     table: `play-closed-clues`, `play-closed-mcts`, `play-closed-pick`, `play-real --closed-sheet`.
   - 029's 40-game screen is still a Reg M-C result (029 Gaps).
5. **Python 3.12 and a closed pipe.** `subprocess.communicate()` flushes `proc.stdin` whenever it is set, so a pipe you
   closed yourself raises `ValueError: I/O operation on closed file` (`kill()` too, since it calls `communicate()`).
   The preview search's six tests failed this way through 029 and 033, until 27c8731 set `proc.stdin = None` after
   closing it (017 Gaps 3).
6. **A name on screen is in the look-for lines.** 95aca37 named the players Me and Opp, and ten lines quoting
   "JoeUX9" and "LexiconVGC" went stale. Quote the page's words in a case only where the line checks them, and grep
   the cases when a label changes.
7. **Renumbering leaves stale references.** The Reg M-D specs went from 024–026 to 030–032, and two "Depends on"
   lines kept the old numbers. After a renumber, grep the specs, the cases, the decisions and the code comments for
   the old numbers.
8. **Usage data names what the engine can't play.**
   - 47 of 260 species' likeliest ability isn't modeled. Their stand-ins can't start a game, and the drawn sets use
     the inert ability (029 Gaps).
   - Also unmodeled: Commander beside Dondozo, Psychic Terrain against Prankster, and Immunity and Water Veil not
     curing a status already there (032 Gaps).
   - Item and ability coverage is measured in 032's Measures. Check it before you trust a closed-sheet table.
9. **Saved closed-sheet games can't be replayed.** Their guess changed during the game, so `champions games` reads
   them as "drifted", and nothing reopens one as a closed-sheet game (027 and 029 Gaps).
10. **HP entered around a berry.** A Sitrus Berry the stand-in doesn't hold but theirs ate reads as less damage than
    any set deals (028 Gaps); a berry that took them back over half is not replayed (023 Gaps 1).
11. **A layout change strands old cases.** The owner's feedback rounds on 019 removed the Hint button and the side
    column. Six older cases still press Hint (019 build file, Gaps 3). When a part of the page goes, grep the cases
    for its name in the same commit.
12. **The data and its code land together.** Refreshed M-D data fails the gate without its code, so 030 is one
    commit (030 Tasks). Plan for a task that can't be split.
13. **Files a spec needs must be committed.** 034 changed `teams/regmd/` while the files existed only in the working
    tree. They were committed afterwards (8b02ba4), and are now in 034's Contracts.

## The walk-through, for the owner

When the last merge is in, walk these in a browser. Each command prints its look-for lines in the terminal, and the
page opens at its start.

| After spec | Command | What it shows |
|---|---|---|
| 016 | `python3 -m champions play --case play-sand-team` (also `play-back-order`, `pivot-rain`, `pivot-every-attack`) | the per-slot engine's top pair, the Matrix as the one view |
| 017 | `--case play-preview` | the engine's bring searched at team preview, hidden until Start |
| 018–019 | `--case play-moves`, `--case play-resume`, `--case play-tour` | the server holds the game; the page's layout, labels, keys and Restart |
| 020 | `--case save-a-win` | the game written to `runs/play/`; `champions games` |
| 021–025 | `--case play-real` (also `play-real-cards`, `play-real-aim`, `play-hidden-aim`) | a watched game: leads, the three tabs, cards one move at a time, Me and Opp |
| 027 | `--case play-real --closed-sheet` | the closed sheet: the guess in the move list, Item or ability, the plates, the bench icons |
| 028 | `--case play-closed-clues --closed-sheet` | turn order and damage moving the guess, and the notes under the log lines |
| 029 | `--case play-closed-mcts --closed-sheet` | the Matrix's "in set" under their choices |
| 030–032 | `--case play-reg-md`, `play-reg-md-items`, `play-reg-md-meta` | Flash Fire, the new items, the common M-D moves and abilities |
| 033 | `--case play-closed-pick --closed-sheet` | the start screen in one window, one search for their six |
| 034 | `--case play-stomping-tantrum`, `play-triple-axel`, `play-cheap-moves` | Stomping Tantrum doubling, Triple Axel stopping at a miss and logging its hits |

The lines 019's build file lists under Gaps 3 still press Hint, so they won't hold until they are walked again.

## Screenshots to take, by a person

No headless browser runs here. These are for the owner, or whoever rebuilds, to take by hand: they pin down what the
specs can only describe. For each one:
1. Run the command, open the address, and do the steps.
2. Check that everything listed under "must show" is in the shot.
3. Save it under `specs/img/` (create the folder) with the file name given. The build files already link these
   names.

Use a browser window about 1440 × 900, dark theme (the default), at 100% zoom.

1. **`019-battle.png`:** the play page's layout.
   - Run `python3 -m champions play --case play-moves`, open `http://127.0.0.1:8003/` and press Start.
   - Must show: the top bar ("Me vs Opp", the arc, the thinking line, Light/Dark, Restart, Feedback); the field with
     both strips of six; the evaluation bar; the step list and the choose window under the field; the Matrix panel
     below.
   - The whole window.
2. **`019-feedback.png`:** ratings that are added, not written over.
   - On the same page, press "👍👎 Feedback: off" to turn it on. Hover the turn log and press 👎 twice, giving two
     different reasons.
   - Must show: the top bar's note counting both points, and the turn log's marks.
3. **`033-start-empty.png`:** the closed sheet's start screen.
   - Run `python3 -m champions play --case play-closed-pick --closed-sheet` and open
     `http://127.0.0.1:8003/closed-sheet`.
   - Must show: mine as one column on the left; theirs on the right under a short search bar; six empty slots with
     slot 1 outlined; four matches in a row (Rillaboom, Heatran, Sneasler, Regidrago). The whole start screen fits
     the window.
4. **`033-start-gar.png`:** a species picked.
   - Type `gar`, then Enter.
   - Must show: slot 1 filled with Garchomp's tile (six moves two a row, its sprite, Rough Skin, and Life Orb,
     Garchompite Z and Choice Scarf with their icons); slot 2 outlined as next; the search cleared.
5. **`033-start-fire-flying.png`:** picking by type.
   - Click the Fire type icon, then Flying.
   - Must show: the matches narrowed to Charizard and Talonflame; Ground dimmed.
6. **`027-move-list.png`:** what theirs used.
   - Run `python3 -m champions play --case play-closed-clues --closed-sheet`, open
     `http://127.0.0.1:8003/closed-sheet` and press Start.
   - Leads: Me Charizard and Grimmsnarl, Opp Garchomp and Incineroar (the page asks Opp first).
   - On "Who moved first?" type `g`, Enter.
   - Must show: "What did Opp's Garchomp use?" with Dragon Claw 68% first, ten moves with their chances, and the line
     "type to find any of the … more it can learn".
7. **`023-per-target-rows.png`:** a spread move asks each target.
   - Type `rock`, Enter (Rock Slide).
   - Must show: the card's "Did it happen?" pane with one row for Charizard and one for Grimmsnarl, each with its
     picture, "Hit" and the roll's chance; the checklist beside it.
8. **`027-item-ability.png`:** the card's last step.
   - Go on through the card. On Damage, select Charizard and type 19.
   - Must show: the "Item or ability" step, with an Item row (Life Orb, Garchompite Z, Choice Scarf… with their
     chances and icons) and an Ability row.
9. **`027-stat-panel.png`:** their plate.
   - Click Garchomp's plate on the field.
   - Must show: the popup with the Item and Ability rows; under them, the stat panel in the training-screen style (a
     bar a stat; Attack 135 with 135–200 beside it after the 19%); Stat alignment with its two likeliest natures.
10. **`028-notes.png`:** what a turn taught.
    - Close the popup.
    - Finish the turn as `play-closed-clues` line 3 says: Charizard (`c`, Enter), Flamethrower at Garchomp, leave its
      HP as the card has it, the rest as the engine suggests, then Finalize turn.
    - Must show: under Garchomp's Rock Slide line in the log, "↳ moved before Charizard (152): Speed 153 or more ·
      no change" and "↳ Rock Slide took Charizard from 100% to 19% · Modest 9.4% → 75%".
    - Not taken (2026-12-09): the notes didn't show in the owner's walk; see 028's build file, Gaps.
11. **`029-matrix-in-set.png`:** the search drawing their sets.
    - Run `python3 -m champions play --case play-closed-mcts --closed-sheet`, open
      `http://127.0.0.1:8003/closed-sheet` and press Start.
    - Leads: Me Charizard and Grimmsnarl, Opp Farigiraf and Garchomp. Wait until the thinking line says 20,000
      iterations.
    - Must show: the Matrix panel's first column, a Farigiraf switch with Rock Slide at 55%, with "100% in set" and
      "67% in set" under them, and +0.18.
12. **`025-watched-turn.png`:** a watched turn.
    - Run `python3 -m champions play --case play-real`. On the start screen press **A real game** (not vs MCTS: the
      browser keeps the last mode), then Start. A watched game doesn't play by itself: you say each action as it
      happened, which `play-real`'s lines 1 to 4 walk through.
    - Take the shot at line 4, with the card for Opp's Charizard's Flamethrower at Grimmsnarl open.
    - Must show: the three columns (field, logger, the turn's log); the tabs Pre-move, Mega, Moves; the checklist
      naming Flamethrower and its steps.

For a diff of the styles behind a shot: every rule is in `src/champions/explore/static/new.css`, and each UI build
file names the line ranges for its part:
- 027: lines 302–316 and 397–430;
- 023: lines 390–395;
- 033: lines 317–388;
- 029: line 135.

`git diff origin/main...HEAD -- src/champions/explore/static/new.css` shows what this branch added.

## Hand-off report

End with:
1. The merges and the final gate.
2. Each build file's Measures, your number beside the expected one.
3. Every Gap, and the choices you think a spec should have fixed.
4. The walk-through above, with every line you couldn't confirm by script marked "check by eye", and the screenshots
   you took.
