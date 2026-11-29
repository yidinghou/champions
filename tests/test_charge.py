"""Charge moves: the charge turn, the weather skip, the forced release, losing the charge, and where it lands.
Dice: every chance succeeds, every roll is 100 and nothing crits."""
import unittest

from champions.calc.field import field_bp_mod
from champions.engine import arena, decisions, game, pretty
from champions.engine.actions import Move, Switch
from champions.engine.effects_table import is_supported_move, move_effects
from champions.engine.rng import LabeledRng
from champions.engine.teams import moves_data
from champions.live import scout


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


def archaludon(ability="stalwart", *moves, **extra):
    return mon("archaludon", ability, *(moves or ("electroshot", "dracometeor", "protect")), **extra)


def snorlax(**extra):
    return mon("snorlax", "thickfat", "bodyslam", "protect", "roar", **extra)


def garchomp():
    return mon("garchomp", "sandveil", "ironhead", "protect")


def start(p1, p2, format="singles"):
    return game.start([p1, p2], seed=1, format=format, rng=LabeledRng())


def shoot(side=0, slot=0, move="electroshot", target=(1, 0), **kw):
    return Move(side, slot, move, target, **kw)


def wait(side=1, slot=0, move="protect"):
    return Move(side, slot, move)


def charged(*foes, **extra):
    """A battle one charge turn in: Archaludon has used Electro Shot at slot (1, 0)."""
    b = start([archaludon(**extra), snorlax()], [snorlax(), *foes])
    game.play_turn(b, [shoot(), wait()])
    return b


def since(b, n):
    return [e for e in b.log[n:] if e.kind != "rng"]


def own(b):
    return b.sides[0].team[0]


class ChargeTurn(unittest.TestCase):
    def test_no_damage_a_boost_and_the_charge_is_held(self):
        b = start([archaludon()], [snorlax()])
        n = len(b.log)
        game.play_turn(b, [shoot(), Move(1, 0, "bodyslam", (0, 0))])
        self.assertEqual(b.sides[1].team[0].hp, b.sides[1].team[0].max_hp)
        self.assertEqual(own(b).stages["spa"], 1)
        self.assertEqual(own(b).volatiles["charging"], {"move": "electroshot", "target": [1, 0]})
        self.assertEqual(own(b).pp["electroshot"], moves_data()["electroshot"]["pp"] - 1)
        mine = [e.kind for e in since(b, n) if e.data.get("mon") == own(b).ref and e.kind != "damage"]
        self.assertEqual(mine[:4], ["move", "prepare", "boost", "volatile"])

    def test_the_log_shows_the_games_line_and_hides_the_volatile(self):
        b = start([archaludon()], [snorlax()])
        n = len(b.log)
        game.play_turn(b, [shoot(), wait()])
        pretty.set_color(False)
        lines = [line.strip() for line in pretty.render_turn(since(b, n))]
        self.assertIn("Archaludon (P1) absorbed electricity!", lines)
        self.assertFalse([line for line in lines if "charging" in line.lower()])

    def test_each_moves_line(self):
        from champions.engine.charge import prepare_text
        self.assertEqual([prepare_text(m) for m in ("meteorbeam", "solarbeam", "solarblade", "skyattack")],
                         ["is overflowing with space power!", "absorbed light!", "absorbed light!",
                          "became cloaked in a harsh light!"])
        self.assertEqual(prepare_text("tackle"), "is charging Tackle")

    def test_meteor_beam_boosts_and_solar_beam_only_charges(self):
        for move, boost in (("meteorbeam", 1), ("solarbeam", 0)):
            with self.subTest(move):
                b = start([archaludon("stalwart", move, "protect")], [snorlax()])
                game.play_turn(b, [shoot(move=move), wait()])
                self.assertEqual((own(b).stages["spa"], own(b).volatiles["charging"]["move"]), (boost, move))

    def test_protect_cannot_stop_the_charge(self):
        b = start([archaludon()], [snorlax()])
        game.play_turn(b, [shoot(), wait()])
        self.assertEqual(b.events("protected"), [])
        self.assertIn("charging", own(b).volatiles)

    def test_a_user_that_cannot_move_starts_nothing(self):
        b = start([archaludon(status="par")], [snorlax()])
        game.play_turn(b, [shoot(), wait()])
        self.assertEqual((own(b).pp["electroshot"], own(b).stages["spa"]), (moves_data()["electroshot"]["pp"], 0))
        self.assertNotIn("charging", own(b).volatiles)
        self.assertEqual(b.events("prepare"), [])


class WeatherSkip(unittest.TestCase):
    def shot_in_rain(self, ability):
        b = start([archaludon(ability)], [snorlax()])
        arena.set_weather(b, "rain")
        game.play_turn(b, [shoot(), Move(1, 0, "bodyslam", (0, 0))])
        return b

    def test_electro_shot_in_rain_boosts_then_hits_at_once(self):
        b = self.shot_in_rain("stalwart")
        self.assertEqual((own(b).stages["spa"], len(b.events("hit", move="electroshot"))), (1, 1))
        self.assertNotIn("charging", own(b).volatiles)
        self.assertGreater(len(game.legal_choices(b, 0)), 1)

    def test_the_boost_comes_before_the_hit(self):
        hurt = [self.shot_in_rain(a).sides[1].team[0] for a in ("stalwart", "contrary")]
        self.assertGreater(hurt[0].max_hp - hurt[0].hp, hurt[1].max_hp - hurt[1].hp)

    def test_solar_beam_hits_in_sun_and_charges_in_rain(self):
        for weather, hits in (("sun", 1), ("rain", 0)):
            with self.subTest(weather):
                b = start([archaludon("stalwart", "solarbeam", "protect")], [snorlax()])
                arena.set_weather(b, weather)
                game.play_turn(b, [shoot(move="solarbeam"), Move(1, 0, "bodyslam", (0, 0))])
                self.assertEqual(len(b.events("hit", move="solarbeam")), hits)
                self.assertEqual("charging" in own(b).volatiles, not hits)

    def test_a_mega_sol_user_never_waits(self):
        b = start([archaludon("megasol", "solarblade", "protect")], [snorlax()])
        game.play_turn(b, [shoot(move="solarblade"), Move(1, 0, "bodyslam", (0, 0))])
        self.assertEqual(len(b.events("hit", move="solarblade")), 1)

    def test_mega_charizard_ys_sun_is_up_in_time(self):
        b = start([mon("charizard", "blaze", "solarbeam", "protect", item="charizarditey")], [snorlax()])
        game.play_turn(b, [shoot(move="solarbeam", mega=True), Move(1, 0, "bodyslam", (0, 0))])
        self.assertEqual((arena.weather(b), len(b.events("hit", move="solarbeam"))), ("sun", 1))

    def test_solar_beams_power_by_weather(self):
        b = start([archaludon("stalwart", "solarbeam", "protect")], [snorlax()])
        got = []
        for weather in (None, "sun", "rain", "sand", "snow"):
            move = arena.adjust_move(b, moves_data()["solarbeam"], move_effects("solarbeam"), own(b))
            got.append(field_bp_mod(weather, None, move, own(b), b.sides[1].team[0]))
        self.assertEqual(got, [4096, 4096, 2048, 2048, 2048])


class Release(unittest.TestCase):
    def test_the_release_is_the_only_choice(self):
        b = charged()
        self.assertEqual(game.legal_choices(b, 0), [shoot()])
        self.assertEqual(decisions.locked_move(own(b)), ("electroshot", (1, 0)))

    def test_anything_else_is_refused(self):
        b = charged()
        for choice in (Switch(0, 0, 1), shoot(move="dracometeor"), Move(0, 0, "protect"),
                       shoot(target=(0, 0)), shoot(mega=True), shoot(pivot_to=1)):
            with self.subTest(choice), self.assertRaisesRegex(ValueError, "charging"):
                game.play_turn(b, [choice, wait()])
        self.assertEqual(b.turn, 1)

    def test_the_release_hits_once_costs_no_pp_and_frees_the_choices(self):
        b = charged()
        n = len(b.log)
        game.play_turn(b, [shoot(), Move(1, 0, "bodyslam", (0, 0))])
        self.assertEqual(len([e for e in since(b, n) if e.kind == "hit" and e.data["move"] == "electroshot"]), 1)
        self.assertEqual((own(b).pp["electroshot"], own(b).stages["spa"]), (moves_data()["electroshot"]["pp"] - 1, 1))
        self.assertNotIn("charging", own(b).volatiles)
        self.assertGreater(len(game.legal_choices(b, 0)), 1)

    def test_protect_blocks_the_release_and_uses_up_the_charge(self):
        b = charged()
        game.play_turn(b, [shoot(), wait()])
        self.assertEqual(len(b.events("protected")), 1)
        self.assertNotIn("charging", own(b).volatiles)
        self.assertEqual(own(b).pp["electroshot"], moves_data()["electroshot"]["pp"] - 1)

    def lost(self, b, choices, reason):
        n = len(b.log)
        game.play_turn(b, choices)
        fails = [e.data["reason"] for e in since(b, n) if e.kind == "fail" and e.data["mon"] == own(b).ref]
        self.assertEqual(fails, [reason])
        self.assertNotIn("charging", own(b).volatiles)
        self.assertEqual((own(b).pp["electroshot"], own(b).stages["spa"]), (moves_data()["electroshot"]["pp"] - 1, 1))

    def test_sleep_loses_the_charge(self):
        b = charged()
        own(b).status, own(b).status_turns = "slp", 3
        self.lost(b, [shoot(), Move(1, 0, "bodyslam", (0, 0))], "asleep")

    def test_a_flinch_loses_the_charge(self):
        b = start([archaludon(), snorlax()], [garchomp()])
        game.play_turn(b, [shoot(), wait()])
        self.lost(b, [shoot(), Move(1, 0, "ironhead", (0, 0))], "flinch")

    def test_a_choice_scarf_locks_on_the_charge_turn(self):
        b = charged(item="choicescarf")
        self.assertEqual(own(b).volatiles["choicelock"], "electroshot")


class Leaving(unittest.TestCase):
    def test_roar_forces_the_charger_out_and_the_choices_reopen(self):
        b = start([archaludon(), snorlax()], [snorlax()])
        game.play_turn(b, [shoot(), Move(1, 0, "roar", (0, 0))])
        self.assertNotIn("charging", own(b).volatiles)
        self.assertEqual(b.sides[0].active, [1])
        self.assertGreater(len(game.legal_choices(b, 0)), 1)

    def test_fainting_clears_it(self):
        b = charged()
        own(b).take(own(b).hp)
        self.assertNotIn("charging", own(b).volatiles)


class Targeting(unittest.TestCase):
    def doubles(self, *bench):
        b = start([archaludon(), snorlax()], [snorlax(), mon("clefable", "noability", "protect"), *bench], "doubles")
        game.play_turn(b, [shoot(), Move(0, 1, "protect"), wait(), wait(1, 1)])
        return b

    def hit_by_release(self, b, choices):
        n = len(b.log)
        game.play_turn(b, choices)
        return [e.data["mon"] for e in since(b, n) if e.kind == "hit" and e.data["move"] == "electroshot"]

    def test_the_release_goes_at_the_slot(self):
        b = self.doubles(mon("incineroar", "blaze", "protect"))
        self.assertEqual(self.hit_by_release(b, [shoot(), Switch(1, 0, 2)]), ["p2:incineroar"])

    def test_an_emptied_slot_retargets_to_the_other_foe(self):
        b = self.doubles()
        b.sides[1].team[0].hp = 0
        b.sides[1].active[0] = None
        self.assertEqual(self.hit_by_release(b, [shoot()]), ["p2:clefable"])

    def test_charging_without_mega_evolving_rules_it_out_for_the_release(self):
        b = start([mon("charizard", "blaze", "solarbeam", "protect", item="charizarditey")], [snorlax()])
        self.assertTrue(any(c.mega for c in game.legal_choices(b, 0)))
        game.play_turn(b, [shoot(move="solarbeam"), wait()])
        self.assertEqual(game.legal_choices(b, 0), [shoot(move="solarbeam")])
        with self.assertRaisesRegex(ValueError, "charging"):
            game.play_turn(b, [shoot(move="solarbeam", mega=True), wait()])


class SkyAttackAndEncore(unittest.TestCase):
    def test_sky_attack_flinches_on_the_hit_only_with_a_raised_crit_chance(self):
        b = start([mon("aerodactyl", "unnerve", "skyattack")], [snorlax()])
        asked = []
        real = b.rng.chance

        def chance(pct, label="chance"):
            if label == "crit":
                asked.append(pct)
            return real(pct, label)
        b.rng.chance = chance
        slam = Move(1, 0, "bodyslam", (0, 0))
        game.play_turn(b, [shoot(move="skyattack"), slam])
        self.assertEqual(len(b.events("move", mon="p2:snorlax")), 1)
        asked.clear()
        game.play_turn(b, [shoot(move="skyattack"), slam])
        self.assertEqual([e.data["reason"] for e in b.events("fail", mon="p2:snorlax")], ["flinch"])
        self.assertEqual(asked, [12.5])

    def test_an_encored_charge_move_charges_again(self):
        b = start([archaludon()], [mon("whimsicott", "prankster", "encore", "protect")])
        game.play_turn(b, [shoot(), wait()])
        game.play_turn(b, [shoot(), wait()])
        game.play_turn(b, [shoot(move="dracometeor"), Move(1, 0, "encore", (0, 0))])
        self.assertIn("charging", own(b).volatiles)
        self.assertEqual(game.legal_choices(b, 0), [shoot()])


class LiveCalc(unittest.TestCase):
    def test_solar_beam_is_halved_in_rain(self):
        def top(weather):
            team = [mon("venusaur", "overgrow", "solarbeam")]
            reply = scout.scout({"mine": [{"name": "venusaur"}], "foes": [{"name": "pelipper"}], "weather": weather}, team)
            return next(c["hi"] for c in reply["calc"] if c["move"] == "solarbeam")
        self.assertLess(top("rain"), top("none") * .6)


class Unsupported(unittest.TestCase):
    def test_the_five_that_hide_stay_unmodeled(self):
        for move in ("dig", "fly", "dive", "bounce", "phantomforce"):
            self.assertFalse(is_supported_move(move), move)
        with self.assertRaisesRegex(ValueError, "move not modeled: dig"):
            start([mon("garchomp", "sandveil", "dig")], [snorlax()])


if __name__ == "__main__":
    unittest.main()
