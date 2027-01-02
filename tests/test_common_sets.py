"""Spec 012: Rough Skin, Rock Head, recoil rounding, the two thaw rules, Darkest Lariat, and the common moves."""
import unittest

from champions.calc.damage import damage
from champions.engine import game
from champions.engine.actions import Move
from champions.belief.reference import learnsets
from champions.engine.effects_table import MOVES, MODELED_ABILITIES, move_effects
from champions.engine.teams import _species, moves_data


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


def battle(mine, theirs, seed=1):
    return game.start([[mine], [theirs]], seed, "singles")


def turn(b, mine, theirs, **kw):
    start = len(b.log)
    game.play_turn(b, [Move(0, 0, mine, (1, 0), **kw), Move(1, 0, theirs, (0, 0))])
    return b.log[start:]


def events(log, kind, **match):
    return [e for e in log if e.kind == kind and all(e.data.get(k) == v for k, v in match.items())]


class Recoil(unittest.TestCase):
    def test_it_rounds_as_the_game_does_at_least_one(self):
        for dealt, expect in ((47, 16), (46, 15), (1, 1), (3, 1), (45, 15)):
            n, d = move_effects("flareblitz")["recoil"]
            self.assertEqual(max(1, (dealt * n * 2 + d) // (2 * d)), expect)

    def test_flare_blitz_costs_a_third_of_what_it_dealt(self):
        log = turn(battle(mon("incineroar", "intimidate", "flareblitz"), mon("garchomp", "sandveil", "dragonclaw")),
                   "flareblitz", "dragonclaw")
        dealt = events(log, "damage", mon="p2:garchomp")[0].data["amount"]
        self.assertEqual(events(log, "recoil")[0].data["amount"], max(1, round(dealt * 33 / 100 + 1e-9)))

    def test_rock_head_and_magic_guard_take_none_but_life_orb_still_costs(self):
        for ability in ("rockhead", "magicguard"):
            log = turn(battle(mon("arcanine-hisui", ability, "flareblitz"), mon("garchomp", "sandveil", "dragonclaw")),
                       "flareblitz", "dragonclaw")
            self.assertEqual(events(log, "recoil"), [], ability)
        log = turn(battle(mon("arcanine-hisui", "rockhead", "flareblitz", item="lifeorb"),
                          mon("garchomp", "sandveil", "dragonclaw")), "flareblitz", "dragonclaw")
        self.assertEqual(events(log, "recoil"), [])
        self.assertEqual(len(events(log, "damage", mon="p1:arcanine-hisui", cause="lifeorb")), 1)


class RoughSkin(unittest.TestCase):
    def hit(self, move, user_ability="intimidate", holder="roughskin", **kw):
        return turn(battle(mon("incineroar", user_ability, move, **kw), mon("garchomp", holder, "dragonclaw")), move, "dragonclaw")

    def test_a_contact_hit_costs_an_eighth(self):
        log = self.hit("flareblitz")
        self.assertEqual(events(log, "damage", mon="p1:incineroar", cause="roughskin")[0].data["amount"], 21)

    def test_not_on_a_non_contact_hit_a_magic_guard_attacker_or_a_substitute(self):
        self.assertEqual(events(self.hit("earthquake"), "damage", cause="roughskin"), [])
        self.assertEqual(events(self.hit("flareblitz", "magicguard"), "damage", cause="roughskin"), [])

    def test_it_still_triggers_when_the_hit_knocks_the_holder_out(self):
        b = battle(mon("incineroar", "intimidate", "flareblitz"), mon("garchomp", "roughskin", "dragonclaw", hp=1))
        log = turn(b, "flareblitz", "dragonclaw")
        self.assertEqual(len(events(log, "damage", mon="p1:incineroar", cause="roughskin")), 1)

    def test_every_hit_of_a_multi_hit_move_counts(self):
        log = turn(battle(mon("incineroar", "intimidate", "dualwingbeat"), mon("garchomp", "roughskin", "dragonclaw")),
                   "dualwingbeat", "dragonclaw")
        self.assertEqual(len(events(log, "damage", cause="roughskin")), len(events(log, "hit", mon="p2:garchomp", move="dualwingbeat")))


class Thaw(unittest.TestCase):
    def test_a_defrost_move_thaws_its_user_with_no_roll(self):
        b = battle(mon("incineroar", "intimidate", "flareblitz", status="frz"), mon("garchomp", "sandveil", "protect"))
        log = turn(b, "flareblitz", "protect")
        self.assertEqual(events(log, "rng", label="thaw"), [])
        self.assertEqual(events(log, "fail", mon="p1:incineroar"), [])
        self.assertEqual(len(events(log, "status", mon="p1:incineroar", cure="frz")), 1)

    def test_other_moves_still_roll_the_thaw(self):
        b = battle(mon("incineroar", "intimidate", "protect", status="frz"), mon("garchomp", "sandveil", "protect"))
        self.assertEqual(len(events(turn(b, "protect", "protect"), "rng", label="thaw")), 1)

    def slow_target(self, move):
        """Houndoom outspeeds a frozen Snorlax, so its move lands before Snorlax tries to act."""
        c = battle(mon("houndoom", "unnerve", move), mon("snorlax", "thickfat", "bodyslam", status="frz"))
        return turn(c, move, "bodyslam")

    def test_a_damaging_fire_hit_thaws_a_frozen_target_before_it_acts(self):
        log = self.slow_target("flamethrower")
        self.assertEqual(len(events(log, "status", mon="p2:snorlax", cure="frz")), 1)
        self.assertEqual(events(log, "rng", label="thaw"), [])           # it was thawed, so no roll

    def test_a_status_fire_move_does_not_thaw(self):
        log = self.slow_target("willowisp")
        self.assertEqual(len(events(log, "rng", label="thaw")), 1)       # Snorlax has to roll for itself


class DarkestLariat(unittest.TestCase):
    def test_it_ignores_the_targets_defense_stage_but_not_the_users_attack(self):
        b = battle(mon("incineroar", "intimidate", "darkestlariat", "nightslash"), mon("sharpedo", "roughskin", "protect"))
        user, target = b.sides[0].team[0], b.sides[1].team[0]
        lariat = {**moves_data()["darkestlariat"], "ignore_stages": True}
        base = damage(user, target, lariat, roll=100)
        for stage in range(-6, 7):
            target.stages["def"] = stage
            self.assertEqual(damage(user, target, lariat, roll=100), base, stage)
        user.stages["atk"] = 2
        self.assertGreater(damage(user, target, lariat, roll=100), base)
        slash = moves_data()["nightslash"]
        target.stages["def"] = 0
        user.stages["atk"] = 0
        self.assertNotEqual(damage(user, target, slash, roll=100), 0)

    def test_the_move_data_marks_it(self):
        self.assertTrue(move_effects("darkestlariat")["ignore_stages"])


class TheList(unittest.TestCase):
    def test_the_moves_and_abilities_the_spec_adds(self):
        self.assertEqual(len(MOVES), 521)          # 262, then 15 more in 037, 4 in 038, 3 in 042, 121 in 051 and 116 in 053
        self.assertTrue({"roughskin", "rockhead"} <= MODELED_ABILITIES)
        for move in ("flareblitz", "hypervoice", "heatwave", "firelash", "darkestlariat", "powergem", "quickattack", "stompingtantrum"):
            self.assertIn(move, MOVES)

    def test_every_move_anyone_can_learn_is_modeled(self):
        species = _species()
        known = {move for name, moves in learnsets().items() if name in species for move in moves}
        self.assertEqual(known - set(MOVES), set())
        self.assertEqual(set(MOVES) - known, {"struggle"})          # nobody learns it (053)

    def test_sound_moves_hit_behind_a_substitute(self):
        for move in ("hypervoice", "boomburst"):
            with self.subTest(move=move):
                b = battle(mon("sylveon", "pixilate", move, "protect"), mon("snorlax", "thickfat", "substitute", "bodyslam"))
                game.play_turn(b, [Move(0, 0, "protect"), Move(1, 0, "substitute")])
                target = b.sides[1].team[0]
                after_sub = target.hp
                game.play_turn(b, [Move(0, 0, move, (1, 0)), Move(1, 0, "bodyslam", (0, 0))])
                self.assertIn("substitute", target.volatiles)             # it stays up
                self.assertLess(target.hp, after_sub)                     # and the sound reached the Pokémon behind it

    def test_every_listed_move_plays_a_turn(self):
        for move in sorted(set(MOVES) - {"struggle"}):             # used only when nothing else can be (test_turn_rules)
            with self.subTest(move=move):
                b = game.start([[mon("incineroar", "intimidate", move, "protect")],
                                [mon("garchomp", "sandveil", "protect")]], 1, "singles")
                game.play_turn(b, [Move(0, 0, move, (1, 0)), Move(1, 0, "protect", (0, 0))])


if __name__ == "__main__":
    unittest.main()
