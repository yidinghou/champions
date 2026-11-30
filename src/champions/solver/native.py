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
