"""A closed-sheet game (027): the opponent's sets are guessed, what they show is logged, and the engine plays stand-ins."""
import unittest

from champions.explore import api
from champions.explore import play as P

SIX = ["Charizard", "Farigiraf", "Venusaur", "Garchomp", "Incineroar", "Sylveon"]


def started():
    pl = P.make_play(case="play-real")
    pl.floor, pl.iterations = 0, 200
    pl.post("/api/play/start", {"real": True, "closed": {"name": "Them", "species": SIX}})
    out = pl.post("/api/play/leads", {"leads": [[0, 1], [3, 4]]})
    return pl, out["game"]


def choice(game, side, slot, move):
    return next(o["choice"] for o in game["now"]["menu"][side][str(slot)] if o["choice"].get("move") == move)


class ClosedSheetTest(unittest.TestCase):
    def setUp(self):
        self.pl, self.game = started()

    def tearDown(self):
        self.pl.drop()

    def sheet(self, game, species="garchomp"):
        return game["closed"]["species"][species]

    def test_starts_with_the_guess(self):
        g = self.sheet(self.game)
        self.assertEqual(self.game["closed"]["who"], "Them")
        self.assertEqual(g["moves"][0]["name"], "Dragon Claw")               # likeliest first (68% on Reg M-D usage)
        self.assertGreater(len(g["moves"]), 40)                              # and every move it can learn, for the search
        self.assertEqual(len(g["playing"]["moves"]), 4)
        self.assertIsNone(g["seen"]["item"])

    def test_a_move_the_data_never_lists_is_played_and_keeps_the_guess(self):
        out = self.pl.post("/api/play/seen", {"species": "garchomp", "move": "dragontail"})
        g = self.sheet(out["game"])
        self.assertTrue(out["playable"])
        self.assertIn("Dragon Tail", g["playing"]["moves"])
        p = {m["id"]: m["p"] for m in g["moves"]}
        self.assertEqual(p["dragontail"], 1.0)
        self.assertLess(p["protect"], 0.9)                                   # the other moves share the 3 slots left
        self.assertGreater(p["earthquake"], 0.15)                            # nothing collapses onto a few sets (27% before)
        self.assertTrue(any(o["choice"].get("move") == "dragontail" for o in out["game"]["now"]["menu"][1]["0"]))
        self.assertIn("not in the usage data", g["notes"][0]["text"])

    def test_an_item_seen_is_held_and_noted(self):
        out = self.pl.post("/api/play/seen", {"species": "garchomp", "item": "lifeorb"})
        g = self.sheet(out["game"])
        self.assertEqual(g["playing"]["item"], "Life Orb")
        self.assertEqual(g["seen"]["item"], "lifeorb")
        self.assertEqual(g["notes"][-1]["text"], "Life Orb: was 33% likely")
        out = self.pl.post("/api/play/seen", {"species": "garchomp", "item": "lifeorb", "remove": True})
        self.assertIsNone(self.sheet(out["game"])["seen"]["item"])

    def test_the_order_entered_is_a_speed_clue(self):
        body = {"said": {"1,0": choice(self.game, 1, 0, "rockslide"), "0,0": choice(self.game, 0, 0, "flamethrower")},
                "mega": {}, "order": [[1, 0], [0, 0]], "told": {}, "fixes": {}, "sends": {}}
        out = self.pl.post("/api/play/record", body)
        g = self.sheet(out["game"])
        speed = [n for n in g["notes"] if n.get("speed")]
        self.assertEqual(len(speed), 1)
        self.assertTrue(speed[0]["text"].startswith("moved before Charizard (152): Speed 153 or more"))
        self.assertGreaterEqual(g["speed"][0], 152)
        self.assertEqual(out["game"]["nodes"][-1]["turn"], 1)

    def test_going_back_drops_what_was_seen_after(self):
        body = {"said": {"1,0": choice(self.game, 1, 0, "protect")}, "mega": {}, "order": [[1, 0]], "told": {}, "fixes": {},
                "sends": {}}
        self.pl.post("/api/play/seen", {"species": "garchomp", "move": "protect"})
        self.pl.post("/api/play/record", body)
        self.pl.post("/api/play/seen", {"species": "incineroar", "move": "fakeout"})          # in turn 2
        out = self.pl.post("/api/play/reopen", {"turn": 1})
        self.assertEqual(self.sheet(out["game"], "incineroar")["seen"]["moves"], [])
        self.assertEqual(self.sheet(out["game"])["seen"]["moves"], ["protect"])               # turn 1's stays

    def test_speed_narrows_with_turn_order_and_nothing_else(self):
        start = self.sheet(self.game)["stats"]
        self.assertEqual(start["speed"]["hi"], 169)
        out = self.pl.post("/api/play/seen", {"species": "garchomp", "item": "lifeorb"})
        self.assertEqual(self.sheet(out["game"])["stats"], start)                 # an item says nothing of its spread
        body = {"said": {"1,0": choice(self.game, 1, 0, "rockslide"), "0,0": choice(self.game, 0, 0, "flamethrower")},
                "mega": {}, "order": [[1, 0], [0, 0]], "told": {}, "fixes": {}, "sends": {}}
        after = self.sheet(self.pl.post("/api/play/record", body)["game"])["stats"]
        self.assertGreaterEqual(after["speed"]["lo"], 152)                        # it moved before Charizard (152)

    def test_the_stat_bars_are_one_whole_set_that_fits_its_nature(self):
        from champions.explore import closed as C
        for slug, sh in self.game["closed"]["species"].items():
            self.assertEqual(sum(v["sp"]["likely"] for v in sh["stats"].values()), 66, slug)   # a set's points add up
        g = self.sheet(self.game)
        spread = "/".join(str(g["stats"][k]["sp"]["likely"]) for k in C.SPK)
        self.assertTrue(C.fits(g["nature_ids"][0], spread))
        self.assertFalse(C.fits("modest", "2/32/0/0/0/32"))                   # Modest on a physical spread clashes

    def test_my_own_stats_are_fixed(self):
        mine = self.game["closed"]["mine"]["charizard"]
        self.assertEqual(mine["stats"]["speed"], {"lo": 152, "hi": 152, "likely": 152, "sp": {"lo": 32, "hi": 32, "likely": 32}})
        self.assertEqual((mine["item_name"], mine["ability"], mine["nature_ids"]), ("Charizardite Y", "Blaze", ["modest"]))

    def test_the_start_screen_shows_a_species_usual_set(self):
        p = self.pl.post("/api/play/species", {"name": "Abomasnow"})
        self.assertEqual(p["species"], "abomasnow")
        self.assertEqual(p["moves"][0]["name"], "Blizzard")
        self.assertEqual(p["items"][0]["name"], "Abomasite")
        self.assertEqual(p["abilities"][0]["name"], "Snow Warning")             # the data spells it snow-warning

    def test_a_species_it_doesnt_know_is_named(self):
        pl = P.make_play(case="play-real")
        with self.assertRaises(api.ApiError) as e:
            pl.post("/api/play/start", {"real": True, "closed": {"species": ["Garchomp", "Incinroar", "Sylveon", "Venusaur"]}})
        self.assertIn("Incinroar", str(e.exception))

    def test_a_game_after_it_plays_the_file_again(self):
        self.pl.post("/api/play/start", {"real": True})
        self.assertIsNone(self.pl.closed)
        self.assertEqual(self.pl.vs["team"], self.pl.vs_file["team"])
        self.assertIsNone(self.pl.view(0)["closed"])


if __name__ == "__main__":
    unittest.main()
