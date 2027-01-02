"""Spec 051, step 1: Good as Gold, Cursed Body and Body Slam's paralysis, which the engine played as doing nothing. The
Rust engine is held to the same rules draw for draw by rust/compare.py."""
import unittest

from champions.engine import game
from champions.engine.actions import Move
from champions.engine.rng import LabeledRng
from champions.explore import real


def mon(species, ability="noability", *moves, **more):
    return {"species": species, "ability": ability, "moves": list(moves) or ["protect"], **more}


BULK = mon("snorlax", "noability", "protect", "bodyslam", "earthquake")
GOLD = mon("gholdengo", "goodasgold", "nastyplot", "shadowball", "protect")


def fight(mine, theirs, rolls=None):
    b = game.start([mine, theirs], 1)
    b.rng = LabeledRng(rolls)
    b.rng.sink = b.log_event
    return b


def kinds(b, kind):
    return [e.data for e in b.log if e.kind == kind]


class GoodAsGold(unittest.TestCase):
    def at_it(self, move, user="snorlax", ability="noability", target=(1, 0)):
        b = fight([mon(user, ability, move), BULK], [GOLD, BULK])
        game.play_turn(b, [Move(0, 0, move, target)])
        return b, b.sides[1].team[0]

    def test_a_foes_status_moves_do_nothing(self):
        for move in ("thunderwave", "willowisp", "taunt", "encore", "leechseed", "swagger", "yawn", "skillswap", "trick"):
            with self.subTest(move):
                b, m = self.at_it(move)
                self.assertEqual([(e["mon"], e["ability"]) for e in kinds(b, "immune")], [(m.ref, "goodasgold")])
                self.assertEqual((m.status, m.volatiles, m.ability), (None, {}, "goodasgold"))

    def test_parting_shot_stops_and_its_user_stays(self):
        b = fight([mon("incineroar", "intimidate", "partingshot"), BULK, BULK], [GOLD, BULK])
        game.play_turn(b, [Move(0, 0, "partingshot", (1, 0), pivot_to=2)])
        self.assertEqual(b.sides[0].active[0], 0)
        self.assertEqual(len(kinds(b, "immune")), 1)

    def test_attacks_and_mold_breaker_get_through(self):
        b, m = self.at_it("earthquake", target=None)
        self.assertLess(m.hp, m.max_hp)
        b, m = self.at_it("taunt", "excadrill", "moldbreaker")
        self.assertIn("taunt", m.volatiles)

    def test_its_own_status_moves_work(self):
        b = fight([GOLD, BULK], [BULK, BULK])
        game.play_turn(b, [Move(0, 0, "nastyplot", None)])
        self.assertEqual(b.sides[0].team[0].stages["spa"], 2)

    def test_an_allys_help_is_kept_off_too(self):
        for move in ("helpinghand", "coaching", "lifedew"):
            with self.subTest(move):
                b = fight([mon("milotic", "competitive", move), {**GOLD, "hp": 50}], [BULK, BULK])
                gold = b.sides[0].team[1]
                before = gold.hp
                game.play_turn(b, [Move(0, 0, move, None)])
                self.assertEqual((gold.hp, gold.volatiles, set(gold.stages.values())), (before, {}, {0}))
                self.assertEqual([e["mon"] for e in kinds(b, "immune")], [gold.ref])

    def test_an_allys_heal_bell_cures_the_rest_of_the_party(self):
        b = fight([mon("altaria", "naturalcure", "healbell"), {**GOLD, "status": "psn"}, mon("milotic", status="brn")], [BULK, BULK])
        game.play_turn(b, [Move(0, 0, "healbell", None)])
        self.assertEqual([m.status for m in b.sides[0].team], [None, "psn", None])
        self.assertEqual(len(kinds(b, "immune")), 1)

    def test_perish_song_counts_for_everyone_else(self):
        b = fight([mon("altaria", "naturalcure", "perishsong"), BULK], [GOLD, mon("milotic")])
        game.play_turn(b, [Move(0, 0, "perishsong", None)])
        self.assertEqual(["perishsong" in m.volatiles for s in b.sides for m in s.team], [True, True, False, True])

    def test_hazards_are_laid_on_its_side_even_when_bounced(self):
        b = fight([mon("garchomp", "roughskin", "stealthrock"), BULK], [GOLD, BULK])
        game.play_turn(b, [Move(0, 0, "stealthrock", None)])
        self.assertIn("stealthrock", b.sides[1].conditions)
        b = fight([mon("gholdengo", "goodasgold", "stealthrock"), BULK], [mon("hatterene", "magicbounce"), BULK])
        game.play_turn(b, [Move(0, 0, "stealthrock", None)])
        self.assertIn("stealthrock", b.sides[0].conditions)


class CursedBody(unittest.TestCase):
    def hit(self, move="shadowball", rolls=(True,), user="gengar", target=mon("froslass", "cursedbody"), **more):
        b = fight([mon(user, "noability", move, "protect", **more), BULK], [target, BULK], {"cursedbody": list(rolls)})
        game.play_turn(b, [Move(0, 0, move, (1, 0))])
        return b, b.sides[0].team[0]

    def rolled(self, b):
        return sum(e["label"] == "cursedbody" for e in kinds(b, "rng"))

    def test_it_disables_the_move_that_hit_contact_or_not(self):
        for user, move in (("gengar", "shadowball"), ("incineroar", "knockoff")):
            b, m = self.hit(move, user=user)
            self.assertEqual(m.volatiles["disable"], {"move": move, "turns": 3})       # this turn's end counted

    def test_for_three_more_turns(self):
        b, m = self.hit()
        for left in (2, 1):
            game.play_turn(b, [])
            self.assertEqual(m.volatiles["disable"]["turns"], left)
        game.play_turn(b, [])
        self.assertNotIn("disable", m.volatiles)

    def test_seven_times_in_ten_it_does_not(self):
        b, m = self.hit(rolls=(False,))
        self.assertNotIn("disable", m.volatiles)

    def test_even_when_the_hit_knocks_it_out(self):
        b, m = self.hit(target=mon("froslass", "cursedbody", hp=1))
        self.assertTrue(b.sides[1].team[0].fainted)
        self.assertEqual(m.volatiles["disable"]["move"], "shadowball")

    def test_each_hit_rolls_until_one_disables(self):
        b, m = self.hit("dualwingbeat", rolls=(False, True), user="dragonite")
        self.assertEqual(self.rolled(b), 2)
        self.assertIn("disable", m.volatiles)

    def test_a_mental_herb_cures_it(self):
        b, m = self.hit(item="mentalherb")
        self.assertNotIn("disable", m.volatiles)
        self.assertIsNone(m.item)

    def test_a_watched_game_can_say_it_happened(self):
        draw = {"key": "cursedbody|p2:froslass|p1:gengar|0", "user": "p1:gengar", "target": "p2:froslass"}
        said = real._after({"marks": [("move", "p1:gengar", "shadowball")]}, draw)
        self.assertEqual((said["after"], said["on"]), ("Disabled by Cursed Body", "p1:gengar"))


class BodySlam(unittest.TestCase):
    def test_it_paralyzes_three_times_in_ten(self):
        for lands, status in ((True, "par"), (False, None)):
            b = fight([BULK, BULK], [mon("milotic"), BULK], {"secondary:bodyslam": [lands]})
            game.play_turn(b, [Move(0, 0, "bodyslam", (1, 0))])
            self.assertEqual(b.sides[1].team[0].status, status)
        hit = 0
        for seed in range(300):
            b = game.start([[BULK, BULK], [mon("milotic"), BULK]], seed)
            game.play_turn(b, [Move(0, 0, "bodyslam", (1, 0))])
            hit += b.sides[1].team[0].status == "par"
        self.assertTrue(65 <= hit <= 115, hit)


class TheCase(unittest.TestCase):
    def test_it_plays_as_its_lines_say(self):
        from champions.explore import play
        pl = play.make_play(case="play-quiet-abilities")
        self.addCleanup(pl.drop)
        pl.floor, pl.iterations = 0, 200
        nodes = pl.post("/api/play/start", {"bring": [0, 1, 2, 3]})["game"]["nodes"]
        for turn, text in ((1, "Gholdengo (P2)'s Good as Gold keeps Taunt off it"), (1, "Regigigas (P1) is disabled"),
                           (2, "Incineroar (P2) is paralyzed"), (4, "Gholdengo (P2)'s Good as Gold keeps Perish Song off it"),
                           (4, "Regigigas (P1) is no longer disabled")):
            with self.subTest(text):
                self.assertIn(text, nodes[turn]["log"])


if __name__ == "__main__":
    unittest.main()
