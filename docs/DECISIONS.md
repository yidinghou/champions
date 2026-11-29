# Decisions

Numbering continues the old codebase's decision log (001–029). Each entry says what was chosen, what was measured, and how to reproduce it.

## 030 · MCTS and rollouts offer Protect and every switch

**Choice.** The root options of `solver/rollout.py` and `solver/mcts.py` (`rollout.ROOT`) are the top 2 damaging moves, Protect, and every switch per slot: `dict(moves=2, status=0, switches=2, protect=1)`. Bring-4 doubles has at most 2 on the bench, so `switches=2` is every switch. The root table grows from 8×8 to 14×14 on teams without Protect and 23×23 on teams with it. `search.LIVE`, `FALLBACK` and `recommend.py` are unchanged (`protect=0` ranks Protect with the other status moves, as before). The old options stay available as `OLD_ROOT` for comparisons.

**Why.** The old root could not choose Protect at all, and offered only the best switch. A known-answer position (`tests/test_rollout.py::protect_or_lose`: Protect beats a burned 1 HP Extreme Speed user) is worth +1 with the new options and −1 with the old ones, in both rollouts and MCTS.

**Measured: does it win games?** Not shown. Each row is 10 games on Protect teams (every mon's last move is Protect), 2 s per move, one core, new options (`mcts`) against old (`mcts-old`), sides swapped on each team pair:

| Bot picks its move by | Playouts | New | Old |
|---|---|---|---|
| sampling its mix | random | 5 | 5 |
| sampling its mix | greedy | 6 | 4 |
| its top option | random | 5 | 5 |
| its top option, second seed | random | 5 | 5 |

The new bots chose Protect for 20–28% of their choices and switched 11–19% of the time; the old ones never Protected and switched 8–14%. So the options are used, but 10 games cannot separate a 5–5 from a real difference of a few points. These runs did not reproduce the loss that sampling a mix spread over 23 options might be expected to cause, and they do not show a gain either.

**Not done.** Longer runs (20+ games, 5 s per move, more seeds). If sampling the wide mix does turn out to cost games, the next step is to drop options with a tiny share of the mix in `solve_mcts` and renormalize.

**Reproduce.**

```
PYTHONPATH=src .venv/bin/python scripts/compare_solvers.py 1 --match 10 --bots mcts,mcts-old --budget 2 --protect
PYTHONPATH=src .venv/bin/python scripts/compare_solvers.py 1 --match 10 --bots mcts-greedy,mcts-greedy-old --budget 2 --protect
PYTHONPATH=src .venv/bin/python scripts/compare_solvers.py 1 --match 10 --bots mcts,mcts-old --budget 2 --protect --top
PYTHONPATH=src .venv/bin/python scripts/compare_solvers.py 8 2 --match 10 --bots mcts,mcts-old --budget 2 --protect --top
```

Add `--shard I/N` to split games over processes, and `--json FILE` to keep every game (winner, turns, and each bot's choices, Protects and switches).

## 032 · The explorer: a stateless server, seeded cases, two players

(031 is reserved for charge moves, `specs/006-charge-moves.md`.)

**Choice.** `champions explore` (`specs/002-explorer-core.md`) is how a person checks the engine and the solver.
- **The server holds no game state.** The page holds every state it has visited, as engine snapshots, and sends the
  one it asks about. So states form a tree that can be branched from anywhere, and a reload starts over.
- **A seeded case is the acceptance unit** for every behaviour change: `cases/NAME.json`, with numbered look-for
  lines that the builder walks through the explorer's own analyze and step calls before hand-off.
- **The sides are "Player 1" and "Player 2".** The policy is a small tag, because both sides can be MCTS.
- **Watching a roll and committing it are separate actions.** The preview can be re-rolled and closed; only "Go to"
  makes it the next state.
- **One copy of the root filter** (`solver.rollout.ROOT`) and of every display label (`engine/labels.py`).

**Why.** The owner checks the engine by watching it, not by reading code. An auto-played replay couldn't answer "what
if Player 2 had played X?".

**Reproduce.** `PYTHONPATH=src python3 -m unittest tests.test_explore`, then
`PYTHONPATH=src python3 -m champions explore --case explorer-tour`.

## 033 · The opening is how you reach State 0

State 0 stays the first point where both players choose. What happens before it (the leads coming in, then their
abilities and items) is recorded and played as State 0's "How we got here", not as a state of its own: there is nothing
to analyze on an empty field.

- All leads come in together, in one `leads` step, as the engine does it: every lead is on the field before any ability
  starts. Playing them one by one would suggest an early Intimidate misses a later Pokemon.
- A switch-in ability's stat changes record their source (`by`). At the opening several can happen back to back, so the
  events alone couldn't say which Pokemon did what.
- An edit at turn 0 is a new game, so it has its own opening, played with the new sets. Showing the old opening, or
  none, could leave the board holding effects nobody saw happen.
- It has no Re-roll: most openings would come out the same, and a new roll would change the whole game after it.
- Team preview (choosing the leads) is later work. It would be a real choice with its own analysis, and would lead
  into this opening.

## 034 · One shared rulebook for who a move hits and what stops it

The solver's quick damage estimate knew only the type chart, so it rated moves stopped by an ability or item as strong
(Earthquake into a Levitate Rotom: 74% of its HP) and rated Scrappy and Iron Ball hits as 0. The engine's answers are
now pure functions in `engine/decisions.py`: the engine's absorb, immunity, redirect and target stages ask them and
then log, heal or boost, and everything else asks the same ones. The engine's logs and outcomes didn't change (600
seeded games, 8,138 turns, hash the same before and after).

Who uses what:
- **The move estimate** (MCTS's shortlist and the greedy opponent): targets, then landing, then hit damage. So it
  sees retargeting, redirection, Psychic Terrain, absorbing and immunity, and the type -ate abilities and Weather
  Ball give a move. The priority bonus needs something to be hit.
- **Switch scoring:** hit damage, so blocked attacks count 0. It doesn't redirect: the incoming Pokemon isn't on the
  field yet, so who would draw its move isn't known.
- **Position scoring:** hit damage on the move's plain data. It doesn't look at the board, so redirection, terrain,
  weather and changed types stay out. Its cache is bounded (oldest out) and keyed on all the damage reads.
- **The live page:** the calc uses hit damage ("no effect (immune)" for a blocked move), and "who it hits" uses
  targets. It stays one attacker against one target: no -ate typing, Weather Ball or redirection in the calc.

**The spread cut** (0.75x) applies only when two or more Pokemon are really hit, as the engine does it. With a
no-ability Rotom as the only thing Earthquake can hit, the estimate went from 92 to 122 of 125 HP.

**The shortlist stays.** A spike (original build, 8 positions, 5 s, one core; `SPIKE_mcts_no_shortlist.md`) searched
every legal option: the first-turn table grew 31x (196 to 6,160 pairs), only 11% of pairs were tried (70% with the
shortlist), and it lost 5-15 to the shortlist. Keeping 3 attacks instead of 2 made no difference (19-21 in 40 games;
the same team won both games for 17 of 20 team pairs). So the shortlist has to be right instead.

**Checks.** The estimate is compared with the engine rule by rule (30 boards) and in a sweep over every modeled and
inert ability and every modeled item: 5,472 single turns, 0 disagreements. Undoing the fix (every listed target
counts, or redirection is ignored) fails both. On the four examples the estimate went from 0.74, 0.86, 1.00 and 0.19
to 0.

**Cost,** old and new in one process, alternating: building the shortlist takes 182 us a call against 126 us (+45%),
and MCTS runs about 4% fewer iterations a second (615 against 639, then 606 against 630). The original fix, with four
copies of the damage helper, measured +28% and -8% on its machine.

Open follow-ups, to be filed as issues: Mold Breaker doesn't yet get past Lightning Rod and Storm Drain redirection
in the engine; the engine's spread-cut rule isn't checked against Showdown (catalogue case `spread-with-protect` is
"verify"); the live calc ignores -ate typing, Weather Ball and redirection; `pressure` reads like the ability and
should be renamed; the greedy opponent picks each slot alone, never switches or Protects, and plays a random move 10%
of the time with no setting.

