"""Regulation M-D: the balance changes (spec 024), and the effects table against the Champions overrides."""
import unittest

from champions.calc.damage import damage
from champions.engine import game
from champions.engine.actions import Move
from champions.engine.effects_table import MOVES
from champions.engine.rng import LabeledRng
from champions.engine.teams import moves_data


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


def start(p1, p2):
    return game.start([[p1], [p2]], seed=1, format="singles", rng=LabeledRng())


class Overrides(unittest.TestCase):
    """moves.json records what Champions changes; the hand-written table must say the same."""

    def test_secondary_chances(self):
        for move_id, effects in MOVES.items():
            stated = (moves_data()[move_id].get("champions_overrides") or {}).get("secondary")
            if stated and "chance" in stated:
                self.assertEqual([s["chance"] for s in effects.get("secondary", [])], [stated["chance"]], move_id)

    def test_self_drops(self):
        for move_id, effects in MOVES.items():
            stated = (moves_data()[move_id].get("champions_overrides") or {}).get("self")
            if stated and "boosts" in stated:
                self.assertEqual(effects.get("self_drop"), stated["boosts"], move_id)

    def test_the_overrides_are_read(self):
        self.assertEqual(moves_data()["ironhead"]["champions_overrides"]["secondary"],
                         {"chance": 20, "volatileStatus": "flinch"})
        self.assertEqual(moves_data()["makeitrain"]["champions_overrides"]["self"], {"boosts": {"spa": -2}})
        self.assertIn("slicing", moves_data()["dragonclaw"]["flags"])


class FlashFire(unittest.TestCase):
    def hit(self, move, ability="flashfire", user_ability="intimidate"):
        b = start(mon("charizard", user_ability, move), mon("heatran", ability, "flamethrower", "protect"))
        game.play_turn(b, [Move(0, 0, move, (1, 0))])
        return b, b.sides[1].team[0]

    def test_a_fire_move_does_nothing_and_leaves_the_boost(self):
        b, holder = self.hit("flamethrower")
        self.assertEqual(holder.hp, holder.max_hp)
        self.assertIn("flashfire", holder.volatiles)

    def test_a_status_fire_move_too(self):
        _, holder = self.hit("willowisp")
        self.assertIsNone(holder.status)
        self.assertIn("flashfire", holder.volatiles)

    def test_mold_breaker_ignores_it(self):
        _, holder = self.hit("flamethrower", user_ability="moldbreaker")
        self.assertLess(holder.hp, holder.max_hp)
        self.assertNotIn("flashfire", holder.volatiles)

    def test_the_boost_raises_fire_moves_whatever_the_ability_now_is(self):
        b = start(mon("charizard", "intimidate", "flamethrower"), mon("snorlax", "thickfat", "protect"))
        user, target, move = b.sides[0].team[0], b.sides[1].team[0], moves_data()["flamethrower"]
        plain = damage(user, target, move)
        user.volatiles["flashfire"] = True
        self.assertGreater(damage(user, target, move), plain * 14 // 10)


class MegaAbilities(unittest.TestCase):
    def test_water_compaction_raises_defense_two_stages_on_a_water_hit_only(self):
        for move, stage in (("aquajet", 2), ("quickattack", 0)):
            b = start(mon("azumarill", "thickfat", move), mon("heatran", "watercompaction", "protect"))
            game.play_turn(b, [Move(0, 0, move, (1, 0))])
            self.assertEqual(b.sides[1].team[0].stages["def"], stage, move)

    def test_special_order_raises_sp_atk_on_entry(self):
        b = start(mon("tatsugiri-curly", "specialorder", "protect"), mon("snorlax", "thickfat", "protect"))
        self.assertEqual(b.sides[0].team[0].stages["spa"], 1)


class Stalwart(unittest.TestCase):
    def hit(self, ability):
        b = start(mon("archaludon", ability, "dragonclaw"),
                  mon("snorlax", "thickfat", "protect", volatiles={"substitute": {"hp": 1000}}))
        game.play_turn(b, [Move(0, 0, "dragonclaw", (1, 0))])
        return b.sides[1].team[0]

    def test_it_hits_through_a_substitute(self):
        holder = self.hit("stalwart")
        self.assertLess(holder.hp, holder.max_hp)

    def test_without_it_the_decoy_takes_the_hit(self):
        holder = self.hit("noability")
        self.assertEqual(holder.hp, holder.max_hp)


if __name__ == "__main__":
    unittest.main()
