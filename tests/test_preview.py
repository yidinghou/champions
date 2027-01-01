"""Team preview (spec 017): the list of brings, the preview search's own properties, and what play does with it."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from champions import rustbin
from champions.explore import api, play
from champions.solver import preview, slot
from tests.rust_support import needs_rust

CASE = json.loads(Path("cases/play-hint.json").read_text())
SIX = CASE["team"]
THEIRS = json.loads(Path("teams/meta/02-joeux9.json").read_text())["team"]


class Brings(unittest.TestCase):
    def test_a_team_of_six_has_180_brings(self):
        out = preview.brings(6)
        self.assertEqual((len(out), len({tuple(b) for b in out})), (180, 180))
        self.assertTrue(all(len(b) == 4 and len(set(b)) == 4 and all(0 <= i < 6 for i in b) for b in out))

    def test_smaller_teams_have_fewer(self):
        self.assertEqual((len(preview.brings(5)), len(preview.brings(4))), (60, 12))

    def test_each_names_who_leads_and_who_comes_in_first(self):
        out = preview.brings(4)
        self.assertEqual({tuple(sorted(b[:2])) for b in out}, {(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)})
        self.assertIn([0, 1, 2, 3], out)
        self.assertIn([0, 1, 3, 2], out)


class TwoASideBrings(unittest.TestCase):
    def test_two_a_side_brings_every_pair_of_leads_once(self):
        out = preview.brings(6, 2)
        self.assertEqual((len(out), len({tuple(b) for b in out}), {len(b) for b in out}), (15, 15, {2}))


@needs_rust
class PreviewSearch(unittest.TestCase):
    def test_the_same_seed_and_count_give_the_same_result(self):
        a = preview.solve_preview(SIX, THEIRS, iterations=300, seed=1)
        b = preview.solve_preview(SIX, THEIRS, iterations=300, seed=1)
        c = preview.solve_preview(SIX, THEIRS, iterations=300, seed=2)
        shares = lambda r: ([p.p for p in r.rows], [p.p for p in r.cols], r.value, r.iterations)
        self.assertEqual(shares(a), shares(b))
        self.assertNotEqual(shares(a), shares(c))
        self.assertEqual(a.iterations, 300)

    def test_two_a_side_it_picks_from_fifteen_pairs_without_seeing_mine(self):
        played = []
        for mine in ([2, 3], [0, 5]):
            s = play.make_play(case="play-bring-two")
            self.addCleanup(s.drop)
            s.iterations, s.preview_iterations, s.floor = 10, 225, 60        # a floor it ends well within
            self.assertEqual((s.page_data()["vs"]["bring"], s.page_data()["vs"]["hidden"]), ([], True))
            game = s.start({"bring": mine, "seed": 1})["game"]
            self.assertEqual([len(side) for side in game["nodes"][0]["board"]], [2, 2])
            played.append(game["preview"]["played"])
        self.assertEqual(played[0], played[1])
        self.assertEqual(len(played[0]["bring"]), 2)

    def test_both_mixes_cover_every_bring_and_sum_to_one(self):
        r = preview.solve_preview(SIX, THEIRS, iterations=300)
        self.assertEqual((len(r.rows), len(r.cols)), (180, 180))
        self.assertAlmostEqual(sum(p.p for p in r.rows), 1.0)
        self.assertAlmostEqual(sum(p.p for p in r.cols), 1.0)
        self.assertEqual(sum(p.n for p in r.rows), 300)

    def test_a_bring_naming_nobody_is_refused(self):
        item = {"engine": "preview", "teams": [SIX[:4], THEIRS], "brings": [[[0, 1, 2, 5]], [[0, 1, 2, 3]]], "iterations": 5}
        (line,), _ = rustbin.run("mcts", [item], binary=rustbin.BINARY)
        self.assertIn("doesn't have", line["error"])


def session(iterations=300, preview_iterations=300):
    s = play.make_play(case="play-hint")
    s.iterations, s.preview_iterations, s.preview_seconds = iterations, preview_iterations, 0
    return s


@needs_rust
class ShortSearches(unittest.TestCase):
    """071, on the owner's matchup: Blaziken + Latios beat Charizard + Venusaur (+0.78 over 50 real games), by Detect while
    Latios attacks. Quick games, where nobody uses Detect, called it even."""
    MINE = json.loads(Path("teams/regmd/08-scraftita.json").read_text())["team"]

    def test_it_sees_that_my_pair_beats_theirs(self):
        pair = lambda team, *names: [[m["species"] for m in team].index(n) for n in names]
        item = {"engine": "preview", "judge": "search", "teams": [self.MINE, THEIRS], "iterations": 3, "mcts_seed": 1,
                "brings": [[pair(self.MINE, "blaziken", "latios")], [pair(THEIRS, "charizard", "venusaur")]]}
        (line,), _ = rustbin.run("mcts", [item], binary=rustbin.BINARY)
        self.assertGreater(line["value"], .4)

    def test_it_expects_that_pair_and_does_not_always_bring_the_same_two(self):
        result = preview.solve_preview(self.MINE, THEIRS, iterations=450, seed=1, size=2)
        names = lambda team, c: {team[i]["species"] for i in c.bring}
        self.assertEqual(names(self.MINE, max(result.rows, key=lambda c: c.p)), {"blaziken", "latios"})
        brought = {preview.plays(result, seed, 2)[0] for seed in range(1, 21)}
        self.assertGreater(len(brought), 1)

    def test_told_my_two_it_brings_the_pair_that_beats_them(self):
        names = [m["species"] for m in self.MINE]
        known = [names.index("blaziken"), names.index("latios")]
        result = preview.solve_preview(self.MINE, THEIRS, iterations=45, seed=1, size=2, known=known)      # to 3,000 each
        self.assertEqual([row.bring for row in result.rows], [known])
        brought = result.cols[preview.plays(result, 1, 2)[0]].bring
        self.assertEqual({THEIRS[i]["species"] for i in brought}, {"garchomp", "incineroar"})       # -0.13 over 60 real games

    def test_the_switch_tells_it_my_two_and_the_game_replays(self):
        s = play.make_play(case="play-bring-two")
        self.addCleanup(s.drop)
        self.assertTrue(s.page_data()["knows"])
        s.iterations, s.preview_iterations, s.floor = 10, 15, 60
        told = s.start({"bring": [3, 2], "seed": 1, "knows": True})["game"]["preview"]
        self.assertEqual(told["known"], [3, 2])
        self.assertEqual(list(play.replay(s.game.record)), [])
        self.assertIsNone(s.start({"bring": [3, 2], "seed": 1})["game"]["preview"]["known"])
        with self.assertRaisesRegex(api.ApiError, "exactly 2"):
            s.preview({"knows": True, "bring": [3]})
        self.assertFalse(play.make_play(case="play-hint").page_data()["knows"])

    def test_each_run_of_the_case_starts_on_new_dice(self):
        seeds = {play.make_play(case="play-bring-two").seed for _ in range(8)}
        self.assertGreater(len(seeds), 1)                       # 8 alike of 9,999: never
        self.assertTrue(all(isinstance(seed, int) for seed in seeds))
        self.assertEqual(play.make_play(case="play-hint").seed, play.load_case("play-hint").get("seed", 1))

    def test_it_counts_searches_and_stops_at_the_last(self):
        result = preview.solve_preview(SIX[:4], THEIRS[:4], iterations=50, seed=1, size=2)
        self.assertEqual((result.iterations, result.of), (50, 50))
        self.assertAlmostEqual(sum(c.p for c in result.cols), 1)


@needs_rust
class InPlay(unittest.TestCase):
    def test_a_game_with_no_preview_shows_the_files_bring(self):
        s = play.make_play(case="play-hint")
        self.assertFalse(s.searching)
        self.assertEqual(s.page_data()["vs"]["bring"], play.brought(s.vs))
        self.assertFalse(s.page_data()["vs"]["hidden"])

    def test_the_engines_bring_is_hidden_until_start(self):
        s = session()
        data = s.page_data()["vs"]
        self.assertEqual((data["bring"], data["hidden"]), ([], True))

    def test_start_plays_the_searched_bring_by_the_play_rule_and_keeps_what_it_thought(self):
        s = session()
        start = s.start({"bring": [1, 0, 3, 4], "seed": 1})["game"]
        thought = start["preview"]
        self.assertEqual(thought["iterations"], 300)
        self.assertEqual(len(thought["top"]), 6)
        self.assertEqual([m["name"].lower() for m in start["nodes"][0]["board"][1]], thought["played"]["bring"])
        again = preview.solve_preview(*thought["teams"], iterations=300, seed=thought["seed"])
        k, contending = slot.plays([c.p for c in again.cols], 1)
        self.assertEqual(thought["played"]["contenders"], contending)
        self.assertEqual(thought["played"]["p"], again.cols[k].p)

    def test_starting_early_goes_with_what_it_has_and_still_replays(self):
        s = session(preview_iterations=50_000_000)                 # hours of games
        s.floor = .3
        self.addCleanup(s.drop)
        first, began = s.preview({}), time.monotonic()
        self.assertLess(first["done"], .01)
        time.sleep(.1)
        self.assertGreater(s.preview({})["games"], first["games"])
        thought = s.start({"bring": [1, 0, 3, 4], "seed": 1})["game"]["preview"]
        self.assertLess(time.monotonic() - began, 5)
        self.assertGreater(thought["iterations"], 100)
        again = preview.solve_preview(*thought["teams"], iterations=thought["iterations"], seed=thought["seed"])
        k, _ = slot.plays([c.p for c in again.cols], 1)
        self.assertEqual(thought["played"]["p"], again.cols[k].p)

    def test_going_back_to_choosing_ends_the_search(self):
        s = session(preview_iterations=50_000_000)
        s.preview({})
        process = s._preview["search"].session.proc
        self.assertEqual(s.preview({"stop": True}), {"done": None})
        self.assertIsNotNone(process.returncode)
        self.assertIsNone(s._preview)
        self.assertEqual(s.preview({"stop": True}), {"done": None})            # nothing to stop

    def test_a_finished_search_says_so(self):
        s = session(preview_iterations=100)
        self.addCleanup(lambda: s._preview["search"].kill())
        s._ensure_preview(SIX)["search"].wait()
        self.assertEqual(s.preview({"sets": SIX}), {"done": 1.0, "games": 100})            # four a side: its plan stays hidden

    def test_two_a_side_it_shows_its_top_three_as_it_goes(self):
        s = play.make_play(case="play-bring-two")
        self.addCleanup(s.preview, {"stop": True})
        s.preview_iterations = 50_000_000
        s.preview({})
        time.sleep(.3)
        out = s.preview({})
        self.assertEqual([len(c["bring"]) for c in out["top"]], [2, 2, 2])
        shares = [round(c["p"], 2) for c in out["top"]]           # level shares go by value
        self.assertEqual(shares, sorted(shares, reverse=True))
        self.assertTrue(all(-1 <= c["value"] <= 1 for c in out["top"]))

    def test_asking_how_far_it_is_changes_nothing(self):
        asked = preview.PreviewSearch(SIX, THEIRS, iterations=300, seed=1, size=2)
        while asked.progress()[0] < 1:
            pass
        plain = preview.solve_preview(SIX, THEIRS, iterations=300, seed=1, size=2)
        self.assertEqual([(c.p, c.worth) for c in asked.result.cols], [(c.p, c.worth) for c in plain.cols])

    def test_it_searches_my_six_never_my_bring(self):
        a, b = session(), session()
        one = a.start({"bring": [1, 0, 3, 4], "seed": 1})["game"]
        two = b.start({"bring": [0, 1, 2, 5], "seed": 1})["game"]
        self.assertEqual(one["preview"]["played"], two["preview"]["played"])
        a.drop(); b.drop()

    def test_the_preview_call_keeps_the_search_for_the_same_six_and_drops_it_for_other_sixes(self):
        s = session(preview_iterations=100)
        first = s._ensure_preview(SIX)
        self.assertIs(s._ensure_preview(SIX), first)
        self.assertLessEqual(s.preview({"sets": SIX})["done"], 1)
        other = s._ensure_preview(SIX[:5])
        self.assertIsNot(other, first)
        self.assertIsNone(s._ensure_preview(SIX[:5])["search"].result)         # a new search, not yet read
        s._preview["search"].kill()

    def test_a_record_replays_and_a_drifted_bring_is_reported(self):
        s = session()
        s.start({"bring": [1, 0, 3, 4], "seed": 1})
        record = s.game.record
        self.assertEqual(list(play.replay(record)), [])
        record["preview"] = {**record["preview"], "played": {**record["preview"]["played"], "bring": ["x", "y", "z", "w"]}}
        with self.assertRaisesRegex(ValueError, "drifted"):
            list(play.replay(record))

    def test_the_command_has_a_preview_flag(self):
        from champions.explore import play_cli
        self.assertEqual(play.PREVIEW, 30.0)
        with self.assertRaises(SystemExit):
            play_cli.main(["--case", "play-hint", "--preview", "-1"])


if __name__ == "__main__":
    unittest.main()
