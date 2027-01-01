"""Spec 051, step 4: moves one Pokémon is built on, and what leaves with a Pokémon when it switches out.
Rust is held to the same by rust/compare.py."""
import unittest

from champions.engine import decisions, game, volatiles
from champions.engine.actions import Move, Switch
from champions.engine.rng import LabeledRng
from champions.engine.teams import moves_data
from champions.engine.turn import speed
from champions.solver.actions import slot_choices


def mon(species, ability="noability", *moves, **more):
    return {"species": species, "ability": ability, "moves": list(moves) or ["protect", "recover"], **more}


BULK = mon("snorlax", "noability", "protect", "recover", "bodyslam")


def fight(mine, theirs=(BULK, BULK), rolls=None, format="doubles"):
    b = game.start([list(mine), list(theirs)], 1, format)
    b.rng = LabeledRng(rolls)
    b.rng.sink = b.log_event
    return b


def kinds(b, kind, **match):
    return [e.data for e in b.events(kind, **match)]


def reasons(b):
    return [d["reason"] for d in kinds(b, "fail")]


def me(b, i=0):
    return b.sides[0].team[i]


def foe(b, i=0):
    return b.sides[1].team[i]


def use(b, move, target=(1, 0), *also, **more):
    game.play_turn(b, [*also, Move(0, 0, move, target, **more)])
    return b


class GlaiveRush(unittest.TestCase):
    def hit_back(self, first):
        b = use(fight([mon("baxcalibur", "noability", first, "protect"), BULK]), first)
        before = me(b).hp
        game.play_turn(b, [Move(1, 0, "bodyslam", (0, 0))])
        return b, before - me(b).hp

    def test_its_user_takes_double_until_its_next_move(self):
        b, doubled = self.hit_back("glaiverush")
        self.assertIn("glaiverush", me(b).volatiles)
        plain = self.hit_back("protect")[1]
        self.assertAlmostEqual(doubled, 2 * plain, delta=1)
        use(b, "protect", None)
        self.assertNotIn("glaiverush", me(b).volatiles)

    def test_nothing_misses_it(self):
        b = use(fight([mon("baxcalibur", "noability", "glaiverush"), BULK], [mon("gyarados", "noability", "hydropump"), BULK],
                      {"accuracy:hydropump": [False]}), "glaiverush")
        game.play_turn(b, [Move(1, 0, "hydropump", (0, 0))])
        self.assertEqual(kinds(b, "missed"), [])

    def test_a_miss_or_protect_leaves_no_opening(self):
        b = use(fight([mon("baxcalibur", "noability", "glaiverush"), BULK]), "glaiverush", (1, 0), Move(1, 0, "protect", None))
        self.assertNotIn("glaiverush", me(b).volatiles)


class SpentTypes(unittest.TestCase):
    def test_double_shock_works_once_and_switching_gives_the_type_back(self):
        b = use(fight([mon("pawmot", "noability", "doubleshock"), BULK, BULK]), "doubleshock")
        self.assertEqual(me(b).types, ["fighting"])
        use(b, "doubleshock")
        self.assertEqual(reasons(b), ["no_type_left"])
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertEqual(me(b).types, ["electric", "fighting"])

    def test_a_pure_fire_type_is_left_with_no_type(self):
        b = use(fight([mon("typhlosion", "noability", "burnup"), BULK], [mon("milotic", "noability", "scald"), BULK]), "burnup")
        self.assertEqual(me(b).types, [])
        game.play_turn(b, [Move(1, 0, "scald", (0, 0))])          # hits for plain damage
        self.assertTrue(kinds(b, "damage", mon="p1:typhlosion"))

    def test_soak(self):
        b = use(fight([mon("milotic", "noability", "soak"), BULK]), "soak")
        self.assertEqual(foe(b).types, ["water"])
        use(b, "soak")
        self.assertEqual(reasons(b), ["already_water"])


class AuraWheel(unittest.TestCase):
    def test_its_type_follows_the_form_and_the_form_changes_each_turn(self):
        b = fight([mon("morpeko-full-belly", "hungerswitch", "aurawheel"), BULK, BULK])
        seen = []
        for _ in range(3):
            seen.append(decisions.move_used(b, me(b), "aurawheel")["type"])
            use(b, "aurawheel")
        self.assertEqual(seen, ["Electric", "Dark", "Electric"])
        self.assertEqual(me(b).stages["spe"], 3)
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertIsNone(me(b).form)

    def test_only_morpeko_can_use_it(self):
        self.assertEqual(reasons(use(fight([mon("pikachu", "noability", "aurawheel"), BULK]), "aurawheel")), ["only_morpeko_can"])


class GigatonHammer(unittest.TestCase):
    def test_not_twice_in_a_row(self):
        b = use(fight([mon("tinkaton", "noability", "gigatonhammer", "protect"), BULK]), "gigatonhammer")
        offered = lambda: {c.move for c in slot_choices(b, 0)[0] if isinstance(c, Move)}
        self.assertEqual(offered(), {"protect"})
        self.assertIn("twice in a row", volatiles.refusal(me(b), "gigatonhammer", moves_data()["gigatonhammer"]))
        use(b, "protect", None)
        self.assertEqual(offered(), {"protect", "gigatonhammer"})


class RevivalBlessing(unittest.TestCase):
    def side_with(self, *down, ally=BULK):
        b = fight([mon("pawmot", "noability", "revivalblessing"), ally, mon("gyarados", "intimidate"), mon("garchomp")])
        for i in down:
            me(b, i).set_status("brn")
            me(b, i).faint()
        return b

    def test_it_names_who_comes_back_with_half_its_hp_and_no_status(self):
        b = self.side_with(2, 3)
        self.assertEqual({c.pivot_to for c in slot_choices(b, 0)[0] if isinstance(c, Move)}, {2, 3})
        use(b, "revivalblessing", None, pivot_to=3)
        self.assertEqual((me(b, 3).hp, me(b, 3).status, me(b, 2).fainted), (me(b, 3).max_hp // 2, None, True))

    def test_it_fails_with_nobody_down_and_refuses_one_still_standing(self):
        self.assertEqual(reasons(use(self.side_with(), "revivalblessing", None)), ["nobody_has_fainted"])
        with self.assertRaises(ValueError):
            use(self.side_with(3), "revivalblessing", None, pivot_to=2)

    def test_an_ally_that_fell_this_turn_stands_again_at_once_without_a_move(self):
        b = fight([mon("pawmot", "noability", "revivalblessing"), mon("gyarados", "intimidate", "waterfall"), BULK],
                  [mon("dragapult", "noability", "thunderbolt"), BULK])
        me(b, 0).stages["spe"], me(b, 1).hp = 0, 1
        me(b, 1).stats["spe"] = 1
        game.play_turn(b, [Move(0, 0, "revivalblessing", None), Move(0, 1, "waterfall", (1, 0)), Move(1, 0, "thunderbolt", (0, 1))])
        self.assertEqual((b.sides[0].active, me(b, 1).hp), ([0, 1], me(b, 1).max_hp // 2))
        self.assertEqual(kinds(b, "move", move="waterfall"), [])
        self.assertEqual(foe(b).stages["atk"], -2)              # Intimidate once at the start, once as it came back

    def test_an_empty_place_is_filled_at_the_end_of_the_turn(self):
        b = fight([mon("pawmot", "noability", "revivalblessing"), BULK, mon("garchomp")])
        for i in (1, 2):
            me(b, i).faint()
        b.sides[0].active[1] = None                              # Snorlax fell there and nobody was left
        use(b, "revivalblessing", None, pivot_to=2)
        self.assertEqual(b.sides[0].active, [0, 2])


class Doodle(unittest.TestCase):
    def test_the_user_and_its_ally_take_the_ability_until_they_leave(self):
        b = fight([mon("grafaiai", "prankster", "doodle"), mon("snorlax", "thickfat"), BULK], [mon("gyarados", "intimidate"), BULK])
        use(b, "doodle")
        self.assertEqual([me(b, i).ability for i in (0, 1)], ["intimidate"] * 2)
        self.assertEqual(foe(b).stages["atk"], -2)               # each one starts
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertEqual(me(b).ability, "prankster")

    def test_it_fails_on_an_ability_that_cannot_be_copied(self):
        b = fight([mon("grafaiai", "prankster", "doodle"), BULK], [mon("aegislash-shield", "stancechange"), BULK])
        self.assertEqual(reasons(use(b, "doodle")), ["cannot_copy"])


class BorrowedAbilities(unittest.TestCase):
    def test_trace_copies_anew_each_time_it_comes_in(self):
        b = fight([mon("alakazam", "trace"), BULK, BULK], [mon("gyarados", "intimidate"), BULK])
        self.assertEqual(me(b).ability, "intimidate")
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertEqual(me(b).ability, "trace")

    def test_skill_swap_ends_when_either_leaves(self):
        b = fight([mon("alakazam", "innerfocus", "skillswap"), BULK, BULK], [mon("snorlax", "thickfat"), BULK])
        use(b, "skillswap")
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertEqual((me(b).ability, foe(b).ability), ("innerfocus", "innerfocus"))


class TerrainMoves(unittest.TestCase):
    def test_terrain_pulse_doubles_and_takes_the_terrains_type(self):
        b = fight([mon("blastoise", "noability", "terrainpulse"), BULK], [mon("rillaboom", "grassysurge"), BULK])
        used = decisions.move_used(b, me(b), "terrainpulse")
        self.assertEqual((used["type"], used["base_power"]), ("Grass", 100))

    def test_steel_roller_needs_a_terrain_and_ends_it(self):
        b = fight([mon("metagross", "noability", "steelroller"), BULK], [mon("rillaboom", "grassysurge"), BULK])
        use(b, "steelroller")
        self.assertNotIn("terrain", b.arena)
        use(b, "steelroller")
        self.assertEqual(reasons(b), ["no_terrain"])


class WhatAMissCosts(unittest.TestCase):
    def lost(self, move, *also, ability="noability", theirs=BULK, rolls=None):
        b = use(fight([mon("lucario", ability, move), BULK], [theirs, BULK], rolls), move, (1, 0), *also)
        return me(b).max_hp - me(b).hp, me(b).max_hp

    def test_high_jump_kick(self):
        for more in ({"rolls": {"accuracy": [False]}}, {"theirs": mon("gengar")}):
            lost, full = self.lost("highjumpkick", **more)
            self.assertEqual(lost, full // 2)
        self.assertEqual(self.lost("highjumpkick", Move(1, 0, "protect", None))[0], self.lost("highjumpkick", rolls={"accuracy": [False]})[0])
        self.assertEqual(self.lost("highjumpkick")[0], 0)
        self.assertEqual(self.lost("highjumpkick", ability="magicguard", rolls={"accuracy": [False]})[0], 0)

    def test_steel_beam_costs_half_either_way(self):
        for rolls in (None, {"accuracy": [False]}):
            lost, full = self.lost("steelbeam", rolls=rolls)
            self.assertEqual(lost, (full + 1) // 2)

    def test_poltergeist_needs_an_item(self):
        b = fight([mon("aegislash-shield", "noability", "poltergeist"), BULK], [mon("gengar"), mon("gengar", item="leftovers")])
        use(b, "poltergeist", (1, 0))
        self.assertEqual(reasons(b), ["target_has_no_item"])
        use(b, "poltergeist", (1, 1))
        self.assertLess(foe(b, 1).hp, foe(b, 1).max_hp)


class HpForStages(unittest.TestCase):
    def test_clangorous_soul_and_belly_drum(self):
        b = use(fight([mon("kommo-o", "noability", "clangoroussoul"), BULK]), "clangoroussoul", None)
        self.assertEqual(me(b).max_hp - me(b).hp, me(b).max_hp * 33 // 100)
        self.assertEqual([me(b).stages[s] for s in ("atk", "def", "spa", "spd", "spe")], [1] * 5)
        b = use(fight([mon("azumarill", "noability", "bellydrum"), BULK]), "bellydrum", None)
        self.assertEqual((me(b).stages["atk"], me(b).hp), (6, me(b).max_hp - me(b).max_hp // 2))
        use(b, "bellydrum", None)
        self.assertEqual(len(reasons(b)), 1)


class SpeedAndOrder(unittest.TestCase):
    def test_speed_swap_lasts_until_it_leaves(self):
        b = fight([mon("alakazam", "noability", "speedswap"), BULK, BULK])
        mine, theirs = speed(b, me(b)), speed(b, foe(b))
        use(b, "speedswap")
        self.assertEqual((speed(b, me(b)), speed(b, foe(b))), (theirs, mine))
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertEqual((me(b).stats["spe"], foe(b).stats["spe"]), (mine, mine))

    def order(self, move, target, user="alakazam"):
        b = fight([mon(user, "noability", move), mon("torkoal", "noability", "bodyslam")],
                  [mon("garchomp", "noability", "dragonclaw"), mon("gyarados", "noability", "waterfall")], {"secondary": [False] * 9})
        game.play_turn(b, [Move(0, 0, move, target), Move(0, 1, "bodyslam", (1, 1)), Move(1, 0, "dragonclaw", (0, 0)),
                           Move(1, 1, "waterfall", (0, 0))])
        return [d["mon"].split(":")[1] for d in kinds(b, "move")], reasons(b)

    def test_after_you_and_quash(self):
        self.assertEqual(self.order("afteryou", (0, 1))[0][:2], ["alakazam", "torkoal"])
        self.assertEqual(self.order("quash", (1, 0))[0], ["alakazam", "gyarados", "torkoal", "garchomp"])
        self.assertEqual(self.order("quash", (1, 0), user="snorlax")[1], ["target_already_moved"])


class HitsWithMore(unittest.TestCase):
    def test_bug_bite_eats_the_berry(self):
        b = fight([mon("scizor", "noability", "bugbite"), BULK], [mon("snorlax", item="sitrusberry"), BULK])
        me(b).hp = 20
        use(b, "bugbite")
        self.assertEqual((me(b).hp, foe(b).item), (20 + me(b).max_hp // 4, None))

    def test_salt_cure_hurts_each_turn_and_water_and_steel_twice_as_much(self):
        for species, part in (("snorlax", 16), ("milotic", 8)):
            b = use(fight([mon("garganacl", "noability", "saltcure"), BULK], [mon(species), BULK]), "saltcure")
            self.assertEqual(kinds(b, "damage", cause="saltcure")[0]["amount"], foe(b).max_hp // part)

    def test_stone_axe_and_ceaseless_edge_lay_hazards_but_not_with_sheer_force(self):
        for move, hazard in (("stoneaxe", "stealthrock"), ("ceaselessedge", "spikes")):
            self.assertEqual(use(fight([mon("kleavor", "noability", move), BULK]), move).sides[1].conditions, {hazard: 1})
            self.assertEqual(use(fight([mon("kleavor", "sheerforce", move), BULK]), move).sides[1].conditions, {})

    def test_spirit_shackle_holds_all_but_ghosts(self):
        b = use(fight([mon("decidueye", "noability", "spiritshackle"), BULK], [mon("garchomp"), BULK]), "spiritshackle")
        self.assertTrue(volatiles.is_trapped(foe(b), b))
        b = use(fight([mon("decidueye", "noability", "spiritshackle"), BULK], [mon("gengar", item="focussash"), BULK]), "spiritshackle")
        self.assertNotIn("trapped", foe(b).volatiles)

    def test_snipe_shot_cannot_be_drawn_away(self):
        b = fight([mon("inteleon", "noability", "snipeshot"), BULK], [BULK, mon("clefable", "noability", "followme")])
        use(b, "snipeshot", (1, 0), Move(1, 1, "followme", None))
        self.assertEqual([d["mon"] for d in kinds(b, "hit", move="snipeshot")], ["p2:snorlax"])


class WhoComesIn(unittest.TestCase):
    def test_a_move_with_no_target_still_offers_every_replacement(self):
        b = fight([mon("slowking", "noability", "chillyreception"), BULK, mon("garchomp"), mon("gyarados")])
        self.assertEqual({c.pivot_to for c in slot_choices(b, 0)[0] if isinstance(c, Move)}, {2, 3})


class TheCase(unittest.TestCase):
    def test_it_plays_as_its_lines_say(self):
        from champions.explore import play
        pl = play.make_play(case="play-signature-moves")
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 200
        nodes = pl.post("/api/play/start", {"bring": [0, 1, 2, 3]})["game"]["nodes"]
        for turn, text in ((1, "Pawmot (P2)'s type is Fighting now"), (1, "Baxcalibur (P1) takes 108 damage (54/222)"),
                           (2, "Pawmot (P2) can't use Double Shock: no type left"), (2, "Garganacl (P2) fainted!"),
                           (3, "Garganacl (P2) was brought back by Pawmot (P2) (103/207)"), (4, "Tinkaton (P1) copied Gyarados (P2)'s Intimidate")):
            with self.subTest(text):
                self.assertIn(text, nodes[turn]["log"])

    def test_my_own_revival_blessing_offers_both_who_fainted(self):
        from champions.explore import play
        pl = play.make_play(case="play-revival-blessing")
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 200
        pl.post("/api/play/start", {"bring": [0, 1, 2, 3]})
        from champions.engine.replay import restore
        b = restore(pl.game.snaps[-1])
        b.sides[0].team[0].hp = b.sides[0].team[1].hp = 0
        b.sides[0].active = [2, 3]
        names = {c.pivot_to for c in game.legal_choices(b, 0) if getattr(c, "move", None) == "revivalblessing"}
        self.assertEqual(names, {0, 1})


if __name__ == "__main__":
    unittest.main()
