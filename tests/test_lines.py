"""Going back in a game vs Engine: a past turn opens again, and the line I leave is set aside (050)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from champions.explore import api, saved
from tests.rust_support import needs_rust
from tests.test_play import fresh


@needs_rust
class GoingBack(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.runs = Path(d.name)
        patch = mock.patch.object(saved, "RUNS", self.runs)
        patch.start()
        self.addCleanup(patch.stop)

    def game(self, case="play-two-a-side", bring=(0, 1)):
        self.session = fresh(case)
        self.addCleanup(self.session.drop)
        self.session.start({"bring": list(bring)})
        return self.session

    def turn(self, option=0):
        """One turn, and whoever must come in after it. Returns the page's view."""
        s = self.session
        options = s.hint({})["options"]
        view = s.lock({"picks": options[min(option, len(options) - 1)]["picks"]})["game"]
        while view["now"]["kind"] == "replace":
            view = s.replace({"pick": 0})["game"]
        return s.view(0)

    def finish(self, option=0):
        while self.session.view(0)["now"]["kind"] == "choose":
            view = self.turn(option)
        return view

    def post(self, name, **body):
        return self.session.post(f"/api/play/{name}", body)["game"]

    def replays(self):
        g = self.session.game
        return saved.replays_to_the_same_end(g.record, g.snaps[-1], early=True)

    def test_the_turn_opens_as_it_stood_and_the_line_is_set_aside(self):
        s = self.game()
        opening = s.view(0)
        menus = s.game.entry["menu"]
        left = self.turn()
        view = self.post("go_back", turn=1)
        self.assertEqual((view["nodes"], view["now"]), (opening["nodes"], opening["now"]))
        self.assertEqual(s.game.entry["menu"], menus)
        self.assertEqual([(l["from"], l["last"], l["over"]) for l in view["lines"]], [(1, 1, False)])
        self.assertEqual(self.post("take_line", line=0)["nodes"], left["nodes"])
        self.assertEqual(s.view(0)["lines"], [])                  # the line with no turn played was no line of its own
        self.assertEqual(s.view(0)["now"]["kind"], "choose")

    def test_the_same_choices_meet_the_same_luck(self):
        self.game()
        first = self.turn()
        self.post("go_back", turn=1)
        self.assertEqual(self.turn()["nodes"][1]["board"], first["nodes"][1]["board"])

    def test_two_lines_swap_and_each_replays(self):
        s = self.game("play-tour", (0, 1, 2, 3))
        self.finish()
        long = len(s.game.record["turns"])
        self.assertGreater(long, 3)
        self.assertTrue(any("replace" in t for t in s.game.record["turns"]))
        ended = s.view(0)["saved"]
        view = self.post("go_back", turn=3)
        self.assertEqual((view["saved"], view["now"]["kind"], len(view["nodes"])), (None, "choose", 3))
        self.turn(option=1)
        self.assertTrue(self.replays())
        self.assertEqual([a["turn"] for a in s.game.analysis], [1, 2, 3])
        view = self.post("take_line", line=0)
        self.assertEqual((view["now"]["kind"], view["saved"], len(view["nodes"])), ("over", ended, long + 1))
        self.assertEqual([(l["from"], l["last"], l["over"]) for l in view["lines"]], [(3, 3, False)])
        self.assertTrue(self.replays())

    def test_each_finished_line_has_a_file_of_its_own(self):
        s = self.game()
        self.finish()
        first = Path(s.game.saved["at"])
        was = first.read_text()
        self.post("go_back", turn=1)
        self.finish()                                              # the same choices: the same result and minute
        second = Path(s.game.saved["at"])
        self.assertNotEqual(first, second)
        self.assertEqual(first.read_text(), was)
        self.assertEqual([json.loads(p.read_text())["play"]["went_back"] for p in (first, second)], [[], [1]])
        lines = []
        saved.report(self.runs, replay=True, out=lines.append)
        self.assertEqual(sum("replays exactly" in x for x in lines), 2)
        self.assertEqual(sum("went back to turn 1" in x for x in lines), 1)

    def test_back_while_someone_must_come_in(self):
        s = self.game("play-tour", (0, 1, 2, 3))
        view = s.view(0)
        while view["now"]["kind"] == "choose":
            view = s.lock({"picks": s.hint({})["options"][0]["picks"]})["game"]
        self.assertEqual(view["now"]["kind"], "replace")
        turn = len(s.game.record["turns"])
        self.assertEqual(self.post("go_back", turn=turn)["now"]["kind"], "choose")
        self.assertEqual(self.post("take_line", line=0)["now"], view["now"])
        s.replace({"pick": 0})
        self.assertTrue(self.replays())

    def even(self, s):
        """The next lock-in's search, with its first two choices made as likely as each other."""
        stop = s.game.entry["search"].stop

        def evened():
            result = stop()
            for j, c in enumerate(result.cols):
                c.p = .5 if j < 2 else 0
            return result
        s.game.entry["search"].stop = evened

    def test_a_reroll_draws_its_choice_again_on_new_dice(self):
        s = self.game()
        self.even(s)
        self.turn()
        was = s.game.record["turns"][0]
        cols, seeds, boards = {json.dumps(was["col"])}, {was["seed"]}, {}
        for n in range(2, 12):
            view = self.post("reroll", turn=1)
            turn, node = s.game.record["turns"][0], view["nodes"][1]
            self.assertEqual((turn["row"], turn["iterations"]), (was["row"], was["iterations"]))
            self.assertEqual(sum(o["drawn"] for o in node["mix"]["options"]), n)
            self.assertEqual([o["odds"] for o in node["mix"]["options"]], [.5, .5])
            self.assertEqual(node["engine"]["view"], node["mix"]["options"][node["mix"]["played"]]["view"])
            table = node["analysis"]["table"]
            self.assertEqual(table["cols"][table["played"]["col"]]["choices"], turn["col"])
            self.assertTrue(self.replays())
            self.assertEqual(view["lines"], [])                       # the last turn is replaced, not set aside
            cols.add(json.dumps(turn["col"]))
            seeds.add(turn["seed"])
            boards.setdefault(json.dumps(turn["col"]), set()).add(json.dumps(node["board"]))
        self.assertEqual((len(cols), len(seeds)), (2, 11))
        self.assertGreater(max(len(b) for b in boards.values()), 1)      # the same choices came out another way

    def test_a_reroll_of_an_earlier_turn_sets_what_followed_aside(self):
        s = self.game()
        self.even(s)
        self.turn()
        self.turn()
        view = self.post("reroll", turn=1)
        self.assertEqual((len(view["nodes"]), view["lines"][0]["last"]), (2, 2))
        self.assertEqual(len(self.post("take_line", line=0)["nodes"]), 3)
        self.assertTrue(self.replays())

    def test_rerolls_count_hits_and_misses(self):
        s = self.game()
        self.even(s)
        self.turn()
        for _ in range(7):
            view = self.post("reroll", turn=1)
        rolls, seen = [], []
        for hits in ("hit", "hit", "missed"):
            s._tally([{"user": [0, 0], "move": {"move": "Draco Meteor"}, "hits": [{"mon": [1, 0], "out": hits, "rolled": True}, {"mon": [1, 1], "out": "hit"}],
                       "board": view["nodes"][1]["board"]}, {"k": "note"}], rolls)
        self.assertEqual([(r["move"], r["target"], r["hit"], r["missed"]) for r in rolls], [("Draco Meteor", [1, 0], 2, 1)])
        for r in view["nodes"][1]["mix"]["rolls"]:
            seen.append(r["hit"] + r["missed"])
        self.assertTrue(all(1 <= n <= 8 for n in seen))

    def test_with_one_choice_worth_playing_a_reroll_still_rolls_the_dice(self):
        s = self.game()
        stop = s.game.entry["search"].stop

        def sure():
            result = stop()
            for j, c in enumerate(result.cols):
                c.p = float(j == 0)
            return result
        s.game.entry["search"].stop = sure
        self.turn()
        was = s.game.record["turns"][0]
        self.post("reroll", turn=1)
        turn = s.game.record["turns"][0]
        self.assertEqual(turn["col"], was["col"])
        self.assertNotEqual(turn["seed"], was["seed"])
        for turn in (0, 2, True, None):
            with self.assertRaises(api.ApiError):
                self.post("reroll", turn=turn)

    def test_going_back_keeps_the_first_dice_even_after_a_reroll(self):
        s = self.game()
        first = self.turn()
        self.post("reroll", turn=1)
        self.post("go_back", turn=1)
        self.assertEqual(self.turn()["nodes"][1]["board"], first["nodes"][1]["board"])

    def test_a_reroll_of_the_turn_that_ended_the_game_keeps_that_line(self):
        s = self.game()
        self.finish()
        view = self.post("reroll", turn=len(s.game.record["turns"]))
        self.assertEqual([line["over"] for line in view["lines"]], [True])

    def test_what_is_refused(self):
        s = self.game()
        for name, body in (("go_back", {"turn": 1}), ("go_back", {"turn": 0}), ("go_back", {"turn": True}), ("go_back", {}),
                           ("take_line", {"line": 0}), ("take_line", {"line": -1}), ("take_line", {})):
            with self.assertRaises(api.ApiError):
                s.post(f"/api/play/{name}", body)
        self.turn()
        s.game.record["turns"][0]["preplayed"] = True
        with self.assertRaisesRegex(api.ApiError, "the case plays that turn"):
            self.post("go_back", turn=1)
        s.game.real = True
        with self.assertRaisesRegex(api.ApiError, "Redo"):
            self.post("go_back", turn=1)


if __name__ == "__main__":
    unittest.main()
