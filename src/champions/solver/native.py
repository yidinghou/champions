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
