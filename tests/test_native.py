"""The bridge to the Rust search: the same result as the Python search, field for field, and clear errors."""
import dataclasses
import os
import random
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from champions import rustbin
from champions.engine import game
from champions.engine.errors import Unsupported
from champions.explore import cases, play_cli
from champions.solver import mcts, native
from champions.solver.rollout import ROOT, TOURNAMENT_ROOT, random_choices
from tests.rust_support import needs_rust


class Inline:
    """Stands in for the process pool: the same tasks, one after another."""

    def submit(self, fn, *args):
        done = fn(*args)
        return mock.Mock(result=lambda: done)


def position(turns, seed=1):
    battle = cases.build(cases.DEFAULT_TEAMS, seed, "defaults")
    rnd = random.Random(seed)
    for _ in range(turns):
        game.play_turn(battle, random_choices(battle, 0, rnd) + random_choices(battle, 1, rnd))
    return battle


def fields(result):
    out = dataclasses.asdict(result.stats)
    out.pop("seconds")
    return {"value": result.value, "rows": result.rows, "cols": result.cols, "matrix": result.matrix,
            "row_mix": result.row_mix, "col_mix": result.col_mix, "row_actions": result.row_actions,
            "col_actions": result.col_actions, "label": result.label, "stats": out}


@needs_rust
class Bridge(unittest.TestCase):
    SETTINGS = [(0, {}), (2, {"policy": "greedy", "seed": 7}), (3, {"workers": 3, "root": TOURNAMENT_ROOT, "seed": 2}),
                (4, {"explore": 0.5, "seed": 11, "root": ROOT})]

    def test_it_gives_the_python_search_field_for_field(self):
        for turns, settings in self.SETTINGS:
            with self.subTest(turns=turns, **{k: v for k, v in settings.items() if k != "root"}):
                battle = position(turns)
                if battle.winner is not None:
                    self.fail("the position is over")
                with mock.patch.object(mcts, "get_pool", return_value=Inline()):
                    python = mcts.solve_mcts(battle, iterations=80, **settings)
                before = len(battle.log), battle.turn
                self.assertEqual(fields(native.solve_mcts(battle, iterations=80, **settings)), fields(python))
                self.assertEqual((len(battle.log), battle.turn), before)

    def test_a_battle_with_no_choices_gives_the_trivial_result(self):
        battle = position(0)
        battle.winner = 1
        rust, python = native.solve_mcts(battle, iterations=5), mcts.solve_mcts(battle, iterations=5)
        self.assertEqual(fields(rust), fields(python))
        self.assertEqual((rust.value, rust.rows), (-1.0, ["no choices"]))

    def test_a_time_budget_is_kept(self):
        r = native.solve_mcts(position(0), budget=0.3)
        self.assertGreater(r.stats.iterations, 50)
        self.assertLess(r.stats.seconds, 1.0)

    def test_what_rust_does_not_know_is_unsupported_and_named(self):
        battle = position(0)
        battle.sides[0].team[0].volatiles["smackdown"] = True
        with self.assertRaisesRegex(Unsupported, "volatile not modeled: smackdown"):
            native.solve_mcts(battle, iterations=5)
        with self.assertRaisesRegex(Unsupported, "unknown playout policy: clever"):
            native.solve_mcts(position(0), iterations=5, policy="clever")
        with self.assertRaisesRegex(Unsupported, "unknown root setting: pivots"):
            native.solve_mcts(position(0), iterations=5, root={"pivots": 1})


class Failures(unittest.TestCase):
    def test_a_crashed_binary_is_quoted(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "champions-rs"
            binary.write_text("#!/bin/sh\necho 'thread main panicked: boom' >&2\nexit 101\n")
            os.chmod(binary, binary.stat().st_mode | stat.S_IEXEC)
            with mock.patch.object(rustbin, "BINARY", binary), \
                    self.assertRaisesRegex(rustbin.RustUnavailable, r"exit 101.*panicked: boom"):
                native.solve_mcts(position(0), iterations=5)

    def test_a_missing_binary_says_how_to_build_it(self):
        with mock.patch.object(rustbin, "BINARY", Path("/nowhere/champions-rs")), \
                self.assertRaisesRegex(rustbin.RustUnavailable, "python3 -m champions.rustbin"):
            native.solve_mcts(position(0), iterations=5)


class Startup(unittest.TestCase):
    def test_the_play_page_does_not_open_without_a_search(self):
        why = rustbin.RustUnavailable("champions-rs isn't built and cargo isn't installed")
        with mock.patch.object(rustbin, "build", side_effect=why), mock.patch.object(play_cli, "serve") as serve, \
                mock.patch.object(play_cli.webbrowser, "open") as browser, \
                self.assertRaisesRegex(SystemExit, "isn't built and cargo isn't installed"):
            play_cli.main(["--case", "play-hint", "--port", "0"])
        serve.assert_not_called()
        browser.assert_not_called()



if __name__ == "__main__":
    unittest.main()
