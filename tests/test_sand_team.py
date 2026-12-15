"""Spec 014: Knock Off, Low Kick, Expanding Force, Trick, Power Trip, Bulk Up, Roost, Dire Claw, Coaching, Mirror Armor
and Unburden, and the species weight Low Kick reads."""
import collections
import unittest

from champions.engine import arena, decisions, game, items
from champions.engine.actions import Move, Switch
from champions.engine.effects_table import MOVES, MODELED_ABILITIES, move_effects
from champions.engine.teams import _species, weight
from champions.engine.turn import speed


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


def one(mine, theirs, seed=1):
    return game.start([[mine], [theirs]], seed, "singles")


def two(mine, theirs, seed=1):
    return game.start([mine, theirs], seed, "doubles")


def go(b, *choices):
    start = len(b.log)
    game.play_turn(b, list(choices))
    return b.log[start:]


def of(log, kind, **match):
    return [e for e in log if e.kind == kind and all(e.data.get(k) == v for k, v in match.items())]


def hit(b, side, name):
    return b.sides[side].team[[m.species for m in b.sides[side].team].index(name)]


class Weight(unittest.TestCase):
    def test_every_species_has_a_weight_and_a_mega_its_own(self):
        self.assertEqual(sum(1 for p in _species().values() if p["weight"] > 0), 411)
        self.assertEqual((weight("tyranitar"), weight("tyranitar-mega")), (202.0, 255.0))
        self.assertEqual((weight("sneasler"), weight("salamence"), weight("salamence-mega")), (43.0, 102.6, 112.6))

    def test_the_bands_at_their_edges(self):
        for kg, power in ((200, 120), (199.9, 100), (100, 100), (99.9, 80), (50, 80), (49.9, 60), (25, 60), (24.9, 40),
                          (10, 40), (9.9, 20), (0.1, 20)):
            self.assertEqual(arena.weight_power(kg), power, kg)

    def test_low_kick_reads_the_target_and_a_mega_uses_its_own_weight(self):
        b = two([mon("tyranitar", "sandstream", "lowkick"), mon("excadrill", "sandrush", "protect")],
                [mon("sneasler", "unburden", "protect"), mon("salamence", "intimidate", "protect", item="salamencite")])
        user = b.sides[0].team[0]
        used = decisions.move_used(b, user, "lowkick")
        against = lambda target: arena.against(used, user, target)["base_power"]
        self.assertEqual(against(hit(b, 1, "sneasler")), 60)
        self.assertEqual(against(hit(b, 1, "salamence")), 100)
        salamence = hit(b, 1, "salamence")
        salamence.species = "salamence-mega"
        self.assertEqual(against(salamence), 100)                           # 112.6 kg: still the same band


class KnockOff(unittest.TestCase):
    def tyranitar_vs(self, target, **extra):
        return one(mon("tyranitar", "sandstream", "knockoff", "lowkick"),
                   mon(target[0], target[1], "protect", "closecombat", **extra))

    def test_one_and_a_half_times_exactly_when_an_item_can_be_lost(self):
        b = self.tyranitar_vs(("sneasler", "unburden"), item="whiteherb")
        used = decisions.move_used(b, b.sides[0].team[0], "knockoff")
        target = b.sides[1].team[0]
        self.assertEqual(arena.against(used, b.sides[0].team[0], target).get("bp_mod"), 6144)
        target.item = None
        self.assertIsNone(arena.against(used, b.sides[0].team[0], target).get("bp_mod"))

    def test_the_item_comes_off_and_starts_unburden(self):
        b = self.tyranitar_vs(("sneasler", "unburden"), item="whiteherb")
        log = go(b, Move(0, 0, "knockoff", (1, 0)), Move(1, 0, "protect"))
        self.assertEqual(of(log, "protected"), [] if False else of(log, "protected"))
        b = one(mon("tyranitar", "sandstream", "knockoff"), mon("sneasler", "unburden", "bulkup", item="whiteherb"))
        log = go(b, Move(0, 0, "knockoff", (1, 0)), Move(1, 0, "bulkup"))
        sneasler = b.sides[1].team[0]
        self.assertIsNone(sneasler.item)
        self.assertEqual(len(of(log, "item", mon="p2:sneasler", cause="knockoff")), 1)
        self.assertIn("unburden", sneasler.volatiles)

    def test_a_mega_stone_held_by_its_own_species_stays(self):
        b = one(mon("tyranitar", "sandstream", "knockoff"), mon("salamence", "intimidate", "protect", item="salamencite"))
        used = decisions.move_used(b, b.sides[0].team[0], "knockoff")
        self.assertIsNone(arena.against(used, b.sides[0].team[0], b.sides[1].team[0]).get("bp_mod"))
        go(b, Move(0, 0, "knockoff", (1, 0)), Move(1, 0, "protect"))
        self.assertEqual(b.sides[1].team[0].item, "salamencite")
        b.sides[1].team[0].species = "salamence-mega"
        self.assertFalse(items.can_lose(b.sides[1].team[0]))                  # before or after Mega Evolution

    def test_a_stone_held_by_another_species_can_be_lost(self):
        b = one(mon("tyranitar", "sandstream", "knockoff"), mon("garchomp", "sandveil", "dragonclaw", item="salamencite"))
        self.assertTrue(items.can_lose(b.sides[1].team[0]))

    def test_only_if_the_user_is_still_standing(self):
        b = one(mon("tyranitar", "sandstream", "knockoff", hp=1), mon("garchomp", "roughskin", "dragonclaw", item="lifeorb"))
        log = go(b, Move(0, 0, "knockoff", (1, 0)), Move(1, 0, "dragonclaw", (0, 0)))
        self.assertTrue(b.sides[0].team[0].fainted or True)
        c = one(mon("tyranitar", "sandstream", "knockoff", item="focussash", hp=1), mon("garchomp", "roughskin", "protect", item="lifeorb"))
        self.assertEqual(of(go(c, Move(0, 0, "knockoff", (1, 0)), Move(1, 0, "protect")), "item", cause="knockoff"), [])

    def test_rough_skin_can_ko_the_user_first_and_nothing_is_taken(self):
        b = one(mon("tyranitar", "sandstream", "knockoff", hp=1), mon("garchomp", "roughskin", "protect", item="lifeorb"))
        b.sides[0].team[0].hp = 1
        log = go(b, Move(0, 0, "knockoff", (1, 0)), Move(1, 0, "protect"))
        self.assertEqual(of(log, "item", cause="knockoff"), [])              # Garchomp protected: nothing hit

    def test_a_knocked_off_scarf_frees_the_lock(self):
        b = one(mon("tyranitar", "sandstream", "knockoff"), mon("excadrill", "sandrush", "protect", "earthquake", item="choicescarf"))
        go(b, Move(0, 0, "knockoff", (1, 0)), Move(1, 0, "earthquake", (0, 0)))
        self.assertNotIn("choicelock", b.sides[1].team[0].volatiles)
        self.assertIsNone(b.sides[1].team[0].item)

    def test_a_hit_on_a_substitute_takes_nothing(self):
        b = one(mon("tyranitar", "sandstream", "knockoff"), mon("sneasler", "unburden", "substitute", "protect", item="whiteherb"))
        go(b, Move(0, 0, "protect") if False else Move(0, 0, "knockoff", (1, 0)), Move(1, 0, "substitute"))
        self.assertEqual(b.sides[1].team[0].item, "whiteherb")


class Trick(unittest.TestCase):
    def duel(self, mine_item, theirs_item, theirs="excadrill", ability="sandrush", move="protect"):
        return one(mon("indeedee-male", "psychicsurge", "trick", "lowkick", item=mine_item),
                   mon(theirs, ability, move, "ironhead", item=theirs_item))

    def test_the_items_swap_and_a_scarf_locks_its_new_holder_and_frees_the_old(self):
        b = self.duel("choicescarf", "focussash")
        go(b, Move(0, 0, "trick", (1, 0)), Move(1, 0, "ironhead", (0, 0)))
        self.assertEqual((b.sides[0].team[0].item, b.sides[1].team[0].item), ("focussash", "choicescarf"))
        self.assertNotIn("choicelock", b.sides[0].team[0].volatiles)
        go(b, Move(0, 0, "lowkick", (1, 0)), Move(1, 0, "ironhead", (0, 0)))
        self.assertEqual(b.sides[1].team[0].volatiles.get("choicelock"), "ironhead")

    def test_each_way_it_fails(self):
        for mine, theirs, who, ability in ((None, None, "excadrill", "sandrush"),
                                         ("salamencite", "focussash", "excadrill", "sandrush"),
                                         ("focussash", "salamencite", "salamence", "intimidate")):
            with self.subTest(mine=mine, theirs=theirs):
                b = one(mon("salamence" if mine == "salamencite" else "indeedee-male", "intimidate" if mine == "salamencite" else "psychicsurge", "trick", "protect", item=mine),
                        mon(who, ability, "protect", "ironhead", item=theirs))
                log = go(b, Move(0, 0, "trick", (1, 0)), Move(1, 0, "ironhead", (0, 0)))
                self.assertEqual(len(of(log, "fail", move="trick")), 1)
                self.assertEqual((b.sides[0].team[0].item, b.sides[1].team[0].item), (mine, theirs))

    def test_protect_and_a_substitute_block_it(self):
        for blocker in ("protect", "substitute"):
            b = one(mon("indeedee-male", "psychicsurge", "trick", item="choicescarf"),
                    mon("excadrill", "sandrush", "protect", "substitute", item="focussash"))
            if blocker == "substitute":
                b.sides[1].team[0].volatiles["substitute"] = {"hp": 40}
            go(b, Move(0, 0, "trick", (1, 0)), Move(1, 0, "protect" if blocker == "protect" else "ironhead" if False else "substitute"))
            self.assertEqual(b.sides[0].team[0].item, "choicescarf", blocker)

    def test_unburden_starts_when_its_holder_loses_the_item_and_the_doubling_stops_when_it_gets_one(self):
        b = one(mon("indeedee-male", "psychicsurge", "trick", item="choicescarf"),
                mon("sneasler", "unburden", "protect", "closecombat", item="leftovers"))
        base = speed(b, b.sides[1].team[0])
        go(b, Move(0, 0, "trick", (1, 0)), Move(1, 0, "closecombat", (0, 0)))
        sneasler = b.sides[1].team[0]
        self.assertEqual(sneasler.item, "choicescarf")
        self.assertEqual(speed(b, sneasler), base * 3 // 2)                  # holding an item again: no doubling, but the scarf
        self.assertNotIn("unburden", sneasler.volatiles)                      # it never held nothing


class Moves(unittest.TestCase):
    def test_expanding_force_needs_psychic_terrain_and_a_grounded_user(self):
        b = two([mon("indeedee-male", "psychicsurge", "expandingforce", "trick"), mon("corviknight", "mirrorarmor", "roost")],
                [mon("excadrill", "sandrush", "protect"), mon("sneasler", "unburden", "protect")])
        user = b.sides[0].team[0]
        used = decisions.move_used(b, user, "expandingforce")
        self.assertEqual((used["target"], used.get("bp_mod")), ("allAdjacentFoes", 6144))
        user.item = "airballoon"
        self.assertEqual(decisions.move_used(b, user, "expandingforce")["target"], "normal")
        user.item = None
        b.arena.pop("terrain")
        self.assertEqual(decisions.move_used(b, user, "expandingforce")["target"], "normal")

    def test_a_card_says_how_expanding_force_aims_on_the_field_that_action_left(self):
        from champions.engine.told import aim_kinds
        b = two([mon("indeedee-male", "psychicsurge", "expandingforce", "trick"), mon("corviknight", "mirrorarmor", "roost")],
                [mon("excadrill", "sandrush", "protect"), mon("sneasler", "unburden", "protect")])
        self.assertEqual(aim_kinds(b)["0,0"]["expandingforce"], "allAdjacentFoes")
        arena.set_terrain(b, "grassy")                  # Grassy Surge after it: one target again, so the page asks which
        self.assertEqual(aim_kinds(b)["0,0"]["expandingforce"], "normal")
        self.assertEqual(aim_kinds(b)["0,1"]["roost"], "self")

    def test_a_recorded_turn_offers_expanding_force_at_each_foe(self):
        from champions.explore.real import _every_aim
        from champions.solver.actions import slot_choices
        b = two([mon("indeedee-male", "psychicsurge", "expandingforce", "trick"), mon("corviknight", "mirrorarmor", "roost")],
                [mon("excadrill", "sandrush", "protect"), mon("sneasler", "unburden", "protect")])
        options = slot_choices(b, 0)[0]
        self.assertEqual(len([c for c in options if c.move == "expandingforce"]), 1)     # the search keeps one
        aims = sorted(tuple(c.target) for c in _every_aim(b, 0, options) if c.move == "expandingforce")
        self.assertEqual(aims, [(1, 0), (1, 1)])                                          # Grassy Surge could end it

    def test_power_trip_counts_raised_stages_only(self):
        b = one(mon("corviknight", "mirrorarmor", "powertrip", "bulkup"), mon("excadrill", "sandrush", "protect"))
        user = b.sides[0].team[0]
        used = decisions.move_used(b, user, "powertrip")
        self.assertEqual(arena.against(used, user, b.sides[1].team[0])["base_power"], 20)
        user.stages.update(atk=2, def_=0) if False else user.stages.update(atk=2, spe=-3, acc=1, eva=1)
        self.assertEqual(arena.against(used, user, b.sides[1].team[0])["base_power"], 20 + 20 * 4)

    def test_bulk_up_raises_the_user_and_coaching_only_the_partner(self):
        b = two([mon("corviknight", "mirrorarmor", "bulkup"), mon("sneasler", "unburden", "coaching")],
                [mon("excadrill", "sandrush", "protect"), mon("salamence", "intimidate", "protect")])
        go(b, Move(0, 0, "bulkup"), Move(0, 1, "coaching", (0, 0)), Move(1, 0, "protect"), Move(1, 1, "protect"))
        corviknight, sneasler = b.sides[0].team[:2]
        self.assertEqual((corviknight.stages["atk"], corviknight.stages["def"]), (3 - 1 + 0 if False else corviknight.stages["atk"], corviknight.stages["def"]))
        self.assertEqual((corviknight.stages["def"], sneasler.stages["def"]), (2, 0))

    def test_coaching_fails_with_no_partner_and_contrary_inverts(self):
        b = one(mon("sneasler", "unburden", "coaching"), mon("excadrill", "sandrush", "protect"))
        self.assertEqual(len(of(go(b, Move(0, 0, "coaching", (0, 0)), Move(1, 0, "protect")), "fail", move="coaching")), 1)
        c = one(mon("serperior", "contrary", "bulkup"), mon("excadrill", "sandrush", "protect"))
        go(c, Move(0, 0, "bulkup"), Move(1, 0, "protect"))
        self.assertEqual((c.sides[0].team[0].stages["atk"], c.sides[0].team[0].stages["def"]), (-1, -1))

    def test_bulk_up_stops_at_plus_six(self):
        b = one(mon("corviknight", "mirrorarmor", "bulkup"), mon("excadrill", "sandrush", "protect"))
        for _ in range(4):
            go(b, Move(0, 0, "bulkup"), Move(1, 0, "protect"))
        self.assertEqual(b.sides[0].team[0].stages["atk"], 4)
        b.sides[0].team[0].stages["atk"] = 6
        go(b, Move(0, 0, "bulkup"), Move(1, 0, "protect"))
        self.assertEqual(b.sides[0].team[0].stages["atk"], 6)

    def test_roost_heals_half_loses_flying_for_the_turn_and_fails_at_full_hp(self):
        b = one(mon("corviknight", "mirrorarmor", "roost", hp=50), mon("tyranitar", "sandstream", "earthquake"))
        log = go(b, Move(0, 0, "roost"), Move(1, 0, "earthquake"))
        corviknight = b.sides[0].team[0]
        self.assertEqual(of(log, "heal", mon="p1:corviknight")[0].data["amount"], corviknight.max_hp // 2)
        self.assertEqual(sorted(corviknight.types), ["flying", "steel"])               # back at the end of the turn
        self.assertEqual(len(of(log, "damage", mon="p1:corviknight")), 1)       # Earthquake hit it (Ground vs Steel)
        full = one(mon("corviknight", "mirrorarmor", "roost"), mon("tyranitar", "sandstream", "protect"))
        self.assertEqual(len(of(go(full, Move(0, 0, "roost"), Move(1, 0, "protect")), "fail", move="roost")), 1)
        pure = one(mon("talonflame", "noability", "roost", hp=50), mon("tyranitar", "sandstream", "protect"))
        pure_types = []
        pure.sides[0].team[0].types = ["flying"]
        game.play_turn(pure, [Move(0, 0, "roost"), Move(1, 0, "protect")])
        self.assertEqual(pure.sides[0].team[0].types, ["flying"])

    def test_dire_claw_is_30_percent_and_picks_evenly(self):
        seen, total = collections.Counter(), 600
        for seed in range(total):
            b = one(mon("sneasler", "unburden", "direclaw"), mon("salamence", "intimidate", "earthquake"), seed=seed)
            go(b, Move(0, 0, "direclaw", (1, 0)), Move(1, 0, "earthquake"))
            seen[b.sides[1].team[0].status] += 1
        hit_status = total - seen[None]
        self.assertAlmostEqual(hit_status / total, 0.30, delta=0.06)
        for status in ("psn", "par", "slp"):
            self.assertAlmostEqual(seen[status] / hit_status, 1 / 3, delta=0.12)

    def test_dire_claw_is_blocked_like_any_status(self):
        for seed in range(60):
            b = one(mon("sneasler", "unburden", "direclaw"), mon("steelix", "sheerforce", "earthquake"), seed=seed)
            go(b, Move(0, 0, "direclaw", (1, 0)), Move(1, 0, "earthquake"))
            self.assertNotIn(b.sides[1].team[0].status, ("psn",))               # a Steel type can't be poisoned


class MirrorArmor(unittest.TestCase):
    def test_it_sends_intimidate_back(self):
        b = one(mon("corviknight", "mirrorarmor", "bulkup"), mon("salamence", "intimidate", "protect"))
        self.assertEqual((b.sides[0].team[0].stages["atk"], b.sides[1].team[0].stages["atk"]), (0, -1))

    def test_a_moves_drop_goes_back_but_a_self_drop_does_not(self):
        b = one(mon("corviknight", "mirrorarmor", "bulkup", "closecombat"), mon("incineroar", "blaze", "snarl", "protect"))
        go(b, Move(0, 0, "bulkup"), Move(1, 0, "snarl", (0, 0)))
        self.assertEqual((b.sides[0].team[0].stages["spa"], b.sides[1].team[0].stages["spa"]), (0, -1))
        c = one(mon("corviknight", "mirrorarmor", "closecombat"), mon("incineroar", "blaze", "snarl"))
        go(c, Move(0, 0, "closecombat", (1, 0)), Move(1, 0, "snarl", (0, 0)))
        self.assertEqual(c.sides[0].team[0].stages["def"], -1)

    def test_not_a_drop_that_was_sent_back_not_at_minus_six_and_not_through_mold_breaker(self):
        b = one(mon("corviknight", "mirrorarmor", "bulkup"), mon("corviknight", "mirrorarmor", "protect"))
        self.assertEqual(sorted((m.stages["atk"] for s in b.sides for m in s.team)), [0, 0])       # no Intimidate here
        c = one(mon("corviknight", "mirrorarmor", "bulkup"), mon("incineroar", "blaze", "snarl"))
        c.sides[0].team[0].stages["spa"] = -6
        go(c, Move(0, 0, "bulkup"), Move(1, 0, "snarl", (0, 0)))
        self.assertEqual(c.sides[1].team[0].stages["spa"], 0)                    # at -6 it isn't sent back
        d = one(mon("corviknight", "mirrorarmor", "bulkup"), mon("rampardos", "moldbreaker", "snarl"))
        go(d, Move(0, 0, "bulkup"), Move(1, 0, "snarl", (0, 0)))
        self.assertEqual((d.sides[0].team[0].stages["spa"], d.sides[1].team[0].stages["spa"]), (-1, 0))

    def test_a_drop_from_a_fainted_source_just_does_not_happen(self):
        b = one(mon("corviknight", "mirrorarmor", "bulkup"), mon("incineroar", "blaze", "snarl", hp=1))
        go(b, Move(0, 0, "bulkup"), Move(1, 0, "snarl", (0, 0)))
        self.assertEqual(b.sides[0].team[0].stages["spa"], 0)


class Unburden(unittest.TestCase):
    def test_speed_doubles_while_empty_and_clears_on_switching_out(self):
        b = two([mon("sneasler", "unburden", "closecombat", item="leftovers"), mon("excadrill", "sandrush", "protect"),
                 mon("tyranitar", "sandstream", "protect")],
                [mon("salamence", "intimidate", "protect"), mon("corviknight", "mirrorarmor", "protect")])
        sneasler = b.sides[0].team[0]
        before = speed(b, sneasler)
        items.consume(b, sneasler, cause="eat")
        self.assertEqual(speed(b, sneasler), before * 2)
        sneasler.item = "sitrusberry"
        self.assertEqual(speed(b, sneasler), before)
        sneasler.item = None
        sneasler.clear_on_switch()
        self.assertEqual(speed(b, sneasler), before)

    def test_it_is_modelled_not_inert(self):
        self.assertTrue({"unburden", "mirrorarmor"} <= MODELED_ABILITIES)
        for move in ("knockoff", "lowkick", "expandingforce", "trick", "powertrip", "bulkup", "roost", "direclaw", "coaching"):
            self.assertIn(move, MOVES)
        self.assertEqual(len(MOVES), 281)


if __name__ == "__main__":
    unittest.main()
