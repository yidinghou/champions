"""The Rust search, the one way Python reaches it. `solve_mcts` here is a drop-in for `mcts.solve_mcts`: the same
arguments, the same result, and at a fixed iteration count the same numbers (rust/compare.py checks that). The Python
search stays the reference. Every call is its own process, so searches never wait on each other.

The binary is built by `rustbin.build`, which the explorer runs at startup; this module only runs it."""
from __future__ import annotations

from .. import rustbin
from ..engine.actions import from_dict
from ..engine.errors import Unsupported
from ..engine.replay import snapshot
from .actions import describe
from .mcts import EXPLORE, MctsStats
from .rollout import ROOT, _trivial
from .search import Result


def solve_mcts(battle, budget=5.0, iterations=None, policy="random", seed=0, root=ROOT, workers=1, explore=EXPLORE):
    """Search `battle` in Rust and return a Result; the battle is not changed. The arguments are `mcts.solve_mcts`'s,
    except that policy must be a name. Raises Unsupported for a position or setting Rust can't search, and
    rustbin.RustUnavailable if the binary is missing or fails."""
    item = {"state": snapshot(battle.clone(record=False)), "budget": budget, "iterations": iterations,
            "policy": policy, "mcts_seed": seed, "root": root, "workers": workers, "explore": explore}
    try:
        (line,), _ = rustbin.run("mcts", [item], binary=rustbin.BINARY)
    except OSError as e:
        raise rustbin.RustUnavailable(f"champions-rs can't be run ({e.strerror or e}): build it with "
                                      "python3 -m champions.rustbin") from None
    if "error" in line:
        raise Unsupported(line["error"])
    return _result(battle, line, policy)


def _result(battle, line, policy):
    if line["iterations"] == 0:                         # no choices to search
        result = _trivial(battle)
        result.stats = MctsStats(0, 1, 0, 0.0, 0, 0, 0, [[0]])
        return result
    rows, cols = ([[from_dict(c) for c in combo] for combo in line[side]] for side in ("rows", "cols"))
    tries = [n for row in line["counts"] for n in row]
    stats = MctsStats(line["iterations"], line["nodes"], line["max_depth"], line["seconds"], line["playouts"],
                      min(tries), max(tries), line["counts"])
    return Result(line["value"], [describe(battle, r) for r in rows], [describe(battle, c) for c in cols],
                  line["matrix"], line["row_mix"], line["col_mix"], stats, rows, cols,
                  f"MCTS, {line['iterations']} iterations ({policy} playouts)")


BYTES_PER_NODE = 27 * 1024      # the worst tree node measured (spec 011), so a cap holds: a 150 MB cap peaked at 146 MB


class Search:
    """A search left running, with the same settings as `solve_mcts`. `stop()` ends it and gives its Result."""

    def __init__(self, battle, session):
        self.battle, self.session, self.policy = battle, session, session.policy
        self.result = self.stopped_by = self.seconds = self.tree_mb = None

    def stop(self):
        if self.result is None:
            try:
                line, self.seconds, peak = self.session.stop()
            except OSError as e:
                raise rustbin.RustUnavailable(f"champions-rs can't be run ({e.strerror or e})") from None
            if "error" in line:
                raise Unsupported(line["error"])
            self.stopped_by, self.tree_mb = line.get("stopped_by", "stop"), peak / 1e6
            self.result = _result(self.battle, line, self.policy)
        return self.result

    def peek(self):
        """The search as it stands, left running exactly as it was. Returns a Result with `iterations`, `seconds` and
        `stopped_by` ("peek", or how it ended if it already had)."""
        if self.result is not None:
            return self.result, self.stopped_by, self.seconds
        try:
            line, seconds = self.session.peek()
        except OSError as e:
            raise rustbin.RustUnavailable(f"champions-rs can't be run ({e.strerror or e})") from None
        if "error" in line:
            raise Unsupported(line["error"])
        return _result(self.battle, line, self.policy), line.get("stopped_by", "peek"), seconds

    def kill(self):
        self.session.kill()


def start_mcts(battle, budget=120.0, cap_mb=2000, policy="random", seed=0, root=ROOT, workers=1, explore=EXPLORE):
    """Start a search that runs until `Search.stop()`, until a worker's tree would pass `cap_mb`, or for `budget`
    seconds. Raises Unsupported or RustUnavailable as `solve_mcts` does."""
    item = {"state": snapshot(battle.clone(record=False)), "budget": budget, "until_stopped": True,
            "max_nodes": max(1, int(cap_mb * 1e6 // BYTES_PER_NODE)), "policy": policy, "mcts_seed": seed,
            "root": root, "workers": workers, "explore": explore}
    session = rustbin.Session("mcts", item)
    session.policy = policy
    return Search(battle, session)


# ---- the per-slot search: the engine in play (spec 016) ----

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


def start_slot(battle, budget=120.0, cap_mb=2000, seed=0, sets=None):
    """Start a per-slot search that runs until `stop()`, until its tree passes `cap_mb`, or for `budget` seconds."""
    item = {"engine": "slot", "state": snapshot(battle.clone(record=False)), "budget": budget, "until_stopped": True,
            "max_nodes": max(1, int(cap_mb * 1e6 // BYTES_PER_SLOT_NODE)), "policy": "random", "mcts_seed": seed}
    if sets is not None:
        item["sets"] = sets
    return SlotSearch(rustbin.Session("mcts", item))
