"""Spec 051, step 3: the moves that knock out their user, Damp, and who wins when both sides' last Pokémon faint.
Rust is held to the same by rust/compare.py."""
import unittest

from champions.engine import game
from champions.engine.actions import Move, Switch
from champions.engine.rng import LabeledRng


def mon(species, ability="noability", *moves, **more):
    return {"species": species, "ability": ability, "moves": list(moves) or ["protect"], **more}


BULK = mon("snorlax", "noability", "protect", "recover")


def fight(mine, theirs, rolls=None, format="doubles"):
    b = game.start([mine, theirs], 1, format)
    b.rng = LabeledRng(rolls)
    b.rng.sink = b.log_event
    return b


def kinds(b, kind):
    return [e.data for e in b.log if e.kind == kind]


def side(b, n):
    return b.sides[n].team


class Explosion(unittest.TestCase):
    def boom(self, *also, ability="noability", mine=BULK, theirs=(BULK, BULK), rolls=None, **more):
        b = fight([mon("metagross", ability, "explosion", **more), mine, BULK], [*theirs, BULK], rolls)
        game.play_turn(b, [*also, Move(0, 0, "explosion", None)])
        return b

    def test_it_hits_everyone_else_and_its_user_faints(self):
        b = self.boom()
        self.assertTrue(side(b, 0)[0].fainted)
        for m in (side(b, 0)[1], side(b, 1)[0], side(b, 1)[1]):
            self.assertLess(m.hp, m.max_hp)

    def test_its_user_faints_behind_protect_a_miss_or_an_immunity(self):
        b = self.boom(Move(1, 0, "protect", None), Move(1, 1, "protect", None), Move(0, 1, "protect", None))
        self.assertTrue(side(b, 0)[0].fainted)
        self.assertEqual([m.hp for m in side(b, 1)], [m.max_hp for m in side(b, 1)])
        self.assertTrue(side(self.boom(rolls={"accuracy": [False] * 3}), 0)[0].fainted)
        ghost = mon("gengar", "noability")
        self.assertTrue(side(self.boom(theirs=(ghost, ghost), mine=ghost), 0)[0].fainted)

    def test_damp_stops_it_whoever_has_it(self):
        damp = mon("politoed", "damp")
        for where in ({"theirs": (damp, BULK)}, {"mine": damp}):
            b = self.boom(**where)
            self.assertFalse(side(b, 0)[0].fainted)
            self.assertEqual([d["reason"] for d in kinds(b, "fail")], ["damp"])
            self.assertEqual(kinds(b, "hit"), [])

    def test_mold_breaker_gets_through_damp(self):
        self.assertTrue(side(self.boom(ability="moldbreaker", theirs=(mon("politoed", "damp"), BULK)), 0)[0].fainted)

    def test_helping_hand_still_counts(self):
        def dealt(help):
            b = fight([mon("metagross", "noability", "explosion"), mon("indeedee-male", "noability", "helpinghand", "protect")], [BULK, BULK])
            game.play_turn(b, [Move(0, 1, "helpinghand" if help else "protect", (0, 0) if help else None), Move(0, 0, "explosion", None)])
            self.assertEqual(side(b, 0)[0].volatiles, {})
            return side(b, 1)[0].max_hp - side(b, 1)[0].hp
        self.assertGreater(dealt(True), dealt(False) * 1.4)

    def test_life_orb_and_shell_bell_do_nothing_for_a_fainted_user(self):
        for item in ("lifeorb", "shellbell"):
            b = self.boom(item=item)
            self.assertEqual((side(b, 0)[0].hp, len([d for d in kinds(b, "faint") if d["mon"] == "p1:metagross"])), (0, 1))

    def test_misty_explosion_is_stronger_on_misty_terrain(self):
        def dealt(ability):
            b = fight([mon("sylveon", ability, "mistyexplosion"), BULK], [BULK, BULK])
            game.play_turn(b, [Move(0, 0, "mistyexplosion", None)])
            return side(b, 1)[0].max_hp - side(b, 1)[0].hp
        self.assertAlmostEqual(dealt("mistysurge") / dealt("noability"), 1.5, delta=0.05)


class FinalGambit(unittest.TestCase):
    def gambit(self, target, *also, hp=60, **more):
        b = fight([mon("staraptor", "noability", "finalgambit", **more), BULK, BULK], [target, BULK, BULK])
        side(b, 0)[0].hp = hp
        for turn in (*also, [Move(0, 0, "finalgambit", (1, 0))]):
            game.play_turn(b, turn)
        return b, side(b, 0)[0], side(b, 1)[0]

    def test_it_deals_the_hp_its_user_had(self):
        for target in (BULK, mon("steelix"), mon("dragonite", "multiscale")):
            _, me, t = self.gambit(target)
            self.assertEqual((me.hp, t.max_hp - t.hp), (0, 60))

    def test_its_user_stays_when_it_does_not_land(self):
        b, me, t = self.gambit(mon("gengar"))
        self.assertEqual((me.hp, t.hp), (60, t.max_hp))
        b = fight([mon("staraptor", "noability", "finalgambit"), BULK], [BULK, BULK])
        game.play_turn(b, [Move(1, 0, "protect", None), Move(0, 0, "finalgambit", (1, 0))])
        self.assertFalse(side(b, 0)[0].fainted)

    def test_a_substitute_takes_it_and_its_user_still_faints(self):
        _, me, t = self.gambit(mon("milotic", "noability", "substitute"), [Move(1, 0, "substitute", None)])
        self.assertTrue(me.fainted)
        self.assertEqual(t.hp, t.max_hp - t.max_hp // 4)


class Memento(unittest.TestCase):
    def memento(self, target, *also, user="noability"):
        b = fight([mon("whimsicott", user, "memento"), BULK, BULK], [target, BULK, BULK])
        for turn in also:
            game.play_turn(b, turn)
        game.play_turn(b, [Move(0, 0, "memento", (1, 0))])
        return side(b, 0)[0].fainted, side(b, 1)[0].stages["atk"], side(b, 1)[0].stages["spa"]

    def test_both_attacks_drop_by_two_and_its_user_faints(self):
        self.assertEqual(self.memento(BULK), (True, -2, -2))

    def test_its_user_faints_even_if_nothing_could_drop(self):
        self.assertEqual(self.memento(mon("metagross", "clearbody")), (True, 0, 0))

    def test_its_user_stays_when_it_does_not_reach_its_target(self):
        self.assertEqual(self.memento(mon("gholdengo", "goodasgold")), (False, 0, 0))
        self.assertEqual(self.memento(mon("umbreon"), user="prankster"), (False, 0, 0))
        self.assertEqual(self.memento(mon("milotic", "noability", "substitute"), [Move(1, 0, "substitute", None)]), (False, 0, 0))


class HealingWish(unittest.TestCase):
    def wish(self, next_hp=1, status=None, before=None, theirs=BULK):
        b = fight([mon("gardevoir", "noability", "healingwish", "protect"), mon("hatterene", "noability", "allyswitch", "protect"),
                   mon("charizard", "noability", "protect"), BULK], [theirs, BULK])
        side(b, 0)[2].hp, side(b, 0)[2].status = next_hp or side(b, 0)[2].max_hp, status
        if before:
            before(b)
        game.play_turn(b, [Move(0, 0, "healingwish", None)])
        return b, side(b, 0)[2]

    def test_the_next_one_in_is_healed_in_full(self):
        b, m = self.wish(1, "brn")
        self.assertTrue(side(b, 0)[0].fainted)
        self.assertEqual((m.hp, m.status, b.sides[0].conditions), (m.max_hp, None, {}))

    def test_it_comes_before_the_hazards(self):
        b, m = self.wish(1, before=lambda b: b.sides[0].conditions.update(stealthrock=1))
        self.assertEqual(m.hp, m.max_hp - m.max_hp // 2)
        self.assertEqual(b.sides[0].conditions, {"stealthrock": 1})

    def test_one_at_full_health_leaves_it_for_the_next(self):
        b, m = self.wish(0)
        self.assertEqual(b.sides[0].conditions, {"healingwish": 1})
        side(b, 0)[3].hp = 1
        game.play_turn(b, [Switch(0, 0, 3)])
        self.assertEqual((side(b, 0)[3].hp, b.sides[0].conditions), (side(b, 0)[3].max_hp, {}))

    def test_it_waits_at_its_own_place_and_ally_switch_brings_someone_to_it(self):
        b, m = self.wish(0)
        side(b, 0)[1].hp = 1
        game.play_turn(b, [Move(0, 1, "protect", None)])
        self.assertEqual(side(b, 0)[1].hp, 1)
        game.play_turn(b, [Move(0, 1, "allyswitch", None)])
        self.assertEqual((side(b, 0)[1].hp, b.sides[0].conditions), (side(b, 0)[1].max_hp, {}))

    def test_with_nobody_to_come_in_it_fails(self):
        b = fight([mon("gardevoir", "noability", "healingwish"), BULK], [BULK, BULK])
        game.play_turn(b, [Move(0, 0, "healingwish", None)])
        self.assertFalse(side(b, 0)[0].fainted)
        self.assertEqual(kinds(b, "fail")[-1]["reason"], "no_bench")

    def test_the_page_names_it_and_counts_no_turns(self):
        from champions.engine import labels
        self.assertEqual(labels.field_chips(self.wish(0)[0])[1][0], [{"name": "Healing Wish", "left": None}])


class BothSidesOut(unittest.TestCase):
    """Showdown: the side whose Pokémon fainted last wins."""
    def last(self, user, move, **more):
        b = fight([mon(user, "noability", move, **more)], [mon("gengar", "noability")], format="singles")
        side(b, 1)[0].hp = side(b, 0)[0].hp = 1
        return b

    def test_explosion_loses_and_recoil_wins(self):
        b = fight([mon("metagross", "noability", "explosion")], [mon("milotic")], format="singles")
        side(b, 1)[0].hp = 1
        game.play_turn(b, [Move(0, 0, "explosion", None)])
        self.assertEqual((side(b, 0)[0].hp, side(b, 1)[0].hp, b.winner), (0, 0, 1))
        b = self.last("staraptor", "bravebird")
        game.play_turn(b, [Move(0, 0, "bravebird", (1, 0))])
        self.assertEqual((side(b, 0)[0].hp, side(b, 1)[0].hp, b.winner), (0, 0, 0))

    def test_a_copy_for_search_answers_the_same(self):
        b = self.last("staraptor", "bravebird").clone(record=False)
        game.play_turn(b, [Move(0, 0, "bravebird", (1, 0))])
        self.assertEqual(b.winner, 0)


class TheCase(unittest.TestCase):
    def test_it_plays_as_its_lines_say(self):
        from champions.explore import play
        pl = play.make_play(case="play-self-knockouts")
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 200
        nodes = pl.post("/api/play/start", {"bring": [0, 1, 2, 3]})["game"]["nodes"]
        for turn, text in ((1, "Metagross (P2) can't use Explosion: Damp"), (2, "Garchomp (P1)'s Attack fell by 2 (stage -2)"),
                           (2, "Whimsicott (P2) fainted!"), (3, "Staraptor (P2) fainted!"), (3, "Garchomp (P1) takes 162 damage (53/215)"),
                           (4, "Metagross (P2) fainted!"), (4, "It doesn't affect Gholdengo (P2)"), (4, "Gardevoir (P1) protected itself")):
            with self.subTest(text):
                self.assertIn(text, nodes[turn]["log"])


if __name__ == "__main__":
    unittest.main()
