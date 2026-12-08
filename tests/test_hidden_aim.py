"""Nobody sees where a charge is aimed (spec 022): not MCTS's search, and not the record of a real game."""
import json
import unittest
from pathlib import Path

from champions.engine.actions import Move
from champions.engine.replay import restore
from champions.explore import play
from champions.solver import native
from tests.rust_support import needs_rust

CASE = json.loads(Path("cases/play-real-aim.json").read_text())


def charging_position(aim):
    """My Archaludon (JoeUX9's team) has charged Electro Shot at Player 2's slot `aim`."""
    s = play.make_play(case="play-hint")
    s.iterations = 100
    s.start({"bring": [3, 1, 2, 0], "seed": 1})
    battle = restore(s.game.snaps[-1])
    from champions.explore import api
    reply = api.play(battle, [Move(0, 0, "electroshot", (1, aim)), Move(0, 1, "lightscreen", (1, 0))] +
                     [Move(1, 0, "protect", (0, 0)), Move(1, 1, "protect", (0, 0))], 5, hold=0)
    s.drop()
    after = restore(reply["state"])
    assert "charging" in after.sides[0].mon_at(0).volatiles
    return after


def mix(result):
    return ([p.p for p in result.rows], [p.p for p in result.cols], result.value)


@needs_rust
class SearchCannotSeeTheAim(unittest.TestCase):
    def test_the_search_is_the_same_whichever_foe_the_charge_was_aimed_at(self):
        at_left, at_right = charging_position(0), charging_position(1)
        a = native.solve_slot(at_left, iterations=1500, seed=3)
        b = native.solve_slot(at_right, iterations=1500, seed=3)
        self.assertEqual(mix(a), mix(b))

    def test_a_search_with_no_charge_pending_is_unchanged_by_it(self):
        s = play.make_play(case="play-hint")
        s.iterations = 100
        s.start({"bring": [1, 0, 3, 4], "seed": 1})
        battle = restore(s.game.snaps[-1])
        s.drop()
        self.assertEqual(mix(native.solve_slot(battle, iterations=300, seed=2)), mix(native.solve_slot(battle, iterations=300, seed=2)))


def real_aim():
    s = play.make_play(case="play-real-aim")
    s.iterations = 300
    s.start({"seed": 1, "real": True})
    s.leads({"leads": [[0, 1], [3, 1]]})
    return s


def shots(s):
    return [o for o in s._now_record()["menu"][1]["0"] if o["view"].get("move") == "Electro Shot"]


@needs_rust
class RecordCannotSeeTheAim(unittest.TestCase):
    def charged(self):
        s = real_aim()
        s.record({"said": {"1,0": shots(s)[0]["choice"]}})
        return s

    def test_a_charge_asks_no_target_and_reads_aim_unseen(self):
        s = real_aim()
        offered = shots(s)
        self.assertEqual(len(offered), 1)
        self.assertEqual((offered[0]["view"]["target"], offered[0]["view"]["charges"]), (None, True))
        s.drop()

    def test_the_turn_it_hits_asks_aimed_at_and_the_aim_moves_the_hit(self):
        s = self.charged()
        self.assertTrue(s.game.nodes[-1]["engine"]["view"][0]["charges"])
        left = s.expect({})
        aim = next(d for d in left["draws"] if d["kind"] == "pick")
        self.assertEqual((aim["key"], aim["text"], aim["value"], aim["told"]), ("aim|1,0", "Aimed at", 0, False))
        self.assertEqual(len(aim["options"]), 2)
        right = s.expect({"told": {"aim|1,0": 1}})
        again = next(d for d in right["draws"] if d["kind"] == "pick")
        self.assertEqual((again["value"], again["told"]), (1, True))
        self.assertTrue(any(l.startswith("Charizard (P1) is down to") for l in left["log"]), left["log"])
        self.assertTrue(any(l.startswith("Farigiraf (P1) is down to") for l in right["log"]), right["log"])
        reply = s.expect({"told": {"aim|1,0": 1}})
        s.record({"told": {"aim|1,0": 1}, "sends": {f"{q['side']},{q['slot']}": 2 for q in reply["sends"]}})
        turn = s.game.record["turns"][-1]
        self.assertEqual(turn["col"][0]["target"], [0, 1])                     # the aim is in the choice
        self.assertNotIn("aim|1,0", turn["real"]["told"])
        self.assertEqual(len(list(play.replay(s.game.record))), 2)             # and the game replays the same way
        s.drop()

    def test_an_aim_that_is_not_a_slot_is_refused_in_words(self):
        s = self.charged()
        from champions.explore import api
        with self.assertRaisesRegex(api.ApiError, "aim\\|1,0: an aim is told as a slot"):
            s.expect({"told": {"aim|1,0": 5}})
        s.drop()


if __name__ == "__main__":
    unittest.main()
