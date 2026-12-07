"""What the engine plays from the per-slot search (spec 016). One definition: play, replay, the team-preview search and
the measuring scripts all use it."""
import random

CONTENDING = 0.5        # a pair within this fraction of the top pair's share is a contender


def contenders(shares):
    """The indexes of the pairs the engine may play: its top pair, and every pair with at least half its share."""
    top = max(shares)
    return [k for k, p in enumerate(shares) if p >= top * CONTENDING]


def plays(shares, seed):
    """(the pair the engine plays, how many contended). Its top pair when no other has half its share; else a draw among
    the contenders by share, with the turn's seed: the first whose running share passes the seed's first random number."""
    chosen = contenders(shares)
    total = sum(shares[k] for k in chosen)
    x, run = random.Random(seed).random() * total, 0.0
    for k in chosen:
        run += shares[k]
        if x < run:
            return k, len(chosen)
    return chosen[-1], len(chosen)
