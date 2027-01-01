# 047 AlphaZero: a net trained by self-play guides the search

Depends on 016 (the per-slot search), 029 (their sets drawn each iteration) and decision 066. The owner, 2027-01-01: "call
it alphazero, lets build this", and to test its behaviour first: "it should explore different options more than the
existing one".

## What

- **A net that looks at a position and says two things:** who is winning, and which choices look good for each Pokémon.
- **A search guided by it.** The net scores a position in place of a playout, and its suggestions say what to try first.
  Both sides choose at once, so the search uses regret matching guided by the net. PUCT, AlphaZero's own rule, is built as
  the other candidate and the two are compared in the real engine.
- **Self-play.** The net starts from random weights, plays itself, trains on what the search found and who won, and goes
  again.
- **It plays by 043's rule:** its top pair, or a draw by share among the pairs with at least half the top pair's share.
- **The per-slot search stays in play** until AlphaZero wins the final match below.

"AlphaZero" is the name of the project, not a promise to copy the paper.

## Why

- Today's search starts from nothing every turn and judges a position by playing it out at random. A net keeps what
  earlier games taught, and judges a position without playing it out.

## Order of work

Each step can stop or reshape the next.

1. **Speed.** An untrained net inside the real search. Passes if some useful size keeps at least today's iterations a second.
   **Done, passed:** see the build file.
2. **Does a net help at all?** Train a small net on games today's search plays against itself, split by game so no game is
   in both halves. On unseen games, compare how well it predicts the winner with the average of 1, 3, 10 and 30 playouts
   and with a plain count of Pokémon and HP. Passes if it beats the plain count, and beats as many playouts as fit in the
   time it takes. If it fails, fix that before building self-play.
3. **The behaviour tests below, written to fail,** then the search that passes them, with a stand-in net.
4. **The net's own tests, then the net** in Rust and in training.
5. **Self-play and training,** with its tests first.
6. **The final match.**
7. **The follow-along guide,** below, once the search is built.

## Tests, written before what they test

**The search, with a stand-in net** whose answers the test sets:
- **It recovers from a bad guess.** The net calls the only winning choice terrible; the search still finds it.
- **It explores more.** Over a fixed list of positions, it does at least as well as today's search on each of:
  - at equal time, how many different positions it reaches;
  - at equal iterations, how many pairs get a real look (at least 1% of the iterations), for each side;
  - at equal iterations, how evenly its tries are spread over the pairs, so that a glance at everything doesn't count as
    variety. Equal time would be unfair to the faster search here: one that has thought more has rightly narrowed more.
- **And it pays.** Variety isn't better by itself: picking at random has the most. So a second list holds positions where the
  right choice looks bad at first (Protect, a switch, a set-up move), and it gets at least as many right as today's.
- **It coordinates.** It finds a play that works only as a pair, such as Earthquake beside a partner using Protect.
- **It can't be read.** On small games with known answers (rock-paper-scissors, and with uneven payoffs) its mix is near
  the known one, by a margin set when the test is written.
- **More time doesn't hurt.** On the same lists, ten times the iterations gets at least as many right.
- **Everything the per-slot search promises** (constitution 2): same seed and count, same result; a stop or a peek at N
  equals an N-iteration search; a peek changes nothing; only legal pairs.

**The net:**
- **It sees only what the player may know.** Two positions that differ only in what is hidden encode the same: where a
  charge is aimed (048), and on a closed sheet whatever hasn't been seen.
- **It has no favourite seat.** Swapping the sides flips who is winning. Swapping a side's two slots swaps their choices.
- **Nothing illegal is suggested,** and a slot with no choice, and each place a pivot can send, are covered.
- **Rust and training agree** on the same position, within 0.0001 on every output.

**Training:**
- It can learn a handful of positions by heart. If it can't, something is broken.
- It predicts unseen games better than the plain count of Pokémon and HP.
- A new net replaces the last only by beating it.

## The guide

The owner, 2027-01-01: "a follow along guide for how the search works after we build it. It should be updated when we update
the search".

- **It follows one real turn from start to finish:** the position, what the net says about it, the first iteration step by
  step, how the picks shift over the iterations, and how the move to play is chosen. One idea a step, in plain words.
- **Its numbers come from the real search,** on one fixed position, seed and count, with the net named. One command writes
  them into the guide; nobody types them in.
- **It can't go stale unnoticed.** A test runs that search again and fails when its numbers differ from the guide's. Changed
  numbers are caught by the test; the words are the builder's to reread whenever the search changes (constitution 10).
- It is a page in `docs/` that opens by itself, and it takes over the search half of `docs/engine-explained.html`, which
  describes a solver that play no longer uses.

## Default

- **Net width: 256,** to start. It is the largest size timed that is clearly faster than today's playouts. Step 2 may change it.

## The final match

AlphaZero replaces the per-slot search only when it wins at equal time a move, with seats swapped, over several hundred
games: against the search in play, and against the regret-fixed one on `worktree-slot-regret-fix`, which beat today's 93–67.

## Case

`play-alphazero`: a position where the right play looks bad at first, with the net named and the iterations fixed. Its look-for
lines are written once the search exists, and walked before hand-off.

## Non-goals

- Team preview: its search (044) stays.
- Building teams.
- Replacing the per-slot search before the final match is won.
