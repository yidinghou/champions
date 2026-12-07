import unittest

from champions.engine.effects_table import is_supported_move
from champions.explore.catalog import NO_ABILITY, catalog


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
        self.assertEqual(max(usage, key=usage.get), "dragonclaw")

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


if __name__ == "__main__":
    unittest.main()
