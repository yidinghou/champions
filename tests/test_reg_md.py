"""Regulation M-D: the balance changes (spec 030), and the effects table against the Champions overrides."""
import unittest

from champions.calc.damage import damage
from champions.engine import arena, game, turn
from champions.engine.actions import Move
from champions.engine.effects_table import MOVES
from champions.engine.errors import Unsupported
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
    """The eight new held items (spec 031)."""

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


class Meta(unittest.TestCase):
    """The moves and abilities of M-D's common sets (spec 032). Each: what it does, and the case where it doesn't."""

    def hit(self, user, target, move, **kw):
        b = start(user, target)
        u, t = b.sides[0].team[0], b.sides[1].team[0]
        used = arena.adjust_move(b, moves_data()[move], MOVES[move], u)
        return damage(u, t, arena.against(used, u, t), **kw)

    def turn(self, mine, theirs, *picks):
        b = start(mine, theirs)
        game.play_turn(b, list(picks))
        return b, b.sides[0].team[0], b.sides[1].team[0]

    def fails(self, b, reason):
        return any(e.kind == "fail" and e.data["reason"] == reason for e in b.log)

    def test_attacking_stat_abilities_raise_their_own_type(self):
        wall = mon("snorlax", "thickfat", "protect")
        for ability, move, other in (("dragonsmaw", "dragonclaw", "bodyslam"), ("transistor", "thunderbolt", "bodyslam")):
            user = mon("garchomp", ability, move, other)
            bare = mon("garchomp", "noability", move, other)
            self.assertGreater(self.hit(user, wall, move), self.hit(bare, wall, move))
            self.assertEqual(self.hit(user, wall, other), self.hit(bare, wall, other))

    def test_toxic_boost_doubles_physical_power_only_while_poisoned(self):
        wall = mon("snorlax", "thickfat", "protect")
        user = mon("zangoose", "toxicboost", "bodyslam", status="psn")
        self.assertGreater(self.hit(user, wall, "bodyslam"), self.hit(dict(user, status=None), wall, "bodyslam") * 18 // 10)

    def test_unaware_ignores_the_other_sides_stages(self):
        b = start(mon("garchomp", "sandveil", "dragonclaw"), mon("snorlax", "unaware", "protect"))
        u, t = b.sides[0].team[0], b.sides[1].team[0]
        plain = damage(u, t, moves_data()["dragonclaw"])
        u.stages["atk"] = 6
        self.assertEqual(damage(u, t, moves_data()["dragonclaw"]), plain)
        t.ability = "thickfat"
        self.assertGreater(damage(u, t, moves_data()["dragonclaw"]), plain * 3)

    def test_sturdy_survives_a_knockout_from_full_hp(self):
        for ability, alive in (("sturdy", True), ("rockhead", False)):
            _, _, t = self.turn(mon("garchomp", "sandveil", "earthquake", sp="0/32/0/0/0/32"),
                                mon("pikachu", ability, "protect"), Move(0, 0, "earthquake", (1, 0)))
            self.assertEqual(not t.fainted, alive, ability)

    def test_armor_tail_stops_a_foes_priority_move(self):
        for ability, hurt in (("armortail", False), ("innerfocus", True)):
            _, _, t = self.turn(mon("garchomp", "sandveil", "aquajet"), mon("farigiraf", ability, "protect"),
                                Move(0, 0, "aquajet", (1, 0)))
            self.assertEqual(t.hp < t.max_hp, hurt, ability)

    def test_sucker_punch_needs_the_target_to_be_attacking(self):
        for move, fails in (("dragonclaw", False), ("swordsdance", True)):
            b, _, t = self.turn(mon("kingambit", "defiant", "suckerpunch"), mon("garchomp", "sandveil", "dragonclaw", "swordsdance"),
                                Move(0, 0, "suckerpunch", (1, 0)), Move(1, 0, move, (0, 0) if move == "dragonclaw" else None))
            self.assertEqual(self.fails(b, "target_not_attacking"), fails, move)

    def test_grassy_glide_goes_first_only_on_grassy_terrain(self):
        for ability, bonus in (("grassysurge", 1), ("overgrow", 0)):
            b = start(mon("rillaboom", ability, "grassyglide"), mon("garchomp", "sandveil", "protect"))
            self.assertEqual(turn.move_priority(b, b.sides[0].team[0], "grassyglide"), bonus, ability)

    def test_haze_clears_every_stage(self):
        _, mine, theirs = self.turn(mon("milotic", "competitive", "haze"), mon("garchomp", "sandveil", "swordsdance"),
                                    Move(0, 0, "haze", None), Move(1, 0, "swordsdance", None))
        self.assertEqual(theirs.stages["atk"], 0)      # Haze is the slower move here: Garchomp boosted first

    def test_feint_hits_through_protect(self):
        _, _, t = self.turn(mon("zangoose", "toxicboost", "feint"), mon("garchomp", "sandveil", "protect"),
                            Move(0, 0, "feint", (1, 0)), Move(1, 0, "protect", None))
        self.assertLess(t.hp, t.max_hp)

    def test_throat_chop_greys_out_sound_moves(self):
        b, _, t = self.turn(mon("incineroar", "blaze", "throatchop"), mon("snorlax", "thickfat", "hypervoice", "bodyslam"),
                            Move(0, 0, "throatchop", (1, 0)))
        self.assertEqual({c.move for c in game.legal_choices(b, 1) if isinstance(c, Move)}, {"bodyslam"})

    def test_power_and_stat_rules(self):
        wall = mon("snorlax", "thickfat", "protect")
        b = start(mon("regidrago", "noability", "dragonenergy"), wall)
        user = b.sides[0].team[0]
        user.hp = user.max_hp // 2
        self.assertEqual(arena.adjust_move(b, moves_data()["dragonenergy"], MOVES["dragonenergy"], user)["base_power"], 74)
        press = mon("registeel", "noability", "bodypress")
        self.assertEqual(self.hit(dict(press, item="choiceband"), wall, "bodypress"), self.hit(press, wall, "bodypress"))
        water = mon("milotic", "noability", "protect")
        ice = mon("ninetales-alola", "noability", "freezedry", "icebeam")
        self.assertGreater(self.hit(ice, water, "freezedry"), self.hit(ice, water, "icebeam"))

    def test_battle_bond_works_once(self):
        b = start(mon("greninja-battle-bond", "battlebond", "darkpulse", "protect"), mon("gengar", "cursedbody", "protect", hp=1))
        game.play_turn(b, [Move(0, 0, "darkpulse", (1, 0))])
        user = b.sides[0].team[0]
        self.assertEqual(user.stages["atk"], 0)         # the foe's last Pokemon: the game is over, no boost

    def test_commander_plays_alone_and_beside_dondozo(self):            # refused beside Dondozo until 036
        tatsugiri = mon("tatsugiri-curly", "commander", "protect")
        self.assertNotIn("commanding", start(tatsugiri, mon("garchomp", "sandveil", "protect")).sides[0].team[0].volatiles)
        b = game.start([[tatsugiri, mon("dondozo", "unaware", "protect")], [mon("garchomp", "sandveil", "protect")]], 1)
        self.assertIn("commanding", b.sides[0].team[0].volatiles)
