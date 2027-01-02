import subprocess
import sys
import unittest
from pathlib import Path

from champions.engine import game
from champions.engine.actions import from_dict
from champions.engine.recorder import frame_state, record_turn
from champions.engine.replay import load_replay, play_replay, snapshot

TESTS = Path(__file__).parent
REPLAYS = sorted(TESTS.glob("replays/*.json"))
FRAME_KEYS = {"kind", "text", "data", "group", "state"}
MON_KEYS = {"ref", "species", "types", "ability", "item", "moves", "hp", "max_hp", "status", "stages", "slot", "fainted", "look", "form", "became", "effects"}


def recorded(replay):
    """[(battle after the turn, frames, groups)] for every turn of a replay."""
    battle, out = game.start(replay["teams"], replay["seed"], replay["format"]), []
    for choices in replay["turns"]:
        turn = record_turn(battle, [from_dict(c) for c in choices])
        battle = turn[0]
        out.append(turn)
    return out


def replay_named(name):
    return load_replay(TESTS / "replays" / f"{name}.json")


class RecorderTests(unittest.TestCase):
    def test_recording_plays_the_same_game(self):
        for path in REPLAYS:
            with self.subTest(path.name):
                replay = load_replay(path)
                turns, plain = recorded(replay), play_replay(replay)
                self.assertEqual(snapshot(turns[-1][0]), snapshot(plain))
                self.assertEqual([str(e) for e in turns[-1][0].log], [str(e) for e in plain.log])

    def test_each_turn_ends_on_the_engines_state(self):
        for path in REPLAYS:
            with self.subTest(path.name):
                for after, frames, _ in recorded(load_replay(path)):
                    self.assertEqual(frames[-1]["state"], frame_state(after))

    def test_move_frames_name_their_targets_and_outcomes(self):
        frames = [f for _, fs, _ in recorded(replay_named("spread_doubles")) for f in fs]
        quake = next(f for f in frames if f["kind"] == "move" and f["data"]["move"] == "earthquake")
        self.assertEqual({(t["mon"], t["outcome"]) for t in quake["targets"]},
                         {("p2:charizard", "immune"), ("p2:garchomp", "missed"), ("p1:tyranitar", "hit")})

    def test_an_actions_events_start_on_its_move(self):
        for path in REPLAYS:
            with self.subTest(path.name):
                for _, frames, groups in recorded(load_replay(path)):
                    numbers = [f["group"] for f in frames]
                    self.assertEqual(numbers, sorted(numbers))
                    self.assertTrue(set(numbers) <= set(groups))
                    for n, f in enumerate(frames):
                        if f["kind"] == "move" and not f["data"].get("bounced"):
                            self.assertTrue(n == 0 or frames[n - 1]["group"] != f["group"] or frames[n - 1]["kind"] == "mega")

    def test_a_crit_shares_its_moves_action(self):
        for _, frames, _ in recorded(replay_named("trick_room")):
            for crit in (f for f in frames if f["kind"] == "crit"):
                move = [f for f in frames if f["kind"] == "move" and f["group"] == crit["group"]]
                self.assertEqual([m["data"]["move"] for m in move], ["surf"])
                return
        self.fail("no crit in the replay")

    def test_a_frame_and_a_snapshot_carry_only_the_contract_fields(self):
        for _, frames, _ in recorded(replay_named("spread_doubles")):
            for f in frames:
                self.assertEqual(set(f), FRAME_KEYS | ({"targets", "rolled"} if f["kind"] == "move" else set()))
                self.assertEqual(set(f["state"]), {"sides", "arena"})
                self.assertEqual(set(f["state"]["arena"]), {"weather", "terrain", "room", "rooms", "sides"})
                for side in f["state"]["sides"]:
                    self.assertEqual(set(side), {"active", "team"})
                    for mon in side["team"]:
                        self.assertEqual(set(mon), MON_KEYS)
                        self.assertTrue(all(set(m) == {"id", "pp"} for m in mon["moves"]))

    def test_the_battle_given_is_untouched_and_the_wrappers_are_removed(self):
        replay = replay_named("spread_doubles")
        battle = game.start(replay["teams"], replay["seed"], replay["format"])
        before, events, originals = snapshot(battle), len(battle.log), (game.run_action, game.run_residuals)
        after = record_turn(battle, [from_dict(c) for c in replay["turns"][0]])[0]
        self.assertEqual((snapshot(battle), len(battle.log)), (before, events))
        self.assertEqual((game.run_action, game.run_residuals), originals)
        self.assertNotIn("log_event", vars(after))
        self.assertEqual(after.sides[0].team[0]._log, after.log_event)

    def test_a_seed_chooses_the_turns_luck(self):
        replay = replay_named("spread_doubles")
        battle = game.start(replay["teams"], replay["seed"], replay["format"])
        choices = [from_dict(c) for c in replay["turns"][0]]
        rolls = {seed: record_turn(battle, choices, seed)[1] for seed in (5, 6, 7, 8, 9)}
        self.assertEqual(record_turn(battle, choices, 5)[1], rolls[5])
        self.assertTrue(any(frames != rolls[5] for frames in rolls.values()))

    def test_the_move_data_is_read_from_disk_at_most_once(self):
        script = """
import pathlib, sys
reads, real = [], pathlib.Path.read_text
def counting(self, *a, **k):
    if self.name == "moves.json":
        reads.append(1)
    return real(self, *a, **k)
pathlib.Path.read_text = counting
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from champions.engine import labels
from test_recorder import recorded, replay_named
recorded(replay_named("spread_doubles"))
recorded(replay_named("trick_room"))
labels.move_name("surf")
print(len(reads))
"""
        out = subprocess.run([sys.executable, "-c", script, str(TESTS.parent / "src"), str(TESTS)],
                             capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "1")


if __name__ == "__main__":
    unittest.main()
