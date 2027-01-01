"""The team-preview search (spec 017): which four of its six the engine brings, and in what order. The list of brings is
defined here, once, and sent to the Rust search. A bring is four indexes into a team, leads first."""
from __future__ import annotations

import itertools
import json
import threading

from .. import rustbin
from ..engine.errors import Unsupported
from . import native, slot


TWO_KEEPS = .1      # two a side, the share of the top bring's that another needs to be drawn (071)


def brings(count, size=4):
    """Every bring of a team of `count` Pokémon: which four (15 of six), which two of them lead (6), and which of the
    other two comes in first (2): 180 for six. Each is [lead, lead, first on the bench, last]. `size` 2 brings only the
    leads (048): 15 for six."""
    out = []
    for four in itertools.combinations(range(count), size):
        for leads in itertools.combinations(four, 2):
            rest = [i for i in four if i not in leads]
            if not rest:                            # two a side: both lead, and nobody waits (048)
                out.append([*leads])
            for first in rest:
                out.append([*leads, first, *[i for i in rest if i != first]])
    return out


class PreviewPair:
    """A bring: its share of the mix, how often it was played and what it came to, and its `worth`, my mean result with it
    against the other side's mix."""
    __slots__ = ("bring", "p", "n", "total", "worth")

    def __init__(self, bring, p, n, total, worth):
        self.bring, self.p, self.n, self.total, self.worth = bring, p, n, total, worth

    @property
    def score(self):
        return self.total / self.n if self.n else None


class PreviewResult:
    def __init__(self, line, mine, theirs):
        self.value, self.iterations, self.seconds = line["value"], line["iterations"], line["seconds"]
        self.of = line.get("of")                    # two a side: how many short searches there are to do
        self.widened = line.get("widened", 0)       # judged by "grow": how many times it has tried every bring off its list
        self.rows = [PreviewPair(b, **r) for b, r in zip(mine, line["rows"])]
        self.cols = [PreviewPair(b, **r) for b, r in zip(theirs, line["cols"])]


def plays(result, seed, size=4):
    """(which of the engine's brings it plays, how many contended), by the play rule (016). Two a side the mix is the best
    one for a table of every pairing, so any bring with a tenth of the top share contends, not half (071)."""
    return slot.plays([c.p for c in result.cols], seed, TWO_KEEPS if size == 2 else slot.KEEPS)


class PreviewSearch:
    """A preview search running in its own process, for `budget` seconds or `iterations`, or until `stop`. Two a side it
    judges each pairing by short turn searches, which `iterations` then counts (071); four a side it plays quick games.
    `judge` "grow" judges four a side by short turn searches too, on a shortlist that it widens (076).
    `known`: my bring, when the engine is told it (072); otherwise it weighs all that my six could bring. `wait()` and
    `stop()` give its result; stopped after N games it is what a search of N games gives."""

    def __init__(self, my_sets, its_sets, budget=60.0, iterations=None, seed=0, binary=None, size=4, known=None,
                 judge=None):
        self.mine = [known] if known else brings(len(my_sets), size)
        self.theirs = brings(len(its_sets), size)
        item = {"engine": "preview", "teams": [my_sets, its_sets], "brings": [self.mine, self.theirs], "budget": budget,
                "iterations": iterations, "mcts_seed": seed, "until_stopped": True,
                "judge": judge or ("search" if size == 2 else None)}
        self.budget, self.iterations, self.result = budget, iterations, None
        self.latest = None                          # the result as it stood when last asked how far it was
        self._one = threading.Lock()                # the page asks how far it is while Start may be stopping it
        self.session = rustbin.Session("mcts", item, binary or rustbin.BINARY)

    def _finish(self, line):
        if line is None:
            raise rustbin.RustUnavailable("champions-rs ended without a result")
        if "error" in line:
            raise Unsupported(line["error"])
        self.result = self.latest = PreviewResult(line, self.mine, self.theirs)
        return self.result

    def progress(self):
        """(how much of it is done, 1 once it has ended, and the games played so far, or two a side the short searches)."""
        with self._one:
            if self.result is None:
                line, seconds = self.session.peek()
                if line.get("stopped_by") == "peek":
                    self.latest = PreviewResult(line, self.mine, self.theirs)
                    if "part" in line:              # by short searches (071): it ends when they are all done, or the budget is
                        done = line["part"] if self.iterations else max(line["part"], seconds / self.budget)
                    else:
                        done = line["iterations"] / self.iterations if self.iterations else seconds / self.budget
                    return min(done, .999), line["iterations"]          # 1 only once it has ended
                self._finish(self.session.stop()[0])
            return 1.0, self.result.iterations

    def stop(self):
        """Its result as it stands now."""
        with self._one:
            return self.result or self._finish(self.session.stop()[0])

    def wait(self):
        with self._one:
            if self.result is None:
                text = self.session.proc.stdout.readline()
                self.session.final = json.loads(text) if text.strip() else None
                self._finish(self.session.stop()[0])
            return self.result

    def kill(self):
        if self.result is None:
            self.session.kill()


def solve_preview(my_sets, its_sets, budget=60.0, iterations=None, seed=0, size=4, known=None):
    """The preview search to its end, as a PreviewResult."""
    return PreviewSearch(my_sets, its_sets, budget, iterations, seed, size=size, known=known).wait()
