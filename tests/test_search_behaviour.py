"""What a search in play must do (spec 047): find the one play that is sure to win, whatever a net tells it first."""
import unittest

from champions import rustbin
from champions.engine.replay import snapshot
from champions.solver import native
from champions.solver.actions import describe
from tests.known_positions import POSITIONS, only_sure_win
from tests.rust_support import needs_rust

ITERATIONS = 3000


def top_play(battle, result):
    return describe(battle, max(result.rows, key=lambda pair: pair.p).choices)


def alphazero(battle, prior=None):
    """AlphaZero with a stand-in net: playouts judge positions, and `prior` is [side][slot][weight per option], in the order
    the search lists its options; None is an even net."""
    item = {"engine": "alphazero", "state": snapshot(battle.clone(record=False)), "iterations": ITERATIONS, "mcts_seed": 1,
            "policy": "random", "prior": prior}
    (line,), _ = rustbin.run("mcts", [item], binary=rustbin.BINARY)
    return native._slot_result(line)


class Answers(unittest.TestCase):
    """The positions themselves: exactly one play is sure to win, proven by every outcome."""


def _proof(name):
    _, answer, turns, start = POSITIONS[name]

    def test(self):
        self.assertEqual(only_sure_win(start(), turns), ([answer], []))
    return test


for _name in POSITIONS:
    setattr(Answers, "test_" + _name.replace(" ", "_"), _proof(_name))


@needs_rust
class PerSlotSearch(unittest.TestCase):
    def test_it_finds_every_answer(self):
        for name, (_, answer, _, start) in POSITIONS.items():
            with self.subTest(name):
                battle = start()
                self.assertEqual(top_play(battle, native.solve_slot(battle, iterations=ITERATIONS, seed=1)), answer)


@needs_rust
class AlphaZero(unittest.TestCase):
    """Written before the search: each is expected to fail until it is built, and then the marks come off."""

    @unittest.expectedFailure
    def test_it_finds_every_answer_with_an_even_net(self):
        for _, answer, _, start in POSITIONS.values():
            battle = start()
            self.assertEqual(top_play(battle, alphazero(battle)), answer)

    @unittest.expectedFailure
    def test_it_finds_every_answer_when_the_net_calls_it_terrible(self):
        for _, answer, _, start in POSITIONS.values():
            battle = start()
            options = native.solve_slot(battle, iterations=1, seed=1).options
            right = next(pair.choices for pair in native.solve_slot(battle, iterations=ITERATIONS, seed=1).rows
                         if describe(battle, pair.choices) == answer)
            prior = [[[0.001 if choice in right else 1.0 for choice in slot] for slot in side] for side in options]
            self.assertEqual(top_play(battle, alphazero(battle, prior)), answer)


if __name__ == "__main__":
    unittest.main()
