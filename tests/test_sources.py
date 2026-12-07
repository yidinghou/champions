"""Parser checks for champions.sources, on real saved pages (tests/fixtures, no network)."""
import gzip
import unittest
from pathlib import Path

from champions.sources import common, championslab, munchstats, pikalytics

FIXTURES = Path(__file__).parent / "fixtures"


def page(name):
    return gzip.decompress((FIXTURES / f"{name}.html.gz").read_bytes()).decode("utf-8")


class SourcesTests(unittest.TestCase):
    def test_key(self):
        self.assertEqual(common.key("Mr. Rime"), common.key("mr-rime"))
        self.assertEqual(common.key("Garchomp-Mega-Z"), "garchompmegaz")

    def test_munchstats_garchomp(self):
        html = page("munchstats-garchomp")
        e = munchstats.parse(html)
        self.assertEqual(list(e["moves"].items())[:3], [("Protect", 80.9), ("Power Gem", 42.7), ("Rock Slide", 39.3)])
        self.assertEqual(list(e["items"].items())[:2], [("Garchompite Z", 51.6), ("Life Orb", 22.1)])
        self.assertEqual(e["abilities"], {"Rough Skin": 96.7, "Sand Veil": 3.3})
        self.assertEqual(list(e["spreads"].items())[:2], [("2/32/0/0/0/32", 22.4), ("2/0/0/32/0/32", 21.4)])
        self.assertEqual(list(e["natures"].items())[:2], [("Modest", 40.3), ("Jolly", 26.2)])
        self.assertEqual((e["rank"], e["as_of"]), (6, "October 06, 2026 at 12:07 UTC"))
        self.assertEqual(e["teammate_ranks"][:3], ["Rillaboom", "Incineroar", "Sneasler"])
        # internal consistency: four moves per set, one item/ability/nature each
        self.assertLessEqual(sum(e["moves"].values()), 400)
        self.assertGreater(sum(e["moves"].values()), 300)
        for f in ("items", "abilities", "natures"):
            self.assertAlmostEqual(sum(e[f].values()), 100, delta=5, msg=f)

    def test_munchstats_roster(self):
        r = munchstats.roster(page("munchstats-garchomp"))
        self.assertEqual(len(r), 260)
        self.assertEqual(list(r.items())[:3], [("Rillaboom", 1), ("Sneasler", 2), ("Incineroar", 3)])

    def test_pikalytics_garchomp(self):
        e = pikalytics.parse(page("pikalytics-garchomp"))
        self.assertEqual(list(e["moves"].items())[:3], [("Dragon Claw", 66.7), ("Protect", 64.2), ("Rock Slide", 65.5)])
        self.assertEqual(list(e["teammates"])[:2], ["Rillaboom", "Heatran"])
        self.assertEqual(list(e["items"].items())[:2], [("Life Orb", 31.8), ("Garchompite Z", 28.4)])
        self.assertEqual(list(e["abilities"].items())[:2], [("Rough Skin", 97.0), ("Sand Veil", 1.7)])
        self.assertEqual(list(e["natures"].items())[:2], [("Jolly", 40.5), ("Adamant", 30.7)])
        self.assertEqual(list(e["spreads"].items())[:2], [("2/32/0/0/0/32", 30.8), ("2/0/0/32/0/32", 14.3)])
        self.assertEqual((e["usage"], e["winrate"]), (16.4, 48.0))
        self.assertAlmostEqual(sum(e["moves"].values()), 400, delta=10)
        self.assertAlmostEqual(sum(e["items"].values()), 100, delta=5)

    def test_pikalytics_index(self):
        html = page("pikalytics-index")
        ranks = pikalytics.index_ranks(html)
        self.assertEqual((ranks["Rillaboom"], ranks["Heatran"], len(ranks)), (1, 2, 48))
        self.assertEqual(len(pikalytics.roster(html)), 48)

    def test_championslab_meta(self):
        d = championslab.parse(page("championslab-meta"))
        self.assertEqual(len(d["usage"]), 20)
        self.assertEqual(d["usage"][0], {"rank": 1, "name": "Garchomp", "usage": 46.32, "winrate": 52.8})
        self.assertEqual(len(d["teams"]), 8)
        self.assertTrue(all(len(t["team"]) == 6 for t in d["teams"]))
        self.assertEqual(d["teams"][0]["player"], "LexiconVGC")

    def test_championslab_empty_page(self):
        d = championslab.parse("<html></html>")
        self.assertEqual((d["usage"], d["teams"]), ([], []))


if __name__ == "__main__":
    unittest.main()
