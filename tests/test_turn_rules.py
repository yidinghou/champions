"""Spec 053, step 3: moves that hold their user, hide it, wait two turns, watch the turn or use another move, and Struggle.
Rust is held to the same by rust/compare.py."""
import unittest

from champions.engine import decisions, forms, game, labels, volatiles
from champions.engine.actions import Move, Switch
from champions.engine.replay import digest, restore, snapshot

from tests.test_signature_moves import BULK, fight, foe, kinds, me, mon, reasons, use

WALL = mon("snorlax", "noability", "protect", "recover", "bodyslam", "earthquake")


def one(*moves, theirs=(WALL, WALL, WALL), ability="noability", species="umbreon", rolls=None, **spec):
    return fight([mon(species, ability, *moves, **spec), BULK, BULK], theirs, rolls)


def turn(b, *choices):
    game.play_turn(b, list(choices))
    return b


def lost(m):
    return m.max_hp - m.hp


def offered(b, side=0, slot=0):
    return {c.move for c in game.legal_choices(b, side) if isinstance(c, Move) and c.slot == slot}


def used(b):
    return [d["move"] for d in kinds(b, "move")]


class Rampage(unittest.TestCase):
    def test_it_locks_for_two_or_three_turns_then_confuses(self):
        for name in ("outrage", "thrash", "petaldance", "ragingfury"):
            for turns in (2, 3):
                with self.subTest(name, turns=turns):
                    b = one(name, "protect", rolls={"rampage": [turns], "confusion_hit": [False] * 3})
                    for n in range(turns):
                        self.assertNotIn("confusion", me(b).volatiles)
                        use(b, name, None)
                        if n + 1 < turns:
                            self.assertEqual(game.legal_choices(b, 0)[0], Move(0, 0, name))
                            self.assertEqual(len([c for c in game.legal_choices(b, 0) if c.slot == 0]), 1)     # nor can it leave
                    self.assertIn("confusion", me(b).volatiles)
                    self.assertEqual(me(b).pp[name], 11)                        # one PP for all of it
                    self.assertIn("protect", offered(b))

    def test_it_goes_at_a_foe_at_random(self):
        b = one("outrage", rolls={"random_target": [1]})
        use(b, "outrage", None)
        self.assertEqual((lost(foe(b)), lost(foe(b, 1)) > 0), (0, True))

    def test_a_protect_ends_it_with_no_confusion_unless_it_was_the_last_turn(self):
        for turns, confused in ((3, False), (2, True)):
            b = use(one("outrage", rolls={"rampage": [turns]}), "outrage", None)
            use(b, "outrage", None, Move(1, 0, "protect", None))
            self.assertEqual(("rampage" in me(b).volatiles, "confusion" in me(b).volatiles), (False, confused))

    def test_a_first_turn_into_protect_locks_nothing(self):
        b = use(one("outrage"), "outrage", None, Move(1, 0, "protect", None))
        self.assertIsNone(decisions.locked_move(me(b)))

    def test_sleep_ends_it(self):
        b = use(one("outrage", rolls={"rampage": [3]}, theirs=[mon("whimsicott", "noability", "sleeppowder"), WALL]), "outrage", None,
                Move(1, 0, "sleeppowder", (0, 0)))
        self.assertEqual(me(b).status, "slp")
        self.assertIsNone(decisions.locked_move(me(b)))
        self.assertNotIn("confusion", me(b).volatiles)

    def test_choosing_anything_else_is_refused(self):
        b = use(one("outrage", "protect", rolls={"rampage": [3]}), "outrage", None)
        with self.assertRaisesRegex(ValueError, "in the middle of Outrage"):
            turn(b, Move(0, 0, "protect"))


class Uproar(unittest.TestCase):
    def test_three_turns_without_sleep(self):
        b = one("uproar", "protect", theirs=[mon("vileplume", "noability", "rest", "sleeppowder"), WALL])
        foe(b, 1).set_status("slp", 3)
        use(b, "uproar", None)
        self.assertIsNone(foe(b, 1).status)                                     # it wakes everyone
        turn(b, Move(0, 0, "uproar"), Move(1, 0, "sleeppowder", (0, 1)))
        self.assertIsNone(me(b, 1).status)
        foe(b).hp = foe(b).max_hp - 30
        turn(b, Move(0, 0, "uproar"), Move(1, 0, "rest"))
        self.assertIsNone(foe(b).status)
        self.assertEqual(reasons(b), ["uproar", "uproar"])
        self.assertNotIn("uproar", me(b).volatiles)
        self.assertNotIn("confusion", me(b).volatiles)
        self.assertEqual(me(b).pp["uproar"], 11)


class Hiding(unittest.TestCase):
    def test_it_hides_then_hits(self):
        for name in ("dig", "dive", "fly", "bounce"):
            with self.subTest(name):
                b = use(one(name, species="gyarados"), name, (1, 0), Move(1, 0, "bodyslam", (0, 0)))
                self.assertEqual((lost(me(b)), lost(foe(b))), (0, 0))
                self.assertEqual(kinds(b, "missed")[0]["reason"], "vanished")
                turn(b, Move(0, 0, name, (1, 0)))
                self.assertGreater(lost(foe(b)), 0)
                self.assertIsNone(decisions.locked_move(me(b)))
        self.assertEqual(foe(b).status, "par")                                  # Bounce

    def test_what_reaches_it(self):
        for hides, by, times in (("dig", "earthquake", 2), ("dive", "surf", 2), ("dive", "whirlpool", 2), ("fly", "thunder", 1),
                                 ("bounce", "hurricane", 1), ("dig", "surf", 0), ("fly", "earthquake", 0), ("phantomforce", "earthquake", 0)):
            with self.subTest(hides, by=by):
                hit = []
                for first in ("calmmind", hides):
                    b = one(first, theirs=[mon("metagross", "noability", by), WALL, WALL], rolls={"secondary": [False] * 9})
                    me(b).stats["spe"] = 999
                    me(b).stages["spd"] = -1 if first == "calmmind" else 0        # Calm Mind brings it back to 0
                    use(b, first, (1, 1), Move(1, 0, by, (0, 0)))
                    hit.append(next((d["amount"] for d in kinds(b, "damage", mon="p1:umbreon") if "cause" not in d), 0))
                self.assertAlmostEqual(hit[1], hit[0] * times, delta=2)

    def test_gravity_and_smack_down_bring_it_down(self):
        for name, aim in (("gravity", None), ("smackdown", (0, 0))):
            with self.subTest(name):
                b = use(one("fly", species="charizard", theirs=[mon("metagross", "noability", name, "protect"), WALL, WALL]), "fly")
                self.assertEqual(decisions.hidden(me(b)), "sky")
                me(b).stats["spe"] = 1                                          # it falls before it can strike
                turn(b, Move(0, 0, "fly", (1, 0)), Move(1, 0, name, aim))
                self.assertEqual((decisions.hidden(me(b)), lost(foe(b)), used(b)), (None, 0, ["fly", name]))

    def test_sand_does_not_reach_underground(self):
        b = one("dig", "fly", theirs=[mon("tyranitar", "sandstream"), WALL])
        self.assertEqual(lost(me(use(b, "dig"))), 0)
        b = one("dig", "fly", theirs=[mon("tyranitar", "sandstream"), WALL])
        self.assertEqual(lost(me(use(b, "fly"))), me(b).max_hp // 16)


class FutureSight(unittest.TestCase):
    def test_it_lands_two_turns_later_on_whoever_stands_there(self):
        b = use(one("futuresight", "protect", species="espeon"), "futuresight")
        self.assertEqual(labels.field_chips(b)[1][1], [{"name": "Future Sight", "left": 2}])
        again = restore(snapshot(b))
        self.assertEqual(digest(again), digest(b))
        turn(b, Switch(1, 0, 2), Switch(0, 0, 2))
        self.assertEqual(lost(foe(b, 2)), 0)
        turn(b, Move(1, 0, "protect"))                                          # no Protect stops it, and its user has left
        self.assertGreater(lost(foe(b, 2)), 0)
        self.assertEqual(b.sides[1].conditions, {})

    def test_one_at_a_time_at_each_place(self):
        b = use(one("futuresight"), "futuresight")
        use(b, "futuresight")
        self.assertEqual(reasons(b), ["already_futuresight"])
        use(b, "futuresight", (1, 1))
        self.assertEqual(len(reasons(b)), 1)

    def test_a_dark_type_is_immune(self):
        b = use(one("futuresight", theirs=[mon("umbreon", "noability"), WALL]), "futuresight")
        turn(turn(b))
        self.assertEqual((lost(foe(b)), len(kinds(b, "immune"))), (0, 1))


class Readied(unittest.TestCase):
    def test_focus_punch_is_lost_to_a_hit_but_not_to_a_status_move_or_a_substitute(self):
        b = use(one("focuspunch"), "focuspunch", (1, 0), Move(1, 1, "earthquake"))
        self.assertEqual((reasons(b), used(b), me(b).pp["focuspunch"]), (["lost_focus"], ["earthquake"], 20))
        b = use(one("focuspunch", theirs=[mon("umbreon", "noability", "charm"), WALL]), "focuspunch", (1, 0), Move(1, 0, "charm", (0, 0)))
        self.assertEqual(reasons(b), [])
        b = one("focuspunch")
        me(b).volatiles["substitute"] = {"hp": 200}
        use(b, "focuspunch", (1, 0), Move(1, 1, "bodyslam", (0, 0)))
        self.assertGreater(lost(foe(b)), 0)
        self.assertEqual(kinds(b, "focus")[0]["move"], "focuspunch")

    def test_beak_blast_burns_whoever_touches_it_first(self):
        for hit, burned in (("bodyslam", "brn"), ("earthquake", None)):
            b = use(one("beakblast", species="toucannon"), "beakblast", (1, 1), Move(1, 0, hit, (0, 0)))
            self.assertEqual(foe(b).status, burned)
        b = one("beakblast", species="toucannon")
        use(b, "beakblast", (1, 1))
        turn(b, Move(1, 0, "bodyslam", (0, 0)))
        self.assertIsNone(foe(b).status)                                        # only while it heats up


class Sleeping(unittest.TestCase):
    def test_snore_and_sleep_talk_work_asleep_only(self):
        for name in ("snore", "sleeptalk"):
            with self.subTest(name):
                b = one(name, "bodyslam", "dig", "uproar")
                self.assertEqual(reasons(use(b, name)), ["not_asleep"])
                me(b).set_status("slp", 3)
                use(b, name)
                self.assertGreater(lost(foe(b)), 0)
        self.assertEqual(used(b)[-2:], ["sleeptalk", "bodyslam"])                # never Dig, Uproar or itself
        self.assertEqual((me(b).pp["bodyslam"], me(b).pp["sleeptalk"], me(b).last_move), (16, 10, "sleeptalk"))

    def test_nothing_to_use(self):
        b = one("sleeptalk", "dig")
        me(b).set_status("slp", 3)
        self.assertEqual(reasons(use(b, "sleeptalk", None)), ["nothing_to_use"])


class Copied(unittest.TestCase):
    def test_copycat_uses_the_last_move_used(self):
        b = one("copycat", "protect", theirs=[mon("garchomp", "noability", "dragonclaw", "swordsdance"), WALL])
        self.assertEqual(reasons(use(b, "copycat", None)), ["nothing_to_use"])
        turn(b, Move(1, 0, "swordsdance"))
        b = restore(snapshot(b))
        use(b, "copycat", None)
        self.assertEqual(me(b).stages["atk"], 2)
        turn(b, Move(1, 0, "dragonclaw", (0, 1)))
        use(b, "copycat", None)
        self.assertGreater(lost(foe(b)) + lost(foe(b, 1)), 0)

    def test_a_copied_two_turn_move_holds_it(self):
        b = one("copycat", theirs=[mon("garchomp", "noability", "dig"), WALL], rolls={"random_target": [1]})
        use(b, "copycat", None, Move(1, 0, "dig", (0, 1)))
        choice = [c for c in game.legal_choices(b, 0) if c.slot == 0]
        self.assertEqual([c.move for c in choice], ["dig"])
        turn(b, *choice)
        self.assertGreater(sum(map(lost, b.sides[1].team)), 0)

    def test_prankster_goes_with_it_and_a_dark_type_is_immune(self):
        b = one("copycat", species="liepard", ability="prankster", theirs=[mon("umbreon", "noability", "bodyslam"), mon("umbreon", "noability")])
        turn(b, Move(1, 0, "bodyslam", (0, 1)))
        use(b, "copycat", None)
        self.assertEqual(lost(foe(b)) + lost(foe(b, 1)), 0)
        self.assertEqual(kinds(b, "immune")[0]["ability"], "prankster")

    def test_instruct_repeats_the_last_move_at_the_same_place(self):
        b = fight([mon("oranguru", "noability", "instruct"), mon("garchomp", "noability", "dragonclaw", "earthquake", "outrage", "fly")], [WALL, WALL])
        self.assertEqual(reasons(use(b, "instruct", (0, 1))), ["no_last_move"])
        use(b, "instruct", (0, 1), Move(0, 1, "dragonclaw", (1, 1)))
        self.assertEqual(used(b)[1:], ["dragonclaw", "instruct", "dragonclaw"])
        self.assertEqual((lost(foe(b)), me(b, 1).pp["dragonclaw"]), (0, 14))
        again = restore(snapshot(b))
        foe(again, 1).hp = foe(again, 1).max_hp
        me(again).stats["spe"] = 999
        use(again, "instruct", (0, 1), Move(0, 1, "earthquake"))                 # before its own move: last turn's, then its own
        self.assertEqual(used(again)[-3:], ["instruct", "dragonclaw", "earthquake"])
        self.assertGreater(lost(foe(again, 1)), 0)
        turn(b, Move(0, 1, "outrage"))
        self.assertEqual(reasons(use(b, "instruct", (0, 1)))[-1], "cannot_repeat")

    def test_instruct_is_offered_at_the_ally(self):
        b = one("instruct", species="oranguru")
        self.assertEqual({c.target for c in game.legal_choices(b, 0) if isinstance(c, Move) and c.slot == 0}, {(0, 1)})


class Transformed(unittest.TestCase):
    def test_it_becomes_its_target_until_it_leaves(self):
        b = one("transform", species="ditto", ability="limber", theirs=[mon("incineroar", "intimidate", "knockoff", "fakeout"), WALL])
        before = (list(me(b).moves), dict(me(b).stats), list(me(b).types), me(b).ability)
        foe(b).stages["def"] = 2
        hp = me(b).hp
        use(b, "transform")
        m, t = me(b), foe(b)
        self.assertEqual((m.moves, m.types, m.ability, m.stages["def"]), (t.moves, t.types, "intimidate", 2))
        self.assertEqual({k: v for k, v in m.stats.items() if k != "hp"}, {k: v for k, v in t.stats.items() if k != "hp"})
        self.assertEqual((m.pp, m.hp, m.ref, forms.look(m)), ({"knockoff": 5, "fakeout": 5}, hp, "p1:ditto", "incineroar"))
        self.assertEqual(t.stages["atk"], -1)                                   # Intimidate starts
        self.assertEqual(digest(restore(snapshot(b))), digest(b))
        use(b, "knockoff")
        self.assertGreater(lost(foe(b)), 0)
        turn(b, Switch(0, 0, 2))
        self.assertEqual((m.moves, m.stats, m.types, m.ability), before)
        self.assertEqual(m.pp, {"transform": 11})

    def test_not_twice_and_not_through_a_substitute(self):
        b = one("transform", species="ditto", theirs=[mon("ditto", "noability", "transform"), WALL])
        use(b, "transform", (1, 1))
        turn(b, Move(1, 0, "transform", (0, 0)))
        self.assertEqual(reasons(b), ["cannot_transform"])
        b = one("transform", species="ditto")
        foe(b).volatiles["substitute"] = {"hp": 20}
        self.assertNotIn("transformed", me(use(b, "transform")).volatiles)


class Imposter(unittest.TestCase):
    """Ditto comes in as the foe across from it: the one in the same slot."""
    FOES = (mon("garchomp", "roughskin", "earthquake", "protect", item="garchompite"), mon("incineroar", "intimidate", "fakeout", "uturn"),
            mon("corviknight", "pressure", "roost"))
    DITTO = mon("ditto", "imposter", "transform", item="choicescarf")

    def test_each_slot_copies_the_one_across(self):
        b = fight([self.DITTO, dict(self.DITTO), BULK], self.FOES)
        self.assertEqual([(m.volatiles["transformed"], m.ability, m.item) for _, m in b.sides[0].alive_active()],
                         [("garchomp", "roughskin", "choicescarf"), ("incineroar", "intimidate", "choicescarf")])
        self.assertEqual(me(b).pp, {"earthquake": 5, "protect": 5})
        self.assertEqual(digest(restore(snapshot(b))), digest(b))
        self.assertEqual([d["cause"] for d in kinds(b, "ability") if d.get("copied_from")], ["imposter"] * 2)

    def test_a_copied_intimidate_starts(self):
        b = fight([BULK, self.DITTO, BULK], self.FOES)
        self.assertEqual([m.stages["atk"] for _, m in b.sides[1].alive_active()], [-1, -1])
        self.assertEqual(b.mon(0, 1).stages["atk"], -1)                        # with its Scarf it came first, so Incineroar's reached it

    def test_it_changes_back_and_copies_again(self):
        b = turn(fight([BULK, BULK, self.DITTO], self.FOES), Switch(0, 0, 2))
        ditto = b.mon(0, 0)
        self.assertEqual(ditto.volatiles["transformed"], "garchomp")
        turn(b, Switch(0, 0, 0))
        self.assertEqual((ditto.ability, ditto.moves, ditto.types), ("imposter", ["transform"], ["normal"]))
        turn(b, Switch(1, 0, 2))
        turn(b, Switch(0, 0, 2))
        self.assertEqual(ditto.volatiles["transformed"], "corviknight")

    def test_a_mega_gives_its_looks_and_stats_and_ditto_cannot_evolve(self):
        b = turn(fight([BULK, BULK, self.DITTO], self.FOES), Move(1, 0, "protect", mega=True))
        turn(b, Switch(0, 0, 2))
        ditto = b.mon(0, 0)
        self.assertEqual((forms.look(ditto), ditto.stats["atk"], ditto.ability), ("garchomp-mega", foe(b).stats["atk"], "sandforce"))
        self.assertFalse(any(getattr(c, "mega", False) for c in game.legal_choices(b, 0)))

    def test_who_it_cannot_copy(self):
        hidden = mon("zoroark", "illusion", "nightdaze")
        b = fight([self.DITTO, BULK, BULK], [hidden, WALL, WALL])
        self.assertNotIn("transformed", me(b).volatiles)
        b = fight([BULK, BULK, self.DITTO], self.FOES)
        foe(b).volatiles["substitute"] = {"hp": 20}
        self.assertNotIn("transformed", turn(b, Switch(0, 0, 2)).mon(0, 0).volatiles)

    def test_two_dittos(self):
        b = fight([self.DITTO, BULK, BULK], [mon("ditto", "imposter", "transform"), WALL, WALL])
        self.assertEqual((me(b).volatiles["transformed"], "transformed" in foe(b).volatiles), ("ditto", False))

    def test_skill_swap_gives_it_without_starting_it(self):
        b = fight([mon("whimsicott", "prankster", "skillswap"), BULK, BULK], [mon("ditto", "imposter", "transform"), WALL, WALL])
        self.assertIn("transformed", foe(b).volatiles)                         # it has Prankster now, so nothing is left to give
        foe(b).clear_on_switch()
        use(b, "skillswap")
        self.assertEqual((me(b).ability, "transformed" in me(b).volatiles), ("imposter", False))

    def test_a_copied_disguise_does_nothing(self):
        b = fight([self.DITTO, BULK, BULK], [mon("mimikyu-disguised", "disguise", "shadowclaw"), WALL, WALL])
        self.assertEqual(me(b).ability, "disguise")
        self.assertFalse(forms.disguised(me(b)))


class OneHit(unittest.TestCase):
    def test_it_faints_or_misses(self):
        for name in ("fissure", "guillotine", "horndrill", "sheercold"):
            with self.subTest(name):
                self.assertTrue(foe(use(one(name), name)).fainted)
                self.assertFalse(foe(use(one(name, rolls={f"accuracy:{name}": [False]}), name)).fainted)

    def test_who_is_spared(self):
        for name, target in (("fissure", mon("corviknight")), ("guillotine", mon("gengar")), ("sheercold", mon("glaceon")),
                             ("fissure", mon("garganacl", "sturdy"))):
            with self.subTest(name):
                self.assertEqual(lost(foe(use(one(name, theirs=[target, WALL]), name))), 0)
        b = use(one("fissure", theirs=[mon("snorlax", "noability", item="focussash"), WALL]), "fissure")
        self.assertEqual(foe(b).hp, 1)

    def test_its_chance_ignores_stages_and_sheer_cold_is_harder_for_others(self):
        from champions.engine.rng import LabeledRng

        class Asked(LabeledRng):
            asked = ()

            def chance(self, pct, label="chance"):
                self.asked += ((label, pct),)
                return super().chance(pct, label)

        for species, name, pct in (("umbreon", "fissure", 30), ("umbreon", "sheercold", 20), ("glaceon", "sheercold", 30)):
            b = one(name, species=species)
            foe(b).stages["eva"], me(b).stages["acc"] = 6, -6
            b.rng = Asked()
            use(b, name)
            self.assertIn((f"accuracy:{name}", pct), b.rng.asked)


class NothingLeft(unittest.TestCase):
    def test_struggle_when_no_move_can_be_chosen(self):
        b = one("bodyslam", pp={"bodyslam": 1})
        with self.assertRaisesRegex(ValueError, "no Struggle"):
            turn(b, Move(0, 0, "struggle"))
        use(b, "bodyslam")
        self.assertEqual(offered(b), {"struggle"})
        foe(b).types = ["ghost"]
        before = lost(foe(b))
        turn(b, Move(0, 0, "struggle"))
        self.assertGreater(lost(foe(b)), before)                                 # it has no type
        self.assertEqual(lost(me(b)), (me(b).max_hp + 2) // 4)

    def test_torment_and_a_choice_item(self):
        b = use(one("bodyslam", "protect", item="choiceband", theirs=[mon("umbreon", "noability", "torment"), WALL]), "bodyslam", (1, 1))
        turn(b, Move(1, 0, "torment", (0, 0)))
        self.assertEqual(offered(b), {"struggle"})
        turn(b, Move(0, 0, "struggle"))
        self.assertEqual(offered(b), {"bodyslam"})

    def test_an_encore_ends_with_the_moves_pp(self):
        b = use(one("bodyslam", "protect", pp={"bodyslam": 2}, theirs=[mon("whimsicott", "noability", "encore"), WALL]), "bodyslam", (1, 1))
        turn(b, Move(1, 0, "encore", (0, 0)))
        self.assertEqual(offered(b), {"bodyslam"})
        use(b, "bodyslam", (1, 1))
        self.assertEqual(offered(b), {"protect"})
        self.assertIn("No PP left", volatiles.refusal(me(b), "bodyslam", {"category": "Physical", "flags": []}))


if __name__ == "__main__":
    unittest.main()
