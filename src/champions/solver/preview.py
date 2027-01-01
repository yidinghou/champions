"""The team-preview search (spec 017): which four of its six the engine brings, and in what order. The list of brings is
defined here, once, and sent to the Rust search. A bring is four indexes into a team, leads first."""
from __future__ import annotations

import itertools
import json
import subprocess

from .. import rustbin
from ..engine.errors import Unsupported
from . import native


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
    __slots__ = ("bring", "p", "n", "total")

    def __init__(self, bring, p, n, total):
        self.bring, self.p, self.n, self.total = bring, p, n, total

    @property
    def score(self):
        return self.total / self.n if self.n else None


class PreviewResult:
    def __init__(self, line, mine, theirs):
        self.value, self.iterations, self.seconds = line["value"], line["iterations"], line["seconds"]
        self.rows = [PreviewPair(b, **r) for b, r in zip(mine, line["rows"])]
        self.cols = [PreviewPair(b, **r) for b, r in zip(theirs, line["cols"])]


class PreviewSearch:
    """A preview search running in its own process, for `budget` seconds or `iterations`. `wait()` gives its result."""

    def __init__(self, my_sets, its_sets, budget=60.0, iterations=None, seed=0, binary=None, size=4):
        self.mine, self.theirs = brings(len(my_sets), size), brings(len(its_sets), size)
        item = {"engine": "preview", "teams": [my_sets, its_sets], "brings": [self.mine, self.theirs], "budget": budget,
                "iterations": iterations, "mcts_seed": seed}
        self.budget, self.iterations, self.result = budget, iterations, None
        try:
            self.proc = subprocess.Popen([str(binary or rustbin.BINARY), "mcts", "-"], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        except OSError as e:
            raise rustbin.RustUnavailable(f"champions-rs can't be run ({e.strerror or e}): build it with "
                                          "python3 -m champions.rustbin") from None
        self.proc.stdin.write(json.dumps([item]) + "\n")
        self.proc.stdin.close()
        self.proc.stdin = None      # communicate() and kill() flush a set stdin, and Python 3.12 refuses a closed one (017)

    def wait(self):
        if self.result is None:
            out, err = self.proc.communicate()
            if self.proc.returncode:
                raise rustbin.RustUnavailable(f"champions-rs failed (exit {self.proc.returncode}): {err.strip()[-300:]}")
            line = json.loads(out.strip().splitlines()[-1])
            if "error" in line:
                raise Unsupported(line["error"])
            self.result = PreviewResult(line, self.mine, self.theirs)
        return self.result

    def kill(self):
        if self.proc.returncode is None:
            self.proc.kill()
            self.proc.communicate()


def solve_preview(my_sets, its_sets, budget=60.0, iterations=None, seed=0, size=4):
    """The preview search to its end, as a PreviewResult."""
    return PreviewSearch(my_sets, its_sets, budget, iterations, seed, size=size).wait()
