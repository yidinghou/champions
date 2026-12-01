"""The Rust search's stop mode: a search left running, and ended on request, equals a fixed-iteration search."""
import time
import unittest

from champions.solver import native
from tests.rust_support import needs_rust
from tests.test_native import fields, position


@needs_rust
class StopMode(unittest.TestCase):
    def test_a_stop_gives_exactly_what_a_fixed_count_gives(self):
        for turns, seed in ((0, 0), (2, 3), (4, 1)):
            with self.subTest(turns=turns):
                battle = position(turns)
                search = native.start_mcts(battle, seed=seed)
                time.sleep(0.15)
                stopped = search.stop()
                self.assertEqual(search.stopped_by, "stop")
                self.assertGreater(stopped.stats.iterations, 0)
                fixed = native.solve_mcts(battle, iterations=stopped.stats.iterations, seed=seed)
                self.assertEqual(fields(stopped), fields(fixed))

    def test_it_stops_itself_at_the_node_cap_and_stays_under_it(self):
        battle = position(0)
        search = native.start_mcts(battle, cap_mb=30)
        time.sleep(6)                                   # long enough to fill 30 MB at 27 KB a node
        started = time.monotonic()
        search.stop()
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(search.stopped_by, "nodes")
        self.assertLess(search.tree_mb, 30 + 60)        # the cap, plus the process's own base

    def test_it_stops_at_its_budget(self):
        search = native.start_mcts(position(0), budget=0.3)
        time.sleep(1)
        search.stop()
        self.assertEqual(search.stopped_by, "budget")

    def test_a_stop_at_once_still_runs_one_iteration(self):
        search = native.start_mcts(position(0))
        self.assertGreaterEqual(search.stop().stats.iterations, 1)


if __name__ == "__main__":
    unittest.main()
