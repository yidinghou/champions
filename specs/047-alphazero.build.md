# 047 AlphaZero: build file

## Done

1. Speed (2027-01-01).
2. Does a net help at all? Yes (2027-01-01).

## Measures

### Step 1: speed

An untrained net in place of the playout, in a scratch copy of the per-slot search. Everything else is the same code. Apple M4,
Rust with no crates, one worker.

The net: one shared layer turns each of the 8 Pokémon into 64 numbers; those and the field go through two layers of the
width below, then to one value and 160 choice scores. Iterations a second, six positions (turns 0, 2 and 4 of two games), 0.6 s
each, run twice in opposite orders:

| Width | Median it/s | Range over positions | Time to judge a position | Whole iteration |
|---|---|---|---|---|
| Today: a playout | 22,100 | 16,500–38,000 | 28 µs | 45 µs |
| 128 | 42,300 | 40,300–47,100 | 5 µs | 24 µs |
| **256** | **34,900** | 33,400–41,300 | 10 µs | 29 µs |
| 512 | 23,700 | 23,200–29,100 | 24 µs | 42 µs |
| 1024 | 11,900 | 11,800–14,800 | 66 µs | 84 µs |

The two runs of a cell differed by at most 8%.

- **It passes.** 256 wide is about 1.6 times today's speed; 512 is level; 1024 is about half.
- **About 18 µs of an iteration isn't the net:** playing turns and keeping the tree. So below 256 a smaller net gains less and less.
- **Several searches at once** (one position, 1 s, one run each), iterations a second in all:

| At once | Today | 256 wide | 512 wide |
|---|---|---|---|
| 1 | 19,400 | 34,200 | 22,300 |
| 4 | 66,200 | 112,900 | 76,200 |
| 8 | 97,500 | 163,400 | 92,200 |
| 10 | 108,600 | 170,000 | 94,900 |

  For self-play, 8 at once gets nearly all there is from this machine.

**What this doesn't show:**
- The weights were random, so nothing here says a net plays well. That is step 2.
- The value that steered the tree was a plain count of Pokémon and HP. A trained net may look deeper, which plays more turns
  an iteration and is slower. Time it again with a real net.
- The choice scores were computed but not used, and the encoding is a sketch.

### Step 2: does a net help at all?

**It passes, and the net wins games.** The net only says who is winning; it doesn't suggest choices yet.

- **Games:** today's search against itself, 400 iterations a move, 14 of the 16 tournament teams, four of each six brought at
  random. 11,000 games (116,799 positions) to train on, 700 to choose the best epoch, 1,500 to judge, and 1,000 more in
  which one team is one of the two never trained on (`meta/07`, `regmd/03`). Made in about 9 minutes; no errors.
- **The net:** 256 wide, trained to name the winner, in 17 seconds. Rust and torch agree within 0.0000005.

**Judging who wins, on unseen games.** Log loss: lower is better. Every rival's scale was fitted on the training games.

| | Unseen games | Turns 1–3 only | A team never trained on |
|---|---|---|---|
| Count of Pokémon and HP | 0.384 | 0.629 | 0.412 |
| 1 playout (28 µs) | 0.443 | 0.641 | 0.498 |
| 3 playouts | 0.342 | 0.551 | 0.400 |
| 10 playouts | 0.285 | 0.484 | 0.331 |
| 30 playouts | 0.263 | 0.452 | 0.303 |
| **The net (about 10 µs)** | **0.267** | **0.458** | **0.361** |
| Today's search, 400 iterations | 0.226 | 0.407 | 0.257 |

- On teams it knows, one look is worth between 10 and 30 playouts (30 and the net are too close to call), in the time of a third of one.
- On a team it has never seen, between 3 and 10.

**Matches:** today's search with the net in place of its playouts, against today's search. Equal time a move, seats swapped, 8 games at once.

| | Games | Net – today (draws) | Score (95%) |
|---|---|---|---|
| 0.1 s a move | 400 | 261 – 133 (6) | 66.0% (62.3–69.6) |
| 0.1 s, one team never trained on | 300 | 186 – 112 (2) | 62.3% (58.3–66.5) |
| 0.5 s a move | 160 | 92 – 66 (2) | 58.1% (51.6–65.0) |

**Variety,** 40 positions, one search at a time. Spread is the number of pairs the tries would cover if shared evenly.

| | Today | With the net |
|---|---|---|
| Different positions reached, 0.3 s | 4,832 | 9,863 (more in 39 of 40) |
| Deepest turn, 0.3 s | 4.0 | 5.0 |
| Pairs with at least 1%, 10,000 iterations | 15.2 | 15.4 |
| Spread over the pairs, 10,000 iterations | 13.2 | 10.3 (less in 33 of 40) |

- It reaches about twice as many positions, but **spreads over the pairs less**. As it stands it would fail the spec's spread test:
  the net's judgement is less noisy than a playout, so the same rule settles sooner. The new search rule must fix this.

**What this doesn't show:**
- **Whether the edge lasts with a long think.** It was smaller at 0.5 s than at 0.1 s, though 160 games can't prove that it shrinks.
  Play thinks for many seconds. Measure this again before the final match.
- The regret-fixed search wasn't played.

The tools and games are in `.tmp/047-step2` (`gen.py`, `train.py`, `agree.py`, `match.py`, `variety.py`), a scratch copy of the Rust
code; no engine code changed.

## Gaps

- **A net can lean on teams it knows.** Its edge in judging fell by more than half on an unseen team. Self-play needs more than
  these 16 teams.
