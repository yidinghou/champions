"""Log anything I saw (052): moves the engine doesn't have, items, the field, and the sixes I enter."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from champions.engine.effects_table import MOVES, is_supported_move
from champions.engine.replay import restore
from champions.engine.teams import moves_data
from champions.explore import api, entered
from champions.explore import play as P
from champions.explore import saved

SIX = ["Toxtricity Amped", "Staraptor", "Excadrill", "Garchomp", "Incineroar", "Sylveon"]
MISSING = "uproar"           # the engine has every move now (053), so these tests take this one away from it


def without(test):
    """The engine as if it didn't have MISSING."""
    patch = mock.patch.dict(MOVES)
    patch.start()
    test.addCleanup(patch.stop)
    del MOVES[MISSING]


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
        without(self)
        self.assertFalse(is_supported_move(MISSING))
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
        step = next(s for s in out["steps"] if s["k"] == "move" and s["move"]["move"] == "Uproar")
        self.assertTrue(step["unmodeled"])
        self.assertEqual(step["hits"][0]["dmg"], mine["hp"] - 50)
        self.assertEqual([m["hp"] for m in out["cards"][0]["mons"] if m["side"] == 0][1], self.game["nodes"][-1]["board"][0][1]["hp"])
        done = self.post("record", body(fixes=fixes))["game"]["nodes"][-1]
        self.assertEqual(done["engine"]["view"][0]["move"], "Uproar")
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

    def test_a_field_effect_said_at_the_end_has_this_turn_counted(self):
        up = {"weather": "rain", "terrain": "grassy", "room": True, "sides": [{}, {"tailwind": True, "reflect": True}]}
        counts = []
        for key in ("1,0", "end"):
            pl, _ = started()
            self.addCleanup(pl.drop)
            fixes = {k: dict(v) for k, v in IDLE.items()}
            fixes.setdefault(key, {})["field"] = up
            pl.post("/api/play/record", body(fixes=fixes))
            b = restore(pl.game.snaps[-1])
            counts.append((b.arena["weather_turns"], b.arena["terrain_turns"], b.arena["trick_room"],
                           b.sides[1].conditions["tailwind"], b.sides[1].conditions["reflect"]))
        self.assertEqual(counts, [(4, 4, 4, 3, 4)] * 2)

    def test_sleep_talk_and_snore_do_not_wake_their_user(self):
        self.post("record", body(fixes={**IDLE, "1,0": {"move": {"id": None}, "1:0": {"status": "slp"}}}))
        for move, status in (("sleeptalk", "slp"), ("snore", "slp"), (MISSING, None)):
            if move == MISSING or moves_data().get(move):
                out = self.post("expect", body(fixes={**IDLE, "1,0": {"move": {"id": move}}}))
                self.assertEqual(next(m for m in out["cards"][0]["mons"] if m["ref"] == "1:0")["status"], status, move)

    def test_the_review_scores_only_what_was_really_used(self):
        """A stand-in's score isn't mine, and a move of theirs that only failed keeps the chance MCTS gave it."""
        menu, result = self.game["now"]["menu"], {}
        running = self.pl.game.entry["search"]
        stop = running.stop
        running.stop = lambda: result.setdefault("it", stop())
        col = max(running.stop().cols, key=lambda c: c.p)
        row = max(result["it"].rows, key=lambda r: r.n)
        theirs = {f"1,{c.slot}": c.to_dict() for c in col.choices}
        said = {**theirs, **{f"0,{c.slot}": c.to_dict() for c in row.choices}}
        self.assertTrue(menu)
        move = next(c for c in theirs.values() if c.get("move"))
        failed = {f"1,{move['slot']}": {"move": {"id": move["move"], "failed": True}}}
        order = [[1, move["slot"]]]
        node = self.post("record", body(said=said, order=order, fixes=failed))["game"]["nodes"][-1]
        self.assertEqual((node["engine"]["p"], node["engine"]["moved"]), (col.p, True))
        self.assertIsNotNone(node["reveal"]["yours"])
        self.assertIsNotNone(self.pl.game.analysis[-1]["mine"])

    def test_a_stand_in_for_my_move_has_no_score(self):
        fixes = {"0,0": {"move": {"id": None}}}
        running, seen = self.pl.game.entry["search"], {}
        stop = running.stop
        running.stop = lambda: seen.setdefault("it", stop())
        reveal = self.pl._reveal
        self.pl._reveal = lambda battle, result, entry, mine, col: seen.update(mine=mine) or reveal(battle, result, entry, mine, col)
        node = self.post("record", body(order=[[0, 0]], fixes=fixes))["game"]["nodes"][-1]
        self.assertIsNone(seen["mine"])
        self.assertIsNone(node["reveal"]["yours"])
        self.assertIsNone(self.pl.game.analysis[-1]["mine"])

    def test_what_it_refuses(self):
        for fix in ({"move": {"id": "nosuchmove"}}, {"move": MISSING}, {"field": {"weather": "fog"}}, {"field": {"sides": [{"x": True}]}},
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
        without(self)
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

    def test_a_file_it_cannot_read_is_left_as_it_is(self):
        pl, _ = started(self.dir)
        self.addCleanup(pl.drop)
        path = next(self.dir.glob("*.json"))
        whole = path.read_text()
        for text in (f"<<<<<<< HEAD\n{whole}=======\n{whole}>>>>>>> other\n", "{}", "[]", '{"games": [{}]}'):
            path.write_text(text)
            with contextlib.redirect_stderr(io.StringIO()) as err:
                out = pl.post("/api/play/seen", {"species": "excadrill", "item": "focussash"})      # the game goes on
            self.assertIn("game", out)
            self.assertIn(path.name, err.getvalue())
            self.assertEqual(path.read_text(), text)

    def test_a_case_keeps_nothing(self):
        pl, _ = started()
        self.addCleanup(pl.drop)
        pl.entered_dir = self.dir
        pl.post("/api/play/seen", {"species": "excadrill", "item": "focussash"})
        self.assertFalse(self.dir.exists())

    def test_entered_teams_are_not_offered_as_team_files(self):
        self.assertFalse([t for t in P.saved_teams() if "entered" in t["path"]])


class Clicks(unittest.TestCase):
    def test_refusals_are_ranked_by_their_reason(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("clicks", Path(__file__).resolve().parent.parent / "scripts" / "clicks.py")
        clicks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(clicks)
        line = {"kind": "line", "how": "refused", "turn": 1}
        rows = [{**line, "typed": "zard", "read": "“zard”: which side?"}, {**line, "typed": "chomp", "read": "“chomp”: which side?"},
                {**line, "typed": "zard rs", "read": "whom?"}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            path.write_text("\n".join(json.dumps(r) for r in [*rows, {"kind": "line", "how": "logged", "text": "zard rs chomp"}]))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                clicks.everything(tmp)
                clicks.main(path)
        self.assertRegex(out.getvalue(), r"2  “…”: which side\?   e\.g\. 'chomp'")
        self.assertIn("refused: whom? · typed 'zard rs'", out.getvalue())


if __name__ == "__main__":
    unittest.main()
