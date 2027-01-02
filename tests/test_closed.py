"""A closed-sheet game (027): the opponent's sets are guessed, what they show is logged, and the engine plays stand-ins."""
import time
import unittest

from champions.explore import api
from champions.explore import closed as C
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

    def test_every_move_says_whom_it_aims_at(self):
        # Enter stages a move and asks for its target, also when the move is off its likely four
        aim = {m["id"]: m["aim"] for m in self.sheet(self.game, "charizard")["moves"]}
        self.assertEqual((aim["flareblitz"], aim["heatwave"], aim["earthquake"], aim["protect"]), ("one", "foes", "all", None))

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


class DittoTest(unittest.TestCase):
    """053: a Ditto that became another has that one's moves, so what it uses is on that one's sheet, or on none."""
    DITTO = {"species": "ditto", "ability": "imposter", "item": "choicescarf", "nature": "bold", "sp": "32/0/32/0/2/0", "moves": ["transform"]}

    def begin(self, mine, theirs, leads):
        pl = P.make_play(case="play-real")
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 200
        if mine:
            pl.team = {**pl.team, "team": [self.DITTO, *pl.team["team"][1:]]}
        pl.post("/api/play/start", {"real": True, "closed": {"name": "Them", "species": theirs}})
        return pl, pl.post("/api/play/leads", {"leads": leads})["game"]

    def moves(self, game, side, slot):
        return {o["choice"]["move"] for o in game["now"]["menu"][side][str(slot)] if o["choice"].get("move")}

    def test_mine_shows_what_theirs_knows(self):
        pl, game = self.begin(True, SIX, [[0, 1], [3, 4]])
        board = game["nodes"][-1]["board"]
        self.assertEqual((board[0][0]["became"], board[1][0]["became"]), ("garchomp", None))
        self.assertEqual(self.moves(game, 0, 0), self.moves(game, 1, 0))
        new = "dragontail"
        self.assertNotIn(new, self.moves(game, 0, 0))
        game = pl.post("/api/play/seen", {"species": "garchomp", "move": new})["game"]          # "ditto dragon tail"
        self.assertIn(new, self.moves(game, 0, 0))
        out = pl.post("/api/play/record", {"said": {"0,0": choice(game, 0, 0, new), "1,0": choice(game, 1, 0, new)}, "mega": {},
                                           "order": [[0, 0], [1, 0]], "told": {}, "fixes": {"0,0": {"1:0": {"hp": 20}}}, "sends": {}})
        notes = out["game"]["closed"]["species"]["garchomp"]["notes"]
        self.assertFalse([n for n in notes if n.get("speed") or n.get("damage")])       # a copy's Speed and hits teach nothing

    def test_theirs_has_my_moves(self):
        pl, game = self.begin(False, ["Ditto", *SIX[1:]], [[0, 1], [0, 1]])
        self.assertEqual(game["closed"]["species"]["ditto"]["playing"]["ability"], "Imposter")
        self.assertEqual(self.moves(game, 1, 0), self.moves(game, 0, 0))
        out = pl.post("/api/play/record", {"said": {"1,0": choice(game, 1, 0, "flamethrower")}, "mega": {}, "order": [[1, 0]],
                                           "told": {}, "fixes": {}, "sends": {}})
        self.assertEqual(out["game"]["closed"]["species"]["ditto"]["seen"]["moves"], [])


class DamageClueTest(unittest.TestCase):
    """028: a hit whose HP I set moves the guess at attack and bulk, and the log says why."""

    def setUp(self):
        self.pl, self.game = started()
        board = self.game["nodes"][-1]["board"]
        self.charizard, self.garchomp = board[0][0], board[1][0]          # Garchomp is their team's index 0, in bring order

    def tearDown(self):
        self.pl.drop()

    def record(self, order, fixes):
        body = {"said": {"1,0": choice(self.game, 1, 0, "rockslide"), "0,0": choice(self.game, 0, 0, "flamethrower")},
                "mega": {}, "order": order, "told": {}, "fixes": fixes, "sends": {}}
        return self.pl.post("/api/play/record", body)["game"]

    def notes(self, game):
        return [n for n in game["closed"]["species"]["garchomp"]["notes"] if n.get("damage")]

    def test_a_hit_theirs_dealt_moves_its_attack(self):
        game = self.record([[1, 0], [0, 0]], {"1,0": {"0:0": {"hp": round(0.19 * self.charizard["max"])}}})
        note, = self.notes(game)
        self.assertEqual(note["text"], "Rock Slide took Charizard from 100% to 19% · Modest 9.4% → 75% · Levitate 29% → 46% · Life Orb 33% → 2.2%")
        self.assertEqual(note["move_name"], "Rock Slide")
        attack = game["closed"]["species"]["garchomp"]["stats"]["attack"]
        self.assertEqual((attack["likely"], attack["lo"], attack["hi"]), (135, 135, 200))   # ruled out, but kept at 0.5%

    def test_a_hit_theirs_took_moves_its_bulk_and_keeps_the_share_i_saw(self):
        hp = round(0.70 * self.garchomp["max"])
        game = self.record([[0, 0], [1, 0]], {"0,0": {"1:0": {"hp": hp}}})
        note, = self.notes(game)
        self.assertEqual(note["text"], "Flamethrower took Garchomp from 100% to 70% · Naive 0.1% → 7.0% · Sp. Def 105–107 → 94–107")
        self.assertEqual(note["hit_by"], "Flamethrower")
        stand_in = game["nodes"][-1]["board"][1][0]
        kept = self.pl.game.record["turns"][0]["real"]["fixes"]["0,0"]["1:0"]["hp"]
        self.assertNotEqual(stand_in["max"], self.garchomp["max"])          # the clue changed its HP stat ...
        self.assertAlmostEqual(kept / stand_in["max"], 0.70, delta=0.005)   # ... and what I entered stays 70%

    def test_a_reading_no_set_makes_changes_nothing(self):
        game = self.record([[1, 0], [0, 0]], {"1,0": {"0:0": {"hp": round(0.77 * self.charizard["max"])}}})
        note, = self.notes(game)
        self.assertEqual(note["text"], "Rock Slide took Charizard from 100% to 77% · no change")

    def test_an_hp_left_as_the_engine_had_it_is_no_clue(self):
        self.assertEqual(self.notes(self.record([[1, 0], [0, 0]], {})), [])

    def test_a_multi_hit_ko_tells_its_ability(self):
        """Population Bomb KO'd from full: only Technician can, however many of its 10 hits landed."""
        pl = P.make_play(case="play-real")
        pl.floor, pl.iterations = 0, 200
        try:
            pl.post("/api/play/start", {"real": True, "closed": {"name": "Them", "species": ["Maushold"] + SIX[1:]}})
            game = pl.post("/api/play/leads", {"leads": [[0, 1], [0, 1]]})["game"]
            bomb = next(o["choice"] for o in game["now"]["menu"][1]["0"]
                        if o["choice"]["move"] == "populationbomb" and o["choice"]["target"] == [0, 1])
            body = {"said": {"1,0": bomb}, "mega": {}, "order": [[1, 0]], "told": {}, "fixes": {"1,0": {"0:1": {"hp": 0}}},
                    "sends": {}}
            sheet = pl.post("/api/play/record", body)["game"]["closed"]["species"]["maushold-family-of-four"]
            note, = [n for n in sheet["notes"] if n.get("damage")]
            self.assertIn("Friend Guard 76% → 1.7%", note["text"])
            self.assertEqual(sheet["abilities"][0]["id"], "technician")
            self.assertEqual(sheet["playing"]["ability"], "Technician")
        finally:
            pl.drop()

    def test_watching_a_hit_changes_nothing(self):
        from champions.engine.replay import restore
        from champions.explore.real import play_recorded
        self.record([[1, 0], [0, 0]], {"1,0": {"0:0": {"hp": round(0.19 * self.charizard["max"])}}})
        g = self.pl.game
        turn = g.record["turns"][0]
        plain = play_recorded(restore(g.snaps[0]), turn, turn["seed"])["state"]
        watched = restore(g.snaps[0])
        seen = []
        watched.hit_seen = lambda ctx, target, **k: seen.append(target.species)
        self.assertEqual(play_recorded(watched, turn, turn["seed"])["state"], plain)
        self.assertIn("charizard", seen)


class DrawnSetsTest(unittest.TestCase):
    """029: the search draws their sets from the guess; the Matrix says how often each of their choices was in the set."""

    def setUp(self):
        self.pl = P.make_play(case="play-closed-mcts")
        self.pl.floor, self.pl.iterations = 0, 2000
        self.pl.post("/api/play/start", {"real": True, "closed": {"name": "Opp", "species": SIX}})
        self.game = self.pl.post("/api/play/leads", {"leads": [[0, 1], [0, 1]]})["game"]

    def tearDown(self):
        self.pl.drop()

    def sets(self):
        from champions.engine.replay import restore
        return self.pl._search_sets(restore(self.pl.game.snaps[-1]))

    def test_each_of_theirs_has_its_sets_weighted_to_one(self):
        sets = self.sets()
        self.assertEqual(len(sets), len(self.pl.game.teams[1]))
        for entry in sets:
            self.assertAlmostEqual(sum(x["w"] for x in entry), 1.0)
        self.assertGreater(len(sets[1]), 50)                                  # Farigiraf: many distinct sets
        self.assertEqual(sets, self.sets())                                   # seeded by the turn: the same again

    def test_what_was_seen_is_in_every_set(self):
        self.pl.post("/api/play/seen", {"species": "farigiraf", "move": "thunderbolt"})
        self.pl.post("/api/play/seen", {"species": "farigiraf", "item": "sitrusberry"})
        for x in self.sets()[1]:
            self.assertIn("thunderbolt", x["set"]["moves"])
            self.assertEqual(x["set"]["item"], "sitrusberry")

    def test_their_columns_say_how_often_each_choice_was_in_the_set(self):
        def psychic():
            table = self.pl.post("/api/play/value", {})["table"]
            for c in table["cols"]:
                for v, share in zip(c["view"], c["in_set"]):
                    if v.get("move") == "Psychic":
                        return share
            self.assertTrue(all("in_set" not in r for r in table["rows"]))
        self.assertLess(psychic(), 0.95)
        self.pl.post("/api/play/seen", {"species": "farigiraf", "move": "psychic"})
        self.assertEqual(psychic(), 1.0)

    def test_a_game_not_closed_draws_nothing(self):
        pl = P.make_play(case="play-real")
        pl.floor, pl.iterations = 0, 200
        pl.post("/api/play/start", {"real": True})
        pl.post("/api/play/leads", {"leads": [[0, 1], [0, 1]]})
        from champions.engine.replay import restore
        self.assertIsNone(pl._search_sets(restore(pl.game.snaps[-1])))
        self.assertTrue(all("in_set" not in c for c in pl.post("/api/play/value", {})["table"]["cols"]))
        pl.drop()


class PickerTest(unittest.TestCase):
    """033: the start screen's one search, and what a tile shows."""

    def test_the_list_is_every_species_with_usage_most_used_first_no_megas(self):
        got = C.species_list()
        self.assertEqual(len(got), 283)
        self.assertEqual([x["name"] for x in got[:4]], ["Rillaboom", "Heatran", "Sneasler", "Regidrago"])
        self.assertEqual(got[1]["types"], ["fire", "steel"])
        self.assertEqual([x["use"] for x in got], sorted((x["use"] for x in got), reverse=True))
        self.assertFalse(any("mega" in x["id"].split("-") for x in got))

    def test_a_name_with_a_space_from_the_list_starts_a_game(self):
        rotom = next(x["name"] for x in C.species_list() if x["id"] == "rotom-wash")
        self.assertEqual(rotom, "Rotom Wash")
        pl = P.make_play(case="play-real")
        pl.floor, pl.iterations = 0, 200
        out = pl.post("/api/play/start", {"real": True, "closed": {"species": [rotom, "Garchomp", "Incineroar", "Sylveon"]}})
        self.assertIn("rotom-wash", out["game"]["closed"]["species"])
        pl.drop()

    def test_a_blank_case_says_so(self):
        self.assertTrue(P.make_play(case="play-closed-pick").page_data()["case"]["blank"])
        self.assertFalse(P.make_play(case="play-closed-clues").page_data()["case"]["blank"])

    def test_a_tile_has_six_moves_three_items_and_its_types(self):
        p = C.preview("Garchomp")
        self.assertEqual(p["types"], ["dragon", "ground"])
        self.assertEqual(len(p["moves"]), 6)
        self.assertEqual([i["name"] for i in p["items"]], ["Life Orb", "Garchompite Z", "Choice Scarf"])
        self.assertEqual(p["items"][0]["id"], "lifeorb")
        self.assertEqual(p["abilities"][0]["name"], "Rough Skin")

    def test_charizards_usual_ability_is_not_drought(self):
        self.assertEqual(C.preview("Charizard")["abilities"][0]["name"], "Blaze")      # Drought is Mega Y's



class LeadSearchTest(unittest.TestCase):
    """035: the start screen's lead search, my best bring against their six's stand-ins."""

    def setUp(self):
        self.pl = P.make_play(case="play-closed-leads")
        self.pl.case = {**self.pl.case, "lead_iterations": 60}        # short searches (076)
        self.six = [c["name"] for c in self.pl.page_data()["vs"]["cards"]]

    def tearDown(self):
        self.pl.post("/api/play/lead-search", {"stop": True})
        self.pl.drop()

    def search(self, six=None):
        while True:
            out = self.pl.post("/api/play/lead-search", {"species": six or self.six})
            if "result" in out:
                return out["result"]
            time.sleep(.05)

    def test_five_of_my_brings_and_three_of_their_lead_pairs(self):
        got = self.search()
        self.assertEqual(got["iterations"], 60)
        self.assertEqual(len(got["mine"]), C.LEAD_MINE)
        self.assertEqual([b["p"] for b in got["mine"]], sorted((b["p"] for b in got["mine"]), reverse=True))
        for b in got["mine"]:
            self.assertEqual(len(set(b["bring"])), 4)
            self.assertTrue(-1 <= b["value"] <= 1)
        self.assertEqual(len(got["theirs"]), C.LEAD_THEIRS)
        for pair in got["theirs"]:
            self.assertEqual(pair["leads"], sorted(pair["leads"]))
            self.assertTrue(all(0 <= i < 6 for i in pair["leads"]))

    def test_the_same_six_and_count_give_the_same_answer(self):
        untimed = lambda r: {k: v for k, v in r.items() if k != "seconds"}      # the run time varies
        first = untimed(self.search())
        self.pl.post("/api/play/lead-search", {"stop": True})
        self.assertEqual(untimed(self.search()), first)

    def test_four_to_six_of_theirs(self):
        with self.assertRaises(api.ApiError):
            self.pl.post("/api/play/lead-search", {"species": self.six[:3]})
        self.assertEqual(len(self.search(self.six[:4])["theirs"]), C.LEAD_THEIRS)

    def test_a_species_whose_abilities_the_engine_cant_play_gets_the_inert_one(self):
        six = ["Lopunny", "Ditto", "Zoroark", "Garchomp"]       # Cute Charm isn't played; Imposter (053) and Illusion (042) are
        specs = C.ClosedSheet(six, "Them").specs()
        self.assertEqual([s["ability"] for s in specs[:3]], [C.S.INERT_ABILITY, "imposter", "illusion"])
        self.assertEqual(len(self.search(six)["mine"]), C.LEAD_MINE)

    def test_commander_beside_dondozo_keeps_it(self):                    # played with no ability until 036
        six = ["Tatsugiri", "Dondozo", "Sneasler", "Raichu"]
        self.assertEqual(C.ClosedSheet(six, "Them").specs()[0]["ability"], "commander")
        self.assertEqual(len(self.search(six)["mine"]), C.LEAD_MINE)
        self.pl.post("/api/play/start", {"seed": 1, "closed": {"species": six}})
        self.assertEqual(self.pl.vs["team"][0]["ability"], "commander")

    def test_it_shows_what_it_has_at_fifteen_seconds_and_goes_on(self):
        self.pl.case = {**self.pl.case, "lead_iterations": None}
        ask = lambda: self.pl.post("/api/play/lead-search", {"species": self.six})
        out = ask()
        self.assertEqual((out["searches"], "result" in out), (0, False))
        while not out["searches"]:
            time.sleep(.1)
            out = ask()
        self.assertNotIn("result", out)                                 # it has some, but 15 s aren't up
        self.assertTrue(0 < out["part"] < 1)
        self.pl._leads["born"] -= C.LEAD_SHOW
        early = ask()
        self.assertNotIn("result", early)                               # nor has it looked beyond its shortlist
        while "result" not in early:
            time.sleep(.1)
            early = ask()
        self.assertTrue(early["done"] < 1 and early["part"] == 1)
        self.assertEqual(len(early["result"]["mine"]), C.LEAD_MINE)
        while ask()["searches"] <= early["searches"]:
            time.sleep(.1)

    def test_another_six_of_mine_starts_it_again(self):
        self.pl.post("/api/play/lead-search", {"species": self.six})
        was = self.pl._leads["search"]
        self.pl.team = {**self.pl.team, "team": list(reversed(self.pl.team["team"]))}
        self.pl.post("/api/play/lead-search", {"species": self.six})
        self.assertIsNot(self.pl._leads["search"], was)

    def test_starting_the_game_stops_it(self):
        self.pl.post("/api/play/lead-search", {"species": self.six})
        self.pl.post("/api/play/start", {"seed": 1, "closed": {"species": self.six}})
        self.assertIsNone(getattr(self.pl, "_leads", None))


if __name__ == "__main__":
    unittest.main()
