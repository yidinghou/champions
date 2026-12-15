"""Spec 029: a search that draws Player 2's sets each iteration. One set at weight 1 is the search without sets, a move
in only some sets is searched in those and says how often, and a set the engine can't play is named."""
import unittest

from champions import rustbin
from champions.solver import native
from tests.rust_support import needs_rust

THEIRS = {"species": "garchomp", "ability": "roughskin", "nature": "jolly", "sp": "2/32/0/0/0/32",
          "moves": ["earthquake", "rockslide", "protect", "dragonclaw"]}
OTHER = {"species": "garchomp", "ability": "roughskin", "nature": "adamant", "sp": "32/32/2/0/0/0",
         "moves": ["earthquake", "rockslide", "protect", "stoneedge"]}
TEAMS = [[{"species": "charizard", "ability": "blaze", "nature": "modest", "sp": "2/0/0/32/0/32",
           "moves": ["heatwave", "airslash", "protect", "solarbeam"]},
          {"species": "incineroar", "ability": "intimidate", "nature": "careful", "sp": "32/2/0/0/32/0",
           "moves": ["fakeout", "flareblitz", "partingshot", "knockoff"]},
          {"species": "sylveon", "ability": "pixilate", "nature": "modest", "sp": "32/0/0/32/2/0",
           "moves": ["hypervoice", "protect", "moonblast", "calmmind"]}],
         [THEIRS,
          {"species": "incineroar", "ability": "intimidate", "nature": "adamant", "sp": "32/32/0/0/2/0",
           "moves": ["fakeout", "flareblitz", "partingshot", "protect"]},
          {"species": "sylveon", "ability": "pixilate", "nature": "calm", "sp": "32/0/2/0/32/0",
           "moves": ["hypervoice", "protect", "moonblast", "quickattack"]}]]


def search(sets):
    item = {"engine": "slot", "teams": TEAMS, "seed": 3, "iterations": 400, "mcts_seed": 5}
    if sets is not None:
        item["sets"] = sets
    (line,), _ = rustbin.run("mcts", [item], binary=rustbin.BINARY)
    return line


def without(v, drop):
    if isinstance(v, dict):
        return {k: without(x, drop) for k, x in v.items() if k not in drop}
    if isinstance(v, list):
        return [without(x, drop) for x in v]
    return v


@needs_rust
class DrawnSets(unittest.TestCase):
    def test_one_set_at_weight_one_is_the_search_without_sets(self):
        plain, drawn = search(None), search([[{"w": 1, "set": THEIRS}], None, None])
        self.assertEqual(without(drawn, {"seconds", "in_set"}), without(plain, {"seconds"}))
        self.assertTrue(all(x == 1.0 for x in drawn["slots"][1][0]["in_set"]))

    def test_a_move_in_some_sets_is_searched_in_those_and_says_how_often(self):
        line = search([[{"w": 3, "set": THEIRS}, {"w": 1, "set": OTHER}], None, None])
        slot = line["slots"][1][0]
        share = {}
        for c, p in zip(slot["options"], slot["in_set"]):
            if c.get("move"):
                share[c["move"]] = max(share.get(c["move"], 0), p)
        self.assertEqual(share["earthquake"], 1.0)
        self.assertAlmostEqual(share["dragonclaw"], 0.75, delta=0.08)
        self.assertAlmostEqual(share["stoneedge"], 0.25, delta=0.08)
        self.assertNotIn("in_set", line["slots"][0][0])          # my side is known

    def test_the_same_seed_gives_the_same_draws(self):
        sets = [[{"w": 3, "set": THEIRS}, {"w": 1, "set": OTHER}], None, None]
        self.assertEqual(without(search(sets), {"seconds"}), without(search(sets), {"seconds"}))

    def test_a_set_the_engine_cant_play_is_named(self):
        line = search([[{"w": 1, "set": {**THEIRS, "moves": ["notamove"]}}], None, None])
        self.assertIn("set 1 of garchomp", line["error"])

    def test_the_result_reads_in_set_per_choice(self):
        result = native._slot_result(search([[{"w": 3, "set": THEIRS}, {"w": 1, "set": OTHER}], None, None]))
        self.assertTrue(all(len(p.in_set) == len(p.choices) for p in result.cols))
        self.assertIsNone(result.rows[0].in_set)


if __name__ == "__main__":
    unittest.main()
