"""The Rust engine's edges: errors instead of crashes, and saying why when it can't be used. That it plays the same
games as Python is rust/compare.py's job, which the gate runs. Tests that need the binary skip, with the reason, when
it can't be built."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from champions import rustbin

GOOD = {"species": "garchomp", "ability": "sandveil", "moves": ["earthquake", "protect"]}


def game(first=GOOD):
    return {"teams": [[first, GOOD], [GOOD, GOOD]], "seed": 3, "policy_seed": 4, "max_turns": 5}


class Availability(unittest.TestCase):
    def reason(self, cargo, built, stale=False):
        with mock.patch.object(rustbin, "find_cargo", return_value=cargo), \
                mock.patch.object(rustbin, "BINARY", Path(__file__) if built else Path("/nowhere/champions-rs")), \
                mock.patch.object(rustbin, "_stale", return_value=stale):
            return rustbin.unavailable()

    def test_says_what_is_missing(self):
        self.assertEqual(self.reason(None, built=False), "champions-rs isn't built and cargo isn't installed")
        self.assertEqual(self.reason(None, built=True, stale=True),
                         "champions-rs needs building and cargo isn't installed")

    def test_a_current_binary_or_cargo_is_enough(self):
        self.assertIsNone(self.reason(None, built=True))
        self.assertIsNone(self.reason("/usr/bin/cargo", built=False))

    def test_building_without_cargo_or_a_binary_raises_the_reason(self):
        with mock.patch.object(rustbin, "find_cargo", return_value=None), \
                mock.patch.object(rustbin, "BINARY", Path("/nowhere/champions-rs")):
            with self.assertRaisesRegex(rustbin.RustUnavailable, "isn't built and cargo isn't installed"):
                rustbin.build()


@unittest.skipIf(rustbin.unavailable(), str(rustbin.unavailable()))
class Errors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = rustbin.build()

    def copied(self, data=True):
        """The binary (and its data file) somewhere else."""
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        binary = Path(shutil.copy2(self.binary, folder))
        if data:
            shutil.copy2(self.binary.parent / rustbin.DATA_NAME, folder)
        return binary

    def call(self, binary, text):
        return subprocess.run([str(binary), "run", "-", "--record"], input=text, capture_output=True, text=True)

    def test_a_game_it_cannot_play_fails_alone_naming_the_thing(self):
        games = [game(), game({**GOOD, "moves": ["tackle"]}), game({**GOOD, "ability": "emergencyexit"})]
        lines, timing = rustbin.run("run", games, "--record", binary=self.binary)
        self.assertEqual([line["error"] for line in lines],
                         [None, "move not modeled: tackle", "ability not modeled: emergencyexit"])
        self.assertGreater(len(lines[0]["states"]), 1)
        self.assertIn("games=3 ", timing)

    def test_an_effect_it_does_not_model_fails_only_the_games_that_use_it(self):
        binary = self.copied()
        path = binary.parent / rustbin.DATA_NAME
        data = json.loads(path.read_text())
        data["moves"]["earthquake"]["effects"] = {"something_new": True}
        path.write_text(json.dumps(data))
        other = {**GOOD, "moves": ["protect"]}
        lines, _ = rustbin.run("run", [game(), {**game(), "teams": [[other], [other]]}], "--record", binary=binary)
        self.assertIn("earthquake", lines[0]["error"])
        self.assertIn("something_new", lines[0]["error"])
        self.assertIsNone(lines[1]["error"])

    def test_the_binary_and_its_data_run_from_anywhere(self):
        done = self.call(self.copied(), json.dumps([game()]))
        self.assertEqual((done.returncode, json.loads(done.stdout)["error"]), (0, None))

    def test_missing_data_names_the_path_and_how_to_rebuild(self):
        binary = self.copied(data=False)
        done = self.call(binary, json.dumps([game()]))
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual(len(done.stderr.splitlines()), 1, done.stderr)
        self.assertIn(str(binary.parent / rustbin.DATA_NAME), done.stderr)
        self.assertIn("python3 -m champions.rustbin", done.stderr)

    def test_malformed_input_is_one_line(self):
        for text in ("[{", "{}", "[" * 100_000):
            done = self.call(self.binary, text)
            self.assertNotEqual(done.returncode, 0, text[:10])
            self.assertEqual(len(done.stderr.splitlines()), 1, done.stderr[:500])
            self.assertIn("malformed input", done.stderr)


if __name__ == "__main__":
    unittest.main()
