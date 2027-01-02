"""Spec 043: one step back from a turn with nothing logged (a wrong lead, a wrong send-in), whose ability Trace copied, and the
game so far as a file."""
import json
import unittest

from champions.engine.replay import restore
from champions.engine.rng import OpeningRng, TellingRng
from champions.engine.rng import Rng
from champions.explore import api, play, saved
from tests.rust_support import needs_rust

GARDEVOIR, GARCHOMP, ALAKAZAM, INCINEROAR = 0, 1, 2, 3           # my six
KEY = "trace|p1:gardevoir|0"


@needs_rust
class Back(unittest.TestCase):
    closed = False

    def setUp(self):
        self.pl = play.make_play(case="play-going-back")
        self.pl.floor, self.pl.iterations = 0, 200
        extra = {"closed": {"name": "Them", "species": ["Incineroar", "Garchomp", "Dragonite", "Farigiraf", "Sylveon", "Kingambit"]}} if self.closed else {}
        self.post("start", real=True, **extra)

    def tearDown(self):
        self.pl.drop()

    def post(self, name, **body):
        return self.pl.post(f"/api/play/{name}", body)

    def lead(self, mine, theirs=(0, 1)):
        return self.post("leads", leads=[list(mine), list(theirs)])["game"]

    def said(self, game, side, slot, move, **view):
        return next(o["choice"] for o in game["now"]["menu"][side][str(slot)]
                    if o["choice"].get("move") == move and all(o["view"].get(k) == v for k, v in view.items()))

    def ability(self, side, idx):
        return restore(self.pl.game.snaps[-1]).sides[side].team[idx].ability

    def quiet(self, game, **extra):
        """A turn where all four protect, or do nothing that hits."""
        moves = {f"{s},{sl}": self.said(game, s, sl, "protect") for s in (0, 1) for sl in (0, 1)
                 if any(o["choice"].get("move") == "protect" for o in game["now"]["menu"][s].get(str(sl), []))}
        return {"said": moves, **extra}

    def faint(self, game, side, idx):
        return self.post("record", **self.quiet(game, fixes={"end": {f"{side}:{idx}": {"hp": 0}}}))["game"]

    def replays(self):
        return saved.replays_to_the_same_end(self.pl.game.record, self.pl.game.snaps[-1], early=True)

    # -- the leads

    def test_back_from_turn_1_is_the_leads_as_they_were_named(self):
        game = self.lead((GARCHOMP, INCINEROAR), (2, 1))
        self.assertEqual(game["now"]["back"], {"kind": "leads", "label": "my last lead"})
        out = self.post("relead")
        self.assertEqual((out["leads"], out["game"]["now"]["kind"]), ([[GARCHOMP, INCINEROAR], [2, 1]], "leads"))
        game = self.lead((GARCHOMP, INCINEROAR), (0, 1))
        self.assertEqual([m["species"] for m in game["nodes"][0]["board"][1] if m["active"]], ["incineroar", "garchomp"])
        self.assertEqual(len(self.pl.game.nodes), 1)
        self.faint(game, 1, 0)
        with self.assertRaisesRegex(api.ApiError, "turn 1 first"):
            self.post("relead")

    # -- a send-in

    def test_a_send_in_is_asked_again_and_the_wrong_one_is_a_guess_again(self):
        game = self.lead((GARCHOMP, INCINEROAR))
        self.assertEqual(self.faint(game, 1, 0)["now"]["kind"], "sends")
        first = self.post("reveal", side=1, species="farigiraf")["index"]
        game = self.post("send", sends={"1,0": first})["game"]
        self.assertEqual(game["now"]["back"], {"kind": "send", "label": "who came in for Incineroar"})
        game = self.post("unsend")["game"]
        self.assertEqual((game["now"]["kind"], [q["for"] for q in game["now"]["sends"]]), ("sends", ["Incineroar"]))
        self.assertIn("farigiraf", [o.get("reveal") for o in game["now"]["sends"][0]["options"]])
        self.assertEqual(game["unseen"][1], [2, 3])
        self.assertTrue(self.replays())
        second = self.post("reveal", side=1, species="sylveon")["index"]
        game = self.post("send", sends={"1,0": second})["game"]
        self.assertEqual([m["species"] for m in sorted(game["nodes"][-1]["board"][1], key=lambda m: m.get("slot") or 0) if m["active"]],
                         ["sylveon", "garchomp"])
        self.assertTrue(self.replays())
        with self.assertRaisesRegex(api.ApiError, "turn 1 first"):
            self.post("relead")

    def test_a_turn_nobody_fainted_in_goes_back_to_that_turn(self):
        game = self.lead((GARCHOMP, INCINEROAR))
        game = self.post("record", **self.quiet(game))["game"]
        self.assertEqual(game["now"]["back"], {"kind": "turn", "turn": 1, "label": "turn 1"})
        with self.assertRaisesRegex(api.ApiError, "nobody was sent in"):
            self.post("unsend")

    # -- Trace

    def test_the_leads_trace_is_asked_told_and_taken_back(self):
        game = self.lead((GARDEVOIR, INCINEROAR))
        ask, = game["now"]["traces"]
        self.assertEqual((ask["key"], ask["name"], [(o["name"], o["ability"]) for o in ask["options"]]),
                         (KEY, "Gardevoir", [("Incineroar", "Intimidate"), ("Garchomp", "Rough Skin")]))
        for slot, ability in ((1, "roughskin"), (0, "intimidate")):
            game = self.post("trace", key=KEY, slot=slot)["game"]
            self.assertEqual((self.ability(0, 0), game["now"]["traces"]), (ability, []))
            self.assertEqual(game["now"]["back"], {"kind": "trace", "key": KEY, "label": "whose ability Gardevoir traced"})
        self.assertEqual(restore(self.pl.game.snaps[-1]).sides[1].team[1].stages["atk"], -2)       # mine and the traced Intimidate
        game = self.post("trace", key=KEY, slot=None)["game"]
        self.assertEqual((len(game["now"]["traces"]), game["now"]["back"]["kind"]), (1, "leads"))
        for bad in ({"key": KEY, "slot": 2}, {"key": KEY, "slot": True}, {"key": "trace|x|0", "slot": 0}):
            with self.assertRaises(api.ApiError):
                self.post("trace", **bad)
        self.post("record", **self.quiet(self.post("trace", key=KEY, slot=1)["game"]))
        self.assertTrue(self.replays())

    def test_a_trace_as_it_switches_or_mega_evolves_is_told_with_the_turn(self):
        game = self.lead((ALAKAZAM, GARCHOMP))
        self.assertEqual(game["now"]["traces"], [])
        body = self.quiet(game, mega={"0,0": True})
        ask, = self.post("expect", **body)["traces"]
        self.assertEqual((ask["key"], ask["told"]), ("trace|p1:alakazam|0", False))
        for slot, ability in ((0, "intimidate"), (1, "roughskin")):
            self.post("record", **body, told={ask["key"]: slot})
            self.assertEqual(self.ability(0, 0), ability)
            now = self.pl.game and self.pl.view(0)["now"]
            self.assertEqual((now["traces"], now["back"]["kind"]), ([], "turn"))               # told with the turn: back is the turn
            self.assertTrue(self.replays())
            self.post("reopen", turn=1)

    def test_a_send_in_that_traces_is_asked_as_the_turn_opens(self):
        game = self.lead((GARCHOMP, INCINEROAR))
        self.faint(game, 0, 0)
        index = self.post("reveal", side=0, species="gardevoir")["index"]
        game = self.post("send", sends={"0,0": index})["game"]
        self.assertEqual([t["key"] for t in game["now"]["traces"]], [KEY])
        self.assertEqual(game["now"]["back"]["kind"], "send")
        self.post("trace", key=KEY, slot=1)
        self.assertEqual(self.ability(0, index), "roughskin")
        self.assertTrue(self.replays())
        self.post("trace", key=KEY, slot=None)
        self.assertEqual(self.post("unsend")["game"]["now"]["kind"], "sends")

    def test_one_foe_to_trace_is_not_asked(self):
        game = self.lead((GARDEVOIR, INCINEROAR))
        self.post("trace", key=KEY, slot=1)
        self.assertEqual(TellingRng({}).draws, [])
        from champions.engine.teams import build_battle
        from champions.engine.game import open_battle
        battle = build_battle([self.pl.team["team"][:4], self.pl.vs["team"][:1]], 1, rng=OpeningRng(1))
        open_battle(battle, 1)
        self.assertEqual((battle.sides[0].team[0].ability, battle.rng.draws), ("intimidate", []))

    def test_an_untold_opening_is_the_seeds_own(self):
        a, b = Rng(7), OpeningRng(7)
        self.assertEqual([a.randint(1, 100) for _ in range(20)], [b.randint(1, 100) for _ in range(20)])

    # -- the file

    def test_the_game_so_far_as_a_file(self):
        import tempfile
        from pathlib import Path
        game = self.lead((GARDEVOIR, INCINEROAR))
        with self.assertRaisesRegex(api.ApiError, "no turn"):
            self.post("download")
        game = self.post("trace", key=KEY, slot=1)["game"]
        self.post("record", **self.quiet(game))
        out = self.post("download")
        self.assertTrue(out["name"].endswith("-unfinished.json"))
        self.assertEqual((out["data"]["told"], out["data"]["play"]["result"], len(out["data"]["turns"])), ({KEY: 1}, "unfinished", 1))
        self.assertEqual(self.pl.game.saved, None)                                     # the game goes on, and no file is written
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / out["name"]).write_text(json.dumps(out["data"]))
            (_, data), = saved.load(folder)
            if not self.closed:                                    # a closed sheet's search draws their sets: it isn't rerun
                self.assertIsNone(saved.drifted(data))


@needs_rust
class BackOnAClosedSheet(Back):
    closed = True

    def test_what_a_wrong_lead_showed_goes_with_it(self):
        self.lead((GARCHOMP, INCINEROAR))
        self.post("seen", species="garchomp", move="dragonclaw")
        self.post("relead")
        self.assertEqual(self.pl.closed.events, [])
        self.assertEqual(self.lead((GARCHOMP, INCINEROAR), (2, 3))["now"]["kind"], "record")


class AgainstTheEngine(unittest.TestCase):
    @needs_rust
    def test_a_game_against_the_engine_is_a_file_too(self):
        pl = play.make_play(case="play-mechanics-1")
        pl.floor, pl.iterations = 0, 200
        pl.post("/api/play/start", {"bring": [0, 1, 2, 3]})
        out = pl.post("/api/play/download", {})
        pl.drop()
        self.assertEqual((len(out["data"]["turns"]), out["data"]["play"]["result"], "told" in out["data"]), (5, "unfinished", False))


class TheWalk(unittest.TestCase):
    def test_the_case_opens_playing_itself_only_when_asked(self):
        from champions.explore import play
        from champions.explore.play_cli import opens_at
        case = play.load_case("play-going-back")
        self.assertEqual((opens_at(case), opens_at(case, walk=True), opens_at({"preplay": [1]}, walk=True)),
                         ("", "?walk=1", "open?sheet=engine&walk=1"))
        known = {"type", "draft", "press", "times", "ctrl", "back", "click", "check", "see", "not", "note"}
        areas = {"line", "box", "tiles", "back", "log", "top", "theirs", "mine"}
        for step in case["walk"]:
            self.assertLessEqual(set(step), known)
            self.assertLessEqual({*step.get("see", {}), *step.get("not", {})}, areas)
        self.assertTrue(play.make_play(case="play-going-back").page_data()["case"]["walk"])


if __name__ == "__main__":
    unittest.main()
