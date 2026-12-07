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


class Items(unittest.TestCase):
    """The eight new held items (spec 025)."""

    def dealt(self, user, target, move):
        b = start(user, target)
        return damage(b.sides[0].team[0], b.sides[1].team[0], moves_data()[move])

    def test_choice_band_and_specs_raise_their_own_side_only(self):
        for item, move, other in (("choiceband", "dragonclaw", "dragonpulse"), ("choicespecs", "dragonpulse", "dragonclaw")):
            target = mon("snorlax", "thickfat", "protect")
            bare = mon("garchomp", "roughskin", move)
            self.assertGreater(self.dealt(dict(bare, item=item), target, move), self.dealt(bare, target, move) * 14 // 10)
            self.assertEqual(self.dealt(dict(bare, item=item), target, other), self.dealt(bare, target, other))

    def test_a_choice_item_locks_its_holder_in(self):
        b = start(mon("garchomp", "roughskin", "dragonclaw", "earthquake", item="choiceband"),
                  mon("snorlax", "thickfat", "protect"))
        game.play_turn(b, [Move(0, 0, "dragonclaw", (1, 0))])
        self.assertEqual({c.move for c in game.legal_choices(b, 0) if isinstance(c, Move)}, {"dragonclaw"})

    def test_assault_vest_takes_special_hits_better_and_stops_status_moves(self):
        user = mon("garchomp", "roughskin", "dragonpulse")
        vest = mon("snorlax", "thickfat", "protect", "bodyslam", item="assaultvest")
        self.assertLess(self.dealt(user, vest, "dragonpulse"), self.dealt(user, dict(vest, item=None), "dragonpulse"))
        self.assertEqual(self.dealt(user, vest, "dragonclaw"), self.dealt(user, dict(vest, item=None), "dragonclaw"))
        b = start(vest, user)
        self.assertEqual({c.move for c in game.legal_choices(b, 0) if isinstance(c, Move)}, {"bodyslam"})

    def test_an_orb_gives_its_status_at_the_end_of_the_turn_and_hurts_from_the_next(self):
        for item, status in (("toxicorb", "tox"), ("flameorb", "brn")):
            b = start(mon("snorlax", "thickfat", "protect", item=item), mon("garchomp", "sandveil", "protect"))
            m = b.sides[0].team[0]
            game.play_turn(b, [])
            self.assertEqual((m.status, m.hp), (status, m.max_hp))
            game.play_turn(b, [])
            self.assertLess(m.hp, m.max_hp)

    def test_weakness_policy_answers_a_super_effective_hit_only(self):
        for move, stage in (("icepunch", 2), ("rockslide", 0)):
            b = start(mon("weavile", "pressure", move), mon("garchomp", "sandveil", "protect", item="weaknesspolicy"))
            game.play_turn(b, [Move(0, 0, move, (1, 0))])
            holder = b.sides[1].team[0]
            if not holder.fainted:
                self.assertEqual((holder.stages["atk"], holder.stages["spa"]), (stage, stage), move)

    def test_adrenaline_orb_answers_intimidate_even_when_blocked(self):
        for ability, atk in (("sandveil", -1), ("clearbody", 0)):
            b = start(mon("incineroar", "intimidate", "protect"), mon("garchomp", ability, "protect", item="adrenalineorb"))
            holder = b.sides[1].team[0]
            self.assertEqual((holder.stages["atk"], holder.stages["spe"], holder.item), (atk, 1, None), ability)

    def test_mirror_herb_copies_what_a_foe_raised_once(self):
        b = start(mon("snorlax", "thickfat", "protect", item="mirrorherb"), mon("scizor", "technician", "bulkup"))
        game.play_turn(b, [Move(1, 0, "bulkup", None)])
        holder = b.sides[0].team[0]
        self.assertEqual((holder.stages["atk"], holder.stages["def"], holder.item), (1, 1, None))
        self.assertFalse([k for m in (holder, b.sides[1].team[0]) for k in m.volatiles if k.startswith("raised:")])
