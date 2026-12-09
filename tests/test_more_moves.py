"""Spec 034: Stomping Tantrum after a failed move, Triple Axel and Population Bomb rolling accuracy per hit, the sure
crits, the multi-hit log line, and the fail count kept with the log off."""
import unittest

from champions.calc.damage import damage
from champions.engine import arena, game, pretty
from champions.engine.actions import Move, Switch
from champions.engine.rng import LabeledRng
from champions.engine.teams import moves_data


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


def battle(mine, theirs, rolls=None, seed=1):
    mine = mine if isinstance(mine, list) else [mine]
    theirs = theirs if isinstance(theirs, list) else [theirs]
    if rolls is None:
        return game.start([mine, theirs], seed, "singles")
    return game.start([mine, theirs], seed, "singles", rng=LabeledRng(rolls))


def turn(b, mine, theirs):
    start = len(b.log)
    game.play_turn(b, [mine if not isinstance(mine, str) else Move(0, 0, mine, (1, 0)),
                       theirs if not isinstance(theirs, str) else Move(1, 0, theirs, (0, 0))])
    return b.log[start:]


def events(log, kind, **match):
    return [e for e in log if e.kind == kind and all(e.data.get(k) == v for k, v in match.items())]


def power(b, side, move_id):
    """The move's power as the user would use it now."""
    from champions.engine.effects_table import move_effects
    user = b.sides[side].team[b.sides[side].active[0]]
    return arena.adjust_move(b, moves_data()[move_id], move_effects(move_id), user)["base_power"]


GARCHOMP = mon("garchomp", "roughskin", "stompingtantrum", "protect")


class StompingTantrum(unittest.TestCase):
    def test_an_immune_target_is_a_failure_and_the_next_turn_doubles(self):
        b = battle(GARCHOMP, mon("charizard", "blaze", "protect", "heatwave"))
        self.assertEqual(power(b, 0, "stompingtantrum"), 75)
        turn(b, "stompingtantrum", "heatwave")
        chomp = b.sides[0].team[0]
        self.assertTrue(chomp.failed_last_turn)
        self.assertFalse(chomp.move_failed)
        self.assertEqual(power(b, 0, "stompingtantrum"), 150)

    def test_a_miss_is_a_failure(self):
        b = battle(mon("garchomp", "roughskin", "stoneedge", "stompingtantrum"), mon("snorlax", "immunity", "bodyslam"),
                   rolls={"accuracy": [False]})
        log = turn(b, "stoneedge", "bodyslam")
        self.assertEqual(len(events(log, "missed")), 1)
        self.assertTrue(b.sides[0].team[0].failed_last_turn)

    def test_a_protected_target_is_no_failure(self):
        b = battle(GARCHOMP, mon("snorlax", "immunity", "protect", "bodyslam"))
        log = turn(b, "stompingtantrum", "protect")
        self.assertTrue(events(log, "protected") or events(log, "protect"))
        self.assertFalse(b.sides[0].team[0].failed_last_turn)
        self.assertEqual(power(b, 0, "stompingtantrum"), 75)

    def test_a_flinch_is_a_failure(self):
        b = battle(GARCHOMP, mon("incineroar", "blaze", "fakeout", "flareblitz"))
        log = turn(b, "stompingtantrum", "fakeout")
        self.assertEqual(len(events(log, "fail", mon="p1:garchomp", reason="flinch")), 1)
        self.assertTrue(b.sides[0].team[0].failed_last_turn)

    def test_fake_out_after_the_first_turn_fails(self):
        b = battle(mon("incineroar", "blaze", "fakeout", "stompingtantrum"), mon("snorlax", "immunity", "bodyslam"))
        turn(b, "fakeout", "bodyslam")
        self.assertFalse(b.sides[0].team[0].failed_last_turn)
        turn(b, "fakeout", "bodyslam")
        self.assertTrue(b.sides[0].team[0].failed_last_turn)
        self.assertEqual(power(b, 0, "stompingtantrum"), 150)

    def test_only_the_turn_before_counts(self):
        b = battle(GARCHOMP, [mon("charizard", "blaze", "protect"), mon("snorlax", "immunity", "bodyslam")])
        turn(b, "stompingtantrum", Switch(1, 0, 1))      # Snorlax comes in first and takes it: no failure
        self.assertFalse(b.sides[0].team[0].failed_last_turn)
        b = battle(GARCHOMP, mon("charizard", "blaze", "protect", "heatwave"))
        turn(b, "stompingtantrum", "heatwave")
        turn(b, "protect", "heatwave")
        self.assertFalse(b.sides[0].team[0].failed_last_turn)

    def test_switching_out_forgets_it(self):
        b = battle([GARCHOMP, mon("snorlax", "immunity", "bodyslam")], mon("charizard", "blaze", "protect", "heatwave"))
        turn(b, "stompingtantrum", "heatwave")
        self.assertTrue(b.sides[0].team[0].failed_last_turn)
        turn(b, Switch(0, 0, 1), "heatwave")
        self.assertFalse(b.sides[0].team[0].failed_last_turn)

    def test_the_count_is_kept_with_the_log_off(self):
        b = battle(GARCHOMP, mon("charizard", "blaze", "protect", "heatwave"))
        quiet = b.clone(record=False)
        turn(quiet, "stompingtantrum", "heatwave")
        self.assertEqual(quiet.log, [])
        self.assertEqual(quiet.fails, 0)              # an immunity is no logged fail: the lost target counts instead
        self.assertTrue(quiet.sides[0].team[0].failed_last_turn)
        b = battle(mon("incineroar", "blaze", "fakeout", "stompingtantrum"), mon("snorlax", "immunity", "bodyslam"))
        quiet = b.clone(record=False)
        turn(quiet, "fakeout", "bodyslam")
        turn(quiet, "fakeout", "bodyslam")                 # Fake Out after the first turn: a logged fail, unlogged
        self.assertEqual((quiet.log, quiet.fails), ([], 2))        # Snorlax's flinch, then the late Fake Out
        self.assertTrue(quiet.sides[0].team[0].failed_last_turn)

    def test_it_is_in_the_state_dump(self):
        from champions.engine import replay
        b = battle(GARCHOMP, mon("charizard", "blaze", "protect", "heatwave"))
        turn(b, "stompingtantrum", "heatwave")
        self.assertTrue(replay.digest(b)["sides"][0]["team"][0]["failed_last_turn"])
        again = replay.restore(replay.snapshot(b))
        self.assertTrue(again.sides[0].team[0].failed_last_turn)


WEAVILE = mon("weavile", "pressure", "tripleaxel", "iceshard")
TARGET = mon("snorlax", "immunity", "bodyslam")


class TripleAxel(unittest.TestCase):
    def test_three_hits_at_20_40_60(self):
        b = battle(WEAVILE, TARGET, rolls={})
        user, target = b.sides[0].team[0], b.sides[1].team[0]
        log = turn(b, "tripleaxel", "bodyslam")
        self.assertEqual(len(events(log, "hit", move="tripleaxel")), 3)
        hits = [e.data["amount"] for e in log if e.kind == "damage" and e.data["mon"] == "p2:snorlax" and "cause" not in e.data]
        axel = moves_data()["tripleaxel"]
        want = [damage(user, target, {**axel, "base_power": 20 * n}, roll=100) for n in (1, 2, 3)]
        self.assertEqual(hits, want)
        self.assertEqual(len(events(log, "rng", label="accuracy:tripleaxel")), 3)

    def test_it_stops_at_the_first_miss(self):
        b = battle(WEAVILE, TARGET, rolls={"accuracy": [True, True, False]})
        log = turn(b, "tripleaxel", "bodyslam")
        self.assertEqual(len(events(log, "hit", move="tripleaxel")), 2)
        self.assertFalse(b.sides[0].team[0].failed_last_turn)        # two hits landed

    def test_a_miss_on_the_first_hit_is_a_failure(self):
        b = battle(WEAVILE, TARGET, rolls={"accuracy": [False]})
        log = turn(b, "tripleaxel", "bodyslam")
        self.assertEqual(events(log, "hit", move="tripleaxel"), [])
        self.assertTrue(b.sides[0].team[0].failed_last_turn)

    def test_skill_link_rolls_only_the_first(self):
        b = battle(mon("weavile", "skilllink", "tripleaxel"), TARGET, rolls={"accuracy": [True, False, False]})
        log = turn(b, "tripleaxel", "bodyslam")
        self.assertEqual(len(events(log, "hit", move="tripleaxel")), 3)
        self.assertEqual(len(events(log, "rng", label="accuracy:tripleaxel")), 1)


class PopulationBomb(unittest.TestCase):
    def test_up_to_ten_hits_stopping_at_a_miss(self):
        b = battle(mon("maushold-family-of-four", "technician", "populationbomb"), TARGET, rolls={})
        self.assertEqual(len(events(turn(b, "populationbomb", "bodyslam"), "hit", move="populationbomb")), 10)
        b = battle(mon("maushold-family-of-four", "technician", "populationbomb"), TARGET,
                   rolls={"accuracy": [True] * 4 + [False]})
        self.assertEqual(len(events(turn(b, "populationbomb", "bodyslam"), "hit", move="populationbomb")), 4)


class SureCrits(unittest.TestCase):
    def test_flower_trick_crits_with_no_roll(self):
        b = battle(mon("meowscarada", "overgrow", "flowertrick"), TARGET, rolls={"crit": [False]})
        log = turn(b, "flowertrick", "bodyslam")
        self.assertEqual(len(events(log, "crit")), 1)

    def test_shell_and_battle_armor_stop_it(self):
        for ability in ("shellarmor", "battlearmor"):
            with self.subTest(ability=ability):
                b = battle(mon("glaceon", "icebody", "frostbreath"), mon("torkoal", ability, "protect", "bodyslam"))
                self.assertEqual(events(turn(b, "frostbreath", "bodyslam"), "crit"), [])


class ShellSmash(unittest.TestCase):
    def test_white_herb_restores_the_drops(self):
        b = battle(mon("torkoal", "drought", "shellsmash", item="whiteherb"), TARGET)
        turn(b, "shellsmash", "bodyslam")
        st = b.sides[0].team[0].stages
        self.assertEqual((st["atk"], st["spa"], st["spe"], st["def"], st["spd"]), (2, 2, 2, 0, 0))
        self.assertIsNone(b.sides[0].team[0].item)


class HitCountLine(unittest.TestCase):
    def lines(self, log):
        pretty.set_color(False)
        return [line.strip() for line in pretty.render_turn(log)]

    def test_after_the_last_hit_damage(self):
        b = battle(WEAVILE, TARGET, rolls={"accuracy": [True, True, False]})
        lines = self.lines(turn(b, "tripleaxel", "bodyslam"))
        at = lines.index("Snorlax (P2) was hit 2 times")
        self.assertTrue(lines[at - 1].startswith("Snorlax (P2) takes"))
        self.assertEqual(sum("was hit" in line for line in lines), 1)

    def test_none_for_a_single_hit(self):
        b = battle(mon("garchomp", "roughskin", "dragonclaw"), TARGET)
        self.assertFalse(any("was hit" in line for line in self.lines(turn(b, "dragonclaw", "bodyslam"))))


if __name__ == "__main__":
    unittest.main()
