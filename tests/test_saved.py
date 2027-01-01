"""Saved games (spec 020): a finished game is written once and replays; the report lists where MCTS was surprised."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from champions.explore import play, saved
from tests.rust_support import needs_rust
from tests.test_play import pick


def won_game(directory, iterations=20_000):
    """Play save-a-win's one turn, at the case's own iterations, with the pair it names, saving into `directory`. The pair
    isn't read from the hint: a win now and a win later score the same, so the hint's first row needn't end the game."""
    with mock.patch.object(saved, "RUNS", Path(directory)):
        s = play.make_play(case="save-a-win")
        s.iterations = iterations
        game = s.start({"bring": [2, 3, 0, 1]})["game"]
        wins = pick(game, (0, "Hurricane", "Charizard", False), (1, "Draco Meteor", "Farigiraf", False))
        reply = s.lock({"picks": wins})["game"]
    return s, reply


@needs_rust
class Saving(unittest.TestCase):
    def test_a_won_game_is_saved_with_its_record_and_what_mcts_thought(self):
        with tempfile.TemporaryDirectory() as d:
            s, reply = won_game(d)
            self.assertEqual(reply["now"]["kind"], "over")
            path = Path(reply["saved"]["at"])
            self.assertTrue(path.name.endswith("-lexiconvgc-vs-joeux9-case-save-a-win-won.json"), path.name)
            data = json.loads(path.read_text())
            for key in ("version", "format", "seed", "teams", "turns", "title", "look_for", "analysis", "play"):
                self.assertIn(key, data)
            p = data["play"]
            self.assertEqual((p["engine"], p["result"], p["winner"], p["case"], p["me"]), ("per-slot", "won", 0, "save-a-win", 0))
            for key in ("team", "team_file", "vs", "sixes", "bring", "preview", "floor", "cap_mb", "iterations", "commit",
                        "started", "ended", "turns", "each_turn"):
                self.assertIn(key, p)
            a = data["analysis"][0]
            for key in ("turn", "value", "iterations", "seconds", "stopped_by", "played_p", "p1", "p2", "played", "mine", "best", "table"):
                self.assertIn(key, a)
            self.assertEqual(len(a["p1"]), 3)
            self.assertEqual(a["iterations"], 20_000)
            s.drop()

    def test_a_game_is_saved_once(self):
        with tempfile.TemporaryDirectory() as d:
            s, reply = won_game(d)
            self.assertEqual(len(list(Path(d).glob("*.json"))), 1)
            self.assertEqual(s.start_data()["game"]["saved"], reply["saved"])
            s.drop()

    def test_a_record_that_does_not_play_again_is_not_saved(self):
        with tempfile.TemporaryDirectory() as d:
            s = play.make_play(case="save-a-win")
            s.iterations = 300
            s.start({"bring": [2, 3, 0, 1]})
            s.game.record["turns"].append({"turn": 1, "seed": 0, "row": [], "col": []})
            with mock.patch.object(saved, "RUNS", Path(d)):
                result = saved.save(s, s.game)
            self.assertIn("error", result)
            self.assertEqual(list(Path(d).glob("*.json")), [])
            s.drop()

    def test_the_report_replays_exactly_and_names_a_drifted_turn(self):
        with tempfile.TemporaryDirectory() as d:
            s, reply = won_game(d)
            s.drop()
            out = io.StringIO()
            saved.report(d, replay=True, out=lambda t="": out.write(t + "\n"))
            self.assertIn("replays exactly", out.getvalue())
            path = Path(reply["saved"]["at"])
            data = json.loads(path.read_text())
            data["analysis"][0]["value"] += 0.01
            path.write_text(json.dumps(data))
            out = io.StringIO()
            saved.report(d, replay=True, out=lambda t="": out.write(t + "\n"))
            self.assertIn("drifted at turn 1", out.getvalue())
            data["play"]["engine"] = "joint"
            path.write_text(json.dumps(data))
            self.assertEqual(saved.drifted(data), "not rerun")


class Report(unittest.TestCase):
    def data(self, values, result):
        return {"version": 1, "play": {"result": result, "started": "2026-12-02T14:05:00", "turns": len(values), "team": "mine",
                                       "vs": "them", "engine": "per-slot"},
                "analysis": [{"turn": t + 1, "value": v, "mine_label": f"pick {t + 1}"} for t, v in enumerate(values)]}

    def test_a_surprise_is_the_value_moving_toward_me_by_0_3_over_one_turn(self):
        self.assertEqual(saved.surprises(self.data([0.0, 0.29, 0.1], "lost")), [])
        self.assertEqual(saved.surprises(self.data([0.0, 0.3, 0.1], "lost")), [(1, 0.0, 0.3)])
        self.assertEqual(saved.surprises(self.data([0.5, 0.2, -0.1], "lost")), [])

    def test_the_last_turn_is_judged_against_how_the_game_ended(self):
        self.assertEqual(saved.surprises(self.data([0.2], "won")), [(1, 0.2, 1.0)])
        self.assertEqual(saved.surprises(self.data([0.2], "lost")), [])

    def test_games_i_won_come_first_and_the_counts_are_printed(self):
        with tempfile.TemporaryDirectory() as d:
            for name, result in (("a-lost", "lost"), ("b-won", "won")):
                (Path(d) / f"{name}.json").write_text(json.dumps(self.data([0.0, 0.5], result)))
            lines = []
            saved.report(d, out=lines.append)
            self.assertEqual(lines[0], "2 games: 1 won, 1 lost, 0 drawn")
            self.assertLess(lines.index(next(l for l in lines if "b-won" in l)), lines.index(next(l for l in lines if "a-lost" in l)))

    def test_an_empty_folder_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            lines = []
            saved.report(d, out=lines.append)
            self.assertIn("no saved games", lines[0])


if __name__ == "__main__":
    unittest.main()
