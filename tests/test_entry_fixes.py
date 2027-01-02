"""Typing a turn (054): one with no action this turn, its note, and no key that goes back."""
import json
import re
import unittest
from pathlib import Path

from champions.explore import api, saved
from champions.explore import play as P

STATIC = Path(__file__).resolve().parent.parent / "src/champions/explore/static"
NOTE = {"side": 1, "slot": 0, "name": "Tatsugiri Curly", "text": "failed"}


def body(**x):
    return {"said": {}, "mega": {}, "order": [], "told": {}, "fixes": {}, "sends": {}, **x}


class Tatsugiri(unittest.TestCase):
    def setUp(self):
        self.pl = P.make_play(case="play-entry-fixes")
        self.addCleanup(self.pl.drop)
        self.pl.floor, self.pl.iterations = 0, 200
        names = [c["name"] for c in self.pl.page_data()["vs"]["cards"]]
        self.pl.post("/api/play/start", {"real": True, "closed": {"name": "Them", "species": names}})
        ours = [s["species"] for s in self.pl.page_data()["team"]["sets"]]
        self.game = self.pl.post("/api/play/leads", {"leads": [[ours.index("primarina"), ours.index("garchomp")], [0, 1]]})["game"]

    def knocked_out(self, **x):
        said = next(o["choice"] for o in self.game["now"]["menu"][0]["0"]
                    if o["choice"].get("move") == "moonblast" and o["choice"]["target"] == [1, 1])
        return body(said={"0,0": said}, order=[[0, 0]], fixes={"0,0": {"1:1": {"hp": 0}}}, **x)

    def test_it_has_no_action_though_dondozo_is_knocked_out(self):
        self.assertEqual(sorted(self.game["now"]["menu"][1]), ["1"])
        cards = self.pl.post("/api/play/expect", self.knocked_out())["cards"]
        self.assertNotIn("1,0", [c["key"] for c in cards])
        self.assertTrue(next(m for m in self.pl.post("/api/play/expect", body())["cards"][0]["mons"] if m["ref"] == "1:0")["inside"])

    def test_a_note_is_kept_and_changes_nothing(self):
        out = self.pl.post("/api/play/record", self.knocked_out(notes=[NOTE]))["game"]
        self.assertEqual(out["nodes"][-1]["notes"], [NOTE])
        record = json.loads(json.dumps(self.pl.game.record))
        self.assertTrue(saved.replays_to_the_same_end(record, self.pl.game.snaps[-1], early=True))
        del record["turns"][0]["real"]["entered"]["notes"]
        self.assertTrue(saved.replays_to_the_same_end(record, self.pl.game.snaps[-1], early=True))
        self.assertEqual(self.pl.post("/api/play/reopen", {"turn": 1})["record"]["notes"], [NOTE])

    def test_a_note_that_is_not_one_is_refused(self):
        for bad in ("x", [{"side": 1}], [{**NOTE, "text": 3}], [{**NOTE, "side": 2}]):
            with self.assertRaises(api.ApiError):
                self.pl.post("/api/play/record", self.knocked_out(notes=bad))


class NoKeyGoesBack(unittest.TestCase):
    def test_only_a_press_of_the_button_does(self):
        new, pick = (STATIC / "new.js").read_text(), (STATIC / "pick.js").read_text()
        keys = re.search(r"function entryKey\(e\) \{.*?\n\}", new, re.S)[0]
        self.assertNotIn("entryBack", keys)
        self.assertNotIn("data-back", pick)
        self.assertNotIn("Shift ←", new)


if __name__ == "__main__":
    unittest.main()
