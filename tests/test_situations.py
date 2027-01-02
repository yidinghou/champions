"""Spec 053, step 1: power by the situation, fixed damage, hitting back, stages, crits and raw stats.
Rust is held to the same by rust/compare.py."""
import unittest

from champions.engine import arena, decisions, game, volatiles
from champions.engine.actions import Move, Switch
from champions.engine.replay import restore, snapshot

from tests.test_signature_moves import BULK, fight, foe, kinds, me, mon, reasons, use

WALL = mon("snorlax", "noability", "protect", "recover", "dragonclaw", "powergem", "round")


def dealt(b, n=0, **match):
    """What the nth attack to do damage did, causes apart."""
    return [d["amount"] for d in kinds(b, "damage", **match) if "cause" not in d][n]


def power(b, move, i=0):
    """The base power `move` has now against foe i, its doubling included."""
    used = arena.against(decisions.move_used(b, me(b), move), me(b), foe(b, i))
    return used["base_power"] * used.get("bp_mod", 4096) // 4096


class PowerByTheSituation(unittest.TestCase):
    def one(self, move, **more):
        return fight([mon("umbreon", "noability", move, **more), BULK], [WALL, WALL, WALL])

    def test_status(self):
        for move, base, statuses in (("hex", 65, ("brn", "psn", "slp")), ("infernalparade", 65, ("brn",)),
                                     ("venoshock", 65, ("psn", "tox")), ("barbbarrage", 60, ("psn", "tox"))):
            with self.subTest(move):
                b = self.one(move)
                self.assertEqual(power(b, move), base)
                for status in statuses:
                    foe(b).status = status
                    self.assertEqual(power(b, move), 2 * base)
        b = self.one("venoshock")
        foe(b).status = "brn"
        self.assertEqual(power(b, "venoshock"), 65)

    def test_low_hp(self):
        for hp, bp in ((1, 200), (7, 200), (8, 150), (19, 150), (20, 100), (39, 100), (40, 80), (67, 80), (68, 40), (131, 40), (132, 20), (192, 20)):
            b = self.one("flail")
            me(b).max_hp, me(b).hp = 192, hp
            with self.subTest(hp):
                self.assertEqual((power(b, "flail"), power(b, "reversal")), (bp, bp))

    def test_speed(self):
        b = self.one("electroball")
        for mine, theirs, ball, gyro in ((100, 101, 40, 26), (100, 100, 60, 26), (200, 100, 80, 13), (300, 100, 120, 9), (400, 100, 150, 7), (20, 200, 40, 150)):
            me(b).stats["spe"], foe(b).stats["spe"] = mine, theirs
            with self.subTest((mine, theirs)):
                self.assertEqual((power(b, "electroball"), power(b, "gyroball")), (ball, gyro))

    def test_assurance_and_avalanche_read_this_turn(self):
        b = fight([mon("umbreon", "noability", "assurance"), mon("garchomp", "noability", "dragonclaw")], [WALL, WALL])
        use(b, "assurance", (1, 0), Move(0, 1, "dragonclaw", (1, 0)))
        self.assertEqual(kinds(b, "move")[0]["mon"], "p1:garchomp")
        plain = dealt(use(self.one("assurance"), "assurance"), mon="p2:snorlax")
        self.assertAlmostEqual(dealt(b, 1, mon="p2:snorlax"), 2 * plain, delta=3)
        b = fight([mon("umbreon", "noability", "avalanche"), BULK], [WALL, WALL])
        game.play_turn(b, [Move(0, 0, "avalanche", (1, 0)), Move(1, 0, "dragonclaw", (0, 0))])
        struck = dealt(b, mon="p2:snorlax")
        other = use(fight([mon("umbreon", "noability", "avalanche"), BULK], [WALL, WALL]), "avalanche", (1, 0), Move(1, 1, "dragonclaw", (0, 0)))
        self.assertAlmostEqual(struck, 2 * dealt(other, mon="p2:snorlax"), delta=2)
        use(b, "avalanche")
        self.assertEqual(dealt(b, 1, mon="p2:snorlax"), dealt(other, mon="p2:snorlax"))       # a new turn

    def test_payback_after_its_target_has_moved(self):
        target = mon("milotic", "noability", "protect", "recover")
        slow = fight([mon("torkoal", "noability", "payback"), BULK], [target, BULK])
        use(slow, "payback", (1, 0), Move(1, 0, "recover", None))
        fresh = fight([mon("torkoal", "noability", "payback"), BULK], [BULK, BULK, target])
        use(fresh, "payback", (1, 0), Switch(1, 0, 2))                  # just come in: not twice
        arena_ = fight([mon("torkoal", "noability", "payback"), BULK], [target, BULK])
        game.play_turn(arena_, [Move(1, 0, "protect")])
        use(arena_, "payback", (1, 0), Move(1, 0, "recover", None))
        self.assertAlmostEqual(dealt(arena_), 2 * dealt(fresh), delta=2)
        quick = fight([mon("gengar", "noability", "payback"), BULK], [WALL, WALL])
        game.play_turn(quick, [])
        use(quick, "payback", (1, 0), Move(1, 0, "protect", None))      # protected
        self.assertEqual(kinds(quick, "damage"), [])

    def test_lash_out_after_a_drop_this_turn(self):
        b = self.one("lashout")
        me(b).boost("atk", -1)
        self.assertEqual(power(b, "lashout"), 150)
        game.play_turn(b, [])
        self.assertEqual(power(b, "lashout"), 75)
        me(b).boost("atk", 1, cause="haze")
        self.assertEqual(power(b, "lashout"), 75)

    def test_fickle_beam(self):
        plain = use(fight([mon("hydrapple", "noability", "ficklebeam"), BULK], rolls={"allout": [False]}), "ficklebeam")
        full = use(fight([mon("hydrapple", "noability", "ficklebeam"), BULK], rolls={"allout": [True]}), "ficklebeam")
        self.assertAlmostEqual(dealt(full), 2 * dealt(plain), delta=2)
        self.assertEqual((len(kinds(plain, "allout")), len(kinds(full, "allout"))), (0, 1))

    def test_round_is_sung_together(self):
        b = fight([mon("umbreon", "noability", "round"), mon("torkoal", "noability", "round")], [WALL, WALL])
        game.play_turn(b, [Move(0, 0, "round", (1, 0)), Move(0, 1, "round", (1, 1)), Move(1, 0, "powergem", (0, 0))])
        self.assertEqual([d["mon"] for d in kinds(b, "move")], ["p1:umbreon", "p1:torkoal", "p2:snorlax"])
        alone = use(fight([mon("torkoal", "noability", "round"), BULK], [WALL, WALL]), "round", (1, 1))
        self.assertAlmostEqual(dealt(b, 1, mon="p2:snorlax"), 2 * dealt(alone), delta=2)

    def test_last_resort_waits_for_its_other_moves(self):
        b = fight([mon("umbreon", "noability", "lastresort", "protect", "powergem"), BULK])
        offered = lambda: {c.move for c in game.legal_choices(b, 0) if isinstance(c, Move) and c.slot == 0}
        self.assertNotIn("lastresort", offered())
        self.assertEqual(reasons(use(b, "lastresort")), ["other_moves_first"])
        use(b, "protect", None)
        use(b, "powergem")
        self.assertIn("lastresort", offered())
        use(b, "lastresort")
        self.assertEqual(len(kinds(b, "hit", move="lastresort")), 1)

    def test_belch_needs_a_berry_eaten_this_game(self):
        b = fight([mon("toxtricity-low-key", "noability", "belch", item="sitrusberry"), BULK, BULK])
        self.assertEqual(reasons(use(b, "belch")), ["no_berry_eaten"])
        me(b).hp = 10
        game.play_turn(b, [])
        self.assertIsNone(me(b).item)
        game.play_turn(b, [Switch(0, 0, 2)])
        game.play_turn(b, [Switch(0, 0, 0)])
        use(b, "belch")
        self.assertEqual(len(kinds(b, "hit", move="belch")), 1)


class FixedDamage(unittest.TestCase):
    def test_level(self):
        for move, immune in (("nightshade", "snorlax"), ("seismictoss", "gengar")):
            b = use(fight([mon("annihilape", "noability", move), BULK], [mon("milotic", "noability"), BULK]), move)
            self.assertEqual(dealt(b), 50)
            self.assertEqual(kinds(b, "rng", label="damage_roll") + kinds(b, "rng", label="crit"), [])
            b = use(fight([mon("annihilape", "noability", move), BULK], [mon(immune), BULK]), move)
            self.assertEqual(kinds(b, "damage"), [])

    def test_endeavor(self):
        b = fight([mon("rhyperior", "noability", "endeavor"), BULK])
        me(b).hp = 20
        use(b, "endeavor")
        self.assertEqual(foe(b).hp, 20)
        self.assertEqual(len(kinds(use(b, "endeavor"), "damage")), 1)           # as healthy as its target: nothing

    def test_pain_split(self):
        b = fight([mon("gengar", "noability", "painsplit"), BULK])
        me(b).hp, foe(b).hp = 11, 200
        use(b, "painsplit")
        self.assertEqual((me(b).hp, foe(b).hp), (105, 105))
        b = fight([mon("gengar", "noability", "painsplit"), BULK])
        me(b).hp = 130
        use(b, "painsplit")
        self.assertEqual(me(b).hp, min(me(b).max_hp, (130 + foe(b).max_hp) // 2))


class HittingBack(unittest.TestCase):
    def answer(self, move, with_, by=0, **more):
        b = fight([mon("snorlax", "noability", move), BULK], [mon("gyarados", "noability", "dragonclaw", "powergem"), mon("gyarados", "noability", "dragonclaw", "powergem")])
        game.play_turn(b, [Move(0, 0, move, None), Move(1, by, with_, (0, 0))])
        return b

    def test_twice_or_one_and_a_half_times_to_whoever_hit(self):
        for move, with_, n, d in (("counter", "dragonclaw", 2, 1), ("mirrorcoat", "powergem", 2, 1), ("metalburst", "powergem", 3, 2), ("comeuppance", "dragonclaw", 3, 2)):
            for by in (0, 1):
                with self.subTest((move, by)):
                    b = self.answer(move, with_, by)
                    took = me(b).max_hp - me(b).hp
                    self.assertEqual(foe(b, by).max_hp - foe(b, by).hp, min(foe(b, by).max_hp, took * n // d))

    def test_the_wrong_kind_or_no_hit(self):
        self.assertEqual(reasons(self.answer("counter", "powergem")), ["not_hit_this_turn"])
        self.assertEqual(reasons(self.answer("mirrorcoat", "dragonclaw")), ["not_hit_this_turn"])
        b = self.answer("counter", "dragonclaw")
        use(b, "counter", None)
        self.assertEqual(reasons(b), ["not_hit_this_turn"])             # last turn's hit doesn't count

    def test_an_allys_hit_is_not_answered(self):
        b = fight([mon("snorlax", "noability", "counter"), mon("gyarados", "noability", "dragonclaw")])
        use(b, "counter", None, Move(0, 1, "dragonclaw", (0, 0)))
        self.assertEqual(reasons(b), ["not_hit_this_turn"])


class StagesAndCrits(unittest.TestCase):
    def test_curse(self):
        b = use(fight([mon("snorlax", "noability", "curse"), BULK]), "curse", None)
        self.assertEqual([me(b).stages[s] for s in ("atk", "def", "spe")], [1, 1, -1])
        b = use(fight([mon("gengar", "noability", "curse"), BULK], [BULK, BULK, BULK]), "curse")
        self.assertEqual(me(b).hp, me(b).max_hp - me(b).max_hp // 2)
        self.assertEqual(foe(b).hp, foe(b).max_hp - foe(b).max_hp // 4)
        self.assertEqual(reasons(use(b, "curse")), ["already_curse"])
        game.play_turn(b, [Switch(1, 0, 2)])
        self.assertNotIn("curse", foe(b).volatiles)

    def test_clear_smog_and_topsy_turvy(self):
        b = fight([mon("malamar", "noability", "topsyturvy", "clearsmog"), BULK])
        foe(b).boost("atk", 2)
        foe(b).boost("spe", -1)
        use(b, "topsyturvy")
        self.assertEqual((foe(b).stages["atk"], foe(b).stages["spe"]), (-2, 1))
        use(b, "clearsmog")
        self.assertEqual(set(foe(b).stages.values()), {0})
        self.assertEqual(reasons(use(b, "topsyturvy")), ["no_stages"])

    def test_swaps(self):
        b = fight([mon("medicham", "noability", "powerswap", "guardswap"), BULK])
        for who, n in ((me(b), -2), (foe(b), 3)):
            for stat in ("atk", "def"):
                who.boost(stat, n)
        use(b, "powerswap")
        self.assertEqual([(m.stages["atk"], m.stages["def"]) for m in (me(b), foe(b))], [(3, -2), (-2, 3)])
        use(b, "guardswap")
        self.assertEqual([m.stages["def"] for m in (me(b), foe(b))], [3, -2])

    def test_crit_stages(self):
        b = use(fight([mon("umbreon", "noability", "focusenergy"), BULK]), "focusenergy", None)
        self.assertEqual(me(b).volatiles["focusenergy"], 2)
        self.assertEqual(reasons(use(b, "focusenergy", None)), ["already_focusenergy"])
        b = use(fight([mon("milotic", "noability", "dragoncheer"), BULK]), "dragoncheer", None)
        self.assertEqual(me(b, 1).volatiles["dragoncheer"], 1)
        b = use(fight([mon("milotic", "noability", "dragoncheer"), mon("garchomp")]), "dragoncheer", None)
        self.assertEqual(me(b, 1).volatiles["dragoncheer"], 2)

    def test_psych_up_takes_the_crit_stages_too(self):
        b = fight([mon("clefable", "noability", "psychup"), BULK])
        foe(b).add_volatile("focusenergy", 2)
        use(b, "psychup")
        self.assertEqual(me(b).volatiles["focusenergy"], 2)

    def test_growth(self):
        for weather, n in ((None, 1), ("sun", 2)):
            b = fight([mon("venusaur", "noability", "growth"), BULK])
            if weather:
                arena.set_weather(b, weather, me(b))
            use(b, "growth", None)
            self.assertEqual((me(b).stages["atk"], me(b).stages["spa"]), (n, n))

    def test_acupressure_raises_an_open_stat_of_either(self):
        for at in (None, (0, 1)):
            b = use(fight([mon("medicham", "noability", "acupressure"), BULK]), "acupressure", at)
            self.assertEqual(sum(me(b, at[1] if at else 0).stages.values()), 2)
        aims = {c.target for c in game.legal_choices(b, 0) if isinstance(c, Move) and c.move == "acupressure"}
        self.assertEqual(aims, {(0, 0), (0, 1)})

    def test_fell_stinger_on_a_knock_out(self):
        for hp, n in ((1, 3), (None, 0)):
            b = fight([mon("inteleon", "noability", "fellstinger"), BULK])
            foe(b).hp = hp or foe(b).hp
            use(b, "fellstinger")
            self.assertEqual(me(b).stages["atk"], n)

    def test_only_on_one_raised_this_turn(self):
        for move, sign in (("alluringvoice", lambda m: "confusion" in m.volatiles), ("burningjealousy", lambda m: m.status == "brn")):
            b = use(fight([mon("umbreon", "noability", move), BULK]), move)
            self.assertFalse(sign(foe(b)), move)
            foe(b).boost("atk", 1)
            use(b, move)
            self.assertTrue(sign(foe(b)), move)

    def test_no_retreat_once_and_it_stays(self):
        b = use(fight([mon("falinks", "noability", "noretreat"), BULK, BULK]), "noretreat", None)
        self.assertEqual([me(b).stages[s] for s in ("atk", "def", "spa", "spd", "spe")], [1] * 5)
        self.assertTrue(volatiles.is_trapped(me(b), b))
        self.assertEqual(reasons(use(b, "noretreat", None)), ["already_noretreat"])

    def test_octolock_and_syrup_bomb_wear_down_while_their_user_stays(self):
        b = use(fight([mon("grapploct", "noability", "octolock"), BULK, BULK]), "octolock")
        self.assertEqual((foe(b).stages["def"], foe(b).stages["spd"]), (-1, -1))
        self.assertTrue(volatiles.is_trapped(foe(b), b))
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertEqual(foe(b).stages["def"], -1)
        self.assertNotIn("octolock", foe(b).volatiles)
        b = use(fight([mon("grapploct", "noability", "octolock"), BULK], [mon("gengar"), BULK]), "octolock")
        self.assertNotIn("octolock", foe(b).volatiles)
        b = use(fight([mon("hydrapple", "noability", "syrupbomb"), BULK]), "syrupbomb")
        for _ in range(4):
            game.play_turn(b, [])
        self.assertEqual(foe(b).stages["spe"], -3)

    def test_minimize(self):
        b = use(fight([mon("starmie", "noability", "minimize"), BULK], rolls={"accuracy:bodyslam": [False]}), "minimize", None)
        self.assertEqual(me(b).stages["eva"], 2)
        me(b).max_hp = me(b).hp = 500
        game.play_turn(b, [Move(1, 0, "bodyslam", (0, 0))])
        self.assertEqual(kinds(b, "missed"), [])
        flat = dealt(b)
        b = fight([mon("starmie"), BULK])
        me(b).max_hp = me(b).hp = 500
        game.play_turn(b, [Move(1, 0, "bodyslam", (0, 0))])
        self.assertAlmostEqual(flat, 2 * dealt(b), delta=1)

    def test_magnetic_flux(self):
        b = use(fight([mon("ampharos", "plus", "magneticflux"), mon("manectric", "minus")]), "magneticflux", None)
        self.assertEqual([m.stages["def"] + m.stages["spd"] for m in (me(b), me(b, 1))], [2, 2])
        b = use(fight([mon("ampharos", "noability", "magneticflux"), BULK]), "magneticflux", None)
        self.assertEqual(reasons(b), ["nobody_to_charge"])


class RawStats(unittest.TestCase):
    def test_splits_and_power_trick_last_until_it_leaves(self):
        b = fight([mon("aegislash-shield", "noability", "powersplit", "guardsplit", "powertrick"), BULK, BULK])
        own, theirs = dict(me(b).stats), dict(foe(b).stats)
        use(b, "powersplit")
        for stat in ("atk", "spa"):
            self.assertEqual({me(b).stats[stat], foe(b).stats[stat]}, {(own[stat] + theirs[stat]) // 2})
        use(b, "guardsplit")
        before = dict(me(b).stats)
        self.assertEqual(before["def"], (own["def"] + theirs["def"]) // 2)
        use(b, "powertrick", None)
        self.assertEqual((me(b).stats["atk"], me(b).stats["def"]), (before["def"], before["atk"]))
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertEqual(me(b).stats, own)

    def test_a_saved_position_keeps_them(self):
        b = use(fight([mon("medicham", "noability", "powertrick"), BULK]), "powertrick", None)
        again = restore(snapshot(b))
        self.assertEqual((me(again).stats, me(again).volatiles), (me(b).stats, me(b).volatiles))


class Abilities(unittest.TestCase):
    def test_cloud_nine(self):
        b = fight([mon("altaria", "cloudnine"), BULK, BULK], [mon("tyranitar", "sandstream"), BULK])
        self.assertIsNone(arena.weather(b))
        left = b.arena["weather_turns"] if "weather_turns" in b.arena else None
        game.play_turn(b, [])
        self.assertEqual([d for d in kinds(b, "damage") if d.get("cause") == "sand"], [])
        game.play_turn(b, [Switch(0, 0, 2)])
        self.assertEqual(arena.weather(b), "sand")
        if left is not None:
            self.assertEqual(b.arena["weather_turns"], left - 2)

    def test_soundproof(self):
        for ability, n in (("noability", 1), ("moldbreaker", 1)):
            b = use(fight([mon("sylveon", ability, "hypervoice"), BULK], [mon("kommo-o", "soundproof"), BULK]), "hypervoice", None)
            self.assertEqual(len(kinds(b, "hit", mon="p2:kommo-o")), 0 if ability == "noability" else 1)
        b = use(fight([mon("sylveon", "noability", "perishsong"), BULK], [mon("kommo-o", "soundproof"), BULK]), "perishsong", None)
        self.assertNotIn("perishsong", foe(b).volatiles)
        b = use(fight([mon("kommo-o", "soundproof", "hypervoice"), BULK]), "hypervoice", None)
        self.assertEqual(len(kinds(b, "hit")), 2)

    def test_plus_and_minus_beside_each_other(self):
        got = {}
        for partner in ("minus", "plus", "noability"):
            b = use(fight([mon("ampharos", "plus", "powergem"), mon("manectric", partner)], [WALL, WALL]), "powergem", None)
            got[partner] = dealt(b)
        self.assertEqual(got["plus"], got["minus"])
        self.assertAlmostEqual(got["plus"], got["noability"] * 3 / 2, delta=2)


class TheCase(unittest.TestCase):
    def test_it_plays_as_its_lines_say(self):
        from champions.explore import play
        pl = play.make_play(case="play-situations")
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 200
        nodes = pl.post("/api/play/start", {"bring": [0, 1, 2, 3]})["game"]["nodes"]
        for turn, text in ((1, "Gengar (P1) takes 68 damage (69/137)"), (1, "Kommo O (P2)'s Soundproof keeps Hyper Voice off it"),
                           (1, "Kommo O (P2) takes 45 damage (137/182)"), (2, "Gengar (P1) recovers 68 (137/137)"),
                           (3, "Snorlax (P1) takes 16 damage (251/267)"), (4, "Snorlax (P1) takes 73 damage (178/267)"),
                           (4, "Tyranitar (P2) takes 146 damage (16/207)")):
            with self.subTest(text):
                self.assertIn(text, nodes[turn]["log"])
        self.assertNotIn("Gengar (P1) takes 8 damage (61/137)", nodes[1]["log"])

    def test_counters_badge_says_no_more_than_whether_it_can_hit(self):
        from champions.explore.play import _effects
        b = fight([mon("snorlax", "noability", "counter", "bodyslam"), BULK], [mon("tyranitar"), mon("gengar")])
        shown = _effects(b, 0, 0)
        self.assertEqual([e["x"] for e in shown["counter"]], [1, 0])
        self.assertEqual([e["x"] for e in shown["bodyslam"]], [0.5, 0])


if __name__ == "__main__":
    unittest.main()
