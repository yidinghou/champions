"""Spec 042 on the page: what a plate and a preview tile draw, a Mega whose stone nobody has seen, a flinch on one the
engine had fainted, and saying that one of theirs was an Illusion. Also the two walk cases."""
import unittest

from champions.engine.replay import restore
from champions.explore import api, closed
from champions.explore import play as P
from champions.explore.board import evolves
from champions.engine.teams import build_mon

SIX = ["Garchomp", "Charizard", "Zoroark", "Farigiraf", "Incineroar", "Sylveon"]


def choice(game, side, slot, move, **view):
    return next(o["choice"] for o in game["now"]["menu"][side][str(slot)]
                if o["choice"].get("move") == move and all(o["view"].get(k) == v for k, v in view.items()))


class Watched(unittest.TestCase):
    def setUp(self):
        self.pl = P.make_play(case="play-real")
        self.pl.floor, self.pl.iterations = 0, 200
        self.pl.post("/api/play/start", {"real": True, "closed": {"name": "Them", "species": SIX}})
        self.game = self.pl.post("/api/play/leads", {"leads": [[0, 1], [0, 1]]})["game"]      # their Garchomp and Charizard

    def tearDown(self):
        self.pl.drop()

    def species(self):
        return [m.species for m in restore(self.pl.game.snaps[-1]).sides[1].team]

    def test_the_lead_was_zoroark(self):
        self.pl.post("/api/play/seen", {"species": "garchomp", "move": "protect"})
        self.game = self.pl.post("/api/play/seen", {"species": "garchomp", "move": "dragonclaw"})["game"]
        self.game = self.pl.post("/api/play/record", {"said": {"1,0": choice(self.game, 1, 0, "protect")}})["game"]
        body = {"said": {"1,1": choice(self.game, 1, 1, "protect")}, "told": {"crit|p2:garchomp|p1:x|0": True}, "fixes": {}}
        out = self.pl.post("/api/play/illusion", {"side": 1, "slot": 0, "record": body})
        self.assertEqual(self.species()[0], "zoroark")
        self.assertIn("crit|p2:zoroark|p1:x|0", out["record"]["told"])
        self.assertEqual(len(self.pl.game.record["turns"]), 1)
        seen = {(e["species"], e["value"]) for e in self.pl.closed.events}
        self.assertIn(("zoroark", "protect"), seen)
        self.assertIn(("garchomp", "dragonclaw"), seen)                   # Zoroark can't learn it: it stays where it was
        where = self.species().index("garchomp")
        self.assertIn(where, self.pl.game.unseen[1])                      # and the real Garchomp is unseen again

    def test_whom_the_engine_has_it_copy_is_never_shown(self):
        game = self.pl.post("/api/play/illusion", {"side": 1, "slot": 0})["game"]
        fox = game["nodes"][-1]["board"][1][0]
        self.assertEqual((fox["name"], fox["look"], fox["form"]), ("Zoroark", "zoroark", None))
        from champions.explore.real import in_percent
        self.assertEqual(in_percent("Zoroark (P2)'s illusion wore off: it had looked like Sylveon (P2)"), "Zoroark (P2)'s illusion wore off")

    def test_the_one_that_came_in_was_zoroark(self):
        named = self.pl.post("/api/play/reveal", {"side": 1, "species": "incineroar"})
        into = named["index"]
        self.game = self.pl.post("/api/play/record", {"said": {"1,0": {"side": 1, "slot": 0, "switch": into}}})["game"]
        self.pl.post("/api/play/illusion", {"side": 1, "slot": 0, "record": {}})
        battle = restore(self.pl.game.snaps[-1])
        self.assertEqual(battle.mon(1, 0).species, "zoroark")
        self.assertEqual(self.species()[0], "garchomp")                   # who led is as it was
        self.assertIn(self.species().index("incineroar"), self.pl.game.unseen[1])

    def test_it_is_refused_where_it_cant_be_and_nothing_changes(self):
        was = self.pl.game.snaps[-1]
        with self.assertRaisesRegex(api.ApiError, "none of that side's six"):
            self.pl.post("/api/play/illusion", {"side": 0, "slot": 0})
        self.pl.post("/api/play/illusion", {"side": 1, "slot": 0})
        with self.assertRaisesRegex(api.ApiError, "somewhere else"):
            self.pl.post("/api/play/illusion", {"side": 1, "slot": 1})
        self.assertNotEqual(self.pl.game.snaps[-1], was)

    def test_a_move_it_cant_have_used_this_turn_refuses_it(self):
        game = self.pl.post("/api/play/seen", {"species": "garchomp", "move": "dragonclaw"})["game"]
        was = self.pl.game.snaps[-1]
        body = {"said": {"1,0": choice(game, 1, 0, "dragonclaw")}}
        with self.assertRaisesRegex(api.ApiError, "can't have done"):
            self.pl.post("/api/play/illusion", {"side": 1, "slot": 0, "record": body})
        self.assertEqual(self.pl.game.snaps[-1], was)
        self.assertEqual(self.pl.closed.events[0]["species"], "garchomp")

    def test_an_entered_hp_stays_the_share_i_saw(self):
        top = restore(self.pl.game.snaps[-1]).mon(1, 0).max_hp
        self.pl.post("/api/play/record", {"said": {}, "fixes": {"end": {"1:0": {"hp": top // 2}}}})
        self.pl.post("/api/play/illusion", {"side": 1, "slot": 0})
        fox = restore(self.pl.game.snaps[-1]).mon(1, 0)
        self.assertAlmostEqual(fox.hp / fox.max_hp, 0.5, delta=0.02)

    def test_a_stone_nobody_has_seen_is_on_offer_until_an_item_is(self):
        sheet = lambda game, s: game["closed"]["species"][s]["stones"]
        self.assertEqual([s["form"] for s in sheet(self.game, "charizard")], ["charizard-mega-x", "charizard-mega-y"])
        self.assertEqual(sheet(self.game, "farigiraf"), [])
        game = self.pl.post("/api/play/seen", {"species": "charizard", "item": "charizarditex"})["game"]
        self.assertEqual([s["id"] for s in sheet(game, "charizard")], ["charizarditex"])
        self.assertTrue(any(o["choice"].get("mega") for o in game["now"]["menu"][1]["1"]))       # and now it can be logged
        game = self.pl.post("/api/play/seen", {"species": "charizard", "item": "lifeorb"})["game"]
        self.assertEqual(sheet(game, "charizard"), [])

    def test_a_flinch_can_be_told_of_one_the_engine_had_fainted(self):
        game = self.pl.post("/api/play/seen", {"species": "garchomp", "move": "rockslide"})["game"]
        battle = restore(self.pl.game.snaps[-1])
        mine = battle.mon(0, 0)
        self.pl.post("/api/play/record", {"said": {}, "fixes": {"end": {"0:0": {"hp": 1}}}})
        game = self.pl.view(0)
        body = {"said": {"1,0": choice(game, 1, 0, "rockslide")}, "order": [[1, 0]]}
        card = lambda out: next(c for c in out["cards"] if c["key"] == "1,0")
        first = card(self.pl.post("/api/play/expect", body))
        late = next(d for d in first["draws"] if d.get("late") and d["on"] == mine.ref)
        self.assertEqual((late["after"], late["value"]), ("Flinched", False))
        out = card(self.pl.post("/api/play/expect", {**body, "told": {late["key"]: True}, "fixes": {"1,0": {"0:0": {"hp": 1}}}}))
        self.assertTrue(next(m for m in out["mons"] if m["ref"] == "0:0")["flinched"])


class Tiles(unittest.TestCase):
    def test_a_preview_names_the_mega_its_stone_makes(self):
        mon = build_mon({"species": "charizard", "ability": "blaze", "item": "charizarditey", "moves": ["protect"]})
        self.assertEqual((evolves(mon)["species"], evolves(mon)["ability"]), ("charizard-mega-y", "Drought"))
        mon.item = "leftovers"
        self.assertIsNone(evolves(mon))

    def test_a_closed_sheets_preview_shows_the_likely_ones(self):
        self.assertIn("charizard-mega-y", [m["species"] for m in closed.preview("Charizard")["megas"]])
        self.assertEqual(closed.preview("Farigiraf")["megas"], [])


class Cases(unittest.TestCase):
    """Each mechanic's turn replays as the game would show it."""

    def play(self, name):
        pl = P.make_play(case=name)
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 200
        return pl.post("/api/play/start", {"bring": [0, 1, 2, 3]})["game"]["nodes"]

    def plate(self, node, name):
        return next(m for side in node["board"] for m in side if m["name"] == name)

    def said(self, node, text):
        self.assertTrue(any(text in line for line in node["log"]), f"no “{text}” in {node['log']}")

    def test_mechanics_1(self):
        nodes = self.play("play-mechanics-1")
        self.said(nodes[1], "Disguise took the hit and was busted")
        self.assertEqual(self.plate(nodes[1], "Mimikyu")["form"], "Busted")
        self.assertEqual(self.plate(nodes[1], "Aegislash")["look"], "aegislash-blade")
        self.assertEqual(self.plate(nodes[2], "Aegislash")["look"], "aegislash-shield")
        self.said(nodes[2], "(spread)")                                   # Aegislash protected: Mimikyu still takes the cut
        self.said(nodes[3], "Emergency Exit")
        self.said(nodes[4], "switched places")
        self.said(nodes[5], "limber keeps Thunder Wave off it")

    def test_mechanics_2(self):
        nodes = self.play("play-mechanics-2")
        self.said(nodes[1], "drawn to Indeedee Female")
        self.assertEqual(self.plate(nodes[1], "Zoroark")["look"], "charizard")
        self.assertEqual(self.plate(nodes[2], "Indeedee Female")["boosts"], {"atk": 2, "spe": 2})
        self.said(nodes[3], "illusion wore off")
        self.assertEqual(self.plate(nodes[3], "Zoroark")["look"], "zoroark")
        self.said(nodes[4], "can't use Extreme Speed: flinch")
        self.assertEqual(self.plate(nodes[5], "Charizard")["look"], "charizard-mega-y")


class TheCases(unittest.TestCase):
    def test_both_open_on_vs_engine_with_six_a_side(self):
        from champions.explore import play
        from champions.explore.play_cli import opens_at
        for name in ("play-mechanics-1", "play-mechanics-2"):
            with self.subTest(name):
                case = play.load_case(name)
                self.assertEqual((opens_at(case), opens_at(case, True), opens_at(None)), ("open?sheet=engine", "closed-sheet", ""))
                data = play.make_play(case=name).page_data()
                self.assertEqual((len(data["team"]["sets"]), len(data["vs"]["sets"])), (6, 6))


if __name__ == "__main__":
    unittest.main()
