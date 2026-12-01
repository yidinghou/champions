import json
import threading
import unittest
import urllib.error
import urllib.request

from champions.engine.actions import Move
from champions.engine.effects_table import is_supported_move
from champions.engine.recorder import record_start
from champions.engine.replay import restore
from champions.explore import api, cases
from champions.explore.catalog import NO_ABILITY, catalog
from champions.explore.edit import edit, set_of
from champions.explore.server import Explorer, serve


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = catalog()
        cls.species = {s["id"]: s for s in cls.c["species"]}

    def test_a_species_offers_its_moves_and_its_own_mega_stone(self):
        garchomp = self.species["garchomp"]
        self.assertIn("earthquake", garchomp["learn"])
        self.assertTrue(garchomp["stones"]["garchompite"])
        self.assertNotIn("dragoninite", garchomp["stones"])
        usage = self.c["usage"]["garchomp"]["moves"]
        self.assertEqual(max(usage, key=usage.get), "protect")

    def test_only_what_the_engine_simulates_can_be_picked(self):
        can = self.c["can"]
        self.assertIn("sandveil", can["abilities"])
        self.assertIn(NO_ABILITY, can["abilities"])
        self.assertNotIn("emergencyexit", can["abilities"])
        self.assertFalse([i for i in can["items"] if i in self.species["garchomp"]["stones"]])
        self.assertTrue(set(can["moves"]) <= set(self.c["moves"]))
        self.assertTrue(set(can["abilities"]) <= set(self.c["abilities"]))
        self.assertTrue(set(can["items"]) <= set(self.c["items"]))

    def test_every_species_a_random_team_can_draw_has_four_playable_moves(self):
        """A common set draws from its common moves, then the tail, then anything it learns that the engine plays."""
        self.assertGreater(len(self.c["pool"]), 40)
        for name, weight in self.c["pool"]:
            self.assertGreater(weight, 0)
            self.assertGreaterEqual(sum(map(is_supported_move, self.species[name]["learn"])), 4, name)

    def test_the_tail_holds_playable_moves_the_species_learns_beyond_its_common_ones(self):
        for name, usage in self.c["usage"].items():
            self.assertFalse(set(usage["tail"]) & set(usage["moves"]), name)
            self.assertTrue(all(is_supported_move(m) and m in self.species[name]["learn"] for m in usage["tail"]), name)


def spec(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


TEAMS = [[spec("garchomp", "sandveil", "rockslide", "dragonclaw", "protect"),
          spec("incineroar", "blaze", "flamethrower", "protect")],
         [spec("dragonite", "innerfocus", "dragonclaw", "protect"), spec("gyarados", "intimidate", "protect")]]


def start(teams=TEAMS, seed=1):
    return api.node(cases.build(teams, seed, "test"))


def sets_of(node):
    return [[set_of(m) for m in side.team] for side in restore(node["state"]).sides]


def edited(node, change, preview=False):
    """The reply to `change(sets)` applied to the node's own sets."""
    teams = sets_of(node)
    change(teams)
    return edit({"state": node["state"], "teams": teams, **({"preview": True} if preview else {})})


def one_turn(node):
    """Garchomp uses Rock Slide while everyone else protects or hits it."""
    row = [Move(0, 0, "rockslide", (1, 0)), Move(0, 1, "protect")]
    col = [Move(1, 0, "dragonclaw", (0, 0)), Move(1, 1, "protect")]
    reply = api.step({"state": node["state"], "row": [c.to_dict() for c in row], "col": [c.to_dict() for c in col],
                      "seed": 4})
    battle = restore(reply["state"])
    battle.sides[0].team[0].stages["spe"] = 1                       # something an edit must keep
    return api.node(battle)


def swap(side, index, **changes):
    def change(teams):
        teams[side][index].update(changes)
    return change


class Edits(unittest.TestCase):
    def test_unchanged_sets_give_the_same_board(self):
        for node in (start(), one_turn(start())):
            self.assertEqual(edited(node, lambda t: None)["board"], node["board"])

    def test_an_edit_at_turn_0_starts_the_game_over_with_its_own_opening(self):
        node = start()
        self.assertEqual(node["board"][0][1]["boosts"], {"atk": -1})            # Gyarados' Intimidate
        reply = edited(node, swap(1, 1, ability="noability"))
        self.assertEqual((reply["turn"], reply["board"][0][1]["boosts"]), (0, {}))
        self.assertEqual(reply["steps"][0]["k"], "leads")
        self.assertFalse([s for s in reply["steps"] if s["k"] == "ability"])
        self.assertFalse([m for team in reply["before"] for m in team if m["active"]])
        self.assertEqual(reply["arena_before"], {"weather": None, "terrain": None})
        replaced = edited(node, swap(0, 1, species="dragonite", ability="innerfocus", moves=["dragonclaw"]))
        self.assertEqual((replaced["board"][0][1]["species"], replaced["board"][0][1]["slot"]), ("dragonite", 1))
        self.assertEqual(replaced["board"][0][1]["boosts"], {})                 # Inner Focus blocks it

    def test_a_new_lead_ability_plays_in_the_new_opening(self):
        reply = edited(start(), swap(0, 1, ability="intimidate", species="incineroar"))
        self.assertEqual([(s["mon"], s["ability"]) for s in reply["steps"] if s["k"] == "ability"],
                         [([1, 1], "Intimidate"), ([0, 1], "Intimidate")])

    def test_an_edit_later_keeps_what_it_should(self):
        node = one_turn(start())
        before = restore(node["state"])
        chomp, cat = before.sides[0].team[0], before.sides[0].team[1]
        self.assertLess(chomp.hp, chomp.max_hp)

        def change(teams):
            teams[0][0]["moves"] = ["rockslide", "earthquake", "protect"]
            teams[0][1] = {"species": "salamence", "ability": "intimidate", "item": None, "nature": "hardy",
                           "sp": "0/0/0/0/0/0", "moves": ["dragonclaw", "protect"]}
        reply = edited(node, change)
        after = restore(reply["state"])
        new, mence = after.sides[0].team[0], after.sides[0].team[1]
        self.assertEqual((after.turn, reply["before"], reply["steps"], reply["log"]), (1, None, [], []))
        self.assertEqual((new.hp, new.stages, new.pp["rockslide"]), (chomp.hp, chomp.stages, chomp.pp["rockslide"]))
        self.assertEqual(new.pp["earthquake"], catalog()["moves"]["earthquake"]["pp"])
        self.assertLessEqual(abs(mence.hp / mence.max_hp - cat.hp / cat.max_hp) * mence.max_hp, 1)
        self.assertEqual((mence.species, set(mence.stages.values()), after.sides[0].active), ("salamence", {0}, [0, 1]))
        self.assertEqual(after.sides[1].team[0], before.sides[1].team[0])         # the others are left alone
        row = [Move(0, 0, "earthquake"), Move(0, 1, "dragonclaw", (1, 0))]
        col = [Move(1, 0, "protect"), Move(1, 1, "protect")]
        played = api.step({"state": reply["state"], "row": [c.to_dict() for c in row],
                           "col": [c.to_dict() for c in col], "seed": 2})
        self.assertEqual(played["turn"], 2)

    def test_effects_naming_a_dropped_move_go_with_it(self):
        battle = restore(one_turn(start())["state"])
        chomp = battle.sides[0].team[0]
        chomp.item = "choicescarf"
        chomp.volatiles = {"choicelock": "rockslide", "encore": {"move": "rockslide", "turns": 2}, "confusion": 2}
        chomp.last_move = "rockslide"
        reply = edited(api.node(battle), swap(0, 0, moves=["dragonclaw", "protect"]))
        kept = restore(reply["state"]).sides[0].team[0]
        self.assertEqual((kept.volatiles, kept.last_move), ({"confusion": 2}, None))

    def test_refusals_say_why(self):
        node = start()
        for change, words in [
                (swap(0, 1, species="garchomp", ability="sandveil", moves=["protect"]), "a side can't have the same species twice"),
                (swap(0, 0, ability="emergencyexit"), "ability not modeled: emergencyexit"),
                (swap(0, 0, moves=[]), "each Pokémon needs a set with 1 to 4 moves"),
                (swap(0, 0, moves=["protect", "protect"]), "Garchomp has the same move twice"),
                (swap(0, 0, moves=["nosuchmove"]), "unknown move: nosuchmove"),
                (swap(0, 0, species="missingno"), "unknown species: missingno"),
                (swap(0, 0, moves=["sleeppowder"]), "Garchomp can't learn Sleep Powder"),
                (swap(0, 0, item="leek"), "item not modeled: leek"),
                (swap(0, 0, ability=3), "a set's species, ability, nature, sp and moves are strings"),
                (lambda t: t[0].pop(), "send one set per Pokémon, both sides, in team order")]:
            with self.subTest(words), self.assertRaisesRegex(api.ApiError, words):
                edited(node, change)

    def test_a_move_a_case_gave_the_pokemon_stays_editable(self):
        teams = [[spec("garchomp", "sandveil", "electricterrain", "protect")], [spec("gyarados", "intimidate", "protect")]]
        reply = edited(start(teams), swap(0, 0, item="leftovers"))
        self.assertEqual(reply["board"][0][0]["item"], "Leftovers")

    def test_a_mega_evolved_pokemons_set_cannot_change(self):
        battle = cases.build(TEAMS, 1, "test")
        battle.turn, battle.sides[0].team[0].mega = 1, True
        node = api.node(battle)
        self.assertEqual(edited(node, lambda t: None)["board"], node["board"])
        with self.assertRaisesRegex(api.ApiError, "Garchomp has Mega Evolved, so its set can't change now"):
            edited(node, swap(0, 0, item="leftovers"))

    def test_a_finished_game_is_refused(self):
        battle = cases.build(TEAMS, 1, "test")
        battle.winner = 0
        with self.assertRaisesRegex(api.ApiError, "the game is over"):
            edited(api.node(battle), lambda t: None)

    def test_a_preview_gives_the_board_the_edit_makes(self):
        for node in (start(), one_turn(start())):
            change = swap(0, 0, moves=["earthquake", "protect"], sp="32/0/0/0/0/0", item="leftovers")
            preview = edited(node, change, preview=True)
            real = edited(node, change)
            self.assertEqual((preview["problems"], preview["board"], preview["field"]),
                             ([], real["board"], real["field"]))

    def test_a_preview_lists_problems_instead_of_refusing(self):
        node = start()

        def change(teams):
            teams[0][0]["moves"] = [None, "sleeppowder", None, "protect"]
            teams[0][1]["moves"] = [None, None, None, None]
        reply = edited(node, change, preview=True)
        self.assertEqual(reply["problems"], ["Garchomp can't learn Sleep Powder", "Incineroar has no moves"])
        moves = reply["board"][0][0]["moves"]
        self.assertEqual([m and (m["id"], m.get("bad", False)) for m in moves],
                         [None, ("sleeppowder", True), None, ("protect", False)])

    def test_a_preview_shows_a_set_it_cannot_build_as_it_is(self):
        node = start()
        reply = edited(node, swap(0, 0, ability="emergencyexit"), preview=True)
        self.assertEqual((reply["problems"], reply["board"][0][0]), (["ability not modeled: emergencyexit"], node["board"][0][0]))


class EditServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Explorer(cases.build(TEAMS, 1, "test", record_start), budget=.05)
        cls.srv = serve(cls.app, 0)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def call(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data)) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.headers, e.read()

    def test_icons(self):
        code, headers, _ = self.call("/icon/garchomp.png")
        self.assertEqual((code, headers["Content-Type"]), (200, "image/png"))
        self.assertEqual(self.call("/icon/nope.png")[0], 404)
        self.assertEqual(self.call("/icon/../server.py")[0], 404)

    def test_the_page_carries_the_catalog_and_edit_answers(self):
        self.assertIn(b'"catalog":{', self.call("/")[2])
        node = self.app.start
        code, _, body = self.call("/api/edit", {"state": node["state"], "teams": sets_of(node)})
        self.assertEqual(code, 200, body)
        self.assertEqual(json.loads(body)["board"], json.loads(json.dumps(node["board"])))
        teams = sets_of(node)
        teams[0][0]["moves"] = ["sleeppowder"]
        code, _, body = self.call("/api/edit", {"state": node["state"], "teams": teams})
        self.assertEqual((code, json.loads(body)), (400, {"error": "Garchomp can't learn Sleep Powder"}))


if __name__ == "__main__":
    unittest.main()
