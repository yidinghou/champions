"""Log anything I saw (052): moves the engine doesn't have, items, the field, and the sixes I enter."""
import json
import tempfile
import unittest
from pathlib import Path

from champions.engine.effects_table import is_supported_move
from champions.engine.replay import restore
from champions.explore import api, entered
from champions.explore import play as P
from champions.explore import saved

SIX = ["Toxtricity Amped", "Staraptor", "Excadrill", "Garchomp", "Incineroar", "Sylveon"]
MISSING = "overdrive"


def started(folder=None, case="play-real"):
    pl = P.make_play(case=case)
    pl.floor, pl.iterations = 0, 200
    if folder:
        pl.case, pl.entered_dir = None, folder
    pl.post("/api/play/start", {"real": True, "closed": {"name": "Them", "species": SIX}})
    out = pl.post("/api/play/leads", {"leads": [[0, 1], [0, 2]]})
    return pl, out["game"]


def body(**x):
    return {"said": {}, "mega": {}, "order": [[1, 0]], "told": {}, "fixes": {}, "sends": {}, **x}


IDLE = {k: {"move": {"id": None}} for k in ("0,0", "0,1", "1,0", "1,1")}       # nobody does anything of their own


class LogAnything(unittest.TestCase):
    def setUp(self):
        self.assertFalse(is_supported_move(MISSING), "pick another move: the engine has this one now")
        self.pl, self.game = started()

    def tearDown(self):
        self.pl.drop()

    def post(self, name, request):
        return self.pl.post(f"/api/play/{name}", request)

    def after(self):
        return restore(self.pl.game.snaps[-1])

    def test_a_move_the_engine_does_not_have_does_only_what_i_say(self):
        mine = self.game["nodes"][-1]["board"][0][0]
        self.assertFalse(self.post("seen", {"species": "toxtricity-amped", "move": MISSING})["playable"])
        fixes = {"1,0": {"move": {"id": MISSING}, "0:0": {"hp": 50, "status": "par"}}}
        out = self.post("expect", body(fixes=fixes))
        step = next(s for s in out["steps"] if s["k"] == "move" and s["move"]["move"] == "Overdrive")
        self.assertTrue(step["unmodeled"])
        self.assertEqual(step["hits"][0]["dmg"], mine["hp"] - 50)
        self.assertEqual([m["hp"] for m in out["cards"][0]["mons"] if m["side"] == 0][1], self.game["nodes"][-1]["board"][0][1]["hp"])
        done = self.post("record", body(fixes=fixes))["game"]["nodes"][-1]
        self.assertEqual(done["engine"]["view"][0]["move"], "Overdrive")
        self.assertIsNone(done["engine"]["p"])
        self.assertEqual(self.after().mon(0, 0).status, "par")

    def test_the_saved_game_plays_again_to_the_same_end(self):
        fixes = {**IDLE, "1,0": {"move": {"id": MISSING}, "0:0": {"hp": 50, "item": False}, "field": {"weather": "rain", "sides": [{}, {"tailwind": True}]}},
                 "end": {"1:0": {"item": "leftovers"}}}
        self.post("record", body(fixes=fixes))
        self.post("record", body(fixes={**IDLE, "1,0": {"move": {"id": None, "failed": True}, "0:1": {"hp": 9}}}))
        self.assertTrue(saved.replays_to_the_same_end(json.loads(json.dumps(self.pl.game.record)), self.pl.game.snaps[-1], early=True))
        # and after a set is learned, which plays the whole game again with another stand-in
        self.post("seen", {"species": "toxtricity-amped", "move": "sludgebomb"})
        self.assertEqual(self.after().mon(0, 1).hp, 9)
        self.assertEqual(self.after().sides[1].conditions.get("tailwind"), 2)

    def test_a_move_it_has_can_be_said_to_have_failed(self):
        said = next(o["choice"] for o in self.game["now"]["menu"][0]["0"] if o["choice"].get("move") == "flamethrower")
        out = self.post("expect", body(said={"0,0": said}, order=[[0, 0]], fixes={"0,0": {"move": {"id": "flamethrower", "failed": True}}}))
        step = next(s for s in out["steps"] if s["k"] == "move" and s["user"] == [0, 0])
        self.assertTrue(step["failed"])
        self.assertEqual(step["hits"], [])
        mon = step["board"][0][0]
        flame = next(m for m in mon["moves"] if m["id"] == "flamethrower")
        self.assertEqual(flame["pp"], flame["max"] - 1)

    def test_items_field_and_flinch(self):
        fixes = {**IDLE, "1,0": {"move": {"id": MISSING}, "0:0": {"item": "focussash", "flinched": True},
                         "field": {"terrain": "psychic", "room": True, "sides": [{"stealthrock": True}, {"auroraveil": True}]}}}
        out = self.post("expect", body(fixes=fixes))
        card = out["cards"][0]
        me = next(m for m in card["mons"] if m["ref"] == "0:0")
        self.assertEqual((me["item"], me["flinched"]), ("focussash", True))
        arena = out["steps"][-1]["arena"]
        self.assertEqual((arena["terrain"]["id"], arena["room"]["id"]), ("psychic", "trickroom"))
        self.assertEqual([[c["id"] for c in s] for s in arena["sides"]], [["stealthrock"], ["auroraveil"]])
        off = {"1,0": {"move": {"id": MISSING}, "field": {"weather": "sun"}}, "end": {"field": {"weather": None}}}
        self.assertIsNone(self.post("expect", body(fixes=off))["steps"][-1]["arena"]["weather"])

    def test_a_move_it_used_stays_on_its_set_when_another_is_seen(self):
        """Rock Slide was only the stand-in's guess, and I logged it: a fifth name seen later can't push it out."""
        game = self.game                                     # Excadrill stands beside Toxtricity
        said = next(o["choice"] for o in game["now"]["menu"][1]["1"] if o["choice"].get("move") == "rockslide")
        self.post("record", body(said={"1,1": said}, order=[[1, 1]]))
        self.assertEqual(self.pl.closed.shown_moves("excadrill"), ["rockslide"])
        for move in ("brickbreak", "xscissor", "drillrun"):
            self.post("seen", {"species": "excadrill", "move": move})
        self.assertIn("rockslide", self.pl.closed.sheet("excadrill").spec["moves"])

    def test_what_it_refuses(self):
        for fix in ({"move": {"id": "nosuchmove"}}, {"move": "overdrive"}, {"field": {"weather": "fog"}}, {"field": {"sides": [{"x": True}]}},
                    {"0:0": {"item": "leek"}}, {"0:0": {"item": "nosuchitem"}}):
            with self.assertRaises(api.ApiError, msg=str(fix)):
                self.post("expect", body(fixes={"1,0": fix}))
        with self.assertRaises(api.ApiError):
            self.post("expect", body(fixes={"end": {"move": {"id": None}}}))

    def test_an_item_the_engine_cannot_play_stays_on_the_sheet(self):
        out = self.post("seen", {"species": "excadrill", "item": "metronome"})
        sheet = out["game"]["closed"]["species"]["excadrill"]
        self.assertEqual((sheet["seen"]["item"], sheet["playing"]["item"]), ("metronome", None))


class Entered(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "entered"

    def tearDown(self):
        self.tmp.cleanup()

    def only(self):
        files = list(self.dir.glob("*"))
        self.assertEqual(len(files), 1, files)
        return json.loads(files[0].read_text())

    def test_their_six_and_what_they_showed(self):
        pl, _ = started(self.dir)
        self.addCleanup(pl.drop)
        self.assertEqual([m["species"] for m in self.only()["team"]][:2], ["toxtricity-amped", "staraptor"])
        pl.post("/api/play/seen", {"species": "excadrill", "item": "focussash"})
        out = pl.post("/api/play/seen", {"species": "toxtricity-amped", "move": MISSING})
        self.assertEqual(out["entered"][0]["species"][2], "Excadrill")
        pl.post("/api/play/record", body())
        kept = self.only()
        self.assertEqual((kept["regulation"], kept["partial"], kept["games"][0]["turns"]), ("M-D", True, 1))
        sets = {m["species"]: m for m in kept["team"]}
        self.assertEqual((sets["excadrill"]["item"], sets["toxtricity-amped"]["moves"]), ("focussash", [MISSING]))
        pl.post("/api/play/finish", {"winner": 0})
        self.assertEqual(self.only()["games"][0]["result"], "won")
        # the same six in another order is the same file, with a second game
        pl.game.started -= 3600
        entered.keep(pl.closed, pl.game, self.dir)
        self.assertEqual([len(t["species"]) for t in entered.listed(self.dir)], [6])
        self.assertEqual(len(self.only()["games"]), 2)

    def test_a_case_keeps_nothing(self):
        pl, _ = started()
        self.addCleanup(pl.drop)
        pl.entered_dir = self.dir
        pl.post("/api/play/seen", {"species": "excadrill", "item": "focussash"})
        self.assertFalse(self.dir.exists())

    def test_entered_teams_are_not_offered_as_team_files(self):
        self.assertFalse([t for t in P.saved_teams() if "entered" in t["path"]])


if __name__ == "__main__":
    unittest.main()
