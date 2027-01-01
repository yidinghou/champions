"""The Rust search, the one way Python reaches it: the per-slot search, the engine in play (spec 016). Every call is its
own process, so searches never wait on each other.

The binary is built by `rustbin.build`, which the play page runs at startup; this module only runs it."""
from __future__ import annotations

import json
import select
import threading
import time

from .. import rustbin
from ..engine.actions import from_dict
from ..engine.errors import Unsupported
from ..engine.replay import snapshot


class SlotPair:
    """One side's pick for all of its slots: `choices` (in slot order), its `p` share of that side's mix, and how it did
    over the `n` iterations that played it (`total` of their results, from Player 1's side)."""
    __slots__ = ("choices", "p", "n", "total", "in_set")

    def __init__(self, choices, p, n, total, in_set=None):
        self.choices, self.p, self.n, self.total = choices, p, n, total
        self.in_set = in_set            # a search that drew their sets: per choice, the share of draws that held it (029)

    @property
    def score(self):
        return self.total / self.n if self.n else None


class SlotResult:
    """What the per-slot search found at its root. `rows` are Player 1's pairs and `cols` Player 2's, each a SlotPair
    with its share; `cells` is {(row, col): (tries, total)} for the pairs that met; `value` is the mean result of the
    search, from Player 1's side."""

    def __init__(self, line):
        self.value, self.iterations, self.seconds = line["value"], line["iterations"], line["seconds"]
        self.nodes, self.max_depth, self.playouts = line["nodes"], line["max_depth"], line["playouts"]
        self.options = [[[from_dict(c) for c in slot["options"]] for slot in side] for side in line["slots"]]

        held = [[slot.get("in_set") for slot in side] for side in line["slots"]]

        def pairs(side):
            def in_set(combo):
                if all(h is None for h in held[side]):
                    return None
                return [held[side][s][k] if held[side][s] is not None else 1.0 for s, k in enumerate(combo)]
            return [SlotPair([self.options[side][s][k] for s, k in enumerate(r["combo"])], r["p"], r["n"], r["total"],
                             in_set(r["combo"]))
                    for r in line["rows" if side == 0 else "cols"]]

        self.rows, self.cols = pairs(0), pairs(1)
        self.cells = {(r, c): (n, total) for r, c, n, total in line["cells"]}


def _slot_result(line):
    if "error" in line:
        raise Unsupported(line["error"])
    return SlotResult(line)


def solve_slot(battle, budget=5.0, iterations=None, seed=0, sets=None, sets_side=1):
    """Search `battle` with the per-slot search and return a SlotResult; the battle is not changed. The same seed and
    iterations give the same result. `sets`: per Pokémon of Player 2, None or [{w, set}] to draw from each iteration
    (spec 029)."""
    item = {"engine": "slot", "state": snapshot(battle.clone(record=False)), "budget": budget, "iterations": iterations,
            "policy": "random", "mcts_seed": seed}
    if sets is not None:
        item["sets"], item["sets_side"] = sets, sets_side
    try:
        (line,), _ = rustbin.run("mcts", [item], binary=rustbin.BINARY)
    except OSError as e:
        raise rustbin.RustUnavailable(f"champions-rs can't be run ({e.strerror or e}): build it with "
                                      "python3 -m champions.rustbin") from None
    return _slot_result(line)


BYTES_PER_SLOT_NODE = 13 * 1024     # the worst node measured (spec 016: 12.0 KB), so a cap holds


class SlotSearch:
    """A per-slot search left running. `stop()` ends it and gives its SlotResult; `peek()` reads it as it stands."""

    def __init__(self, session):
        self.session = session
        self.result = self.stopped_by = self.seconds = self.tree_mb = None

    def stop(self):
        if self.result is None:
            try:
                line, self.seconds, peak = self.session.stop()
            except OSError as e:
                raise rustbin.RustUnavailable(f"champions-rs can't be run ({e.strerror or e})") from None
            self.stopped_by, self.tree_mb = line.get("stopped_by", "stop"), peak / 1e6
            self.result = _slot_result(line)
        return self.result

    def peek(self):
        """(a SlotResult, "peek" or how the search ended, seconds so far); the search runs on exactly as it was."""
        if self.result is not None:
            return self.result, self.stopped_by, self.seconds
        try:
            line, seconds = self.session.peek()
        except OSError as e:
            raise rustbin.RustUnavailable(f"champions-rs can't be run ({e.strerror or e})") from None
        return _slot_result(line), line.get("stopped_by", "peek"), seconds

    def kill(self):
        self.session.kill()


class CountedSearch(SlotSearch):
    """A per-slot search of exactly `iterations`, with the numbers `solve_slot` gives, that can be read on its way
    (070). `stop()` and `peek()` wait for its end; `progress()` doesn't."""

    def __init__(self, battle, iterations, seed=0, sets=None):
        item = {"engine": "slot", "state": snapshot(battle.clone(record=False)), "until_stopped": True,
                "iterations": iterations, "policy": "random", "mcts_seed": seed}
        if sets is not None:
            item["sets"] = sets
        super().__init__(rustbin.Session("mcts", item))
        self._one = threading.Lock()                # the page reads it while a lock-in waits for its end
        self._dropped = False

    def _end(self):
        SlotSearch.stop(self)
        self.tree_mb = None
        if self.stopped_by != "fixed":
            raise rustbin.RustUnavailable(f"the search ended before its count ({self.stopped_by})")

    def progress(self):
        """(the result so far, "peek" or "fixed", seconds)."""
        with self._one:
            if self.result is None:
                found, by, seconds = SlotSearch.peek(self)
                if by == "peek":
                    return found, by, seconds
                self._end()
            return self.result, self.stopped_by, self.seconds

    def stop(self):
        while True:
            with self._one:
                if self._dropped:
                    raise rustbin.RustUnavailable("the search was dropped")
                # nothing is left to read but the final reply: a peek takes its own line, under this lock
                if self.result is None and select.select([self.session.proc.stdout], [], [], 0)[0]:
                    text = self.session.proc.stdout.readline()
                    self.session.final = json.loads(text) if text.strip() else None
                    self._end()
                if self.result is not None:
                    return self.result
            time.sleep(.002)

    def peek(self):
        return self.stop(), self.stopped_by, self.seconds

    def kill(self):
        with self._one:
            self._dropped = True
            if self.result is None:
                self.session.kill()


def start_slot(battle, budget=120.0, cap_mb=2000, seed=0, sets=None):
    """Start a per-slot search that runs until `stop()`, until its tree passes `cap_mb`, or for `budget` seconds."""
    item = {"engine": "slot", "state": snapshot(battle.clone(record=False)), "budget": budget, "until_stopped": True,
            "max_nodes": max(1, int(cap_mb * 1e6 // BYTES_PER_SLOT_NODE)), "policy": "random", "mcts_seed": seed}
    if sets is not None:
        item["sets"] = sets
    return SlotSearch(rustbin.Session("mcts", item))
