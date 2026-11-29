"""The solver leaves out a move that can only fail because the user is past its first turn out. The engine still
lists it, as the game does."""
import unittest

from champions.engine import game
from champions.engine.actions import Move
from champions.engine.effects_table import MOVES
from champions.explore import cases
from champions.solver.actions import slot_choices
from champions.solver.prior import candidate_slot_choices
from champions.solver.rollout import ROOT

FIRST_TURN_ONLY = sorted(m for m, effects in MOVES.items() if effects.get("first_turn_only"))


def mon(species, ability, *moves):
    return {"species": species, "ability": ability, "moves": list(moves)}


def singles(*moves):
    return game.start([[mon("incineroar", "intimidate", *moves)], [mon("garchomp", "sandveil", "dragonclaw")]], 1,
                      "singles")


def moves_of(choices):
    return [c.move for c in choices]


def after_a_turn(battle, move):
    game.play_turn(battle, [Move(0, 0, move, (1, 0)), Move(1, 0, "dragonclaw", (0, 0))])
    return battle


class SolverOptions(unittest.TestCase):
    def test_offered_only_on_the_first_turn_out(self):
        battle = singles("fakeout", "flamethrower")
        self.assertIn("fakeout", moves_of(slot_choices(battle, 0)[0]))
        after_a_turn(battle, "flamethrower")
        self.assertEqual(moves_of(slot_choices(battle, 0)[0]), ["flamethrower"])
        self.assertIn("fakeout", moves_of(game.legal_choices(battle, 0)))

    def test_kept_when_it_is_the_only_choice(self):
        battle = after_a_turn(singles("fakeout"), "fakeout")
        self.assertEqual(moves_of(slot_choices(battle, 0)[0]), ["fakeout"])

    def test_the_cases_shortlists(self):
        _, battle = cases.load_case("fakeout-second-turn")
        def incineroar():
            return moves_of(candidate_slot_choices(battle, 0, **ROOT)[0])
        self.assertEqual(incineroar(), ["fakeout", "fakeout", "protect"])
        game.play_turn(battle, [Move(0, 0, "protect"), Move(0, 1, "protect"), Move(1, 0, "protect"), Move(1, 1, "protect")])
        self.assertEqual(incineroar(), ["snarl", "protect"])

    def test_the_solver_and_the_engine_agree(self):
        """For each first-turn-only move the engine models: what the solver leaves out fails, what it keeps doesn't."""
        self.assertIn("fakeout", FIRST_TURN_ONLY)
        for move in FIRST_TURN_ONLY:
            for turns_before in (0, 1):
                with self.subTest(move=move, turns_before=turns_before):
                    battle = singles(move, "flamethrower")
                    for _ in range(turns_before):
                        after_a_turn(battle, "flamethrower")
                    offered = move in moves_of(slot_choices(battle, 0)[0])
                    start = len(battle.log)
                    after_a_turn(battle, move)
                    failed = any(e.kind == "fail" and e.data.get("reason") == "first_turn_only" for e in battle.log[start:])
                    self.assertEqual(offered, not failed)


if __name__ == "__main__":
    unittest.main()
