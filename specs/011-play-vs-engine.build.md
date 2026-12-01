# 011 Play against the engine: build

## Plan

**Approach.** The work goes in this order:
1. the search's stop mode, in Rust;
2. a live search session in Python;
3. the play rules on the explorer's server;
4. the command and the play cases;
5. the page.

The battle screen is POC B, already picked. The Team step and the Preview step get static mock-ups first (§8), and
the owner picks before they are wired. The backend doesn't wait on that pick.

**Modules**
- **`rust/src/main.rs`.** For `mcts -`, read stdin's first line. If it parses on its own and an item sets
  `until_stopped`, a watcher thread reads the rest of stdin and raises a stop flag on a "stop" line or EOF.
  Otherwise read the rest and parse everything, as today.
- **`rust/src/mcts.rs` and `search.rs`.**
  - `Settings` gains `until_stopped`, `max_nodes` and the shared flag.
  - `grow` also stops on the flag (after at least one iteration) or at `max_nodes`, and says why.
  - In stop mode the reply adds `stopped_by`. Without it, nothing changes.
- **`src/champions/rustbin.py`.** A session: `Popen`, write the item line, keep stdin open. On stop, write "stop",
  read the line and reap the process with `os.wait4`. That gives this child's peak memory; on macOS `ru_maxrss` is
  in bytes, on Linux in KB.
- **`src/champions/solver/native.py`.** `start_mcts(...)` returns a search handle. Its `stop()` returns the same
  Result as `solve_mcts`, plus how it stopped, the seconds, and the peak memory.
- **`src/champions/explore/edit.py`.** A public `team_problems(sets, held)`: one side, no battle. It reuses
  `_set_problems` and the same-species rule, so the Team step and Save speak 004's words.
- **`src/champions/explore/play.py`** (new), the play rules:
  - team files: load, check, save (atomic, to the one allowed path);
  - `--vs` lookup;
  - the bring and the start;
  - the seed rule (S × 100 + t), defined once;
  - the menu and its `expected` flags, from `prior.candidate_slot_choices(**ROOT)`, which Rust matches by parity;
  - the legal pairs, from `joint_actions`;
  - the search registry, the lock-in, the draw and the reveal.
- **`src/champions/explore/server.py`.** The `Explorer` app can carry a play game. It adds `GET /play`,
  `/api/play/*`, and the play page's static files to `FILES`.
- **`src/champions/explore/play_cli.py`** (new), and `champions play` in `cli.py`.
- **`src/champions/explore/cases.py`.** Play cases (`mode: "play"`). The explorer refuses them, naming
  `champions play --case`.
- **`src/champions/explore/static/play.html`, `play.js`, `play.css`** (new), as ES modules served by the server,
  importing `player.js`, `editor.js`, `board.js` and `chips.js` unchanged. `board.js` exports `monCard`.

**Contracts and constraints**
- **The engine never sees my pick.** The lock-in reads `row` only after the search has stopped and the engine's
  column has been drawn.
- **Exactness.** A stop at N iterations (one worker) equals a run of `iterations: N`, because the loop runs the same
  iterations either way. A test checks it.
- **The only server state** is `{id: running search}`. Each entry is dropped on lock-in, on the page's next
  `think`, or 10 minutes after the search stopped. Decision 038 records the exception.
- **Floor.** The lock-in waits out the floor before sending "stop".
- **Cap.** `max_nodes` = cap ÷ the measured bytes per node, and the cap applies to each worker. The time budget is
  120 s.

**Risks**
- `os.wait4` versus `Popen`'s own wait.
- A watcher thread blocked on stdin while the search ends by the cap. That's fine: the process exits and the read
  ends with it.
- Server threads touching the registry need a lock.

## Choices

- **The command:** `champions play` (default). Port 8003.
- **Floor and cap:** 1 s, and 2,000 MB per worker. Workers default to 1.
- **Draw or argmax:** draw.
- **The root filter:** the explorer's `ROOT`.
- **The Team step editor:** the full 004 editor.
- **Bring:** not remembered. Save writes `team` only.
- **Downloading a game:** waits for 010.
- **The stop-mode input** is the first line of stdin, as one JSON list, which is what `rustbin` already writes.
- **Tree memory in the reply:** the process's peak memory (`tree_mb`), measured by the OS when the search process is
  reaped.
- **Team and Preview on one screen** (the owner's pick, mock-up C, 2026-11-30). The spec has a Team step, then a
  Preview step. The owner picked one screen instead: the explorer's own board, with my side editable in 004's set
  editor, Random team for my side only, and a bring number on each card. The owner asked that it reuse the
  explorer's views, not new look-alikes. The case lines follow the one screen.
- **A new team** (the owner's ask during the build). A team file that doesn't exist yet starts as 6 common Pokémon,
  drawn by 004's own dice. Save creates the file, and Start needs a saved team.
- **The engine's refusal in words.** The solver's one joint-action rule (`refusal`) gives its reason ("Both can't
  switch to Archaludon", "Only one Pokémon can Mega Evolve a turn"). `joint_actions` uses that same rule.
- **The explorer's board card and pending bar** gained small options with defaults: side tags, which sides have
  Random team, which sides are editable, and the bar's button words and idle words. The explorer's own calls are
  unchanged.

## Tasks

1. **Rust: stop mode in `mcts`.** Adds `until_stopped`, `max_nodes`, `stopped_by` and the stdin watcher, with a
   cargo test. Moves toward: Automated "stop is exact", "cap".
2. **Python: a live search session.** `rustbin` gains a session, and `native` gains `start_mcts`. Tests: a stop at N
   equals N iterations, the floor is waited out, the cap stops itself, and the peak memory is reported. Moves toward:
   Automated "stop is exact", "floor and cap".
3. **Play rules (`explore/play.py`, `edit.team_problems`).**
   - team load, check and save;
   - `--vs` lookup;
   - bring and start;
   - the seed rule;
   - menu, expected flags and pairs;
   - the search registry, lock-in and reveal.

   Tests cover every Automated line except Replays. Moves toward: Automated "never sees my pick", "draw follows the
   seed", "legality", "shortlist tags", "save", "bring", "errors".
4. **Server and command.** `GET /play`, `/api/play/*`, `champions play`, play cases, and the explorer's refusal of
   play cases. Tests through the handler. Moves toward: Contracts "Commands" and "Endpoints", Automated "errors".
5. **Mock-ups for the Team step and the Preview step** (`.tmp/play-mockups/`). The owner picks one of each.
6. **The page.** The battle screen from POC B on the real player: Mega toggle, menu, lock-in, drawer, log, faint
   order, game over, play again. Then the Team step and the Preview step as picked. Moves toward: `play-tour` lines
   1–9 and `play-back-order` lines 1–4.
7. **Cases and the walk.** `cases/play-tour.json` and `cases/play-back-order.json`, walked through the play endpoints
   from a scratch script. Moves toward: every case line, and Automated "Replays".
8. **Docs and measures.** Decision 038 and Measures, then merge.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Search rate, 1 worker | 9,300 iterations/s | 9,300 (64,000 in 6.9 s); 10,000 (4,000 in 0.39–0.43 s) |
| Tree memory | 19 KB per iteration | 12–26 KB per node over 13 positions (median 23 KB). The spec's figure came from one turn-3 position (18.6 KB); full boards at turn 0 cost the most. The cap counts 27 KB, and a 150 MB cap peaked at 146 MB, a 400 MB cap at 381 MB. |
| Iterations at the 2,000 MB cap, 1 worker | about 105,000 after 11–12 s | 77,478, about 8 s. Lower because of the worst-case bytes per node above. |
| Lock-in to the reply, after the floor | under 50 ms beyond the turn | 16 ms median (20 ms max) from "stop" to the search's reply, plus 0.87 ms for the turn |
| A recorded turn through the explorer's step | about 1 ms | 0.87 ms |
| `play-tour` turn 1: my joint picks / on the engine's shortlist / the engine's options | 158 / 18 / 23 | 158 / 18 / 23 |
| `play-tour` turn 1: engine's top option at 4k vs 64k iterations | 60.7% at 4k | 60.7% at 4k (Mega Flamethrower → Grimmsnarl + Farigiraf ⇄ Incineroar), value +0.32. At 64k the top option is a different one: Flamethrower → Grimmsnarl + Farigiraf Thunderbolt → Charizard at 77.4%, with ⇄ Incineroar down to 8.7%, value +0.29. |
| Picks the engine never searched, over games the owner plays | record it | not measured yet: needs the owner's games |

**Where a case line differs from the spec's walk.** `play-back-order` was walked in the spec with `play-tour`'s
Double-Edge edit applied. Without it, which is how the case and the spec describe it:
- the engine draws Mega Flamethrower → Grimmsnarl + Farigiraf ⇄ Garchomp, at 11.6% of its mix rather than the
  spec's 39.8% Thunderbolt draw;
- the value is +0.23 against the spec's +0.15, and the top bar is 31% (not starred);
- Grimmsnarl still faints and Archaludon, number 3, comes in.

Swapping 3 and 4 brings in Basculegion Male (draw: Mega Flamethrower + Farigiraf Protect, 23%). That one change to a
benched Pokémon also moves `play-tour`'s top option, from 47.1% (Thunderbolt → Charizard) to 60.7%
(⇄ Incineroar).

**How the page was checked.** There's no headless browser. `.tmp/play-page-check/` drives the real `play.js` and
the explorer modules it imports in node, against a live play server, with a stub DOM. Only the field player
(which needs a real DOM) and the set editor window are swapped for recorders, and the recorder runs the explorer's
real `prepTurn`/`locate`/`pose`/`stepRow` on every turn.

The check covers two flows:
- **The team file:** edit and save, bring order, `play-tour`'s turn 1 with the Mega toggle, the reveal, a refused
  switch pair, and four more turns.
- **A new team, six times:** draw, save, bring, and five turns.

Layout, hover and animation are left for the owner's walk-through.

## Gaps

- **The opening always has a `leads` step.** `play-tour`'s opening log is empty, but its steps are `['leads']`, so
  the explorer's player draws the field as it is. The Constraint "the field always shows the position" holds
  without a change, because every recorded turn has at least one step. Not a gap. Noted because the spec says the
  opening "has none".
- **Two steps became one screen,** by the owner's choice (see Choices). Not a contradiction in the spec, but its
  Behaviour "Team preview" and the case lines for it describe a separate step. The spec should follow the pick.

## Rebuild notes (second build, from the spec)

Built again from the spec and this build file's plan. Measured on this machine:

| Measure | Measured |
|---|---|
| `play-tour` turn 1: picks / shortlist / engine options | 158 / 18 (tags) / see the walk |
| `play-tour` turn 1 top option at 4k | 60.7%, value +0.32, bars 60.7 / 26.9 / 5.5 / 1.3, yours +0.35, best +0.40 (with the Double-Edge edit applied, as the spec's walk) |
| `play-back-order` | draws 11.6%, value +0.23, Archaludon comes in; swapped, Basculegion Male (23%) |
| Cap | a 30 MB cap stops by `nodes`, process peak under cap + 60 MB |
| Page | driven in a real browser (Playwright): edit, save, bring, Mega toggle, aiming on the field, lock-in, drawer, log |

Choices that differ: the case's team name is an optional `team_name` field; `start`/`think` carry the game's `seed`;
`check` also returns per-set problems and the cards the page draws; `think` also returns `refusals`.
