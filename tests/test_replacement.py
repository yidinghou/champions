"""Spec 013: a side that chooses its own replacements. The engine decision is `game.request_replacements(hold=)`,
`waiting_options` and `finish_replacement`; with no side held, every turn is what it was."""
import unittest

from champions.engine import game
from champions.engine.actions import Move, Switch
from champions.engine.replay import digest, snapshot
from champions.explore import api


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


MINE = [mon("garchomp", "sandveil", "dragonclaw", hp=1), mon("incineroar", "intimidate", "fakeout"),
        mon("rotom", "levitate", "surf"), mon("gengar", "cursedbody", "shadowball")]
THEIRS = [mon("dragonite", "innerfocus", "dragonclaw"), mon("gyarados", "intimidate", "surf"),
          mon("salamence", "intimidate", "surf"), mon("gengar", "cursedbody", "shadowball")]
KO_GARCHOMP = [Move(0, 0, "dragonclaw", (1, 0)), Move(0, 1, "fakeout", (1, 0)),
               Move(1, 0, "dragonclaw", (0, 0)), Move(1, 1, "surf")]


def faint(battle, side, *slots):
    for slot in slots:
        battle.sides[side].team[battle.sides[side].active[slot]].hp = 0


class Options(unittest.TestCase):
    def test_every_way_the_waiting_ones_fill_the_empty_slots(self):
        cases = [                                   # (fainted slots, benched, how many options)
            ((0,), [2, 3], 2), ((0,), [2], 1), ((0, 1), [2, 3], 2), ((0, 1), [2], 1)]
        for slots, bench, count in cases:
            with self.subTest(slots=slots, bench=bench):
                b = game.start([MINE, THEIRS], 1, "doubles")
                faint(b, 0, *slots)
                for out in (2, 3):
                    if out not in bench:
                        b.sides[0].team[out].hp = 0
                options = game.waiting_options(b, 0)
                self.assertEqual(len(options), count)
                self.assertTrue(all(len(pick) == (len(slots) if len(bench) >= len(slots) else len(bench)) for pick in options))
                self.assertTrue(all(isinstance(c, Switch) and c.slot in slots for pick in options for c in pick))
                if bench == [2]:
                    self.assertEqual([c.slot for c in options[0]], [0])             # the left slot

    def test_nothing_held_when_nobody_fainted_or_nobody_waits(self):
        b = game.start([MINE, THEIRS], 1, "doubles")
        self.assertIsNone(game.waiting_options(b, 0))
        faint(b, 0, 0)
        b.sides[0].team[2].hp = b.sides[0].team[3].hp = 0
        self.assertIsNone(game.waiting_options(b, 0))


class Hold(unittest.TestCase):
    def test_a_turn_with_nothing_to_hold_is_unchanged(self):
        choices = [Move(0, 0, "dragonclaw", (1, 0)), Move(0, 1, "fakeout", (1, 0)), Move(1, 0, "dragonclaw", (0, 1)),
                   Move(1, 1, "surf")]
        mine = [{k: v for k, v in s.items() if k != "hp"} for s in MINE]
        a, b = game.start([mine, THEIRS], 3, "doubles"), game.start([mine, THEIRS], 3, "doubles")
        game.play_turn(a, choices)
        game.play_turn(b, choices, hold=0)
        self.assertEqual(digest(a), digest(b))

    def test_a_held_turn_waits_and_finishing_in_bring_order_is_the_same_game(self):
        plain, held = game.start([MINE, THEIRS], 3, "doubles"), game.start([MINE, THEIRS], 3, "doubles")
        game.play_turn(plain, KO_GARCHOMP)
        game.play_turn(held, KO_GARCHOMP, hold=0)
        self.assertEqual(held.sides[0].active[0], 0)                       # Garchomp's slot still holds the fainted one
        pick = game.waiting_options(held, 0)[0]
        self.assertEqual(pick[0].to, plain.sides[0].active[0])             # bring order is the first option
        game.finish_replacement(held, 0, pick)
        self.assertEqual(digest(plain), digest(held))

    def test_the_engines_replacements_follow_bring_order_whatever_i_pick(self):
        theirs = [dict(s, hp=1) if i == 0 else s for i, s in enumerate(THEIRS)]
        for choose in (0, 1):
            b = game.start([MINE, theirs], 3, "doubles")
            game.play_turn(b, KO_GARCHOMP, hold=0)
            game.finish_replacement(b, 0, game.waiting_options(b, 0)[choose])
            self.assertEqual(b.sides[1].active[0], 2)                      # salamence: the next in order

    def test_a_pick_that_is_not_an_option_is_refused(self):
        b = game.start([MINE, THEIRS], 3, "doubles")
        game.play_turn(b, KO_GARCHOMP, hold=0)
        with self.assertRaisesRegex(ValueError, "not a legal replacement"):
            game.finish_replacement(b, 0, [Switch(0, 0, 1)])               # Incineroar is on the field


class Endpoint(unittest.TestCase):
    def test_the_step_reply_says_what_to_choose_and_the_replace_reply_plays_it(self):
        battle = game.start([MINE, THEIRS], 3, "doubles")
        reply = api.play(battle, KO_GARCHOMP, 5, hold=0)
        self.assertEqual(reply["replace"]["slots"], [0])
        self.assertEqual(reply["replace"]["options"][0]["view"][0]["mon"], "Garchomp")
        from champions.engine.replay import restore
        mid = restore(reply["state"])
        with self.assertRaisesRegex(api.ApiError, "not a legal replacement"):
            api.replace(mid, 0, [{"side": 0, "slot": 0, "switch": 1}])
        done = api.replace(mid, 0, reply["replace"]["options"][1]["pick"])
        self.assertEqual([s["k"] for s in done["steps"]], ["switch"])
        with self.assertRaisesRegex(api.ApiError, "nobody is waiting"):
            api.replace(restore(done["state"]), 0, [])


if __name__ == "__main__":
    unittest.main()
