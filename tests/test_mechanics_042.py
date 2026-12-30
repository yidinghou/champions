"""Spec 042: Disguise, Stance Change, Ally Switch, Limber, Upper Hand, Psych Up, Illusion, the spread cut, and a told
flinch on one the engine had fainted. The Rust engine is held to the same rules draw for draw by rust/compare.py."""
import unittest

from champions.engine import forms, game
from champions.engine.actions import Move, Switch
from champions.engine.replay import digest, restore, snapshot
from champions.engine.rng import LabeledRng, TellingRng
from champions.engine.status import try_set_status
from champions.engine.teams import moves_data
from champions.engine.volatiles import before_move



def mon(species, ability="noability", *moves, **more):
    return {"species": species, "ability": ability, "moves": list(moves) or ["protect"], **more}


BULK = mon("snorlax", "noability", "protect", "bodyslam", "swordsdance")
MIMIKYU = mon("mimikyu-disguised", "disguise", "shadowsneak", "protect", "swordsdance")
AEGISLASH = mon("aegislash-shield", "stancechange", "ironhead", "kingsshield", "swordsdance", "protect")


def fight(mine, theirs, rolls=None):
    b = game.start([mine, theirs], 1)
    b.rng = LabeledRng(rolls)
    b.rng.sink = b.log_event
    return b


def kinds(b, kind):
    return [e.data for e in b.log if e.kind == kind]


class Disguise(unittest.TestCase):
    def hit(self, move, attacker="noability", species="garchomp", target=MIMIKYU, rolls=None):
        b = fight([mon(species, attacker, move), BULK], [target, BULK], rolls)
        game.play_turn(b, [Move(0, 0, move, (1, 0))])
        return b, b.sides[1].team[0]

    def test_the_first_hit_only_busts_it_for_an_eighth(self):
        b, m = self.hit("ironhead")
        self.assertEqual(m.max_hp - m.hp, m.max_hp // 8)
        self.assertEqual(m.form, "busted")
        self.assertEqual([e["cause"] for e in kinds(b, "damage")], ["disguise"])

    def test_the_second_hit_lands(self):
        b, m = self.hit("ironhead")
        left = m.hp
        game.play_turn(b, [Move(0, 0, "ironhead", (1, 0))])
        self.assertLess(m.hp, left)
        self.assertEqual(len(kinds(b, "form")), 1)

    def test_a_move_of_many_hits_busts_it_with_the_first(self):
        b, m = self.hit("dualwingbeat")
        self.assertGreater(m.max_hp - m.hp, m.max_hp // 8)

    def test_a_critical_hit_does_no_more(self):
        b, m = self.hit("ironhead", rolls={"crit": [True]})
        self.assertEqual(m.max_hp - m.hp, m.max_hp // 8)
        self.assertEqual(kinds(b, "crit"), [])

    def test_mold_breaker_goes_through(self):
        _, m = self.hit("ironhead", attacker="moldbreaker", species="excadrill")
        self.assertIsNone(m.form)
        self.assertLess(m.hp, m.max_hp)

    def test_the_moves_other_effects_still_happen(self):
        _, m = self.hit("sludgebomb", rolls={"secondary": [True]})
        self.assertEqual(m.status, "psn")

    def test_weakness_policy_waits_for_a_real_hit(self):
        _, m = self.hit("ironhead", target={**MIMIKYU, "item": "weaknesspolicy"})
        self.assertEqual(m.item, "weaknesspolicy")

    def test_a_substitute_takes_the_hit_first(self):
        b = fight([mon("garchomp", "noability", "ironhead", "protect"), BULK],
                  [mon("mimikyu-disguised", "disguise", "substitute", "shadowsneak"), BULK])
        game.play_turn(b, [Move(0, 0, "protect"), Move(1, 0, "substitute")])
        game.play_turn(b, [Move(0, 0, "ironhead", (1, 0))])
        self.assertIsNone(b.sides[1].team[0].form)

    def test_hitting_itself_in_confusion_busts_it(self):
        b = fight([MIMIKYU, BULK], [BULK, BULK], {"confusion_hit": [True]})
        m = b.sides[0].team[0]
        m.add_volatile("confusion", 3)
        self.assertEqual(before_move(b, m, "shadowsneak", moves_data()["shadowsneak"]), "confused")
        self.assertEqual((m.form, m.max_hp - m.hp), ("busted", m.max_hp // 8))

    def test_it_stays_busted_on_the_bench(self):
        b = fight([mon("garchomp", "noability", "ironhead"), BULK], [MIMIKYU, BULK, BULK])
        game.play_turn(b, [Move(0, 0, "ironhead", (1, 0))])
        game.play_turn(b, [Switch(1, 0, 2)])
        self.assertEqual(b.sides[1].team[0].form, "busted")

    def test_the_estimate_knows(self):
        b = fight([mon("garchomp", "noability", "ironhead"), BULK], [MIMIKYU, BULK])
        from champions.engine.decisions import hit_damage
        me, m = b.sides[0].team[0], b.sides[1].team[0]
        self.assertEqual(hit_damage(me, m, moves_data()["ironhead"], 92), m.max_hp // 8)


class StanceChange(unittest.TestCase):
    def setUp(self):
        self.b = fight([AEGISLASH, BULK, BULK], [BULK, BULK])
        self.m = self.b.sides[0].team[0]

    def test_an_attack_draws_the_blade_before_it_lands(self):
        shield = dict(self.m.stats)
        game.play_turn(self.b, [Move(0, 0, "ironhead", (1, 0))])
        self.assertEqual(self.m.form, "blade")
        self.assertGreater(self.m.stats["atk"], shield["atk"])
        self.assertLess(self.m.stats["def"], shield["def"])
        order = [e.kind for e in self.b.log if e.kind in ("form", "move")]
        self.assertEqual(order[0], "form")

    def test_kings_shield_puts_it_away_and_other_status_moves_dont(self):
        shield = dict(self.m.stats)
        game.play_turn(self.b, [Move(0, 0, "ironhead", (1, 0))])
        game.play_turn(self.b, [Move(0, 0, "swordsdance")])
        self.assertEqual(self.m.form, "blade")
        game.play_turn(self.b, [Move(0, 0, "kingsshield")])
        self.assertEqual((self.m.form, self.m.stats), (None, shield))

    def test_it_goes_back_when_it_leaves(self):
        shield = dict(self.m.stats)
        game.play_turn(self.b, [Move(0, 0, "ironhead", (1, 0))])
        game.play_turn(self.b, [Switch(0, 0, 2)])
        self.assertEqual((self.m.form, self.m.stats), (None, shield))

    def test_asleep_it_stays_in_shield_forme(self):
        self.m.set_status("slp", 3)
        game.play_turn(self.b, [Move(0, 0, "ironhead", (1, 0))])
        self.assertIsNone(self.m.form)

    def test_the_estimate_attacks_as_the_blade(self):
        self.assertEqual(forms.as_attacker(self.m, moves_data()["ironhead"]).form, "blade")
        self.assertIs(forms.as_attacker(self.m, moves_data()["swordsdance"]), self.m)
        self.assertIsNone(self.m.form)

    def test_its_picture(self):
        game.play_turn(self.b, [Move(0, 0, "ironhead", (1, 0))])
        self.assertEqual(forms.look(self.m), "aegislash-blade")


class AllySwitch(unittest.TestCase):
    MINE = [mon("gardevoir", "noability", "allyswitch", "protect"), mon("dragonite", "noability", "dragondance", "ironhead")]

    def test_a_move_at_its_place_meets_the_other_one(self):
        b = fight(self.MINE, [mon("snorlax", "noability", "bodyslam"), BULK])
        gard, nite = b.sides[0].team
        game.play_turn(b, [Move(0, 0, "allyswitch"), Move(0, 1, "dragondance"), Move(1, 0, "bodyslam", (0, 0))])
        self.assertEqual(b.sides[0].active, [1, 0])
        self.assertEqual(gard.hp, gard.max_hp)
        self.assertLess(nite.hp, nite.max_hp)
        self.assertEqual(nite.stages["atk"], 1)                    # and the ally still makes its own move
        self.assertNotIn("swapped", b.arena)

    def test_again_the_next_turn_it_can_fail(self):
        b = fight(self.MINE, [BULK, BULK], {"protect:allyswitch": [False]})
        game.play_turn(b, [Move(0, 0, "allyswitch")])
        game.play_turn(b, [Move(0, 1, "allyswitch")])
        self.assertEqual(b.sides[0].active, [1, 0])
        self.assertEqual(kinds(b, "fail")[-1]["reason"], "protect_chain")

    def test_alone_it_fails(self):
        b = fight(self.MINE, [BULK, BULK])
        b.sides[0].team[1].hp = 0
        game.play_turn(b, [Move(0, 0, "allyswitch")])
        self.assertEqual(kinds(b, "swap"), [])
        self.assertEqual(kinds(b, "fail")[-1]["reason"], "no_ally")

    def test_an_allys_heal_pulse_never_turns_on_its_user(self):
        b = fight([self.MINE[0], mon("slowbro", "noability", "healpulse")], [BULK, BULK])
        gard, bro = b.sides[0].team
        gard.hp = bro.hp = 50
        game.play_turn(b, [Move(0, 0, "allyswitch"), Move(0, 1, "healpulse", (0, 0))])
        self.assertEqual(bro.hp, 50)
        self.assertGreater(gard.hp, 50)


class Smaller(unittest.TestCase):
    def test_limber_cant_be_paralysed(self):
        b = fight([mon("lopunny", "limber"), BULK], [BULK, BULK])
        target = b.sides[0].team[0]
        try_set_status(b, target, "par", b.sides[1].team[0], "thunderwave")
        self.assertIsNone(target.status)
        try_set_status(b, target, "brn", b.sides[1].team[0], "willowisp")
        self.assertEqual(target.status, "brn")

    def upper_hand(self, theirs, move, **how):
        b = fight([mon("lucario", "noability", "upperhand"), BULK], [theirs, BULK])
        target = b.sides[1].team[0]
        game.play_turn(b, [Move(0, 0, "upperhand", (1, 0)), Move(1, 0, move, how.get("target", (0, 0)))])
        return b, target

    def test_upper_hand_stops_a_priority_attack(self):
        b, target = self.upper_hand(mon("dragonite", "noability", "extremespeed"), "extremespeed")
        self.assertLess(target.hp, target.max_hp)
        self.assertNotIn("extremespeed", [e["move"] for e in kinds(b, "move")])

    def test_upper_hand_fails_on_anything_else(self):
        for theirs, move in ((mon("garchomp", "noability", "ironhead"), "ironhead"),
                             (mon("whimsicott", "prankster", "taunt"), "taunt")):
            with self.subTest(move=move):
                b, target = self.upper_hand(theirs, move)
                self.assertEqual(target.hp, target.max_hp)
                self.assertEqual(kinds(b, "fail")[0]["reason"], "target_not_attacking")

    def test_upper_hand_sees_a_raised_priority(self):
        _, target = self.upper_hand(mon("talonflame", "galewings", "bravebird"), "bravebird")
        self.assertLess(target.hp, target.max_hp)

    def test_psych_up_copies_every_stage(self):
        b = fight([mon("gardevoir", "noability", "psychup"), BULK], [BULK, BULK])
        me, target = b.sides[0].team[0], b.sides[1].team[0]
        me.stages.update(atk=3, spe=-1)
        target.stages.update(spa=2, eva=-1)
        game.play_turn(b, [Move(0, 0, "psychup", (1, 0))])
        self.assertEqual(me.stages, target.stages)

    def test_the_cut_stays_when_one_is_spared(self):
        def hit(second, protects):
            b = fight([mon("garchomp", "noability", "earthquake"), mon("skarmory")], [BULK, second])
            game.play_turn(b, [Move(0, 0, "earthquake")] + ([Move(1, 1, "protect")] if protects else []))
            return b.sides[1].team[0].hp
        both = hit(BULK, False)
        self.assertEqual(hit(BULK, True), both)                    # the other one protected
        self.assertEqual(hit(mon("skarmory"), False), both)        # the other one is immune


class IllusionTest(unittest.TestCase):
    TEAM = [mon("zoroark", "illusion", "darkpulse"), BULK, mon("gengar"), mon("tyranitar")]

    def test_it_looks_like_the_last_one_until_it_is_damaged(self):
        b = fight(self.TEAM, [mon("garchomp", "noability", "ironhead"), BULK])
        fox = b.sides[0].team[0]
        self.assertEqual(forms.look(fox, b.sides[0].team), "tyranitar")
        game.play_turn(b, [Move(1, 0, "ironhead", (0, 0))])
        self.assertEqual(forms.look(fox, b.sides[0].team), "zoroark")
        self.assertEqual(kinds(b, "illusion")[0]["looked"], "p1:tyranitar")

    def test_the_last_one_changes_as_the_party_does(self):
        b = fight([BULK, mon("gengar"), self.TEAM[0], mon("tyranitar")], [BULK, BULK])
        side = b.sides[0]
        game.play_turn(b, [Switch(0, 0, 3)])                       # Tyranitar goes to the front, Snorlax to the end
        self.assertEqual(side.order, [3, 1, 2, 0])
        game.play_turn(b, [Switch(0, 1, 2)])
        self.assertEqual(forms.look(side.team[2], side.team), "snorlax")

    def test_the_last_one_itself_wears_nothing(self):
        b = fight([BULK, mon("gengar"), mon("tyranitar"), self.TEAM[0]], [BULK, BULK])
        game.play_turn(b, [Switch(0, 0, 3), ])
        side = b.sides[0]
        self.assertEqual(forms.look(side.team[3], side.team), "snorlax")      # it swapped places with the one it replaced
        c = fight([self.TEAM[0], BULK], [BULK, BULK])
        c.sides[0].team[1].hp = 0
        c.sides[0].team[0].volatiles.clear()
        forms.take_illusion(c, c.sides[0].team[0])
        self.assertNotIn("illusion", c.sides[0].team[0].volatiles)


class State(unittest.TestCase):
    def test_a_dump_keeps_form_and_order(self):
        b = fight([AEGISLASH, BULK, BULK], [MIMIKYU, BULK])
        game.play_turn(b, [Move(0, 0, "ironhead", (1, 0))])
        game.play_turn(b, [Switch(0, 1, 2)])
        again = restore(snapshot(b))
        self.assertEqual(digest(again), digest(b))
        self.assertEqual((again.sides[0].order, again.sides[1].team[0].form), ([0, 2, 1], "busted"))

    def test_a_dump_from_before_042_still_opens(self):
        b = fight([BULK, BULK, BULK], [BULK, BULK])
        old = snapshot(b)
        for side in old["sides"]:
            side.pop("order")
            for m in side["team"]:
                m.pop("form")
        self.assertEqual(digest(restore(old)), digest(b))


class ToldFlinch(unittest.TestCase):
    """The engine had it fainted, I say it lived and flinched: the flinch is played."""

    def play(self, told):
        from champions.engine import told as T
        b = game.start([[mon("tyranitar", "noability", "rockslide", item="lifeorb"), BULK], [mon("talonflame", "noability", "bravebird"), BULK]], 1)
        b.rng = TellingRng(told)
        b.rng.sink = b.log_event
        choice, bird = Move(0, 0, "rockslide"), b.sides[1].team[0]
        cards = T.Cards(b, {"0,0": {"1:0": {"hp": 10}}})
        from champions.engine.pipeline import run_move
        run_move(b, b.sides[0].team[0], "rockslide", None)
        self.assertTrue(bird.fainted)
        cards(b, choice)
        return bird

    def test_only_when_i_said_so(self):
        key = "secondary:rockslide|p1:tyranitar|p2:talonflame|0"
        self.assertIn("flinch", self.play({key: True}).volatiles)
        self.assertNotIn("flinch", self.play({}).volatiles)


if __name__ == "__main__":
    unittest.main()
