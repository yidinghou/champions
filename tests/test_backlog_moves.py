"""Spec 037: the M-D moves and abilities left, in the Python engine. Rust matches it in the gate's parity run
(rule sets "037: ...")."""
import unittest

from champions.engine import game
from champions.engine.actions import Move
from champions.engine.rng import LabeledRng


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


def battle(mine, theirs, rolls=None):
    return game.start([mine, theirs], 1, "doubles", rng=LabeledRng(rolls))


def turn(b, *choices):
    start = len(b.log)
    game.play_turn(b, list(choices))
    return b.log[start:]


def events(log, kind, **match):
    return [e for e in log if e.kind == kind and all(e.data.get(k) == v for k, v in match.items())]


PROTECTS = mon("slowbro", "regenerator", "protect", "sleeppowder")
SNORLAX = mon("snorlax", "thickfat", "protect", "bodyslam")


class Moves(unittest.TestCase):
    def test_super_fang_takes_half_the_targets_hp_and_misses_a_ghost(self):
        b = battle([mon("snorlax", "thickfat", "superfang"), PROTECTS], [SNORLAX, mon("gengar", "cursedbody", "protect")])
        lax = b.sides[1].team[0]
        before = lax.hp
        log = turn(b, Move(0, 0, "superfang", (1, 0)), Move(0, 1, "protect", None),
                   Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
        self.assertEqual(lax.hp, before - before // 2)
        self.assertFalse(events(log, "crit"))
        b2 = battle([mon("snorlax", "thickfat", "superfang"), PROTECTS], [mon("gengar", "cursedbody", "shadowball"), SNORLAX])
        log = turn(b2, Move(0, 0, "superfang", (1, 0)), Move(0, 1, "protect", None),
                   Move(1, 0, "shadowball", (0, 1)), Move(1, 1, "protect", None))
        self.assertTrue(events(log, "immune", mon=b2.sides[1].team[0].ref))

    def test_scale_shot_lowers_defense_and_raises_speed_once(self):
        b = battle([mon("garchomp", "roughskin", "scaleshot"), PROTECTS], [SNORLAX, PROTECTS])
        turn(b, Move(0, 0, "scaleshot", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
        chomp = b.sides[0].team[0]
        self.assertEqual((chomp.stages["def"], chomp.stages["spe"]), (-1, 1))

    def test_foul_play_hits_harder_against_more_attack(self):
        def dealt(target_stage):
            b = battle([mon("grimmsnarl", "prankster", "foulplay"), PROTECTS], [SNORLAX, PROTECTS])
            lax = b.sides[1].team[0]
            lax.stages["atk"] = target_stage
            before = lax.hp
            turn(b, Move(0, 0, "foulplay", (1, 0)), Move(0, 1, "protect", None),
                 Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
            return before - lax.hp
        self.assertGreater(dealt(2), dealt(0) * 1.8)

    def test_ice_spinner_ends_the_terrain(self):
        b = battle([mon("baxcalibur", "thermalexchange", "icespinner"), PROTECTS],
                   [mon("rillaboom", "grassysurge", "protect"), PROTECTS])
        self.assertEqual(b.arena.get("terrain"), "grassy")
        turn(b, Move(0, 0, "icespinner", (1, 1)), Move(0, 1, "protect", None),
             Move(1, 0, "protect", None), Move(1, 1, "sleeppowder", (0, 0)))
        self.assertIsNone(b.arena.get("terrain"))

    def test_strength_sap_heals_by_the_targets_attack_and_lowers_it(self):
        b = battle([mon("venusaur", "overgrow", "strengthsap"), PROTECTS], [SNORLAX, PROTECTS])
        user, lax = b.sides[0].team[0], b.sides[1].team[0]
        user.hp = 1
        turn(b, Move(0, 0, "strengthsap", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
        self.assertEqual(user.hp, min(user.max_hp, 1 + lax.stats["atk"]))
        self.assertEqual(lax.stages["atk"], -1)

    def test_strength_sap_fails_at_minus_six(self):
        b = battle([mon("venusaur", "overgrow", "strengthsap"), PROTECTS], [SNORLAX, PROTECTS])
        b.sides[0].team[0].hp = 1
        b.sides[1].team[0].stages["atk"] = -6
        log = turn(b, Move(0, 0, "strengthsap", (1, 0)), Move(0, 1, "protect", None),
                   Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
        self.assertTrue(events(log, "fail", move="strengthsap"))
        self.assertEqual(b.sides[0].team[0].hp, 1)

    def test_life_dew_heals_both_allies(self):
        b = battle([mon("vaporeon", "waterabsorb", "lifedew"), SNORLAX], [PROTECTS, PROTECTS])
        a, c = b.sides[0].team[:2]
        a.hp, c.hp = 1, 1
        turn(b, Move(0, 0, "lifedew", None), Move(0, 1, "protect", None),
             Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertEqual(a.hp, 1 + a.max_hp // 4)
        self.assertEqual(c.hp, 1 + c.max_hp // 4)

    def test_heal_pulse_is_offered_at_the_ally_and_heals_half(self):
        b = battle([mon("indeedee-female", "psychicsurge", "healpulse"), SNORLAX], [PROTECTS, PROTECTS])
        aims = {c.target for c in game.legal_choices(b, 0) if getattr(c, "move", None) == "healpulse"}
        self.assertEqual(aims, {(0, 1)})
        lax = b.sides[0].team[1]
        lax.hp = 1
        turn(b, Move(0, 0, "healpulse", (0, 1)), Move(0, 1, "bodyslam", (1, 0)),
             Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertEqual(lax.hp, 1 + (lax.max_hp + 1) // 2)


class Abilities(unittest.TestCase):
    def test_telepathy_ignores_its_allys_earthquake(self):
        b = battle([mon("garchomp", "roughskin", "earthquake"), mon("gardevoir", "telepathy", "helpinghand")],
                   [SNORLAX, PROTECTS])
        ally = b.sides[0].team[1]
        log = turn(b, Move(0, 0, "earthquake", None), Move(0, 1, "helpinghand", (0, 0)),
                   Move(1, 0, "bodyslam", (0, 0)), Move(1, 1, "protect", None))
        self.assertEqual(ally.hp, ally.max_hp)
        self.assertTrue(events(log, "immune", mon=ally.ref, ability="telepathy"))

    def test_synchronize_passes_poison_back(self):
        b = battle([mon("umbreon", "synchronize", "protect", "foulplay"), PROTECTS],
                   [mon("toxapex", "regenerator", "toxic", "protect"), PROTECTS])
        turn(b, Move(0, 0, "foulplay", (1, 1)), Move(0, 1, "protect", None),
             Move(1, 0, "toxic", (0, 0)), Move(1, 1, "protect", None))
        self.assertEqual(b.sides[0].team[0].status, "tox")
        self.assertEqual(b.sides[1].team[0].status, None)        # Toxapex is a Poison type: it can't be poisoned

    def test_leaf_guard_in_sun_takes_no_status(self):
        b = battle([mon("leafeon", "leafguard", "protect", "leafblade"), mon("torkoal", "drought", "protect")],
                   [mon("jolteon", "voltabsorb", "thunderwave"), PROTECTS])
        log = turn(b, Move(0, 0, "leafblade", (1, 1)), Move(0, 1, "protect", None),
                   Move(1, 0, "thunderwave", (0, 0)), Move(1, 1, "protect", None))
        self.assertIsNone(b.sides[0].team[0].status)
        self.assertTrue(events(log, "immune", mon=b.sides[0].team[0].ref, ability="leafguard"))

    def test_marvel_scale_takes_less_with_a_status(self):
        def dealt(status):
            b = battle([mon("milotic", "marvelscale", "protect", "scald"), PROTECTS],
                       [mon("garchomp", "roughskin", "dragonclaw"), PROTECTS])
            milo = b.sides[0].team[0]
            if status:
                milo.set_status(status, 0)
            turn(b, Move(0, 0, "scald", (1, 1)), Move(0, 1, "protect", None),
                 Move(1, 0, "dragonclaw", (0, 0)), Move(1, 1, "protect", None))
            return milo.max_hp - milo.hp
        self.assertLess(dealt("par"), dealt(None))

    def test_analytic_boosts_only_when_moving_last(self):
        def dealt(slow):
            b = battle([mon("porygon-z", "analytic", "triattack"), PROTECTS],
                       [mon("snorlax" if slow else "jolteon", "thickfat" if slow else "voltabsorb", "protect", "bodyslam"), PROTECTS],
                       {"triattack": [False]})
            foe = b.sides[1].team[0]
            before = foe.hp
            turn(b, Move(0, 0, "triattack", (1, 0)), Move(0, 1, "protect", None),
                 Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
            return before - foe.hp
        # against the faster Jolteon (which moved first) it is boosted; the slower Snorlax still has to move
        b = battle([mon("porygon-z", "analytic", "triattack"), PROTECTS], [SNORLAX, PROTECTS])
        from champions.engine import arena
        b.arena["choices"], b.arena["moved"], b.arena["pending"] = {(1, 0): "bodyslam"}, [], 1
        self.assertFalse(arena.moves_last(b, b.sides[0].team[0]))
        b.arena["moved"] = [b.sides[1].team[0].ref]
        self.assertTrue(arena.moves_last(b, b.sides[0].team[0]))

    def test_magician_takes_the_targets_item(self):
        b = battle([mon("delphox", "magician", "flamethrower"), PROTECTS],
                   [mon("snorlax", "thickfat", "protect", "bodyslam", item="leftovers"), PROTECTS])
        turn(b, Move(0, 0, "flamethrower", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
        self.assertEqual(b.sides[0].team[0].item, "leftovers")
        self.assertIsNone(b.sides[1].team[0].item)

    def test_magma_armor_is_never_frozen_and_illuminate_blocks_accuracy_drops(self):
        from champions.engine.stages import change_stat
        from champions.engine.status import try_set_status
        b = battle([mon("camerupt", "magmaarmor", "protect"), mon("starmie", "illuminate", "protect")], [SNORLAX, PROTECTS])
        cam, star = b.sides[0].team[:2]
        self.assertFalse(try_set_status(b, cam, "frz", b.sides[1].team[0]))
        self.assertEqual(change_stat(b, star, "acc", -1, source=b.sides[1].team[0], cause="foe"), 0)



class Turns(unittest.TestCase):
    def test_hyper_beam_leaves_no_choice_next_turn_then_frees_it(self):
        b = battle([mon("snorlax", "thickfat", "hyperbeam", "protect"), PROTECTS], [mon("garchomp", "roughskin", "dragonclaw", "protect"), PROTECTS])
        lax = b.sides[0].team[0]
        turn(b, Move(0, 0, "hyperbeam", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "dragonclaw", (0, 1)), Move(1, 1, "protect", None))
        self.assertIn("mustrecharge", lax.volatiles)
        self.assertFalse([c for c in game.legal_choices(b, 0) if c.slot == 0])
        with self.assertRaises(ValueError):
            game.validate(b, [Move(0, 0, "protect", None)])
        turn(b, Move(0, 1, "sleeppowder", (1, 0)), Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertNotIn("mustrecharge", lax.volatiles)
        self.assertTrue([c for c in game.legal_choices(b, 0) if c.slot == 0])

    def test_hyper_beam_that_misses_needs_no_recharge(self):
        b = battle([mon("snorlax", "thickfat", "hyperbeam", "protect"), PROTECTS], [mon("garchomp", "roughskin", "dragonclaw", "protect"), PROTECTS],
                   {"accuracy": [False]})
        turn(b, Move(0, 0, "hyperbeam", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "dragonclaw", (0, 1)), Move(1, 1, "protect", None))
        self.assertNotIn("mustrecharge", b.sides[0].team[0].volatiles)

    def test_perish_song_faints_everyone_three_turns_later_unless_they_switch(self):
        b = battle([mon("gengar", "cursedbody", "perishsong", "protect"), PROTECTS, SNORLAX],
                   [mon("garchomp", "roughskin", "protect"), mon("snorlax", "thickfat", "protect")])
        log = turn(b, Move(0, 0, "perishsong", None), Move(0, 1, "protect", None),
                   Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertEqual([e.data["count"] for e in events(log, "perish")], [3, 3, 3, 3])
        from champions.engine.actions import Switch
        turn(b, Move(0, 0, "protect", None), Switch(0, 1, 2), Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        turn(b, Move(0, 0, "protect", None), Move(0, 1, "protect", None), Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertFalse(b.sides[0].team[0].fainted)
        turn(b, Move(0, 0, "protect", None), Move(0, 1, "protect", None), Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertTrue(b.sides[0].team[0].fainted)
        self.assertTrue(all(m.fainted for m in b.sides[1].team))
        self.assertFalse(b.sides[0].team[1].fainted)        # it switched out
        self.assertEqual(b.winner, 0)

    def test_imprison_takes_the_shared_move_away_from_foes(self):
        b = battle([mon("gengar", "cursedbody", "imprison", "protect"), PROTECTS], [mon("garchomp", "roughskin", "protect", "dragonclaw"), PROTECTS])
        turn(b, Move(0, 0, "imprison", None), Move(0, 1, "protect", None),
             Move(1, 0, "dragonclaw", (0, 1)), Move(1, 1, "sleeppowder", (0, 0)))
        foe_moves = {c.move for c in game.legal_choices(b, 1) if c.slot == 0 and isinstance(c, Move)}
        self.assertEqual(foe_moves, {"dragonclaw"})
        foe_moves = {c.move for c in game.legal_choices(b, 1) if c.slot == 1 and isinstance(c, Move)}
        self.assertEqual(foe_moves, {"sleeppowder"})

    def test_rage_fist_rises_with_each_hit_taken_and_keeps_it_on_switching(self):
        b = battle([mon("annihilape", "defiant", "ragefist", "protect"), PROTECTS, SNORLAX],
                   [mon("garchomp", "roughskin", "scaleshot", "protect"), PROTECTS], {"hit_count": [100]})
        ape = b.sides[0].team[0]
        turn(b, Move(0, 0, "ragefist", (1, 1)), Move(0, 1, "protect", None),
             Move(1, 0, "scaleshot", (0, 0)), Move(1, 1, "protect", None))
        self.assertEqual(ape.times_attacked, 5)
        from champions.engine import arena
        from champions.engine.effects_table import move_effects
        from champions.engine.teams import moves_data
        self.assertEqual(arena.adjust_move(b, moves_data()["ragefist"], move_effects("ragefist"), ape)["base_power"], 300)
        from champions.engine.actions import Switch
        turn(b, Switch(0, 0, 2), Move(0, 1, "protect", None), Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertEqual(ape.times_attacked, 5)              # kept on the bench


class Hits(unittest.TestCase):
    def test_dragon_darts_hits_each_foe_once_or_one_foe_twice(self):
        b = battle([mon("dragapult", "infiltrator", "dragondarts"), PROTECTS], [SNORLAX, mon("garchomp", "roughskin", "dragonclaw")])
        log = turn(b, Move(0, 0, "dragondarts", (1, 0)), Move(0, 1, "protect", None),
                   Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "dragonclaw", (0, 1)))
        hit = [e.data["mon"] for e in events(log, "hit", move="dragondarts")]
        self.assertEqual(hit, [b.sides[1].team[0].ref, b.sides[1].team[1].ref])
        b = battle([mon("dragapult", "infiltrator", "dragondarts"), PROTECTS], [SNORLAX, PROTECTS])
        log = turn(b, Move(0, 0, "dragondarts", (1, 0)), Move(0, 1, "protect", None),
                   Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
        hit = [e.data["mon"] for e in events(log, "hit", move="dragondarts")]
        self.assertEqual(hit, [b.sides[1].team[0].ref] * 2)              # the Protect sends both darts at Snorlax

    def test_beat_up_hits_once_per_healthy_party_member(self):
        b = battle([mon("kingambit", "defiant", "beatup"), PROTECTS, SNORLAX, mon("garchomp", "roughskin", "protect", status="par")],
                   [mon("snorlax", "thickfat", "bodyslam"), PROTECTS])
        log = turn(b, Move(0, 0, "beatup", (1, 0)), Move(0, 1, "protect", None),
                   Move(1, 0, "bodyslam", (0, 1)), Move(1, 1, "protect", None))
        self.assertEqual(len(events(log, "hit", move="beatup")), 3)       # not the paralysed Garchomp

    def test_phantom_force_vanishes_then_hits_through_protect(self):
        b = battle([mon("dragapult", "infiltrator", "phantomforce", "protect"), PROTECTS],
                   [mon("garchomp", "roughskin", "dragonclaw", "protect"), PROTECTS])
        pult, chomp = b.sides[0].team[0], b.sides[1].team[0]
        log = turn(b, Move(0, 0, "phantomforce", (1, 0)), Move(0, 1, "protect", None),
                   Move(1, 0, "dragonclaw", (0, 0)), Move(1, 1, "protect", None))
        self.assertTrue(events(log, "missed", reason="vanished"))
        self.assertEqual(pult.hp, pult.max_hp)
        before = chomp.hp
        turn(b, Move(0, 0, "phantomforce", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertLess(chomp.hp, before)

    def test_skill_swap_trades_abilities_and_starts_them(self):
        b = battle([mon("hatterene", "magicbounce", "skillswap"), PROTECTS], [mon("incineroar", "intimidate", "flareblitz"), PROTECTS])
        hat, inc = b.sides[0].team[0], b.sides[1].team[0]
        turn(b, Move(0, 0, "skillswap", (1, 0)), Move(0, 1, "protect", None),
             Move(1, 0, "flareblitz", (0, 1)), Move(1, 1, "protect", None))
        self.assertEqual((hat.ability, inc.ability), ("intimidate", "magicbounce"))
        self.assertEqual(inc.stages["atk"], -1)             # Hatterene's new Intimidate starts at once


class EmergencyExit(unittest.TestCase):
    def test_it_leaves_when_a_hit_takes_it_to_half(self):
        b = battle([mon("golisopod", "emergencyexit", "protect"), PROTECTS, SNORLAX],
                   [mon("garchomp", "roughskin", "dragonclaw", "uturn"), PROTECTS, mon("gengar", "cursedbody", "protect")])
        gol = b.sides[0].team[0]
        gol.hp = gol.max_hp // 2 + 5
        log = turn(b, Move(0, 1, "protect", None), Move(1, 0, "uturn", (0, 0)), Move(1, 1, "protect", None))
        self.assertTrue(events(log, "ability", ability="emergencyexit"))
        self.assertEqual(b.sides[0].active[0], 2)                 # Snorlax came in
        self.assertEqual(b.sides[1].active[0], 0)                 # and the U-turn's switch was called off

    def test_it_leaves_after_end_of_turn_damage(self):
        b = battle([mon("golisopod", "emergencyexit", "protect", status="brn"), PROTECTS, SNORLAX], [SNORLAX, PROTECTS])
        gol = b.sides[0].team[0]
        gol.hp = gol.max_hp // 2 + 2
        turn(b, Move(0, 0, "protect", None), Move(0, 1, "protect", None), Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        self.assertEqual(b.sides[0].active[0], 2)


class Moody(unittest.TestCase):
    def test_moody_raises_one_stat_by_two_and_lowers_another(self):
        b = battle([mon("glalie", "moody", "protect"), PROTECTS], [SNORLAX, PROTECTS], {"moody": [4, 0]})
        turn(b, Move(0, 0, "protect", None), Move(0, 1, "protect", None), Move(1, 0, "protect", None), Move(1, 1, "protect", None))
        g = b.sides[0].team[0]
        self.assertEqual((g.stages["spe"], g.stages["atk"]), (2, -1))


if __name__ == "__main__":
    unittest.main()
