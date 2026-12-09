"""Spec 036: Commander (Tatsugiri inside Dondozo) and Order Up, in the Python engine. Rust matches it in the gate's
parity run (rule set "036: commander...")."""
import unittest

from champions.engine import commander, decisions, game, pretty
from champions.engine.actions import Move, Switch
from champions.engine.rng import LabeledRng
from champions.engine.teams import moves_data
from champions.solver.actions import joint_actions


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


TATSU = mon("tatsugiri-curly", "commander", "dracometeor", "protect")
DOZO = mon("dondozo", "unaware", "orderup", "earthquake", "protect")
CHOMP = mon("garchomp", "roughskin", "dragonclaw", "earthquake", "dragontail", "protect")
INCIN = mon("incineroar", "intimidate", "fakeout", "flareblitz", "protect")


def battle(mine, theirs, rolls=None):
    return game.start([mine, theirs], 1, "doubles", rng=LabeledRng(rolls))


def turn(b, *choices):
    start = len(b.log)
    game.play_turn(b, list(choices))
    return b.log[start:]


def events(log, kind, **match):
    return [e for e in log if e.kind == kind and all(e.data.get(k) == v for k, v in match.items())]


class GoingIn(unittest.TestCase):
    def test_the_leads_go_in_after_intimidate_and_dondozo_rises_by_two(self):
        b = battle([TATSU, DOZO], [CHOMP, INCIN])
        tatsu, dozo = b.sides[0].team
        self.assertEqual(tatsu.volatiles["commanding"], 1)
        self.assertEqual(dozo.volatiles["commanded"], 0)
        self.assertEqual({k: dozo.stages[k] for k in commander.RAISED}, {"atk": 1, "spa": 2, "spe": 2, "def": 2, "spd": 2})
        kinds = [(e.kind, e.data.get("cause")) for e in b.log if e.kind == "boost"]
        self.assertEqual(kinds[:2], [("boost", "intimidate")] * 2)          # Intimidate first, then Commander

    def test_alone_or_without_a_dondozo_nothing_happens(self):
        b = battle([TATSU, CHOMP], [INCIN, mon("dondozo", "unaware", "protect")])
        self.assertFalse(any(commander.held(m) for s in b.sides for m in s.team))

    def test_a_dondozo_commanded_once_cant_be_again(self):
        from champions.engine.teams import build_battle
        b = build_battle([[TATSU, DOZO], [CHOMP, INCIN]], 1, "doubles", LabeledRng())
        b.sides[0].team[1].volatiles["commanded"] = 0
        game.open_battle(b, 1)
        self.assertNotIn("commanding", b.sides[0].team[0].volatiles)


class Inside(unittest.TestCase):
    def setUp(self):
        self.b = battle([TATSU, mon("dondozo", "unaware", "orderup", "earthquake", "protect", item="ejectbutton"), INCIN],
                        [CHOMP, mon("incineroar", "intimidate", "fakeout", "flareblitz", "protect", item="redcard"),
                         mon("pelipper", "drizzle", "protect")])

    def test_tatsugiri_has_no_choice_and_neither_can_switch(self):
        b = self.b
        mine = game.legal_choices(b, 0)
        self.assertEqual({c.slot for c in mine}, {1})
        self.assertFalse(any(isinstance(c, Switch) for c in mine))
        self.assertTrue(all(len(combo) == 1 for combo in joint_actions(b, 0)))
        with self.assertRaises(ValueError):
            game.validate(b, [Move(0, 0, "dracometeor", (1, 0))])

    def test_every_move_aimed_at_it_misses_and_the_solver_knows(self):
        b = self.b
        log = turn(b, Move(0, 1, "earthquake", None), Move(1, 0, "dragonclaw", (0, 0)), Move(1, 1, "fakeout", (0, 0)))
        missed = {(e.data["move"]) for e in events(log, "missed", mon="p1:tatsugiri-curly", reason="commanding")}
        self.assertEqual(missed, {"dragonclaw", "fakeout", "earthquake"})           # my own Earthquake too
        self.assertFalse(events(log, "damage", mon="p1:tatsugiri-curly"))
        tatsu, chomp = b.sides[0].team[0], b.sides[1].team[0]
        self.assertEqual(decisions.blocked(chomp, moves_data()["dragonclaw"], tatsu), "commanding")
        self.assertEqual(decisions.hit_damage(chomp, tatsu, moves_data()["dragonclaw"], 100), 0)
        self.assertIn("inside Dondozo", pretty._describe(events(log, "missed", move="dragonclaw")[0]))

    def test_nothing_forces_dondozo_out(self):
        b = self.b
        log = turn(b, Move(0, 1, "orderup", (1, 1)), Move(1, 0, "dragontail", (0, 1)), Move(1, 1, "flareblitz", (0, 1)))
        self.assertEqual(b.sides[0].active, [0, 1])
        self.assertEqual(b.sides[0].team[1].item, "ejectbutton")                  # kept
        self.assertEqual(b.sides[1].team[1].item, None)                           # Red Card used up all the same
        self.assertTrue(events(log, "item", item="redcard"))
        self.assertFalse(events(log, "switch"))

    def test_dondozo_fainting_lets_tatsugiri_out(self):
        b = self.b
        b.sides[0].team[1].hp = 1
        turn(b, Move(0, 1, "orderup", (1, 0)), Move(1, 0, "dragonclaw", (0, 1)), Move(1, 1, "fakeout", (0, 1)))
        tatsu = b.sides[0].team[0]
        self.assertNotIn("commanding", tatsu.volatiles)
        self.assertIn(0, {c.slot for c in game.legal_choices(b, 0)})


class CancelledMidTurn(unittest.TestCase):
    def test_a_dondozo_pivoted_in_cancels_tatsugiris_move(self):
        pelipper = mon("pelipper", "drizzle", "uturn", "protect", nature="timid", sp="0/0/0/0/0/32")
        slow = mon("tatsugiri-curly", "commander", "dracometeor", "protect", nature="quiet", sp="0/0/0/0/0/0")
        b = battle([pelipper, slow, DOZO], [CHOMP, INCIN])
        log = turn(b, Move(0, 0, "uturn", (1, 1), pivot_to=2), Move(0, 1, "dracometeor", (1, 0)),
                   Move(1, 0, "protect", None), Move(1, 1, "flareblitz", (0, 0)))
        self.assertTrue(events(log, "switch", mon="p1:dondozo"))
        self.assertFalse(events(log, "move", mon="p1:tatsugiri-curly"))
        self.assertIn("commanding", b.sides[0].team[1].volatiles)


class OrderUp(unittest.TestCase):
    def test_the_form_inside_picks_the_stat(self):
        for form, stat in (("curly", "atk"), ("droopy", "def"), ("stretchy", "spe")):
            b = battle([mon(f"tatsugiri-{form}", "commander", "protect"), DOZO], [CHOMP, mon("pelipper", "drizzle", "protect")])
            before = dict(b.sides[0].team[1].stages)
            turn(b, Move(0, 1, "orderup", (1, 0)), Move(1, 0, "protect", None), Move(1, 1, "protect", None))
            self.assertEqual(b.sides[0].team[1].stages[stat], before[stat])        # protected: no hit, no boost
            turn(b, Move(0, 1, "orderup", (1, 0)), Move(1, 0, "dragonclaw", (0, 1)), Move(1, 1, "protect", None))
            self.assertEqual(b.sides[0].team[1].stages[stat], before[stat] + 1, form)

    def test_no_boost_without_a_tatsugiri_inside(self):
        b = battle([mon("dondozo", "unaware", "orderup"), mon("pelipper", "drizzle", "protect")], [CHOMP, INCIN])
        before = dict(b.sides[0].team[0].stages)
        turn(b, Move(0, 0, "orderup", (1, 0)), Move(0, 1, "protect", None), Move(1, 0, "protect", None), Move(1, 1, "flareblitz", (0, 1)))
        self.assertEqual(b.sides[0].team[0].stages, before)


class SavedAndRestored(unittest.TestCase):
    def test_the_volatiles_survive_a_snapshot(self):
        from champions.engine.replay import restore, snapshot
        b = battle([TATSU, DOZO], [CHOMP, INCIN])
        again = restore(snapshot(b))
        self.assertEqual(again.sides[0].team[0].volatiles["commanding"], 1)
        self.assertEqual(again.sides[0].team[1].volatiles["commanded"], 0)
        self.assertEqual({c.slot for c in game.legal_choices(again, 0)}, {1})


if __name__ == "__main__":
    unittest.main()
