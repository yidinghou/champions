"""The rules the two tournament teams of 2026-12-07 needed (teams/conner-pietrusinski.json, teams/sam-pletcher.json)."""
import json
import unittest
from pathlib import Path

from champions.engine import game
from champions.engine.actions import Move
from champions.engine.rng import TellingRng
from champions.engine.turn import move_priority

TEAMS = Path(__file__).resolve().parents[1] / "teams"


def mon(species, ability, *moves, item=None):
    return {"species": species, "ability": ability, "moves": list(moves), "item": item}


def doubles(mine, theirs):
    """A battle whose dice go the likely way (a 10% effect doesn't happen), unless told."""
    return game.start([mine, theirs], seed=1, rng=TellingRng())


def play(b, *moves):
    """moves: (side, slot, move, target slot)."""
    game.play_turn(b, [Move(side, slot, move, (1 - side, at) if move != "helpinghand" else (side, 1 - slot))
                       for side, slot, move, at in moves])


class Rules(unittest.TestCase):
    def pair(self, first, second=None):
        return [first, second or mon("snorlax", "thickfat", "protect", "bodyslam", "crunch")]

    def test_both_teams_start_a_game(self):
        teams = [json.loads((TEAMS / f"{n}.json").read_text())["team"] for n in ("conner-pietrusinski", "sam-pletcher")]
        for i in range(0, 6, 2):
            game.start([teams[0][i:i + 2], teams[1][i:i + 2]], seed=1)

    def test_sucker_punch_works_only_on_one_about_to_attack(self):
        for theirs, hurt in (("bodyslam", True), ("protect", False)):
            b = doubles(self.pair(mon("kingambit", "defiant", "suckerpunch")), self.pair(mon("farigiraf", "innerfocus", theirs)))
            play(b, (0, 0, "suckerpunch", 0), (0, 1, "protect", 0), (1, 0, theirs, 1), (1, 1, "protect", 0))
            self.assertEqual(b.mon(1, 0).hp < b.mon(1, 0).max_hp, hurt, theirs)

    def test_helping_hand_raises_its_partners_damage(self):
        taken = []
        for move in ("helpinghand", "protect"):
            b = doubles([mon("farigiraf", "innerfocus", "helpinghand", "protect"), mon("snorlax", "thickfat", "bodyslam")],
                        self.pair(mon("farigiraf", "innerfocus", "trickroom")))
            play(b, (0, 0, move, 0), (0, 1, "bodyslam", 0), (1, 0, "trickroom", 0), (1, 1, "bodyslam", 1))
            taken.append(b.events("damage", mon="p2:farigiraf")[0].data["amount"])
        self.assertAlmostEqual(taken[0] / taken[1], 1.5, delta=0.05)

    def test_armor_tail_stops_a_priority_move_at_either_of_its_side(self):
        b = doubles(self.pair(mon("sneasler", "unburden", "fakeout")), self.pair(mon("farigiraf", "armortail", "trickroom")))
        play(b, (0, 0, "fakeout", 1), (0, 1, "protect", 0), (1, 0, "trickroom", 0), (1, 1, "bodyslam", 1))
        self.assertEqual(b.events("blocked")[0].data["reason"], "armortail")

    def test_last_respects_grows_with_each_fainted_ally(self):
        from champions.engine import decisions
        b = doubles([mon("basculegion-male", "adaptability", "lastrespects"), mon("snorlax", "thickfat", "protect"),
                     mon("kingambit", "defiant", "protect")], self.pair(mon("farigiraf", "innerfocus", "trickroom")))
        b.sides[0].team[2].hp = 0
        self.assertEqual(decisions.move_used(b, b.mon(0, 0), "lastrespects")["base_power"], 100)

    def test_grassy_glide_has_priority_on_grassy_terrain(self):
        b = doubles(self.pair(mon("rillaboom", "grassysurge", "grassyglide")), self.pair(mon("farigiraf", "innerfocus", "trickroom")))
        self.assertEqual(move_priority(b, b.mon(0, 0), "grassyglide"), 1)
        b.arena["terrain"] = None
        self.assertEqual(move_priority(b, b.mon(0, 0), "grassyglide"), 0)

    def test_freeze_dry_is_super_effective_on_water(self):
        from champions.engine import decisions
        b = doubles(self.pair(mon("aurorus", "snowwarning", "freezedry")), self.pair(mon("politoed", "drizzle", "protect")))
        self.assertEqual(decisions.type_multiplier(b, b.mon(0, 0), "freezedry", b.mon(1, 0)), 2.0)

    def test_throat_chop_and_psychic_noise_last_into_the_next_turn(self):
        b = doubles([mon("incineroar", "intimidate", "throatchop", "protect"), mon("farigiraf", "innerfocus", "psychicnoise", "protect")],
                    [mon("snorlax", "thickfat", "hypervoice", "protect"), mon("snorlax", "thickfat", "synthesis", "protect")])
        play(b, (0, 0, "throatchop", 0), (0, 1, "psychicnoise", 1), (1, 0, "protect", 0), (1, 1, "bodyslam" if False else "synthesis", 0))
        self.assertIn("healblock", b.mon(1, 1).volatiles)
        self.assertEqual(b.mon(1, 1).heal(50), 0)
        self.assertNotIn("synthesis", [c.move for c in game.legal_choices(b, 1) if c.slot == 1 and isinstance(c, Move)])

    def test_solid_rock_softens_a_super_effective_hit(self):
        from champions.calc.abilities import defense_mod
        b = doubles(self.pair(mon("camerupt", "solidrock", "protect")), self.pair(mon("politoed", "drizzle", "protect")))
        self.assertEqual((defense_mod(b.mon(0, 0), 2.0), defense_mod(b.mon(0, 0), 1.0)), (3072, 4096))

    def test_swords_dance(self):
        b = doubles(self.pair(mon("kingambit", "defiant", "swordsdance")), self.pair(mon("farigiraf", "innerfocus", "trickroom")))
        play(b, (0, 0, "swordsdance", 0), (0, 1, "protect", 0), (1, 0, "trickroom", 0), (1, 1, "protect", 0))
        self.assertEqual(b.mon(0, 0).stages["atk"], 2)

    def test_ancient_power_boosts_its_user_when_the_dice_say_so(self):
        b = game.start([self.pair(mon("camerupt", "solidrock", "ancientpower")), self.pair(mon("farigiraf", "innerfocus", "trickroom"))],
                       seed=1, rng=TellingRng({"secondary:ancientpower|p1:camerupt|p2:farigiraf|0": True}))
        play(b, (0, 0, "ancientpower", 0), (0, 1, "protect", 0), (1, 0, "trickroom", 0), (1, 1, "protect", 0))
        self.assertEqual([b.mon(0, 0).stages[s] for s in ("atk", "def", "spa", "spd", "spe")], [1] * 5)

    def test_flame_body_can_burn_a_contact_attacker(self):
        b = game.start([self.pair(mon("volcarona", "flamebody", "ragepowder")), self.pair(mon("rillaboom", "grassysurge", "woodhammer"))],
                       seed=1, rng=TellingRng({"flamebody|p2:rillaboom|p1:volcarona|0": True}))
        play(b, (0, 0, "ragepowder", 0), (0, 1, "protect", 0), (1, 0, "woodhammer", 0), (1, 1, "protect", 0))
        self.assertEqual(b.mon(1, 0).status, "brn")


if __name__ == "__main__":
    unittest.main()
