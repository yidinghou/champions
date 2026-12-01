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


@needs_rust
class Peek(unittest.TestCase):
    def test_a_peek_is_exactly_a_fixed_count_search(self):
        for turns, seed in ((0, 0), (2, 3), (4, 1)):
            with self.subTest(turns=turns):
                battle = position(turns)
                search = native.start_mcts(battle, seed=seed)
                time.sleep(0.12)
                peeked, by, _ = search.peek()
                search.stop()
                self.assertEqual(by, "peek")
                fixed = native.solve_mcts(battle, iterations=peeked.stats.iterations, seed=seed)
                self.assertEqual(fields(peeked), fields(fixed))

    def test_peeking_changes_nothing(self):
        for k in (0, 1, 5):
            with self.subTest(peeks=k):
                battle = position(2)
                search = native.start_mcts(battle, seed=4)
                for _ in range(k):
                    time.sleep(0.03)
                    search.peek()
                time.sleep(0.05)
                stopped = search.stop()
                fixed = native.solve_mcts(battle, iterations=stopped.stats.iterations, seed=4)
                self.assertEqual(fields(stopped), fields(fixed))

    def test_later_peeks_have_more_iterations_and_a_peek_after_the_end_gives_the_final_reply(self):
        search = native.start_mcts(position(0), cap_mb=300)
        first, _, _ = search.peek()
        time.sleep(1.5)                                            # the cap (about 11,000 nodes) has stopped it by now
        late, by, _ = search.peek()
        self.assertEqual(by, "nodes")
        self.assertGreater(late.stats.iterations, first.stats.iterations)
        final = search.stop()
        self.assertEqual(fields(final), fields(late))              # the lock-in then uses that same result

    def test_more_than_one_worker_gives_well_formed_numbers(self):
        search = native.start_mcts(position(0), workers=3)
        time.sleep(0.2)
        peeked, by, _ = search.peek()
        search.stop()
        self.assertEqual(by, "peek")
        self.assertAlmostEqual(sum(peeked.row_mix), 1.0, places=6)
        self.assertAlmostEqual(sum(peeked.col_mix), 1.0, places=6)


if __name__ == "__main__":
    unittest.main()
