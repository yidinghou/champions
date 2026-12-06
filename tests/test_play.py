"""Play against the engine: the team file, the bring, the menu and the lock-in, through the endpoints."""
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from champions.engine.actions import Move, Switch
from champions.engine.recorder import record_start
from champions.engine.replay import restore
from champions.explore import api, cases, edit, play
from champions.explore.server import Explorer, serve
from champions.solver import actions, slot
from tests.rust_support import needs_rust

FAST = 300                  # the engine's iterations in these tests


def fresh(case="play-tour", iterations=FAST, **kw):
    """A play session on a copy of the case's team, writing into a temp directory."""
    session = play.make_play(case=case, **kw)
    session.iterations = iterations
    session.searches = play.Searches()
    session.team_path = Path(tempfile.mkdtemp()) / "team.json"
    return session


class Rules(unittest.TestCase):
    def test_the_draw_follows_the_seed_rule(self):
        self.assertAlmostEqual(__import__("random").Random(play.turn_seed(1, 1)).random(), 0.5812, places=4)
        self.assertEqual(slot.plays([0.5, 0.5], play.turn_seed(1, 1)), (1, 2))        # 0.5812 passes the first 0.5
        self.assertEqual(slot.plays([0.7, 0.3], play.turn_seed(1, 1)), (0, 1))        # 0.3 is under half of 0.7
        self.assertEqual(slot.plays([0.4, 0.6], 5), slot.plays([0.4, 0.6], 5))

    def test_a_team_file_is_checked_when_the_command_starts(self):
        with tempfile.TemporaryDirectory() as d:
            for count in (3, 7):
                path = Path(d) / f"{count}.json"
                path.write_text(json.dumps({"team": [{}] * count}))
                with self.assertRaisesRegex(play.PlayError, f"{count}.json.*4 to 6"):
                    play.read_team(path)

    def test_vs_names_a_team_with_or_without_its_number(self):
        for name in ("02-joeux9", "joeux9"):
            self.assertEqual(play.find_team(name).name, "02-joeux9.json")
        with self.assertRaisesRegex(play.PlayError, "teams: 01-lexiconvgc"):
            play.find_team("nobody")
        self.assertEqual(play.draw_team(1), play.draw_team(1))

    def test_the_explorer_says_where_a_play_case_opens(self):
        with self.assertRaisesRegex(cases.CaseError, "play-tour is a play case: open it with champions play --case play-tour"):
            cases.load_case("play-tour")

    def test_a_menu_pair_is_refused_in_the_engines_words(self):
        battle = restore(fresh().start({"bring": [1, 0, 3, 4]})["state"])
        both = [Switch(0, 0, 2), Switch(0, 1, 2)]
        self.assertIn("switch to", actions.refusal(battle, both))
        self.assertNotIn(both, actions.joint_actions(battle, 0))


class Team(unittest.TestCase):
    def test_save_keeps_every_other_field_and_the_key_order(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "mine.json"
            original = json.loads(Path("teams/meta/01-lexiconvgc.json").read_text())
            path.write_text(json.dumps(original, indent=1))
            sets = json.loads(json.dumps(original["team"]))
            sets[4]["moves"][3] = "doubleedge"
            play.save_team(path, sets)
            after = json.loads(path.read_text())
            self.assertEqual(list(after), list(original))
            self.assertEqual({k: v for k, v in after.items() if k != "team"},
                             {k: v for k, v in original.items() if k != "team"})
            self.assertEqual(after["team"], sets)
            self.assertEqual([p.name for p in Path(d).iterdir()], ["mine.json"])       # no temp file left

    def test_a_failed_write_leaves_the_file_whole(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "mine.json"
            path.write_text('{"team": [], "name": "x"}')
            with mock.patch("os.replace", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    play.save_team(path, [{"species": "x"}])
            self.assertEqual(json.loads(path.read_text()), {"team": [], "name": "x"})
            self.assertEqual([p.name for p in Path(d).iterdir()], ["mine.json"])

    def test_check_and_save_speak_the_editors_words(self):
        session = fresh()
        sets = json.loads(json.dumps(session.team["team"]))
        sets[4]["moves"][3] = "lastrespects"
        self.assertEqual(session.check({"sets": sets})["problems"], ["move not modeled: lastrespects"])
        with self.assertRaisesRegex(api.ApiError, "move not modeled: lastrespects"):
            session.save({"sets": sets})
        self.assertFalse(session.team_path.exists())
        sets[4]["moves"][3] = "doubleedge"
        self.assertEqual(session.save({"sets": sets}), {"saved": play.shown(session.team_path)})
        self.assertEqual(json.loads(session.team_path.read_text())["team"][4]["moves"][3], "doubleedge")

    def test_an_unknown_species_opens_the_team_with_the_problem_shown(self):
        session = fresh()
        session.team = {"team": [{**s} for s in session.team["team"]]}
        session.team["team"][0]["species"] = "notamon"
        self.assertEqual(session.page_data()["team"]["problems"], ["unknown species: notamon"])

    def test_the_case_is_never_written_and_a_saved_team_comes_back(self):
        case = Path("cases/play-tour.json")
        before = case.read_bytes()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(play, "PLAY_DIR", Path(d)):
            session = play.make_play(case="play-tour")
            self.assertEqual(session.team_path, Path(d) / "play-tour.json")
            sets = json.loads(json.dumps(session.team["team"]))
            sets[4]["moves"][3] = "doubleedge"
            session.save({"sets": sets})
            self.assertEqual(play.make_play(case="play-tour").page_data()["team"]["sets"][4]["moves"][3], "doubleedge")
        self.assertEqual(case.read_bytes(), before)

    def test_bring_is_four_different_of_the_team(self):
        session = fresh()
        for bad in ([0, 1, 2], [0, 0, 1, 2], [0, 1, 2, 9], "0123", None, [0, 1, 2, True]):
            with self.assertRaises(api.ApiError, msg=bad):
                session.start({"bring": bad})
        reply = session.start({"bring": [1, 0, 3, 4]})
        self.assertEqual([m["species"] for m in reply["board"][0]], ["grimmsnarl", "charizard", "archaludon", "basculegion-male"])
        self.assertEqual([m["species"] for m in reply["board"][1]], ["charizard", "farigiraf", "garchomp", "incineroar"])
        self.assertEqual(session.page_data()["vs"]["bring"], [0, 1, 3, 4])

    def test_a_case_only_hp_is_kept(self):
        reply = fresh("play-back-order").start({"bring": [1, 0, 3, 4]})
        self.assertEqual(reply["board"][0][0]["hp"], 1)


@needs_rust
class Turn(unittest.TestCase):
    def setUp(self):
        self.session = fresh()
        self.start = self.session.start({"bring": [1, 0, 3, 4]})

    def think(self, session=None, state=None):
        return (session or self.session).think({"state": state or self.start["state"], "seed": 1})

    def pick(self, thought, *wanted):
        """The menu's choices that read (slot, move name, target, mega) or (slot, switch name)."""
        out = []
        for slot, name, *rest in wanted:
            for o in thought["menu"][slot]:
                v = o["view"]
                if (v.get("move") or v.get("switch")) == name and (not rest or (v.get("target"), v["mega"]) == tuple(rest)):
                    out.append(o["choice"])
                    break
            else:
                self.fail(f"no {name} in the menu")
        return out

    def test_the_menu_is_the_engines_and_the_pairs_are_the_legal_ones(self):
        thought = self.think()
        battle = restore(self.start["state"])
        per_slot = [per for _, per in sorted(actions.slot_choices(battle, 0).items())]
        self.assertEqual([[o["choice"] for o in slot] for slot in thought["menu"]],
                         [[c.to_dict() for c in per] for per in per_slot])
        legal = {tuple(c.to_dict().items().__repr__() for c in combo) for combo in actions.joint_actions(battle, 0)}
        pairs = {tuple(repr(per[k].to_dict().items()) for per, k in zip(per_slot, ks)) for ks in thought["pairs"]}
        self.assertEqual(pairs, legal)
        self.assertEqual(len(thought["pairs"]), 158)

    def test_every_option_is_a_real_option_with_no_expected_tag(self):
        thought = self.think()
        self.assertTrue(all("expected" not in o for slot in thought["menu"] for o in slot))
        for name in ("Light Screen", "Reflect", "Weather Ball", "Solar Beam"):          # 015's search cut these
            self.assertTrue(any(o["view"].get("move") == name for slot in thought["menu"] for o in slot))

    def test_a_pick_outside_the_menu_or_the_pairs_is_refused(self):
        thought = self.think()
        state = self.start["state"]
        with self.assertRaisesRegex(api.ApiError, "isn't one of your choices"):
            self.session.lock({"search": thought["search"], "state": state,
                               "row": [{"side": 0, "slot": 0, "move": "surf", "target": [1, 0]}] + self.pick(thought, (1, "Protect"))})
        both = self.pick(thought, (0, "Archaludon"))
        both += [dict(both[0], slot=1)]
        with self.assertRaisesRegex(api.ApiError, "Both can't switch to Archaludon"):
            self.session.lock({"search": thought["search"], "state": state, "row": both})
        with self.assertRaisesRegex(api.ApiError, "choose once"):
            self.session.lock({"search": thought["search"], "state": state, "row": both[:1]})
        self.assertEqual(len(self.session.searches), 1)                  # a refusal keeps the search
        with self.assertRaisesRegex(api.ApiError, "another position"):
            self.session.lock({"search": thought["search"], "state": {"x": 1}, "row": both})

    def test_the_engine_never_sees_my_pick(self):
        results = []
        for picks in (((0, "Fake Out", "Charizard", False), (1, "Protect")),
                      ((0, "Light Screen"), (1, "Flamethrower", "Farigiraf", True))):
            session = fresh()
            thought = self.think(session)
            reply = session.lock({"search": thought["search"], "state": self.start["state"],
                                  "row": self.pick(thought, *picks)})
            results.append((reply["engine"]["choices"], reply["engine"]["p"], [o["p"] for o in reply["reveal"]["options"]]))
        self.assertEqual(results[0], results[1])

    def test_a_lock_in_plays_the_turn_and_says_what_the_engine_thought(self):
        thought = self.think()
        row = self.pick(thought, (0, "Fake Out", "Charizard", False), (1, "Protect"))
        reply = self.session.lock({"search": thought["search"], "state": self.start["state"], "row": row})
        self.assertEqual(reply["turn"], 1)
        self.assertEqual(reply["thought"]["stopped_by"], "fixed")
        self.assertEqual(reply["thought"]["iterations"], FAST)
        self.assertEqual(reply["record"]["seed"], play.turn_seed(1, 1))
        self.assertEqual(len(self.session.searches), 0)                  # dropped once locked
        self.assertEqual(sum(1 for o in reply["reveal"]["options"] if o["played"]), 1)
        self.assertEqual(reply["engine"]["choices"], reply["record"]["col"])
        self.assertGreaterEqual(reply["engine"]["contenders"], 1)
        self.assertGreater(reply["engine"]["p"], 0)
        with self.assertRaisesRegex(api.ApiError, "gone"):
            self.session.lock({"search": thought["search"], "state": self.start["state"], "row": row})

    def test_my_pick_and_its_played_column_are_marked_in_the_matrix(self):
        thought = self.think()
        row = self.pick(thought, (0, "Light Screen"), (1, "Protect"))
        reply = self.session.lock({"search": thought["search"], "state": self.start["state"], "row": row})
        table = reply["reveal"]["table"]
        self.assertLessEqual(len(table["rows"]) - (table["played"]["row"] >= 6), 7)
        self.assertEqual(table["rows"][table["played"]["row"]]["choices"], row)
        self.assertEqual(table["cols"][table["played"]["col"]]["choices"], reply["engine"]["choices"])
        self.assertEqual(len(table["cells"]), len(table["rows"]))
        self.assertEqual(len(table["cells"][0]), len(table["cols"]))
        self.assertEqual(len(table["tries"][0]), len(table["cols"]))

    def test_the_page_starts_one_search_at_a_time(self):
        first, second = self.think(), self.think()
        self.assertEqual(len(self.session.searches), 1)
        with self.assertRaisesRegex(api.ApiError, "gone"):
            self.session.lock({"search": first["search"], "state": self.start["state"], "row": []})
        self.assertIn(second["search"], self.session.searches.items)

    def play_on(self, state, record):
        """One turn from `state` with my first legal pair; a replacement, if asked for, is my first option."""
        thought = self.think(state=state["state"])
        row = [thought["menu"][s][k]["choice"] for s, k in enumerate(thought["pairs"][0])]
        reply = self.session.lock({"search": thought["search"], "state": state["state"], "row": row})
        turn = {k: reply["record"][k] for k in ("row", "col", "iterations")}
        if reply["replace"]:
            pick = reply["replace"]["options"][0]["pick"]
            reply = {**reply, **self.session.replace({"state": reply["state"], "pick": pick})}
            turn["replace"] = pick
        record["turns"].append(turn)
        return reply

    def test_a_finished_game_replays_to_the_same_turns_and_mixes(self):
        record = {"seed": 1, "teams": self.start["teams"], "turns": []}
        state, played = self.start, []
        for _ in range(4):
            if state["winner"] is not None:
                break
            state = self.play_on(state, record)
            played.append(state["state"])
        again = list(play.replay(record))
        self.assertEqual([r["state"] for r, _ in again], played)

    def test_a_record_missing_a_replacement_pick_is_reported(self):
        record = {"seed": 1, "teams": self.start["teams"], "turns": []}
        state = self.start
        for _ in range(8):
            state = self.play_on(state, record)
            if "replace" in record["turns"][-1] or state["winner"] is not None:
                break
        if "replace" not in record["turns"][-1]:
            self.skipTest("nobody of mine fainted with someone waiting in these turns")
        del record["turns"][-1]["replace"]
        with self.assertRaisesRegex(ValueError, "waited on a replacement pick"):
            list(play.replay(record))

    def test_think_refuses_a_state_that_waits_on_my_pick(self):
        session = fresh("play-back-order", iterations=4000)          # the case's own count: its draw faints Grimmsnarl
        start = session.start({"bring": [1, 0, 3, 4]})
        thought = session.think({"state": start["state"], "seed": 1})
        row = [per[k]["choice"] for per, k in zip(thought["menu"], (next(i for i, o in enumerate(thought["menu"][0]) if o["view"].get("move") == "Light Screen"),
                                                                       next(i for i, o in enumerate(thought["menu"][1]) if o["view"].get("move") == "Protect" and not o["view"]["mega"])))]
        reply = session.lock({"search": thought["search"], "state": start["state"], "row": row})
        self.assertEqual(reply["replace"]["slots"], [0])
        names = [o["view"][0]["switch"] for o in reply["replace"]["options"]]
        self.assertEqual(names, ["Archaludon", "Basculegion Male"])
        with self.assertRaisesRegex(api.ApiError, "choose who comes in first"):
            session.think({"state": reply["state"], "seed": 1})
        done = session.replace({"state": reply["state"], "pick": reply["replace"]["options"][1]["pick"]})
        self.assertEqual(done["after"][0][4 - 1]["name"], "Basculegion Male")
        again = session.think({"state": done["state"], "seed": 1})
        self.assertTrue(again["menu"])

    def test_a_live_search_waits_out_the_floor(self):
        session = fresh(iterations=None, floor=0.6)
        thought = self.think(session)
        row = self.pick(thought, (0, "Fake Out", "Charizard", False), (1, "Protect"))
        started = time.monotonic()
        reply = session.lock({"search": thought["search"], "state": self.start["state"], "row": row})
        self.assertGreaterEqual(time.monotonic() - started, 0.5)
        self.assertEqual(reply["thought"]["stopped_by"], "you")
        self.assertGreater(reply["thought"]["iterations"], 0)
        self.assertGreater(reply["thought"]["tree_mb"], 0)

    def test_a_search_left_running_stops_at_the_cap_and_a_late_lock_in_answers_at_once(self):
        session = fresh(iterations=None, floor=0, cap_mb=20)
        thought = self.think(session)
        time.sleep(4)
        row = self.pick(thought, (0, "Fake Out", "Charizard", False), (1, "Protect"))
        started = time.monotonic()
        reply = session.lock({"search": thought["search"], "state": self.start["state"], "row": row})
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(reply["thought"]["stopped_by"], "cap")
        self.assertLess(reply["thought"]["tree_mb"], 20 + 60)


@needs_rust
class Hint(unittest.TestCase):
    def setUp(self):
        self.session = fresh()
        self.start = self.session.start({"bring": [1, 0, 3, 4]})

    def think(self, session=None):
        return (session or self.session).think({"state": self.start["state"], "seed": 1})

    def hint(self, thought, session=None):
        return (session or self.session).hint({"search": thought["search"], "state": self.start["state"]})

    def pick(self, thought, *wanted):
        out = []
        for slot, name in wanted:
            out.append(next(o["choice"] for o in thought["menu"][slot] if (o["view"].get("move") or o["view"].get("switch")) == name
                            and not o["view"].get("mega")))
        return out

    def test_the_hint_has_up_to_six_rows_biggest_share_first_and_the_best_reply(self):
        thought = self.think()
        hint = self.hint(thought)
        self.assertEqual(hint["stopped_by"], "fixed")
        self.assertEqual(hint["iterations"], FAST)
        options = hint["options"]
        self.assertTrue(1 <= len(options) <= 6)
        self.assertEqual([o["p"] for o in options], sorted((o["p"] for o in options), reverse=True))
        self.assertTrue(all(o["combo"] in thought["pairs"] for o in options))
        self.assertTrue(all(isinstance(o["score"], float) for o in options))
        self.assertTrue(all(len(o["choices"]) == 2 for o in options))
        top = max(range(len(options)), key=lambda k: (options[k]["score"], options[k]["p"], -k))
        self.assertEqual(hint["best"], top)
        self.assertEqual(hint["table"]["value"], hint["value"])
        self.assertEqual([r["choices"] for r in hint["table"]["rows"]], [o["choices"] for o in options])
        self.assertEqual(hint["table"]["played"], {"row": None, "col": None})

    def test_the_hint_equals_what_the_drawer_says_after_lock_in_in_a_case(self):
        thought = self.think()
        hint = self.hint(thought)
        row = hint["options"][0]
        mine = [thought["menu"][s][k]["choice"] for s, k in enumerate(row["combo"])]
        reply = self.session.lock({"search": thought["search"], "state": self.start["state"], "row": mine})
        self.assertAlmostEqual(reply["reveal"]["yours"]["score"], row["score"], places=9)
        self.assertAlmostEqual(reply["reveal"]["value"], hint["value"], places=9)
        self.assertEqual(reply["reveal"]["best"]["choices"], hint["options"][hint["best"]]["choices"])
        self.assertEqual(reply["reveal"]["table"]["rows"][:len(hint["table"]["rows"])], hint["table"]["rows"])

    def test_the_engine_never_sees_a_hint(self):
        results = []
        for hints in (0, 3):
            session = fresh()
            thought = self.think(session)
            for _ in range(hints):
                self.hint(thought, session)
            reply = session.lock({"search": thought["search"], "state": self.start["state"],
                                  "row": self.pick(thought, (0, "Fake Out"), (1, "Protect"))})
            results.append((reply["engine"]["choices"], reply["engine"]["p"], [o["p"] for o in reply["reveal"]["options"]],
                            reply["thought"]["iterations"], reply["state"]))
        self.assertEqual(results[0], results[1])

    def test_a_hint_on_a_gone_search_or_another_position_is_refused(self):
        thought = self.think()
        with self.assertRaisesRegex(api.ApiError, "that search has gone: open the turn again"):
            self.session.hint({"search": "nope", "state": self.start["state"]})
        with self.assertRaisesRegex(api.ApiError, "another position"):
            self.session.hint({"search": thought["search"], "state": {"x": 1}})

    def test_a_hint_waits_out_the_floor_in_a_real_game(self):
        session = fresh(iterations=None, floor=0.6)
        thought = self.think(session)
        started = time.monotonic()
        hint = self.hint(thought, session)
        self.assertGreaterEqual(time.monotonic() - started, 0.5)
        self.assertEqual(hint["stopped_by"], "peek")
        self.assertGreater(hint["iterations"], 0)
        later = self.hint(thought, session)
        self.assertGreaterEqual(later["iterations"], hint["iterations"])
        reply = session.lock({"search": thought["search"], "state": self.start["state"],
                              "row": self.pick(thought, (0, "Fake Out"), (1, "Protect"))})
        self.assertGreaterEqual(reply["thought"]["iterations"], later["iterations"])      # the search ran on

    def test_a_hint_after_the_cap_answers_at_once_with_the_final_result_lock_in_then_uses(self):
        session = fresh(iterations=None, floor=0, cap_mb=20)
        thought = self.think(session)
        time.sleep(4)
        started = time.monotonic()
        hint = self.hint(thought, session)
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(hint["stopped_by"], "nodes")
        reply = session.lock({"search": thought["search"], "state": self.start["state"],
                              "row": self.pick(thought, (0, "Fake Out"), (1, "Protect"))})
        self.assertEqual(reply["thought"]["iterations"], hint["iterations"])
        self.assertEqual(reply["thought"]["stopped_by"], "cap")


@needs_rust
class Endpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        session = fresh()
        opening = cases.build([[session.team["team"][i] for i in (0, 1, 3, 4)], session.vs["team"][:4]], 1, "t", record_start)
        cls.app = Explorer(opening, play=session)
        cls.srv = serve(cls.app, 0)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def call(self, path, body=None):
        request = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
                                         method="GET" if body is None else "POST")
        try:
            with urllib.request.urlopen(request) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_the_page_carries_its_start_up_data(self):
        code, body = self.call("/play")
        self.assertEqual(code, 200)
        self.assertIn(b"LexiconVGC", body)
        self.assertNotIn(b"__DATA__", body)
        self.assertIn(b"JoeUX9", body)

    def test_a_turn_through_the_endpoints_and_a_refusal_is_a_400(self):
        code, body = self.call("/api/play/start", {"bring": [1, 0, 3, 4]})
        self.assertEqual(code, 200)
        start = json.loads(body)
        code, body = self.call("/api/play/think", {"state": start["state"], "seed": 1})
        thought = json.loads(body)
        code, body = self.call("/api/play/lock", {"search": thought["search"], "state": start["state"], "row": [{"x": 1}]})
        self.assertEqual(code, 400)
        row = [thought["menu"][s][k]["choice"] for s, k in enumerate(thought["pairs"][0])]
        code, body = self.call("/api/play/lock", {"search": thought["search"], "state": start["state"], "row": row})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.call("/api/play/bogus", {})[0], 404)

    def test_save_writes_only_the_one_path(self):
        code, body = self.call("/api/play/save", {"sets": self.app.play.team["team"], "path": "/tmp/elsewhere.json"})
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["saved"], play.shown(self.app.play.team_path))
        self.assertFalse(Path("/tmp/elsewhere.json").exists())


class NotPlaying(unittest.TestCase):
    def test_the_explorer_alone_has_no_play_page(self):
        app = Explorer(cases.build(cases.DEFAULT_TEAMS, 1, "d", record_start))
        self.assertIsNone(app.play_page())
        self.assertIsNone(app.post("/api/play/start", {}))


if __name__ == "__main__":
    unittest.main()
