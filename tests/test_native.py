"""The bridge to the Rust search: budgets, and clear errors."""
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
from champions.engine.replay import snapshot
from champions.explore import cases, play_cli
from champions.solver import native
from champions.solver.rollout import random_choices
from tests.rust_support import needs_rust


def position(turns, seed=1):
    battle = cases.build(cases.DEFAULT_TEAMS, seed, "defaults")
    rnd = random.Random(seed)
    for _ in range(turns):
        game.play_turn(battle, random_choices(battle, 0, rnd) + random_choices(battle, 1, rnd))
    return battle


@needs_rust
class Bridge(unittest.TestCase):
    def test_a_finished_battle_has_nothing_to_search(self):
        battle = position(0)
        battle.winner = 1
        result = native.solve_slot(battle, iterations=5)
        self.assertEqual((result.value, result.iterations), (-1.0, 0))

    def test_a_time_budget_is_kept(self):
        result = native.solve_slot(position(0), budget=0.3)
        self.assertGreater(result.iterations, 50)
        self.assertLess(result.seconds, 1.0)

    def test_what_rust_does_not_know_is_unsupported_and_named(self):
        battle = position(0)
        battle.sides[0].team[0].volatiles["smackdown"] = True
        with self.assertRaisesRegex(Unsupported, "volatile not modeled: smackdown"):
            native.solve_slot(battle, iterations=5)

    def test_a_bad_request_is_an_error_that_names_it(self):
        item = {"engine": "slot", "state": snapshot(position(0).clone(record=False)), "iterations": 5}
        unnamed = {k: v for k, v in item.items() if k != "engine"}
        lines, _ = rustbin.run("mcts", [{**item, "policy": "clever"}, {**item, "engine": "joint"}, unnamed],
                               binary=rustbin.BINARY)
        self.assertEqual([line["error"] for line in lines],
                         ["unknown playout policy: clever", "unknown search engine: joint",
                          "a search names its engine: slot or preview"])


class Failures(unittest.TestCase):
    def test_a_crashed_binary_is_quoted(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "champions-rs"
            binary.write_text("#!/bin/sh\necho 'thread main panicked: boom' >&2\nexit 101\n")
            os.chmod(binary, binary.stat().st_mode | stat.S_IEXEC)
            with mock.patch.object(rustbin, "BINARY", binary), \
                    self.assertRaisesRegex(rustbin.RustUnavailable, r"exit 101.*panicked: boom"):
                native.solve_slot(position(0), iterations=5)

    def test_a_missing_binary_says_how_to_build_it(self):
        with mock.patch.object(rustbin, "BINARY", Path("/nowhere/champions-rs")), \
                self.assertRaisesRegex(rustbin.RustUnavailable, "python3 -m champions.rustbin"):
            native.solve_slot(position(0), iterations=5)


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
