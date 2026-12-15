# 017 Team preview: build file

## Plan

Rust `preview.rs`: a bring × bring regret-matching search, each pairing played out from its opening with the greedy
playout policy (`game::battle_of` builds a battle from teams already built). `solver/preview.py` defines the 180 brings and
runs the search as a process. `explore/play.py`: `Play.preview` starts it on my six, `start` waits for it and plays by
016's rule, the game keeps `preview`; replay checks it. Page: no bring numbers on its cards, "MCTS is choosing its four.",
a countdown on Start.

## Choices

- A bring is [lead, lead, first on the bench, last]; the preview search's policy is the greedy playout, with the
  engine's own per-turn search not used inside it (it would take hours).
- Cases fix `preview_iterations`; a case without it, and `--preview 0`, show the file's four.
- The record carries `preview.teams` (my six, its six) so a replay can search again.

## Tasks

1. Rust preview search, its bridge and tests.
2. `play.py`, the command's flag, the page, tests.
3. `play-preview`, decision 044.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Brings per side | 180 | 180 (60 for five, 12 for four) |
| Search speed | not given | 50,000 iterations in about 3 s |
| Engine's bring against `play-hint`'s six, 50,000 iterations | Charizard + Venusaur | Farigiraf + Incineroar lead, then Venusaur and Charizard (31%, contenders 2) |
| The searched bring beat the file's bring 26–14 | 26–14 | not re-run (it needs the per-turn engine in a 40-game tournament) |

## Gaps

1. The searched bring against `play-hint`'s six is not Charizard + Venusaur as the spec says; the playout policy and the
   mix are mine. The case says what happens.
2. The 40-game screen behind the default wasn't re-run.
3. (Found during 029, fixed in 27c8731.) The preview search and its six tests failed before Rust ran, on Python 3.12.2
   (conda-forge): `ValueError: I/O operation on closed file`. The search writes its request to the child's stdin and
   closes it, but `proc.stdin` stayed set. With stdout and stderr both pipes, `communicate()` takes its POSIX path, which
   flushes `self.stdin` when it is truthy, and a closed file object still is; `kill()` goes the same way. The fix sets
   `proc.stdin = None` after closing it. Lesson: once you close a child's pipe yourself, drop it too, or pass the input
   through `communicate(input=...)`.
