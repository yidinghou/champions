import unittest

from champions.engine import arena, decisions, game
from champions.engine.teams import moves_data


def mon(species, ability="noability", item=None, moves=("protect",)):
    return {"species": species, "ability": ability, "item": item, "moves": list(moves)}


def board(a, b, c=None, d=None):
    """A doubles board: Player 1's `a` (and partner `c`), Player 2's `b` (and `d`)."""
    return game.start([[a, c or mon("dragonite")], [b, d or mon("skarmory")]], 1)


def user_and_target(a, b):
    battle = board(a, b)
    return battle.sides[0].team[0], battle.sides[1].team[0]


def why(a, move, b):
    user, target = user_and_target(a, b)
    return decisions.blocked(user, moves_data()[move], target)


class Blocked(unittest.TestCase):
    def test_ground_moves(self):
        attacker = mon("gyarados")
        self.assertIsNone(why(attacker, "earthquake", mon("snorlax", "thickfat")))
        self.assertEqual(why(attacker, "earthquake", mon("rotom", "levitate")), "ungrounded")
        self.assertEqual(why(attacker, "earthquake", mon("snorlax", item="airballoon")), "ungrounded")
        self.assertEqual(why(attacker, "earthquake", mon("gyarados")), "type")
        self.assertIsNone(why(attacker, "earthquake", mon("skarmory", item="ironball")))

    def test_bulletproof_scrappy_and_absorbing(self):
        self.assertEqual(why(mon("venusaur"), "sludgebomb", mon("chesnaught", "bulletproof")), "bulletproof")
        self.assertIsNone(why(mon("kangaskhan", "scrappy"), "bodyslam", mon("gengar")))
        self.assertEqual(why(mon("kangaskhan", "innerfocus"), "bodyslam", mon("gengar")), "type")
        self.assertEqual(why(mon("rotom"), "thunderbolt", mon("jolteon", "voltabsorb")), "absorbed")

    def test_mold_breaker_turns_abilities_off_but_not_items(self):
        digger = mon("excadrill", "moldbreaker")
        self.assertIsNone(why(digger, "earthquake", mon("rotom", "levitate")))
        self.assertIsNone(why(digger, "thunderbolt", mon("jolteon", "voltabsorb")))
        self.assertEqual(why(digger, "earthquake", mon("snorlax", item="airballoon")), "ungrounded")

    def test_a_pokemon_never_blocks_its_own_move(self):
        user, _ = user_and_target(mon("rotom", "levitate", "airballoon"), mon("snorlax"))
        self.assertIsNone(decisions.blocked(user, moves_data()["earthquake"], user))
        user, _ = user_and_target(mon("jolteon", "voltabsorb"), mon("snorlax"))
        self.assertIsNone(decisions.blocked(user, moves_data()["thunderbolt"], user))


class Landing(unittest.TestCase):
    def reached(self, battle, move):
        user, foes = battle.sides[0].team[0], battle.sides[1].team
        return [m.species for m in decisions.landing(battle, user, moves_data()[move], list(foes))]

    def test_psychic_terrain_stops_priority_at_the_grounded(self):
        battle = board(mon("snorlax"), mon("clefable"), d=mon("skarmory"))
        self.assertEqual(self.reached(battle, "extremespeed"), ["clefable", "skarmory"])
        arena.set_terrain(battle, "psychic")
        self.assertEqual(self.reached(battle, "extremespeed"), ["skarmory"])

    def test_a_move_can_reach_nobody(self):
        self.assertEqual(self.reached(board(mon("gyarados"), mon("rotom", "levitate")), "earthquake"), [])


class Redirect(unittest.TestCase):
    def setUp(self):
        self.battle = board(mon("rotom"), mon("gyarados"), d=mon("raichu", "lightningrod"))
        self.user, self.aimed, self.rod = (self.battle.sides[0].team[0], self.battle.sides[1].team[0],
                                           self.battle.sides[1].team[1])

    def test_lightning_rod_draws_the_move_and_asking_changes_nothing(self):
        log = [str(e) for e in self.battle.log]
        draws = self.battle.rng.getstate()
        self.assertEqual(decisions.redirected_to(self.battle, self.user, moves_data()["thunderbolt"], self.aimed),
                         (self.rod, "lightningrod"))
        found = decisions.targets(self.battle, self.user, (1, 0), moves_data()["thunderbolt"])
        self.assertEqual((found.mons, found.drawn_from, found.cause), ([self.rod], self.aimed, "lightningrod"))
        self.assertEqual(decisions.landing(self.battle, self.user, moves_data()["thunderbolt"], found.mons), [])
        self.assertEqual([str(e) for e in self.battle.log], log)
        self.assertEqual(self.battle.rng.getstate(), draws)
        self.assertEqual(self.rod.stages["spa"], 0)

    def test_other_types_are_not_drawn(self):
        self.assertEqual(decisions.redirected_to(self.battle, self.user, moves_data()["shadowball"], self.aimed),
                         (self.aimed, None))


class Targets(unittest.TestCase):
    def test_a_fainted_choice_retargets_to_a_living_foe_as_the_engine_does(self):
        battle = board(mon("snorlax"), mon("clefable"), d=mon("skarmory"))
        battle.sides[1].team[0].hp = 0
        found = decisions.targets(battle, battle.sides[0].team[0], (1, 0), moves_data()["bodyslam"])
        self.assertEqual([m.species for m in found.mons], ["skarmory"])


if __name__ == "__main__":
    unittest.main()
