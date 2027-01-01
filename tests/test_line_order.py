"""Spec 044: each action's card says every move's priority as that action began, which is what places a line typed late;
and the order of the record is the order the turn is played in, whatever the Speeds."""
import shutil
import subprocess
import unittest
from pathlib import Path

from champions.explore import play
from tests.rust_support import needs_rust

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Places(unittest.TestCase):
    def test_a_line_goes_by_priority_then_as_entered(self):
        out = subprocess.run(["node", str(ROOT / "tests/js/order.test.mjs")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        self.assertIn("order: ok", out.stdout)


@needs_rust
class Order(unittest.TestCase):
    def setUp(self):
        self.pl = play.make_play(case="play-line-order")
        self.pl.floor, self.pl.iterations = 0, 200
        self.pl.post("/api/play/start", {"real": True})

    def tearDown(self):
        self.pl.drop()

    def turn(self, mine, moves, order):
        """mine: my leads; theirs are Garchomp and Farigiraf. moves: {"side,slot": move}."""
        game = self.pl.post("/api/play/leads", {"leads": [mine, [1, 3]]})["game"]
        said = {k: next(o["choice"] for o in game["now"]["menu"][int(k[0])][k[2]] if o["choice"].get("move") == mv) for k, mv in moves.items()}
        return self.pl.post("/api/play/expect", {"said": said, "order": order})

    def test_priorities_are_the_moves_own_with_pranksters(self):
        out = self.turn([1, 2], {"0,0": "fakeout", "0,1": "tailwind", "1,1": "trickroom"}, [])       # Incineroar, Whimsicott
        first = out["cards"][0]["priority"]
        self.assertEqual((first["0,0"]["fakeout"], first["0,0"]["flareblitz"]), (3, 0))
        self.assertEqual((first["0,1"]["tailwind"], first["0,1"]["moonblast"]), (1, 0))
        self.assertEqual((first["1,1"]["trickroom"], first["1,1"]["protect"]), (-7, 4))

    def test_the_record_plays_in_the_order_it_was_put_in(self):
        moves = {"0,0": "rockslide", "0,1": "flareblitz", "1,0": "rockslide", "1,1": "psychic"}         # Garchomp, Incineroar
        for order in ([[1, 1], [0, 1], [0, 0], [1, 0]], [[0, 1], [1, 0], [1, 1], [0, 0]]):
            out = self.turn([0, 1], moves, order)
            acted = [[a["side"], a["slot"]] for a in out["order"]]
            self.assertEqual(acted, [o for o in order if o in acted])
            self.assertGreaterEqual(len(acted), 3)
            self.pl.post("/api/play/relead", {})
