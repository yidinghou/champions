"""All randomness goes through here so a game is a function of (teams, seed, choices)."""
from __future__ import annotations

import random


class Rng:
    def __init__(self, seed=0):
        self.seed = seed
        self._r = random.Random(seed)
        self.sink = None  # set by Battle: called as sink(kind, **data) to log each draw

    at = None   # (user ref, target ref) of the draw being made, set by the move pipeline for a real game's record

    def send(self, mon, bench, default):
        """Who takes `mon`'s place when a move or item switches it out: `default`, the game's own pick. Only a TellingRng
        asks the record. Draws nothing."""
        return default

    def aim(self, user=None, target=None):
        """Say who the next draws are about. Only a TellingRng reads it."""
        self.at = (getattr(user, "ref", None), getattr(target, "ref", None)) if user is not None else None

    def _note(self, label, value):
        if self.sink:
            self.sink("rng", label=label, value=value)
        return value

    def randint(self, a, b, label="randint"):
        return self._note(label, self._r.randint(a, b))

    def chance(self, pct, label="chance"):
        """True with probability pct/100. pct >= 100 never draws (no randomness consumed)."""
        if pct >= 100:
            return True
        return self._note(label, self._r.random() * 100 < pct) is True

    def choice(self, seq, label="choice"):
        return seq[self.randint(0, len(seq) - 1, label)]

    def clone(self):
        """Independent copy that continues the same stream. The sink is not copied."""
        c = self.__class__.__new__(self.__class__)
        c.__dict__.update(self.__dict__)
        c._r = random.Random.__new__(random.Random)   # skips Random()'s slow OS-entropy seeding
        c._r.setstate(self._r.getstate())
        c.sink = None
        return c

    def getstate(self):
        v, internal, g = self._r.getstate()
        return [v, list(internal), g]

    def setstate(self, st):
        v, internal, g = st
        self._r.setstate((v, tuple(internal), g))


class ForcedRng(Rng):
    """Replays a fixed list of outcomes (ints for randint, bools for chance). For tests."""

    def __init__(self, values=(), default=None):
        super().__init__(0)
        self.values = list(values)
        self.default = default

    def clone(self):
        c = super().clone()
        c.values = list(self.values)
        return c

    def _next(self, label):
        if self.values:
            return self.values.pop(0)
        if self.default is not None:
            return self.default
        raise AssertionError(f"ForcedRng ran out of values at {label!r}")

    def randint(self, a, b, label="randint"):
        v = self._next(label)
        return self._note(label, max(a, min(b, int(v))))

    def chance(self, pct, label="chance"):
        if pct >= 100:
            return True
        return self._note(label, bool(self._next(label)))


class LabeledRng(Rng):
    """Forced outcomes chosen by label prefix, for catalogue cases.

    rolls: {"accuracy": [False], "crit": [True]} - each key is a label prefix with a queue of outcomes.
    Once a queue is empty (or no key matches) a default applies: damage rolls 100, crit False,
    speed ties pick the first, every other chance succeeds, every other randint takes its low end.
    """
    DEFAULTS = {"damage_roll": 100, "crit": False, "speed_tie": 0}

    def __init__(self, rolls=None):
        super().__init__(0)
        self.rolls = {k: list(v) for k, v in (rolls or {}).items()}

    def clone(self):
        c = super().clone()
        c.rolls = {k: list(v) for k, v in self.rolls.items()}
        return c

    def _take(self, label):
        for prefix, queue in self.rolls.items():
            if label.startswith(prefix) and queue:
                return True, queue.pop(0)
        for prefix, v in self.DEFAULTS.items():
            if label.startswith(prefix):
                return True, v
        return False, None

    def randint(self, a, b, label="randint"):
        ok, v = self._take(label)
        return self._note(label, max(a, min(b, int(v))) if ok else a)

    def chance(self, pct, label="chance"):
        if pct >= 100:
            return True
        ok, v = self._take(label)
        return self._note(label, bool(v) if ok else True)


def _buckets(a, b, k):
    """Split a..b into at most k contiguous groups of near-equal size.
    Returns [(representative value, probability)], the representative being the group's middle."""
    n = b - a + 1
    k = max(1, min(k, n))
    out, start = [], a
    for i in range(k):
        size = n // k + (1 if i < n % k else 0)
        out.append((start + (size - 1) // 2, size / n))
        start += size
    return out


class EnumRng(Rng):
    """Walks a decision tree instead of sampling, so a solver can enumerate chance outcomes.

    Each draw is a branch point with a list of (value, probability) outcomes. `prefix` holds the
    outcome index to take at each branch point in order; past the prefix it takes index 0. After a run,
    `trace` lists (n_outcomes, probabilities, chosen_index) per draw, which is what resolve() uses to
    schedule the other branches. Draws that are certain (chance >= 100, one-value ranges) are not branch points.

    buckets: {label prefix: k} - a randint under that label is split into k groups (see _buckets).
    dists:   {label prefix: [(value, prob), ...]} - an exact distribution that replaces the uniform one.
    """
    DEFAULT_BUCKETS = {"damage_roll": 4}
    DEFAULT_DISTS = {"hit_count": [(1, 0.35), (36, 0.35), (71, 0.15), (86, 0.15)]}  # 2/3/4/5 hits

    def __init__(self, prefix=(), buckets=None, dists=None):
        super().__init__(0)
        self.prefix = list(prefix)
        self.buckets = dict(self.DEFAULT_BUCKETS if buckets is None else buckets)
        self.dists = dict(self.DEFAULT_DISTS if dists is None else dists)
        self.trace = []

    def clone(self):
        c = super().clone()
        c.prefix, c.trace = list(self.prefix), list(self.trace)
        return c

    @property
    def probability(self):
        """Probability of the path taken so far."""
        p = 1.0
        for _, probs, idx in self.trace:
            p *= probs[idx]
        return p

    def _draw(self, label, outcomes):
        if len(outcomes) == 1:
            return outcomes[0][0]
        i = len(self.trace)
        idx = self.prefix[i] if i < len(self.prefix) else 0
        self.trace.append((len(outcomes), [p for _, p in outcomes], idx))
        return outcomes[idx][0]

    def randint(self, a, b, label="randint"):
        outcomes = None
        for prefix, d in self.dists.items():
            if label.startswith(prefix):
                outcomes = d
        if outcomes is None:
            k = next((k for p, k in self.buckets.items() if label.startswith(p)), b - a + 1)
            outcomes = _buckets(a, b, k)
        return self._note(label, max(a, min(b, self._draw(label, outcomes))))

    def chance(self, pct, label="chance"):
        if pct >= 100:
            return True
        if pct <= 0:
            return self._note(label, False)
        p = pct / 100
        return self._note(label, self._draw(label, [(True, p), (False, 1 - p)]))


class TellsTrace:
    """Dice that can be told whose ability Trace copied, of two foes that could give one (043): `told` holds
    {"trace|holder|n": the foe's slot}. Until told, it is whichever the dice pick. Each is kept in `draws`."""

    def traced(self, mon, foes):
        n = self._seen.get(("trace", mon.ref), 0)
        self._seen[("trace", mon.ref)] = n + 1
        key = f"trace|{mon.ref}|{n}"
        picked = self.choice(foes, "trace")
        told = next((f for f in foes if f[0] == self.told.get(key)), None)
        slot, foe = told or picked
        self.draws.append({"key": key, "user": mon.ref, "target": None, "kind": "trace", "text": "Traced", "value": slot,
                           "told": told is not None,
                           "options": [{"slot": s, "species": f.species, "ability": f.ability} for s, f in foes]})
        return foe


class OpeningRng(TellsTrace, Rng):
    """A watched game's opening: the seed's own dice, but for what I told of it (043)."""

    def __init__(self, seed, told=None):
        super().__init__(seed)
        self.told, self.draws, self._seen = dict(told or {}), [], {}

    def clone(self):
        c = super().clone()
        c.told, c.draws, c._seen = dict(self.told), list(self.draws), dict(self._seen)
        return c


class TellingRng(TellsTrace, Rng):
    """A real game's record (spec 021): the outcomes the player told, and the likely way for everything else. Each draw is
    keyed `label|user|target|n` (n counts the same draw earlier this turn) and kept in `draws` for the page to ask about.
    Likely: a chance of 50% or more happens, a damage roll is 93, a 2-5 hit move hits 3 times; any other draw takes its
    low end and a choice its first."""
    HITS = {2: 1, 3: 36, 4: 71, 5: 86}              # hit_count's draw (1-100) for each count
    KIND = (("accuracy", "chance"), ("crit", "chance"), ("secondary", "chance"), ("protect", "chance"),
            ("damage_roll", "roll"), ("hit_count", "hits"))
    TEXT = {"accuracy": "Hit", "crit": "Critical hit", "secondary": "Extra effect", "protect": "Protect worked",
            "damage_roll": "Damage roll", "hit_count": "Hits", "protect:allyswitch": "Ally Switch worked",
            "allout": "All out: twice the power"}
    LIKELY_ROLL, LIKELY_HITS = 93, 3

    def __init__(self, told=None):
        super().__init__(0)
        self.told = self.expand_hits(told or {})
        self.draws, self._seen = [], {}

    @staticmethod
    def expand_hits(told):
        """A move that rolls to hit before each hit (Population Bomb, Triple Axel) is told as one count: `hits:MOVE|user|
        target|n` = k, where n - 1 is its first roll at that target. The first k rolls land and the next one misses (k = 0:
        it missed); this overrides each roll told on its own."""
        out = dict(told)
        for key, k in told.items():
            if not key.startswith("hits:"):
                continue
            label, user, target, n = key.split("|")
            acc, n, k = "accuracy:" + label[len("hits:"):], int(n) - 1, max(0, int(k))
            for j in range(k):
                out[f"{acc}|{user}|{target}|{n + j}"] = True
            out[f"{acc}|{user}|{target}|{n + k}"] = False
        return out

    def clone(self):
        c = super().clone()
        c.told, c.draws, c._seen = dict(self.told), list(self.draws), dict(self._seen)
        return c

    def _key(self, label):
        user, target = self.at or (None, None)
        return f"{label}|{user}|{target}|{self._seen.get((label, user, target), 0)}", (label, user, target)

    def _record(self, key, slot, label, kind, value, **extra):
        self._seen[slot] = self._seen.get(slot, 0) + 1
        base = label.split(":")[0]
        user, target = self.at or (None, None)
        self.draws.append({"key": key, "user": user, "target": target, "kind": kind,
                           "text": self.TEXT.get(label) or self.TEXT.get(base, base) + (f" ({label.split(':', 1)[1]})" if ":" in label else ""),
                           "value": value, "told": key in self.told, **extra})

    def ask(self, key, text, likely, user):
        """A yes or no the record answers that is no die of the engine's: could it move, did Sucker Punch work (spec 023)."""
        value = bool(self.told.get(key, likely))
        self.draws.append({"key": key, "user": user, "target": None, "kind": "chance", "text": text,
                           "value": value, "told": key in self.told})
        return value

    def able(self, mon, likely):
        """Was `mon`, asleep, frozen, paralyzed or confused, able to move? Asked once, instead of those dice."""
        return self.ask(f"able|{mon.ref}", "Able to move?", likely, mon.ref)

    def chance(self, pct, label="chance"):
        if pct >= 100:
            return True
        key, slot = self._key(label)
        value = bool(self.told[key]) if key in self.told else pct >= 50
        self._record(key, slot, label, "chance", value, pct=pct)
        return self._note(label, value)

    def randint(self, a, b, label="randint"):
        base = label.split(":")[0]
        if base not in ("damage_roll", "hit_count"):
            return self._note(label, a)
        key, slot = self._key(label)
        told = self.told.get(key)
        if base == "damage_roll":
            value = max(a, min(b, int(told))) if told is not None else self.LIKELY_ROLL
            self._record(key, slot, label, "roll", value)
            return self._note(label, value)
        hits = max(2, min(5, int(told))) if told is not None else self.LIKELY_HITS
        self._record(key, slot, label, "hits", hits)
        return self._note(label, self.HITS[hits])

    def choice(self, seq, label="choice"):
        return seq[0]

    def send(self, mon, bench, default):
        slot = ("switch", mon.ref)
        n = self._seen.get(slot, 0)
        self._seen[slot] = n + 1
        key = f"switch|{mon.ref}|{n}"
        told = self.told.get(key)
        value = told if told in bench else default
        self.draws.append({"key": key, "user": mon.ref, "target": mon.ref, "kind": "switch", "text": "Came in",
                           "value": value, "told": told in bench, "options": list(bench)})
        return value
