"""Spec 038: entry hazards, Toxic Debris and Mortal Spin, in the Python engine. Rust matches it in the gate's parity run
(rule sets "038: ...")."""
import unittest

from champions.engine import game
from champions.engine.actions import Move, Switch
from champions.engine.labels import field_chips
from champions.engine.rng import LabeledRng


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


def battle(mine, theirs, rolls=None):
    return game.start([mine, theirs], 1, "doubles", rng=LabeledRng(rolls))


def turn(b, *choices):
    start = len(b.log)
    game.play_turn(b, list(choices))
    return b.log[start:]


def events(log, kind, **match):
    return [e for e in log if e.kind == kind and all(e.data.get(k) == v for k, v in match.items())]


PROTECTS = mon("slowbro", "regenerator", "protect", "scald")
SNORLAX = mon("snorlax", "thickfat", "protect", "bodyslam")


def comes_in(incoming, conditions):
    """Side 1 has `conditions` and switches `incoming` in for its first slot; returns (battle, the new Pokémon, log)."""
    b = battle([PROTECTS, PROTECTS], [PROTECTS, PROTECTS, incoming])
    b.sides[1].conditions.update(conditions)
    log = turn(b, Move(0, 0, "protect", None), Move(0, 1, "protect", None), Switch(1, 0, 2), Move(1, 1, "protect", None))
    return b, b.sides[1].team[2], log


class OnEntry(unittest.TestCase):
    def test_stealth_rock_takes_an_eighth_times_the_rock_weakness(self):
        for species, ability, part in (("snorlax", "thickfat", 8), ("volcarona", "flamebody", 2), ("excadrill", "sandrush", 32)):
            b, new, log = comes_in(mon(species, ability, "protect"), {"stealthrock": 1})
            self.assertEqual(new.max_hp - new.hp, new.max_hp // part, species)
            self.assertTrue(events(log, "damage", mon=new.ref, cause="stealthrock"))

    def test_spikes_take_more_with_each_layer_and_miss_a_flying_type(self):
        for layers, part in ((1, 8), (2, 6), (3, 4)):
            b, new, _ = comes_in(SNORLAX, {"spikes": layers})
            self.assertEqual(new.max_hp - new.hp, new.max_hp * {8: 3, 6: 4, 4: 6}[part] // 24)
        b, new, _ = comes_in(mon("corviknight", "pressure", "protect"), {"spikes": 3})
        self.assertEqual(new.hp, new.max_hp)

    def test_toxic_spikes_poison_badly_with_two_layers(self):
        self.assertEqual(comes_in(SNORLAX, {"toxicspikes": 1})[1].status, "psn")
        self.assertEqual(comes_in(SNORLAX, {"toxicspikes": 2})[1].status, "tox")

    def test_a_grounded_poison_type_takes_toxic_spikes_away_and_steel_or_flying_leave_them(self):
        b, new, log = comes_in(mon("toxapex", "regenerator", "protect"), {"toxicspikes": 2})
        self.assertIsNone(new.status)
        self.assertNotIn("toxicspikes", b.sides[1].conditions)
        self.assertTrue(events(log, "field", which="toxicspikes", cause="absorbed"))
        for species, ability in (("kingambit", "defiant"), ("corviknight", "pressure")):
            b, new, _ = comes_in(mon(species, ability, "protect"), {"toxicspikes": 2})
            self.assertIsNone(new.status)
            self.assertEqual(b.sides[1].conditions["toxicspikes"], 2)

    def test_magic_guard_takes_no_hazard_damage_but_is_still_poisoned(self):
        b, new, _ = comes_in(mon("clefable", "magicguard", "protect"), {"stealthrock": 1, "spikes": 3, "toxicspikes": 1})
        self.assertEqual(new.hp, new.max_hp)
        self.assertEqual(new.status, "psn")

    def test_a_pokemon_that_faints_on_entry_does_nothing_and_the_next_one_comes(self):
        b = battle([mon("garchomp", "roughskin", "earthquake"), PROTECTS],
                   [mon("volcarona", "flamebody", "flamethrower"), PROTECTS, mon("gyarados", "intimidate", "protect"), SNORLAX])
        b.sides[1].conditions["stealthrock"] = 1
        b.sides[1].team[0].hp = 1
        gyarados = b.sides[1].team[2]
        gyarados.hp = gyarados.max_hp // 4                 # Water/Flying: Stealth Rock takes a quarter
        log = turn(b, Move(0, 0, "earthquake", None), Move(0, 1, "protect", None),
                   Move(1, 0, "flamethrower", (0, 1)), Move(1, 1, "protect", None))
        self.assertTrue(gyarados.fainted)
        self.assertFalse(events(log, "boost", cause="intimidate"))
        self.assertEqual(b.sides[1].active[0], 3)


class Setting(unittest.TestCase):
    def test_stealth_rock_goes_on_the_foes_side_through_protect_once(self):
        b = battle([mon("garchomp", "roughskin", "stealthrock", "spikes"), PROTECTS], [PROTECTS, PROTECTS])
        turn(b, Move(0, 0, "stealthrock", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertEqual(b.sides[1].conditions, {"stealthrock": 1})
        log = turn(b, Move(0, 0, "stealthrock", (1, 0)), Move(0, 1, "scald", (1, 0)),
                   Move(1, 0, "scald", (0, 0)), Move(1, 1, "scald", (0, 0)))
        self.assertTrue(events(log, "fail", reason="max_layers"))
        for _ in range(3):
            for m in b.sides[0].team:
                m.hp = m.max_hp                                 # kept standing for the test
            turn(b, Move(0, 0, "spikes", (1, 0)), Move(0, 1, "scald", (1, 0)),
                 Move(1, 0, "scald", (0, 0)), Move(1, 1, "scald", (0, 0)))
        self.assertEqual(b.sides[1].conditions["spikes"], 3)
        self.assertEqual(field_chips(b)[1][1], [{"name": "Stealth Rock", "left": None}, {"name": "Spikes ×3", "left": None}])

    def test_magic_bounce_lays_it_on_the_users_side(self):
        b = battle([mon("garchomp", "roughskin", "stealthrock"), PROTECTS], [mon("hatterene", "magicbounce", "protect"), PROTECTS])
        log = turn(b, Move(0, 0, "stealthrock", (1, 0)), Move(0, 1, "protect", None),
                   Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertTrue(events(log, "bounce", move="stealthrock"))
        self.assertEqual((b.sides[0].conditions.get("stealthrock"), b.sides[1].conditions.get("stealthrock")), (1, None))

    def test_toxic_debris_lays_toxic_spikes_when_hit_by_a_physical_move_up_to_two(self):
        b = battle([mon("glimmora", "toxicdebris", "protect", "powergem"), PROTECTS],
                   [mon("snorlax", "thickfat", "bodyslam", "hypervoice"), PROTECTS])
        turn(b, Move(0, 0, "powergem", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "hypervoice", None), Move(1, 1, "protect", None))
        self.assertNotIn("toxicspikes", b.sides[1].conditions)            # a special move lays nothing
        for _ in range(3):
            b.sides[0].team[0].hp = b.sides[0].team[0].max_hp     # kept standing for the test
            turn(b, Move(0, 0, "powergem", (1, 1)), Move(0, 1, "scald", (1, 1)),
                 Move(1, 0, "bodyslam", (0, 0)), Move(1, 1, "protect", None))
        self.assertEqual(b.sides[1].conditions["toxicspikes"], 2)


class MortalSpin(unittest.TestCase):
    def test_it_poisons_both_foes_and_clears_the_users_side(self):
        b = battle([mon("glimmora", "toxicdebris", "mortalspin"), PROTECTS],
                   [SNORLAX, mon("venusaur", "overgrow", "leechseed", "protect")], rolls={"secondary": [True, True]})
        b.sides[0].conditions.update({"stealthrock": 1, "spikes": 2, "toxicspikes": 1})
        b.sides[0].team[0].add_volatile("leechseed", {"by": [1, 1]})
        log = turn(b, Move(0, 0, "mortalspin", None), Move(0, 1, "protect", None),
                   Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
        self.assertEqual(b.sides[0].conditions, {})
        self.assertNotIn("leechseed", b.sides[0].team[0].volatiles)
        self.assertEqual(len(events(log, "field", cause="mortalspin")), 3)
        self.assertEqual(b.sides[1].team[0].status, "psn")


if __name__ == "__main__":
    unittest.main()
