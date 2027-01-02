"""Spec 051, step 2: the moves that are an effect the engine has with new numbers, powder against Grass types and Overcoat,
and the user's own boost when its hit goes into a Substitute. Rust is held to the same by rust/compare.py."""
import re
import unittest

from champions.engine import game
from champions.engine.actions import Move, Switch
from champions.engine.effects_table import MOVES
from champions.engine.rng import LabeledRng
from champions.engine.teams import moves_data


def mon(species, ability="noability", *moves, **more):
    return {"species": species, "ability": ability, "moves": list(moves) or ["protect"], **more}


BULK = mon("snorlax", "noability", "protect", "recover")


def fight(mine, theirs, rolls=None):
    b = game.start([mine, theirs], 1)
    b.rng = LabeledRng(rolls)
    b.rng.sink = b.log_event
    return b


def use(move, user="snorlax", ability="noability", target=mon("milotic"), aim=(1, 0), rolls=None, ally=BULK, **more):
    b = fight([mon(user, ability, move, **more), ally], [target, BULK], rolls)
    game.play_turn(b, [Move(0, 0, move, aim)])
    return b, b.sides[0].team[0], b.sides[1].team[0]


def kinds(b, kind):
    return [e.data for e in b.log if e.kind == kind]


class TheTable(unittest.TestCase):
    def test_a_move_described_by_a_chance_has_one(self):
        """Body Slam sat in the table for weeks with no paralysis."""
        for move_id in MOVES:
            desc = moves_data()[move_id]["short_desc"] or ""
            if re.search(r"\d+% (chance|burn|flinch|-1|psn|confus)", desc):
                with self.subTest(move_id, desc=desc):
                    self.assertTrue({"secondary", "all_out"} & set(MOVES[move_id]))       # Fickle Beam's is for its power (053)

    def test_a_move_that_says_nothing_more_has_nothing_more(self):
        for move_id, effects in MOVES.items():
            if moves_data()[move_id]["short_desc"] in ("No additional effect.", "High critical hit ratio."):
                with self.subTest(move_id):
                    self.assertEqual(set(effects) - {"crit_stage"}, set())


class Powder(unittest.TestCase):
    def test_grass_types_and_overcoat_are_immune(self):
        for move in ("sleeppowder", "stunspore", "poisonpowder", "cottonspore"):
            aim = None if move == "cottonspore" else (1, 0)
            for species, ability, said in (("rillaboom", "grassysurge", {}), ("incineroar", "overcoat", {"ability": "overcoat"})):
                with self.subTest(move, species=species):
                    b, _, t = use(move, target=mon(species, ability), aim=aim)
                    self.assertEqual((t.status, t.stages["spe"]), (None, 0))
                    self.assertEqual([e for e in kinds(b, "immune") if e["mon"] == t.ref], [{"mon": t.ref, "move": move, **said}])

    def test_anyone_else_is_not(self):
        self.assertEqual(use("sleeppowder")[2].status, "slp")
        self.assertEqual(use("stunspore")[2].status, "par")
        self.assertEqual(use("cottonspore", aim=None)[2].stages["spe"], -2)

    def test_mold_breaker_goes_through_overcoat_but_not_through_grass(self):
        self.assertEqual(use("stunspore", ability="moldbreaker", target=mon("incineroar", "overcoat"))[2].status, "par")
        self.assertIsNone(use("stunspore", ability="moldbreaker", target=mon("rillaboom", "grassysurge"))[2].status)


class OwnBoostThroughASubstitute(unittest.TestCase):
    def hit(self, move, **more):
        b = fight([mon("talonflame", more.pop("ability", "galewings"), move), BULK], [mon("milotic", "noability", "substitute"), BULK])
        game.play_turn(b, [Move(1, 0, "substitute", None)])
        game.play_turn(b, [Move(0, 0, move, (1, 0))])
        return b.sides[0].team[0], b.sides[1].team[0]

    def test_the_user_still_speeds_up(self):
        for move in ("flamecharge", "trailblaze", "aquastep"):
            self.assertEqual(self.hit(move)[0].stages["spe"], 1, move)

    def test_the_target_still_keeps_its_stats(self):
        self.assertEqual(self.hit("acidspray")[1].stages["spd"], 0)

    def test_sheer_force_trades_it_away(self):
        self.assertEqual(self.hit("flamecharge", ability="sheerforce")[0].stages["spe"], 0)


class Moves(unittest.TestCase):
    def test_discharge_hits_and_can_paralyze_its_own_side(self):
        b = fight([mon("jolteon", "voltabsorb", "discharge"), BULK], [mon("milotic"), BULK])
        game.play_turn(b, [Move(0, 0, "discharge", None)])
        self.assertEqual([m.status for s in b.sides for m in s.team], [None, "par", "par", "par"])

    def test_torch_song_boosts_and_pyro_ball_thaws_its_user(self):
        self.assertEqual(use("torchsong")[1].stages["spa"], 1)
        b, me, t = use("pyroball", status="frz")
        self.assertEqual((me.status, t.status), (None, "brn"))

    def test_toxic_thread_takes_two_speed_stages_and_poisons(self):
        t = use("toxicthread")[2]
        self.assertEqual((t.status, t.stages["spe"]), ("psn", -2))

    def test_decorate_is_offered_at_the_ally(self):
        b = fight([mon("alcremie", "noability", "decorate"), BULK], [mon("milotic"), BULK])
        self.assertEqual({c.target for c in game.legal_choices(b, 0) if isinstance(c, Move) and c.move == "decorate"}, {(0, 1)})
        game.play_turn(b, [Move(0, 0, "decorate", (0, 1))])
        ally = b.sides[0].team[1]
        self.assertEqual((ally.stages["atk"], ally.stages["spa"]), (2, 2))

    def test_howl_lifts_the_ally_too(self):
        b, me, _ = use("howl", aim=None)
        self.assertEqual([m.stages["atk"] for m in b.sides[0].team], [1, 1])

    def test_first_impression_works_on_the_first_turn_only(self):
        b, _, t = use("firstimpression")
        hp = t.hp
        self.assertLess(hp, t.max_hp)
        game.play_turn(b, [Move(0, 0, "firstimpression", (1, 0))])
        self.assertEqual(t.hp, hp)
        self.assertEqual(kinds(b, "fail")[-1]["reason"], "first_turn_only")

    def test_giga_impact_needs_a_turn_to_recharge(self):
        b, me, _ = use("gigaimpact")
        self.assertIn("mustrecharge", me.volatiles)
        self.assertFalse([c for c in game.legal_choices(b, 0) if c.slot == 0])

    def test_temper_flare_doubles_after_a_failed_move(self):
        from champions.engine import arena
        b, me, _ = use("temperflare")
        for failed, power in ((False, 75), (True, 150)):
            me.failed_last_turn = failed
            self.assertEqual(arena.adjust_move(b, moves_data()["temperflare"], MOVES["temperflare"], me)["base_power"], power)

    def test_hard_press_tops_out_at_100_and_crush_grip_at_120(self):
        from champions.engine import arena
        b, me, t = use("hardpress")
        for move, most in (("hardpress", 100), ("crushgrip", 120)):
            marked = arena.adjust_move(b, moves_data()[move], MOVES[move], me)
            t.hp = t.max_hp
            self.assertEqual(arena.against(marked, me, t)["base_power"], most)
            t.hp = t.max_hp // 2
            self.assertAlmostEqual(arena.against(marked, me, t)["base_power"], most // 2, delta=1)

    def test_snap_trap_holds_its_target(self):
        b = fight([mon("stunfisk-galar", "noability", "snaptrap"), BULK], [mon("milotic"), BULK, BULK])
        game.play_turn(b, [Move(0, 0, "snaptrap", (1, 0))])
        self.assertFalse([c for c in game.legal_choices(b, 1) if isinstance(c, Switch) and c.slot == 0])


class Words(unittest.TestCase):
    def test_a_move_that_heals_is_called_by_its_name(self):
        from champions.engine import labels
        self.assertEqual([labels.cause_label(c) for c in ("slackoff", "lifedew", "roughskin", "leftovers", "brn")],
                         ["Slack Off", "Life Dew", "rough skin", "leftovers", "burn"])


class TheCase(unittest.TestCase):
    def test_it_plays_as_its_lines_say(self):
        from champions.explore import play
        pl = play.make_play(case="play-cheap-moves-2")
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 200
        nodes = pl.post("/api/play/start", {"bring": [0, 1, 2, 3]})["game"]["nodes"]
        for turn, text in ((1, "It doesn't affect Rillaboom (P1)"), (1, "Cinderace (P2)'s Speed rose by 1 (stage +1)"),
                           (1, "Skeledirge (P1)'s Sp. Atk rose by 1 (stage +1)"), (3, "hits Cinderace (P2) (spread)"),
                           (3, "Skeledirge (P1)'s Attack rose by 2 (stage +2)"), (5, "Sirfetchd (P1) used First Impression!"),
                           (5, "Skeledirge (P1) is paralyzed")):
            with self.subTest(text):
                self.assertIn(text, nodes[turn]["log"])


if __name__ == "__main__":
    unittest.main()
