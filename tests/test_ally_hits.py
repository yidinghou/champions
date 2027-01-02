"""Decision 087: a hit on its own ally is an option when the ally gains from it. Rust is held to the same by rust/compare.py."""
import unittest

from champions.engine.actions import Move
from champions.solver.actions import slot_choices

from tests.test_signature_moves import BULK, fight, me, mon


def at_ally(user, ally, **change):
    b = fight([user, ally], [BULK, BULK])
    for k, v in change.items():
        setattr(me(b, 1), k, v)
    return {c.move for c in slot_choices(b, 0)[0] if isinstance(c, Move) and c.target == (0, 1)}


WHIMSICOTT = mon("whimsicott", "prankster", "beatup", "moonblast", "tailwind", "encore")


class AllyHits(unittest.TestCase):
    def test_what_each_ally_is_glad_of(self):
        for ability, moves in (("weakarmor", {"beatup"}), ("justified", {"beatup"}), ("stamina", {"beatup", "moonblast"}), ("noability", set())):
            with self.subTest(ability):
                self.assertEqual(at_ally(WHIMSICOTT, mon("snorlax", ability)), moves)
        water = mon("milotic", "noability", "scald", "icebeam")
        self.assertEqual(at_ally(water, mon("snorlax", "watercompaction")), {"scald"})
        self.assertEqual(at_ally(mon("arcanine", "noability", "flamethrower", "protect"), mon("baxcalibur", "thermalexchange")), {"flamethrower"})

    def test_weakness_policy_wants_a_super_effective_hit(self):
        self.assertEqual(at_ally(WHIMSICOTT, mon("gengar", "noability", item="weaknesspolicy")), {"beatup"})
        self.assertEqual(at_ally(WHIMSICOTT, mon("snorlax", "noability", item="weaknesspolicy")), set())

    def test_not_when_it_costs_over_half_or_the_stat_is_full(self):
        hit = mon("garchomp", "noability", "earthquake", "dragonclaw")
        self.assertEqual(at_ally(hit, mon("archaludon", "stamina")), {"dragonclaw"})
        self.assertEqual(at_ally(hit, mon("archaludon", "stamina"), hp=10), set())
        full = {**me(fight([BULK, BULK])).stages, "def": 6}
        self.assertEqual(at_ally(hit, mon("archaludon", "stamina"), stages=full), set())


if __name__ == "__main__":
    unittest.main()
