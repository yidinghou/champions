"""The solver's estimate against the engine. The engine is the reference: each case plays one turn of one move and
compares who it really hit, and whether it took the spread cut, with what the estimate says."""
import json
import unittest
from pathlib import Path
from unittest import mock

from champions.engine import game, teams
from champions.engine.actions import Move, Switch
from champions.engine.effects_table import INERT_ABILITIES, MODELED_ABILITIES
from champions.engine.items import MODELED_ITEMS
from champions.live import scout, solve
from champions.solver import evaluate, prior

PARTNER = {"species": "dragonite", "ability": "noability", "moves": ["protect"]}


def mon(species, ability="noability", item=None, moves=("protect",)):
    return {"species": species, "ability": ability, "item": item, "moves": list(moves)}


def one_move(attacker, target, move, second=None, partner=None):
    """(the engine's (hit, spread cut), the estimate's) for the attacker's `move` at the target; None if it never
    got to move. Nobody else acts, and nothing misses."""
    battle = game.start([[{**attacker, "moves": [move]}, partner or PARTNER], [target, second or mon("skarmory")]], 1)
    choice = Move(0, 0, move, (1, 0))
    _, landed, spread = prior.reach(battle, battle.sides[0].team[0], choice)
    start = len(battle.log)
    with mock.patch("champions.engine.pipeline.accuracy.final_accuracy", lambda *a, **k: 100):
        game.play_turn(battle, [choice])
    events = battle.log[start:]
    if not any(e.kind == "move" for e in events):
        return None
    hits = [e for e in events if e.kind == "hit"]
    return (({e.data["mon"] for e in hits}, any(e.data["spread"] for e in hits)),
            ({m.ref for m in landed}, spread))


GYARADOS, ROTOM, VENUSAUR = mon("gyarados"), mon("rotom"), mon("venusaur")
DIGGER = mon("excadrill", "moldbreaker")
RAICHU = mon("raichu", "lightningrod")
DRAIN = mon("skarmory", "stormdrain")
# (rule, attacker, target, move, extra boards, who the engine hits)
RULES = [
    ("Levitate", GYARADOS, mon("rotom", "levitate"), "earthquake", {}, set()),
    ("Eelevate", GYARADOS, mon("snorlax", "eelevate"), "earthquake", {}, set()),
    ("Air Balloon", GYARADOS, mon("snorlax", item="airballoon"), "earthquake", {}, set()),
    ("Iron Ball grounds a Flying type", GYARADOS, mon("skarmory", item="ironball"), "earthquake",
     {"second": mon("snorlax")}, {"p2:skarmory", "p2:snorlax"}),
    ("Iron Ball beats Levitate", GYARADOS, mon("rotom", "levitate", "ironball"), "earthquake", {}, {"p2:rotom"}),
    ("Mold Breaker vs Levitate", DIGGER, mon("rotom", "levitate"), "earthquake", {}, {"p2:rotom"}),
    ("Mold Breaker vs Air Balloon", DIGGER, mon("snorlax", item="airballoon"), "earthquake", {}, set()),
    ("Type chart: Flying", GYARADOS, mon("gyarados"), "earthquake", {}, set()),
    ("Type chart: lands", GYARADOS, mon("snorlax"), "earthquake", {}, {"p2:snorlax"}),
    ("Bulletproof", VENUSAUR, mon("chesnaught", "bulletproof"), "sludgebomb", {}, set()),
    ("Mold Breaker vs Bulletproof", DIGGER, mon("chesnaught", "bulletproof"), "sludgebomb", {}, {"p2:chesnaught"}),
    ("Scrappy, Normal", mon("kangaskhan", "scrappy"), mon("gengar"), "bodyslam", {}, {"p2:gengar"}),
    ("Scrappy, Fighting", mon("kangaskhan", "scrappy"), mon("gengar"), "closecombat", {}, {"p2:gengar"}),
    ("No Scrappy", mon("kangaskhan", "innerfocus"), mon("gengar"), "bodyslam", {}, set()),
    ("Volt Absorb", ROTOM, mon("jolteon", "voltabsorb"), "thunderbolt", {}, set()),
    ("Motor Drive", ROTOM, mon("emolga", "motordrive"), "thunderbolt", {}, set()),
    ("Water Absorb", GYARADOS, mon("vaporeon", "waterabsorb"), "hydropump", {}, set()),
    ("Sap Sipper", VENUSAUR, mon("gogoat", "sapsipper"), "gigadrain", {}, set()),
    ("Mold Breaker through an absorb", DIGGER, mon("jolteon", "voltabsorb"), "thunderbolt", {}, {"p2:jolteon"}),
    ("Lightning Rod on the foe side", ROTOM, mon("gyarados"), "thunderbolt", {"second": RAICHU}, set()),
    ("Lightning Rod on our own ally", ROTOM, mon("gyarados"), "thunderbolt", {"partner": RAICHU}, set()),
    ("Storm Drain", GYARADOS, mon("snorlax"), "hydropump", {"second": DRAIN}, set()),
    ("Mold Breaker vs Lightning Rod", DIGGER, mon("gyarados"), "thunderbolt", {"second": RAICHU}, {"p2:raichu"}),
    ("Stalwart ignores Lightning Rod", mon("archaludon", "stalwart"), mon("gyarados"), "thunderbolt",
     {"second": RAICHU}, {"p2:gyarados"}),
    ("A spread move isn't redirected", GYARADOS, mon("snorlax"), "surf", {"second": DRAIN},
     {"p2:snorlax", "p1:dragonite"}),
    ("Spread cut only when 2+ are hit", GYARADOS, mon("rotom", "levitate"), "earthquake",
     {"second": mon("snorlax")}, {"p2:snorlax"}),
    ("Psychic Terrain stops priority", mon("snorlax"), mon("snorlax"), "extremespeed",
     {"second": mon("skarmory", "psychicsurge")}, set()),
    ("Pixilate", mon("sylveon", "pixilate"), mon("gengar"), "bodyslam", {}, {"p2:gengar"}),
    ("Weather Ball takes the weather's type", mon("snorlax", "drought"), mon("gengar"), "weatherball", {},
     {"p2:gengar"}),
    ("Weather Ball with no weather", mon("snorlax", "thickfat"), mon("gengar"), "weatherball", {}, set()),
]
# a spread move reaches the partner too; these rows name every Pokemon the engine hits besides the Dragonite partner
SPREAD_MOVES = ("earthquake", "surf")


class Rules(unittest.TestCase):
    def test_the_estimate_hits_what_the_engine_hits(self):
        for rule, attacker, target, move, extra, expected in RULES:
            with self.subTest(rule):
                engine, estimate = one_move(attacker, target, move, **extra)
                hit = engine[0] if move != "earthquake" else engine[0] - {"p1:dragonite"}
                self.assertEqual(hit, expected)                 # so a case can't quietly stop testing its rule
                self.assertEqual(estimate, engine)

    def test_the_spread_cut_needs_two_hit(self):
        engine, _ = one_move(GYARADOS, mon("rotom", "levitate"), "earthquake", second=mon("snorlax"),
                             partner=mon("skarmory"))
        self.assertEqual(engine, ({"p2:snorlax"}, False))


SWEEP_MOVES = ("earthquake", "surf", "rockslide", "thunderbolt", "hydropump", "gigadrain", "sludgebomb",
               "shadowball", "bodyslam", "closecombat", "extremespeed", "weatherball")


class Sweep(unittest.TestCase):
    """Every ability and item the engine models, so a new one is checked with no change here."""

    def boards(self):
        attacker, target, second = mon("snorlax", "thickfat"), mon("gengar", "cursedbody"), mon("skarmory")
        for ability in sorted(MODELED_ABILITIES | INERT_ABILITIES):
            yield f"attacker {ability}", {**attacker, "ability": ability}, target, second
            yield f"target {ability}", attacker, {**target, "ability": ability}, second
            yield f"second foe {ability}", attacker, target, {**second, "ability": ability}
        for item in sorted(MODELED_ITEMS):
            yield f"attacker @ {item}", {**attacker, "item": item}, target, second
            yield f"target @ {item}", attacker, {**target, "item": item}, second

    def test_the_estimate_and_the_engine_never_disagree(self):
        turns, wrong = 0, []
        for label, attacker, target, second in self.boards():
            for move in SWEEP_MOVES:
                result = one_move(attacker, target, move, second=second)
                if result is None:
                    continue
                turns += 1
                if result[0] != result[1]:
                    wrong.append(f"{label}, {move}: engine {result[0]}, estimate {result[1]}")
        self.assertEqual(wrong[:15], [], f"{len(wrong)} disagreements")
        self.assertGreater(turns, 4000)


class Scores(unittest.TestCase):
    def board(self, rotom):
        return game.start([[mon("snorlax"), mon("dragonite"), mon("rotom", rotom, moves=("thunderbolt",))],
                           [mon("gyarados", moves=("earthquake",)), mon("skarmory")]], 1)

    def test_a_blocked_attack_is_no_attack(self):
        battle = self.board("levitate")
        gyarados, rotom = battle.sides[1].team[0], battle.sides[0].team[2]
        self.assertEqual(prior._best_attack(battle, gyarados, [rotom]), 0)

    def test_levitate_makes_the_switch_safer(self):
        scores = [prior._switch_score(b, 0, Switch(0, 0, 2)) for b in (self.board("levitate"), self.board("noability"))]
        self.assertGreater(scores[0], scores[1])

    def test_fake_out_into_a_ghost_gets_no_priority_bonus(self):
        battle = game.start([[mon("incineroar", moves=("fakeout",)), mon("dragonite")],
                             [mon("gengar"), mon("skarmory")]], 1)
        self.assertEqual(prior.pressure(battle, battle.sides[0].team[0], Move(0, 0, "fakeout", (1, 0))), 0)


class PositionScoring(unittest.TestCase):
    def frac(self, attacker, target):
        battle = game.start([[attacker, PARTNER], [target, mon("skarmory")]], 1)
        return evaluate._hit_frac(battle.sides[0].team[0], battle.sides[1].team[0])

    def test_a_blocked_attack_is_no_threat_and_scrappy_is(self):
        self.assertEqual(self.frac(mon("gyarados", moves=("earthquake",)), mon("rotom", "levitate")), 0)
        self.assertGreater(self.frac(mon("kangaskhan", "scrappy", moves=("bodyslam",)), mon("gengar")), 0)

    def test_the_cache_tells_apart_what_changes_the_damage(self):
        quake = mon("gyarados", moves=("earthquake",))
        for first, second in [(mon("rotom"), mon("rotom", "levitate")),
                              (mon("snorlax"), mon("snorlax", item="airballoon"))]:
            self.assertGreater(self.frac(quake, first), 0)
            self.assertEqual(self.frac(quake, second), 0)
        self.assertGreater(self.frac(mon("gyarados", item="lifeorb", moves=("earthquake",)), mon("snorlax")),
                           self.frac(quake, mon("snorlax")))

    def test_the_cache_stays_within_its_bound(self):
        with mock.patch.object(evaluate, "CACHE_SIZE", 3), mock.patch.object(evaluate, "_cache", {}):
            for species in ("snorlax", "gengar", "gyarados", "clefable", "rotom"):
                self.frac(mon("gyarados", moves=("earthquake",)), mon(species))
            self.assertEqual(len(evaluate._cache), 3)


SAMPLE = json.loads((Path(__file__).parents[1] / "teams" / "sample.json").read_text())


class LivePage(unittest.TestCase):
    def calc(self, item=None):
        rillaboom = {"name": "rillaboom", **({"item": item} if item else {})}
        reply = scout.scout({"mine": [{"name": "garchomp"}, {"name": "incineroar"}],
                             "foes": [rillaboom, {"name": "pelipper"}]}, SAMPLE)
        return next(c for c in reply["calc"] if c["move"] == "earthquake" and c["target"]["name"] == "rillaboom")

    def test_an_air_balloon_makes_the_calc_read_immune(self):
        self.assertFalse(self.calc()["immune"])
        held = self.calc("airballoon")
        self.assertEqual((held["immune"], held["lo"], held["hi"], held["ko"]), (True, 0.0, 0.0, None))

    def test_who_a_move_hits_follows_a_lightning_rod_and_a_fainted_target(self):
        battle = teams.build_battle([[mon("rotom", moves=("thunderbolt",)), PARTNER],
                                     [mon("gyarados"), mon("raichu", "lightningrod")]], 0, "doubles")
        choice = Move(0, 0, "thunderbolt", (1, 0))
        data = teams.moves_data()["thunderbolt"]
        self.assertEqual([m.species for m in solve._targets(battle, 0, choice, data)], ["raichu"])
        battle.sides[1].team[1].ability = "noability"
        battle.sides[1].team[0].hp = 0
        self.assertEqual([m.species for m in solve._targets(battle, 0, choice, data)], ["raichu"])


if __name__ == "__main__":
    unittest.main()
