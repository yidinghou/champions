"""Spec 053, step 2: abilities and types changed, items thrown and taken, healing, conditions, and the whole field.
Rust is held to the same by rust/compare.py."""
import unittest

from champions.calc.field import is_grounded, using
from champions.calc.typechart import move_effectiveness
from champions.engine import arena, decisions, game, items, volatiles
from champions.engine.actions import Move, Switch
from champions.engine.replay import digest, restore, snapshot
from champions.engine.turn import speed

from tests.test_signature_moves import BULK, fight, foe, kinds, me, mon, reasons, use

WALL = mon("snorlax", "noability", "protect", "recover", "bodyslam", "round")


def one(move, theirs=(WALL, WALL, WALL), ability="noability", species="umbreon", rolls=None, more=(), **spec):
    return fight([mon(species, ability, move, *more, **spec), BULK, BULK], theirs, rolls)


def turn(b, *choices):
    game.play_turn(b, list(choices))
    return b


def lost(m):
    return m.max_hp - m.hp


class Abilities(unittest.TestCase):
    def test_worry_seed_wakes_its_target_and_keeps_it_awake(self):
        b = one("worryseed", more=("sleeppowder", "yawn"), theirs=[mon("garchomp", "roughskin"), WALL])
        foe(b).set_status("slp", 3)
        use(b, "worryseed")
        self.assertEqual((foe(b).ability, foe(b).status), ("insomnia", None))
        use(b, "sleeppowder")
        use(b, "yawn")
        self.assertIsNone(foe(b).status)
        self.assertNotIn("yawn", foe(b).volatiles)

    def test_the_ability_is_its_own_again_once_it_leaves(self):
        b = use(one("worryseed", theirs=[mon("garchomp", "roughskin"), WALL, WALL]), "worryseed")
        turn(b, Switch(1, 0, 2))
        self.assertEqual(foe(b, 0).ability, "roughskin")

    def test_simple_doubles_every_stage_change(self):
        b = use(one("simplebeam", theirs=[mon("garchomp", "roughskin", "swordsdance"), WALL]), "simplebeam")
        turn(b, Move(1, 0, "swordsdance"))
        self.assertEqual(foe(b).stages["atk"], 4)

    def test_entrainment_gives_and_role_play_takes(self):
        b = use(one("entrainment", ability="stamina", theirs=[mon("garchomp", "roughskin"), WALL]), "entrainment")
        self.assertEqual((me(b).ability, foe(b).ability), ("stamina", "stamina"))
        b = use(one("roleplay", ability="stamina", theirs=[mon("garchomp", "roughskin"), WALL]), "roleplay")
        self.assertEqual((me(b).ability, foe(b).ability), ("roughskin", "roughskin"))

    def test_a_given_intimidate_starts(self):
        b = use(one("roleplay", ability="stamina", theirs=[mon("incineroar", "intimidate"), WALL]), "roleplay")
        self.assertEqual(foe(b).stages["atk"], -1)

    def test_gastro_acid_lasts_until_it_leaves_and_goes_with_baton_pass(self):
        b = fight([mon("umbreon", "noability", "gastroacid"), BULK],
                  [mon("garchomp", "roughskin", "batonpass"), WALL, mon("incineroar", "intimidate"), mon("aegislash-shield", "stancechange")])
        use(b, "gastroacid")
        self.assertEqual(foe(b).ability, "noability")
        again = restore(snapshot(b))
        turn(b, Move(1, 0, "batonpass", None, pivot_to=2))
        self.assertEqual((foe(b, 0).ability, foe(b, 2).ability, me(b).stages["atk"]), ("roughskin", "noability", 0))
        turn(again, Move(1, 0, "batonpass", None, pivot_to=3))             # an ability nothing holds down
        self.assertEqual(foe(again, 3).ability, "stancechange")

    def test_some_abilities_stay(self):
        for move in ("worryseed", "simplebeam", "entrainment", "gastroacid"):
            with self.subTest(move):
                b = use(one(move, ability="stamina", theirs=[mon("aegislash-shield", "stancechange"), WALL]), move)
                self.assertEqual((foe(b).ability, reasons(b)), ("stancechange", ["ability_stays"]))


class Types(unittest.TestCase):
    def test_conversion_takes_its_first_moves_type(self):
        b = fight([mon("porygon-z", "noability", "thunderbolt", "conversion"), BULK])
        use(b, "conversion", None)
        self.assertEqual(me(b).types, ["electric"])
        self.assertEqual(reasons(use(b, "conversion", None)), ["already_electric"])

    def test_conversion_2_resists_the_targets_last_move(self):
        b = fight([mon("porygon-z", "noability", "conversion2"), BULK], [mon("garchomp", "noability", "earthquake", "protect"), WALL])
        self.assertEqual(reasons(use(b, "conversion2")), ["no_type_to_take"])
        turn(b, Move(1, 0, "earthquake"))
        use(b, "conversion2")
        self.assertIn(me(b).types, [["bug"], ["flying"], ["grass"]])

    def test_added_types(self):
        b = fight([mon("trevenant", "noability", "trickortreat", "forestscurse"), mon("umbreon", "noability", "reflecttype")], [WALL, WALL, WALL])
        use(b, "trickortreat")
        self.assertEqual(foe(b).types, ["normal", "ghost"])
        self.assertEqual(reasons(use(b, "trickortreat")), ["already_ghost"])
        turn(b, Move(0, 1, "reflecttype", (1, 0)))
        self.assertEqual(me(b, 1).types, ["normal", "ghost"])
        use(b, "forestscurse")                                              # the second replaces the first
        self.assertEqual(foe(b).types, ["normal", "grass"])
        turn(b, Switch(1, 0, 2))
        self.assertEqual(foe(b, 0).types, ["normal"])

    def test_magic_powder_and_grass(self):
        b = use(one("magicpowder"), "magicpowder")
        self.assertEqual(foe(b).types, ["psychic"])
        b = use(one("magicpowder", theirs=[mon("venusaur", "noability"), WALL]), "magicpowder")
        self.assertEqual(foe(b).types, ["grass", "poison"])                  # a powder

    def test_electrify_turns_this_turns_move_electric(self):
        b = fight([mon("heliolisk", "noability", "electrify"), mon("garchomp", "noability")], [mon("torkoal", "noability", "flamethrower"), WALL])
        use(b, "electrify", (1, 0), Move(1, 0, "flamethrower", (0, 1)))
        self.assertEqual(lost(me(b, 1)), 0)                                  # a Ground type
        turn(b, Move(1, 0, "flamethrower", (0, 1)))
        self.assertGreater(lost(me(b, 1)), 0)
        b = fight([mon("torkoal", "noability", "electrify"), BULK], [mon("gengar", "noability", "shadowball"), WALL])
        self.assertEqual(reasons(use(b, "electrify", (1, 0), Move(1, 0, "shadowball", (0, 0)))), ["target_already_moved"])

    def test_flying_press_is_both(self):
        b = one("flyingpress", species="hawlucha")
        press = decisions.move_used(b, me(b), "flyingpress")
        for types, times in ((["normal"], 2), (["grass"], 2), (["fighting"], 2), (["ghost"], 0), (["rock"], 1), (["bug", "grass"], 2)):
            with self.subTest(types):
                self.assertEqual(move_effectiveness(press, types), times)

    def test_raging_bull_is_its_breeds_and_breaks_screens(self):
        for species, kind in (("tauros", "Normal"), ("tauros-paldea-combat-breed", "Fighting"), ("tauros-paldea-blaze-breed", "Fire"),
                              ("tauros-paldea-aqua-breed", "Water")):
            b = one("ragingbull", species=species)
            self.assertEqual(decisions.move_used(b, me(b), "ragingbull")["type"], kind)
        b.sides[1].conditions["reflect"] = 5
        self.assertNotIn("reflect", use(b, "ragingbull").sides[1].conditions)


class Items(unittest.TestCase):
    def test_thieves_need_empty_hands(self):
        for move in ("thief", "covet"):
            with self.subTest(move):
                b = use(one(move, theirs=[mon("snorlax", "noability", item="leftovers"), WALL]), move)
                self.assertEqual((me(b).item, foe(b).item), ("leftovers", None))
                b = use(one(move, theirs=[mon("snorlax", "noability", item="leftovers"), WALL], item="mysticwater"), move)
                self.assertEqual((me(b).item, foe(b).item), ("mysticwater", "leftovers"))

    def test_fling(self):
        for item, bp in (("ironball", 130), ("hardstone", 100), ("leftovers", 10), ("sitrusberry", 10), ("lifeorb", 30), ("charizarditex", 80)):
            with self.subTest(item):
                b = one("fling", item=item)
                self.assertEqual(decisions.move_used(b, me(b), "fling")["base_power"], bp)
        b = use(one("fling", item="flameorb"), "fling")
        self.assertEqual((me(b).item, foe(b).status), (None, "brn"))
        b = one("fling", item="sitrusberry")
        foe(b).hp = 60
        use(b, "fling")
        self.assertGreater(foe(b).hp, 60)                                    # the target eats it
        self.assertEqual(reasons(use(one("fling"), "fling")), ["nothing_to_throw"])

    def test_fling_into_protect_still_loses_the_item(self):
        b = use(one("fling", item="flameorb"), "fling", (1, 0), Move(1, 0, "protect", None))
        self.assertEqual((me(b).item, foe(b).status), (None, None))

    def test_recycle(self):
        b = one("recycle", more=("fling",), item="flameorb")
        use(b, "fling")
        use(b, "recycle", None)
        self.assertEqual(me(b).item, "flameorb")
        b = fight([mon("umbreon", "noability", "recycle", item="leftovers"), BULK], [mon("weavile", "noability", "knockoff"), WALL])
        turn(b, Move(1, 0, "knockoff", (0, 0)))
        self.assertEqual(reasons(use(b, "recycle", None)), ["nothing_to_recycle"])      # knocked off, not used

    def test_corrosive_gas(self):
        holder = mon("snorlax", "noability", item="leftovers")
        b = fight([mon("garbodor", "noability", "corrosivegas"), holder], [holder, holder])
        use(b, "corrosivegas", None)
        self.assertEqual([m.item for m in (foe(b), foe(b, 1), me(b, 1))], [None] * 3)

    def test_teatime_and_stuff_cheeks(self):
        berry = mon("snorlax", "noability", "stuffcheeks", item="sitrusberry")
        b = fight([mon("sinistcha", "noability", "teatime"), berry], [berry, mon("snorlax", "unnerve")])
        for m in (me(b, 1), foe(b)):
            m.hp = m.max_hp - 100
        use(b, "teatime", None)
        for m in (me(b, 1), foe(b)):
            self.assertEqual((m.item, lost(m)), (None, 100 - m.max_hp // 4))
        b = fight([berry, BULK])
        use(b, "stuffcheeks", None)
        self.assertEqual((me(b).item, me(b).stages["def"]), (None, 2))
        self.assertNotIn("stuffcheeks", [c.move for c in game.legal_choices(b, 0) if isinstance(c, Move) and c.slot == 0])


class Healing(unittest.TestCase):
    def test_wish_heals_whoever_stands_there_at_the_end_of_the_next_turn(self):
        b = one("wish", species="vaporeon")
        for i in (0, 2):
            me(b, i).hp = 50
        use(b, "wish", None)
        self.assertEqual(me(b).hp, 50)
        turn(b, Switch(0, 0, 2))
        self.assertEqual(me(b, 2).hp, 50 + me(b).max_hp // 2)                # by its maker's HP
        self.assertEqual(digest(b)["sides"][0]["conditions"], [])

    def test_a_second_wish_waits_for_the_first(self):
        b = use(one("wish"), "wish", None)
        self.assertEqual(reasons(use(b, "wish", None)), ["already_wish"])

    def test_aqua_ring_and_ingrain(self):
        for move in ("aquaring", "ingrain"):
            with self.subTest(move):
                b = one(move)
                me(b).hp = 50
                use(b, move, None)
                self.assertEqual(me(b).hp, 50 + me(b).max_hp // 16)

    def test_roots_hold(self):
        b = use(one("ingrain", theirs=[mon("snorlax", "noability", "roar"), WALL]), "ingrain", None)
        self.assertTrue(volatiles.is_trapped(me(b), b))
        turn(b, Move(1, 0, "roar", (0, 0)))
        self.assertEqual(b.sides[0].active[0], 0)

    def test_milk_drink(self):
        b = one("milkdrink")
        me(b).hp = 10
        self.assertEqual(me(use(b, "milkdrink", None)).hp, 10 + me(b).max_hp // 2)

    def test_pollen_puff(self):
        b = one("pollenpuff")
        me(b, 1).hp = 20
        use(b, "pollenpuff", (0, 1))
        self.assertEqual(me(b, 1).hp, 20 + me(b, 1).max_hp // 2)
        self.assertGreater(lost(foe(use(b, "pollenpuff"))), 0)
        self.assertIn((0, 1), [tuple(c.target) for c in game.legal_choices(b, 0) if isinstance(c, Move) and c.move == "pollenpuff"])

    def test_sparkling_aria_cures_burns(self):
        b = one("sparklingaria", species="primarina")
        foe(b).set_status("brn")
        foe(b, 1).set_status("par")
        use(b, "sparklingaria", None)
        self.assertEqual((foe(b).status, foe(b, 1).status), (None, "par"))

    def test_stockpile_swallow_and_spit_up(self):
        for n, part in ((1, 4), (2, 2), (3, 1)):
            b = one("stockpile", more=("swallow", "spitup"))
            for _ in range(n):
                use(b, "stockpile", None)
            self.assertEqual((me(b).stages["def"], me(b).stages["spd"]), (n, n))
            self.assertEqual(decisions.move_used(b, me(b), "spitup")["base_power"], 100 * n)
            me(b).hp = 1
            use(b, "swallow", None)
            self.assertAlmostEqual(me(b).hp, min(me(b).max_hp, 1 + me(b).max_hp / part), delta=1)
            self.assertEqual((me(b).stages["def"], me(b).stages["spd"]), (0, 0))
        self.assertEqual(reasons(use(b, "spitup")), ["nothing_stockpiled"])
        for _ in range(3):
            use(b, "stockpile", None)
        self.assertEqual(reasons(use(b, "stockpile", None))[-1], "already_three_layers")
        use(b, "spitup", (1, 0), Move(1, 0, "protect", None))                # spent on a Protect too
        self.assertNotIn("stockpile", me(b).volatiles)

    def test_stockpile_takes_back_only_what_it_gave(self):
        b = one("stockpile", more=("swallow",))
        me(b).stages["def"] = 6
        use(b, "stockpile", None)
        use(b, "swallow", None)
        self.assertEqual((me(b).stages["def"], me(b).stages["spd"]), (6, 0))


class OnePokemon(unittest.TestCase):
    def test_charge_doubles_one_electric_move(self):
        hits = []
        for first in ("protect", "charge"):
            b = one("charge", species="ampharos", more=("thunderbolt", "protect"))
            use(b, first, None)
            for _ in range(2):
                before = foe(b).hp
                use(b, "thunderbolt")
                hits.append(before - foe(b).hp)
        self.assertAlmostEqual(hits[2], 2 * hits[0], delta=2)
        self.assertEqual((hits[1], hits[3]), (hits[0], hits[0]))

    def test_lock_on_lands_the_next_turns_move(self):
        b = one("lockon", more=("zapcannon",), rolls={"accuracy:zapcannon": [False, False]})
        use(b, "lockon")
        use(b, "zapcannon")
        self.assertEqual(foe(b).status, "par")
        use(b, "zapcannon")
        self.assertEqual(len(kinds(b, "missed")), 1)                         # it has worn off

    def test_magnet_rise_and_smack_down(self):
        ground = mon("garchomp", "noability", "earthpower", "smackdown")
        b = use(one("magnetrise", theirs=[ground, WALL], species="ampharos"), "magnetrise", None)
        self.assertFalse(is_grounded(me(b)))
        turn(b, Move(1, 0, "earthpower", (0, 0)))
        self.assertEqual(lost(me(b)), 0)
        turn(b, Move(1, 0, "smackdown", (0, 0)))
        hp = me(b).hp
        turn(b, Move(1, 0, "earthpower", (0, 0)))
        self.assertLess(me(b).hp, hp)
        self.assertEqual(reasons(use(b, "magnetrise", None)), ["held_down"])
        b = use(one("magnetrise"), "magnetrise", None)
        for _ in range(4):
            turn(b)
        self.assertTrue(is_grounded(me(b)))                                  # five turns

    def test_smack_down_grounds_a_flying_type(self):
        b = use(one("smackdown", more=("earthpower",), theirs=[mon("corviknight", "noability"), WALL]), "smackdown")
        hp = foe(b).hp
        use(b, "earthpower")
        self.assertLess(foe(b).hp, hp)

    def test_spite_and_eerie_spell(self):
        for move, n in (("spite", 4), ("eeriespell", 3)):
            with self.subTest(move):
                b = one(move, theirs=[mon("garchomp", "noability", "dragonclaw"), WALL])
                full = foe(b).pp["dragonclaw"]
                turn(b, Move(1, 0, "dragonclaw", (0, 0)))
                use(b, move)
                self.assertEqual(foe(b).pp["dragonclaw"], full - 1 - n)
        self.assertEqual(reasons(use(one("spite"), "spite")), ["no_pp_to_lose"])

    def test_torment_bars_the_same_move_twice(self):
        b = use(one("torment"), "torment")
        turn(b, Move(1, 0, "bodyslam", (0, 1)))
        offered = {c.move for c in game.legal_choices(b, 1) if isinstance(c, Move) and c.slot == 0}
        self.assertNotIn("bodyslam", offered)
        self.assertIn("recover", offered)

    def test_attract(self):
        b = use(one("attract", rolls={"attract": [True, False]}), "attract")
        turn(b, Move(1, 0, "bodyslam", (0, 1)))
        self.assertEqual(reasons(b), ["in_love"])
        turn(b, Move(1, 0, "bodyslam", (0, 1)))
        self.assertGreater(lost(me(b, 1)), 0)
        turn(b, Switch(0, 0, 2))
        self.assertNotIn("attract", foe(b).volatiles)                        # its cause has gone
        for mine, theirs, why in (("tauros", "gallade", "genders"), ("rotom-wash", "snorlax", "genders"), ("froslass", "gallade", None)):
            b = use(one("attract", species=mine, theirs=[mon(theirs), WALL]), "attract")
            self.assertEqual(reasons(b), [why] if why else [])

    def test_jaw_lock_holds_both(self):
        b = use(one("jawlock", theirs=[mon("garchomp", "noability"), WALL]), "jawlock")
        self.assertTrue(volatiles.is_trapped(me(b), b) and volatiles.is_trapped(foe(b), b))
        foe(b).faint()
        turn(b)
        self.assertFalse(volatiles.is_trapped(me(b), b))

    def test_shell_side_arm_takes_the_better_side(self):
        b = one("shellsidearm", species="slowbro-galar", theirs=[mon("garchomp", "roughskin"), WALL])
        for raised, category in (("def", "Special"), ("spd", "Physical")):
            foe(b).stages.update({"def": 0, "spd": 0, raised: 6})
            move = arena.against(decisions.move_used(b, me(b), "shellsidearm"), me(b), foe(b))
            self.assertEqual((move["category"], "contact" in move["flags"]), (category, category == "Physical"))
        use(b, "shellsidearm")                                               # it touches, so Rough Skin hurts
        self.assertEqual(lost(me(b)), me(b).max_hp // 8)

    def test_destiny_bond(self):
        def struck(first, then):
            b = one("destinybond", more=("protect", "recover"), species="gengar", theirs=[mon("weavile", "noability", "knockoff"), WALL])
            use(b, first, None)
            if then:
                use(b, then, None)
            me(b).hp = 1
            return turn(b, Move(1, 0, "knockoff", (0, 0)))
        b = struck("destinybond", None)
        self.assertTrue(me(b).fainted and foe(b).fainted)
        b = struck("destinybond", "recover")                                 # it has moved since
        self.assertTrue(me(b).fainted and not foe(b).fainted)
        b = use(one("destinybond"), "destinybond", None)
        self.assertEqual(reasons(use(b, "destinybond", None)), ["already_destinybond"])


class Sides(unittest.TestCase):
    def test_sticky_web(self):
        b = use(one("stickyweb", theirs=[WALL, WALL, mon("garchomp", "noability"), mon("corviknight", "noability")]), "stickyweb", None)
        turn(b, Switch(1, 0, 2), Switch(1, 1, 3))
        self.assertEqual((foe(b, 2).stages["spe"], foe(b, 3).stages["spe"]), (-1, 0))
        self.assertEqual(reasons(use(b, "stickyweb", None)), ["max_layers"])

    def laid(self, move, **more):
        b = one(move, **more)
        for side in b.sides:
            side.conditions.update({"spikes": 2, "stickyweb": 1, "reflect": 5})
        return b

    def test_rapid_spin_clears_its_own_side(self):
        b = self.laid("rapidspin")
        me(b).volatiles["leechseed"] = {"by": [1, 0]}
        use(b, "rapidspin")
        self.assertEqual(set(b.sides[0].conditions), {"reflect"})
        self.assertIn("spikes", b.sides[1].conditions)
        self.assertEqual(me(b).stages["spe"], 1)
        self.assertNotIn("leechseed", me(b).volatiles)

    def test_defog(self):
        b = self.laid("defog")
        b.arena.update(terrain="grassy", terrain_turns=5)
        use(b, "defog")
        self.assertEqual((set(b.sides[0].conditions), set(b.sides[1].conditions)), ({"reflect"}, set()))
        self.assertEqual((foe(b).stages["eva"], arena.terrain(b)), (-1, None))

    def test_tidy_up(self):
        b = self.laid("tidyup")
        for m in (me(b, 1), foe(b)):
            m.volatiles["substitute"] = {"hp": 20}
        use(b, "tidyup", None)
        self.assertEqual([set(s.conditions) for s in b.sides], [{"reflect"}] * 2)
        self.assertFalse(any("substitute" in m.volatiles for m in (me(b, 1), foe(b))))
        self.assertEqual((me(b).stages["atk"], me(b).stages["spe"]), (1, 1))

    def test_court_change(self):
        b = one("courtchange")
        b.sides[0].conditions.update(spikes=2, reflect=4)
        b.sides[1].conditions.update(tailwind=3, healingwish=1)
        use(b, "courtchange", None)
        self.assertEqual(b.sides[0].conditions, {"tailwind": 2})              # the end of the turn counts one off
        self.assertEqual(b.sides[1].conditions, {"spikes": 2, "reflect": 3, "healingwish": 1})
        self.assertEqual(reasons(use(one("courtchange"), "courtchange", None)), ["no_effect"])


class Rooms(unittest.TestCase):
    def test_gravity(self):
        b = one("gravity", more=("earthpower", "highjumpkick"), theirs=[mon("corviknight", "noability"), WALL, mon("rotom-wash", "levitate")])
        use(b, "gravity", None)
        self.assertTrue(is_grounded(foe(b)))
        use(b, "earthpower")
        self.assertGreater(lost(foe(b)), 0)
        self.assertNotIn("highjumpkick", [c.move for c in game.legal_choices(b, 0) if isinstance(c, Move)])
        turn(b, Switch(1, 0, 2))
        self.assertTrue(is_grounded(foe(b, 2)))                              # over whoever comes in
        self.assertEqual(reasons(use(b, "gravity", None)), ["already_gravity"])
        turn(b)
        self.assertNotIn("gravity", b.arena)                                 # five turns
        self.assertFalse(is_grounded(foe(b, 2)))

    def test_gravity_makes_moves_land(self):
        from champions.engine.pipeline.accuracy import final_accuracy
        b = one("gravity")
        self.assertEqual(final_accuracy(me(b), foe(b), 50), 50)
        use(b, "gravity", None)
        self.assertEqual(final_accuracy(me(b), foe(b), 50), 83)              # 50 x 5/3

    def test_magic_room(self):
        b = one("magicroom", item="choicescarf", theirs=[mon("snorlax", "noability", item="leftovers"), WALL])
        fast = speed(b, me(b))
        foe(b).hp = 50
        use(b, "magicroom", None)
        self.assertEqual(foe(b).hp, 50)
        self.assertEqual((using(me(b)), me(b).item), (None, "choicescarf"))
        self.assertAlmostEqual(speed(b, me(b)), fast * 2 / 3, delta=1)
        use(b, "magicroom", None)                                            # used again, it ends
        self.assertNotIn("magicroom", b.arena)
        self.assertGreater(foe(b).hp, 50)

    def test_wonder_room(self):
        b = one("wonderroom", more=("bodyslam",), theirs=[mon("steelix", "noability"), WALL])
        use(b, "bodyslam")
        plain = lost(foe(b))
        foe(b).hp = foe(b).max_hp
        use(b, "wonderroom", None)
        use(b, "bodyslam")
        self.assertGreater(lost(foe(b)), 2 * plain)                          # Steelix's Sp. Def takes it

    def test_fairy_lock(self):
        b = one("fairylock", theirs=[WALL, mon("gengar", "noability"), WALL])
        use(b, "fairylock", None)
        self.assertEqual([volatiles.is_trapped(m, b) for m in (me(b), foe(b), foe(b, 1))], [True, True, False])     # not a Ghost
        turn(b)
        self.assertFalse(volatiles.is_trapped(foe(b), b))

    def test_a_game_saved_under_gravity_goes_on_alike(self):
        b = use(one("gravity"), "gravity", None)
        again = restore(snapshot(b))
        self.assertEqual(digest(again), digest(b))
        self.assertEqual(digest(b)["field"]["rooms"], [["gravity", 4]])


class EveryItemCanBeFlung(unittest.TestCase):
    def test_a_power_for_each(self):
        for item in items.MODELED_ITEMS | items.INERT_ITEMS:
            self.assertIn(items.flings_for(item), (10, 30, 40, 50, 60, 70, 80, 100, 130))


if __name__ == "__main__":
    unittest.main()
