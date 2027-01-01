"""The per-slot search (spec 016) by its own properties: the same seed and count give the same result, a stop at N
iterations equals an N-iteration search, a peek changes nothing, and it only offers legal pairs."""
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from champions.solver import native, slot
from champions.solver.actions import refusal
from tests.rust_support import needs_rust
from tests.test_native import position
from tests.test_rollout import protect_or_lose, won_singles


def fields(result):
    return {"value": result.value, "iterations": result.iterations,
            "rows": [(p.p, p.n, p.total) for p in result.rows], "cols": [(p.p, p.n, p.total) for p in result.cols],
            "cells": sorted(result.cells.items())}


class PlayRule(unittest.TestCase):
    def test_the_top_pair_plays_when_no_other_has_half_its_share(self):
        for seed in range(20):
            self.assertEqual(slot.plays([0.6, 0.29, 0.11], seed), (0, 1))

    def test_contenders_are_the_pairs_with_half_the_top_pairs_share(self):
        self.assertEqual(slot.contenders([0.1, 0.4, 0.2, 0.3]), [1, 2, 3])
        self.assertEqual(slot.contenders([0.4, 0.2]), [0, 1])

    def test_it_draws_among_the_contenders_by_share_and_the_seed_decides(self):
        picks = [slot.plays([0.5, 0.3, 0.2], seed) for seed in range(300)]
        self.assertEqual({n for _, n in picks}, {2})                       # 0.2 is under half of 0.5
        self.assertNotIn(2, [k for k, _ in picks])
        self.assertEqual(picks, [slot.plays([0.5, 0.3, 0.2], seed) for seed in range(300)])
        share = sum(1 for k, _ in picks if k == 0) / len(picks)
        self.assertAlmostEqual(share, 0.5 / 0.8, delta=0.08)


@needs_rust
class SlotSearch(unittest.TestCase):
    def test_the_same_seed_and_count_give_the_same_result(self):
        for turns, seed in ((0, 0), (2, 3), (4, 1)):
            with self.subTest(turns=turns):
                battle = position(turns)
                self.assertEqual(fields(native.solve_slot(battle, iterations=300, seed=seed)),
                                 fields(native.solve_slot(battle, iterations=300, seed=seed)))

    def test_another_seed_gives_another_result(self):
        battle = position(0)
        self.assertNotEqual(fields(native.solve_slot(battle, iterations=300, seed=1)),
                            fields(native.solve_slot(battle, iterations=300, seed=2)))

    def test_it_doesnt_change_the_battle(self):
        battle = position(2)
        before = len(battle.log), battle.turn
        native.solve_slot(battle, iterations=100)
        self.assertEqual((len(battle.log), battle.turn), before)

    def test_it_offers_only_legal_pairs_with_shares_that_sum_to_one(self):
        for turns in (0, 2, 4):
            with self.subTest(turns=turns):
                battle = position(turns)
                result = native.solve_slot(battle, iterations=200)
                for side, pairs in enumerate((result.rows, result.cols)):
                    self.assertAlmostEqual(sum(p.p for p in pairs), 1.0)
                    for pair in pairs:
                        self.assertIsNone(refusal(battle, pair.choices))
                tries = sum(n for n, _ in result.cells.values())
                self.assertEqual(tries, sum(p.n for p in result.rows))
                self.assertEqual(tries, sum(p.n for p in result.cols))

    def test_a_pair_is_scored_by_what_its_iterations_came_to(self):
        result = native.solve_slot(position(0), iterations=400)
        tried = [p for p in result.rows if p.n]
        self.assertTrue(tried)
        for pair in tried:
            self.assertTrue(-1.0 <= pair.score <= 1.0)
        self.assertAlmostEqual(sum(p.total for p in tried) / sum(p.n for p in tried), result.value, places=6)

    def test_every_option_is_searched_not_a_shortlist(self):
        battle = position(0)
        result = native.solve_slot(battle, iterations=50)
        from champions.solver.actions import slot_choices
        per = sorted(slot_choices(battle, 0).items())
        self.assertEqual([sorted(map(repr, opts)) for opts in result.options[0]],
                         [sorted(map(repr, opts)) for _, opts in per])

    def test_a_won_position_is_worth_plus_or_minus_one(self):
        self.assertEqual(native.solve_slot(won_singles(False), iterations=20).value, 1.0)
        self.assertEqual(native.solve_slot(won_singles(True), iterations=20).value, -1.0)

    def test_it_finds_protect(self):
        result = native.solve_slot(protect_or_lose(), iterations=300, seed=1)
        self.assertEqual({p.choices[0].move: p.score for p in result.rows}, {"protect": 1.0, "gigadrain": -1.0})
        self.assertEqual(max(result.rows, key=lambda p: p.p).choices[0].move, "protect")

    def test_more_than_one_worker_is_refused(self):
        from champions.engine.errors import Unsupported
        from champions.engine.replay import snapshot
        from champions import rustbin
        item = {"engine": "slot", "state": snapshot(position(0).clone(record=False)), "iterations": 5, "workers": 2}
        (line,), _ = rustbin.run("mcts", [item], binary=rustbin.BINARY)
        self.assertIn("one worker", line["error"])


@needs_rust
class StopAndPeek(unittest.TestCase):
    def test_a_stop_gives_exactly_what_a_fixed_count_gives(self):
        for turns, seed in ((0, 0), (2, 3), (4, 1)):
            with self.subTest(turns=turns):
                battle = position(turns)
                search = native.start_slot(battle, seed=seed)
                time.sleep(0.15)
                stopped = search.stop()
                self.assertEqual(search.stopped_by, "stop")
                self.assertGreater(stopped.iterations, 0)
                fixed = native.solve_slot(battle, iterations=stopped.iterations, seed=seed)
                self.assertEqual(fields(stopped), fields(fixed))

    def test_a_peek_is_exactly_a_fixed_count_search(self):
        for turns, seed in ((0, 0), (2, 3), (4, 1)):
            with self.subTest(turns=turns):
                battle = position(turns)
                search = native.start_slot(battle, seed=seed)
                time.sleep(0.12)
                peeked, by, _ = search.peek()
                search.stop()
                self.assertEqual(by, "peek")
                fixed = native.solve_slot(battle, iterations=peeked.iterations, seed=seed)
                self.assertEqual(fields(peeked), fields(fixed))

    def test_peeking_changes_nothing(self):
        for k in (0, 1, 5):
            with self.subTest(peeks=k):
                battle = position(2)
                search = native.start_slot(battle, seed=4)
                for _ in range(k):
                    time.sleep(0.03)
                    search.peek()
                time.sleep(0.05)
                stopped = search.stop()
                fixed = native.solve_slot(battle, iterations=stopped.iterations, seed=4)
                self.assertEqual(fields(stopped), fields(fixed))

    def test_it_stops_itself_at_its_budget_and_at_the_node_cap(self):
        search = native.start_slot(position(0), budget=0.3)
        time.sleep(1)
        search.stop()
        self.assertEqual(search.stopped_by, "budget")
        search = native.start_slot(position(0), cap_mb=30)
        time.sleep(1.5)
        search.stop()
        self.assertEqual(search.stopped_by, "nodes")
        self.assertLess(search.tree_mb, 30 + 60)        # the cap, plus the process's own base

    def test_the_tree_keeps_to_its_cap(self):
        search = native.start_slot(position(0), cap_mb=100)
        while search.peek()[1] == "peek":
            time.sleep(0.2)
        search.stop()
        self.assertEqual(search.stopped_by, "nodes")
        self.assertLess(search.tree_mb, 105)               # the program itself takes a few MB

    def test_a_fixed_count_can_be_read_on_its_way_and_ends_the_same(self):
        plain = native.solve_slot(position(0), iterations=30_000, seed=3)
        search, seen = native.CountedSearch(position(0), 30_000, seed=3), []
        while True:
            found, by, _ = search.progress()
            if by != "peek":
                break
            seen.append(found.iterations)
            time.sleep(.01)
        self.assertEqual(by, "fixed")
        self.assertEqual(seen, sorted(seen))
        self.assertGreater(len(seen), 1)
        self.assertEqual(found.iterations, 30_000)
        self.assertEqual(([p.p for p in found.cols], found.cells), ([p.p for p in plain.cols], plain.cells))
        self.assertIs(search.stop(), found)

    def test_a_fixed_count_can_be_read_while_another_waits_for_its_end(self):
        search = native.CountedSearch(position(0), 60_000, seed=3)
        with ThreadPoolExecutor(1) as pool:
            ended = pool.submit(search.stop)
            self.assertEqual(search.progress()[1], "peek")
            self.assertEqual(ended.result(30).iterations, 60_000)
        self.assertEqual(search.progress()[1], "fixed")

    def test_a_dropped_fixed_count_ends_its_process(self):
        search = native.CountedSearch(position(0), 50_000_000)
        search.kill()
        self.assertIsNotNone(search.session.proc.returncode)
        with self.assertRaises(native.rustbin.RustUnavailable):
            search.stop()

    def test_a_stop_at_once_still_runs_one_iteration(self):
        self.assertGreaterEqual(native.start_slot(position(0)).stop().iterations, 1)

    def test_a_peek_after_the_end_gives_the_final_reply(self):
        search = native.start_slot(position(0), cap_mb=2)
        time.sleep(1.5)
        late, by, _ = search.peek()
        self.assertEqual(by, "nodes")
        self.assertEqual(fields(search.stop()), fields(late))


if __name__ == "__main__":
    unittest.main()
