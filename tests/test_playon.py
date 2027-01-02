"""A square of the matrix, played on (049)."""
import json
import unittest
from unittest import mock

from champions.explore import api, play, playon
from tests.rust_support import needs_rust
from tests.test_play import fresh


SIX = ["Charizard", "Farigiraf", "Venusaur", "Garchomp", "Incineroar", "Sylveon"]


def games(*ends):
    return [{"winner": w, "turns": [None] * n} for w, n in ends]


class Typical(unittest.TestCase):
    def test_it_has_the_commonest_result_and_a_middling_length(self):
        self.assertEqual(playon.typical(games((0, 2), (1, 9), (1, 3), (1, 4))), 3)
        self.assertEqual(playon.typical(games((0, 3), (1, 3))), 0)          # a tie: the first


@needs_rust
class PlayOn(unittest.TestCase):
    def setUp(self):
        for name, value in (("GAMES", 4), ("ITERATIONS", {2: 60, 4: 60}), ("AHEAD", 12)):
            patch = mock.patch.object(playon, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        mock.patch.object(playon.play_on, "__defaults__", (4, lambda: False)).start()
        self.addCleanup(mock.patch.stopall)

    def game(self, case="play-two-a-side", bring=(0, 1)):
        session = fresh(case)
        self.addCleanup(session.drop)
        session.start({"bring": list(bring)})
        return session

    def ask(self, session, r=0, c=0, view=None, table=None):
        table = table or session.value({})["table"]
        return {"row": table["rows"][r]["choices"], "col": table["cols"][c]["choices"], "view": view}

    def test_the_first_turn_is_the_pair_and_each_turn_follows_the_last(self):
        session = self.game()
        ask = self.ask(session, 1, 1)
        out = session.post("/api/play/play_on", ask)
        self.assertEqual(len(out["games"]), 4)
        self.assertEqual(out["won"] + out["lost"] + sum(g["winner"] not in (0, 1) for g in out["games"]), 4)
        for g in out["games"]:
            self.assertEqual([t["turn"] for t in g["turns"]], list(range(1, len(g["turns"]) + 1)))
            self.assertEqual([v["move"] for v in g["turns"][0]["mine"]], [v["move"] for v in session.value({})["table"]["rows"][1]["view"]])
            self.assertIsNone(g["turns"][0]["value"])
            for a, b in zip(g["turns"], g["turns"][1:]):
                self.assertEqual(a["board"], b["before"])
            self.assertTrue(g["over"] or len(g["turns"]) == playon.AHEAD)

    def test_the_same_square_gives_the_same_games_and_leaves_mine_alone(self):
        session = self.game()
        before, ask = json.dumps(session.view(0), sort_keys=True), self.ask(session)
        self.assertEqual(session.play_on(ask), session.play_on(ask))
        self.assertEqual(json.dumps(session.view(0), sort_keys=True), before)

    def test_its_luck_is_not_my_turns(self):
        session, seeds, real_play = self.game(), [], api.play
        ask = self.ask(session)
        with mock.patch.object(api, "play", side_effect=lambda b, c, seed, **kw: seeds.append(seed) or real_play(b, c, seed, **kw)):
            session.play_on(ask)
            mine = len(seeds)
            session.lock({"picks": session.hint({})["options"][0]["picks"]})
        self.assertNotIn(seeds[mine], seeds[:mine])

    def test_a_past_turn_starts_from_where_it_was(self):
        session = self.game()
        session.lock({"picks": session.hint({})["options"][0]["picks"]})
        past = session.view(0)["nodes"][1]
        out = session.play_on(self.ask(session, view=0, table=past["analysis"]["table"]))
        self.assertEqual(out["games"][0]["turns"][0]["before"], past["before"])

    def test_four_a_side(self):
        session = self.game("play-tour", (0, 1, 2, 3))
        self.assertEqual(len(session.play_on(self.ask(session))["games"]), 4)

    def test_what_is_refused(self):
        session = self.game()
        good = self.ask(session)
        for bad in ({**good, "row": []}, {**good, "row": good["col"]}, {**good, "col": "x"}, {**good, "view": 0}, {**good, "view": True}, {"view": None}):
            with self.assertRaises(api.ApiError):
                session.play_on(bad)

    def watched(self, **leads):
        pl = play.make_play(case="play-real")
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 4000
        pl.post("/api/play/start", {"real": True, "closed": {"name": "Them", "species": SIX}})
        pl.post("/api/play/leads", {"leads": [[0, 1], [3, 4]], **leads})
        return pl

    def test_a_closed_sheets_squares_open_even_for_a_move_its_stand_in_lacks(self):
        pl = self.watched(four=[0, 1, 2, 3])
        pl._turn()["search"].stop()
        table, battle = pl.value({})["table"], pl._turn()["battle"]
        foes = {m.idx: m for m in battle.sides[1].team}
        lacks = lambda col: any(c.get("move") and c["move"] not in foes[battle.sides[1].active[c["slot"]]].moves for c in col["choices"])
        cols = [c for c, col in enumerate(table["cols"]) if lacks(col)]
        self.assertTrue(cols)
        for c in {0, cols[0]}:
            out = pl.play_on(self.ask(pl, 0, c, table=table))
            self.assertEqual(len(out["games"]), 4)
            self.assertEqual((out["drawn"], [len(names) for names in out["guesses"]]), (True, [0, 2]))
            for g in out["games"]:
                said = lambda view: [v.get("move") for v in view]                  # a switch has no move
                self.assertEqual(said(g["turns"][0]["theirs"]), said(table["cols"][c]["view"]))

    def test_another_square_stops_it(self):
        session = self.game()
        battle, ask = session.game.entry["battle"], self.ask(session)
        from champions.engine.actions import from_dict
        pair = [[from_dict(c) for c in ask[name]] for name in ("row", "col")]
        with self.assertRaisesRegex(api.ApiError, "another pair"):
            playon.play_on(battle, *pair, lambda b, c: {}, stopped=lambda: True)


if __name__ == "__main__":
    unittest.main()
