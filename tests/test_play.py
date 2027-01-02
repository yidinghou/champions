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
from champions.engine.replay import restore
from champions.explore import api, cases, edit, play, saved
from champions.explore.server import Server, serve
from champions.solver import actions, slot
from tests.rust_support import needs_rust

FAST = 300                  # the engine's iterations in these tests


def fresh(case="play-tour", iterations=FAST, **kw):
    """A play session on the case's team, thinking a fixed number of iterations."""
    session = play.make_play(case=case, **kw)
    session.iterations = iterations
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
        session = fresh()
        session.start({"bring": [1, 0, 3, 4]})
        battle = restore(session.game.snaps[-1])
        session.drop()
        both = [Switch(0, 0, 2), Switch(0, 1, 2)]
        self.assertIn("switch to", actions.refusal(battle, both))
        self.assertNotIn(both, actions.joint_actions(battle, 0))


@needs_rust
class TwoASide(unittest.TestCase):
    """Two against two, with nobody in the back (048)."""
    def two(self, **kw):
        session = fresh("play-two-a-side", **kw)
        self.addCleanup(session.drop)
        return session

    def test_each_side_brings_only_its_leads(self):
        session = self.two()
        view = session.start({"bring": [0, 1]})["game"]
        self.assertEqual([len(side) for side in view["nodes"][0]["board"]], [2, 2])
        self.assertFalse(any(isinstance(c, Switch) for side in (0, 1) for slot_ in
                             actions.slot_choices(session.game.entry["battle"], side).values() for c in slot_))
        with self.assertRaisesRegex(api.ApiError, "exactly 2"):
            session.start({"bring": [0, 1, 2, 3]})

    def test_it_is_only_played_vs_engine(self):
        for sheet in ("real", "closed"):
            with self.assertRaisesRegex(api.ApiError, "only played vs Engine"):
                self.two().start({sheet: True})

    def test_every_address_opens_it_vs_engine(self):
        app = Server(self.two())
        for closed_sheet in (True, False):
            self.assertNotIn('"closed_page"', app.page(closed_sheet=closed_sheet))

    def test_the_matrix_shows_once_a_fixed_count_has_got_far_enough(self):
        session = fresh("play-two-a-side")
        session.iterations = 300_000
        session.start({"bring": [0, 1]})
        self.addCleanup(session.drop)
        early = session.value({"live": True})
        self.assertEqual((early["table"], early["value"], early["of"], early["stopped_by"]), (None, None, 300_000, "peek"))
        with mock.patch.object(play, "SHOW_FROM", 1000):
            while (now := session.value({"live": True}))["table"] is None:
                time.sleep(.02)
        self.assertEqual(now["stopped_by"], "peek")
        self.assertLess(now["iterations"], 300_000)
        done = session.value({})                                # not live: it waits for the end, as a hint does
        self.assertEqual((done["iterations"], done["stopped_by"]), (300_000, "fixed"))

    def test_a_case_brings_two_or_four(self):
        case = {**play.load_case("play-two-a-side"), "bring_size": 3}
        with mock.patch.object(play, "load_case", return_value=case), self.assertRaisesRegex(play.PlayError, "2 or 4"):
            play.make_play(case="play-two-a-side")

    def test_a_game_that_reaches_the_turn_limit_is_saved_as_a_draw(self):
        session = self.two()
        session.start({"bring": [0, 1]})
        with tempfile.TemporaryDirectory() as d, mock.patch.object(saved, "RUNS", Path(d)), mock.patch.object(play.api.game, "MAX_TURNS", 1):
            session.lock({"picks": session.hint({})["options"][0]["picks"]})
            done = session.view(0)
            self.assertEqual(done["now"], {"kind": "over", "winner": None})
            self.assertIn("drew", done["saved"]["at"])

    def test_a_whole_game_saves_and_replays_with_the_engines_searched_bring(self):
        session = self.two()
        session.preview_iterations = 200
        session.start({"bring": [0, 1]})
        self.assertEqual(len(session.game.preview["played"]["bring"]), 2)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(saved, "RUNS", Path(d)):
            while session.view(0)["now"]["kind"] == "choose":
                session.lock({"picks": session.hint({})["options"][0]["picks"]})
            done = session.view(0)
            self.assertEqual(done["now"]["kind"], "over")
            data = json.loads(Path(done["saved"]["at"]).read_text())
        turns = list(play.replay(data))
        self.assertEqual(len(turns), len(data["turns"]))
        self.assertEqual(turns[0][1].value, data["analysis"][0]["value"])


@needs_rust
class Matrix(unittest.TestCase):
    def test_it_holds_every_pair_tried_up_to_its_limit_biggest_share_first(self):
        session = fresh("play-two-a-side", iterations=2000)
        session.start({"bring": [0, 1]})
        table = session.value({})["table"]
        self.assertEqual(table["tried"], [len(table["rows"]), len(table["cols"])])
        self.assertGreater(len(table["rows"]), play.SHOWN)
        for side in ("rows", "cols"):
            shares = [pair["p"] for pair in table[side]]
            self.assertEqual(shares, sorted(shares, reverse=True))
        self.assertEqual(sum(map(sum, table["tries"])), 2000)
        self.assertEqual([o["choices"] for o in session.hint({})["options"]], [r["choices"] for r in table["rows"][:play.SHOWN]])
        session.lock({"picks": session.game.entry["pairs"][0]})
        kept = session.game.nodes[1]["reveal"]["table"]
        self.assertLessEqual(max(len(kept["rows"]), len(kept["cols"])), play.KEPT + 1)
        self.assertEqual(kept["tried"], table["tried"])
        session.drop()


@needs_rust
class Restart(unittest.TestCase):
    def test_a_search_started_again_is_another_one_and_replays(self):
        session = fresh(iterations=2000)
        session.start({"bring": [1, 0, 3, 4]})
        first = session.value({})
        self.assertEqual(session.value({}), first)
        self.assertEqual(session.research({}), {})
        again = session.value({})
        self.assertEqual(again["iterations"], 2000)
        self.assertNotEqual(again["table"], first["table"])                     # the same seed would only say the same
        session.lock({"picks": session.game.entry["pairs"][0]})
        turn = session.game.record["turns"][0]
        self.assertEqual(turn["search_seed"], api.SEARCH_SEED + 1)
        _, result = next(iter(play.replay(session.game.record)))
        self.assertEqual(result.value, session.game.analysis[0]["value"])       # the replay searches on that seed
        self.assertEqual(session.game.entry["search_seed"], api.SEARCH_SEED)    # the next turn starts as always
        old = {**session.game.record, "turns": [{k: v for k, v in turn.items() if k != "search_seed"}]}
        self.assertEqual(len(list(play.replay(old))), 1)                        # a game saved before this


class Team(unittest.TestCase):
    def test_an_unknown_species_opens_the_team_with_the_problem_shown(self):
        session = fresh()
        session.team = {"team": [{**s} for s in session.team["team"]]}
        session.team["team"][0]["species"] = "notamon"
        self.assertEqual(session.page_data()["team"]["problems"], ["unknown species: notamon"])

    def test_bring_is_four_different_of_the_team(self):
        session = fresh()
        for bad in ([0, 1, 2], [0, 0, 1, 2], [0, 1, 2, 9], "0123", None, [0, 1, 2, True]):
            with self.assertRaises(api.ApiError, msg=bad):
                session.start({"bring": bad})
        game = session.start({"bring": [1, 0, 3, 4]})["game"]
        node = game["nodes"][0]
        self.assertEqual([m["species"] for m in node["board"][0]], ["grimmsnarl", "charizard", "archaludon", "basculegion-male"])
        self.assertEqual([m["species"] for m in node["board"][1]], ["charizard", "farigiraf", "garchomp", "incineroar"])
        self.assertEqual(session.page_data()["vs"]["bring"], [0, 1, 3, 4])

    def test_a_case_only_hp_is_kept(self):
        game = fresh("play-back-order").start({"bring": [1, 0, 3, 4]})["game"]
        self.assertEqual(game["nodes"][0]["board"][0][0]["hp"], 1)


def pick(game, *wanted):
    """The option numbers of the menu's choices that read (slot, move name, target, mega) or (slot, switch name)."""
    out = []
    for slot, name, *rest in wanted:
        for k, o in enumerate(game["now"]["menu"][slot]):
            v = o["view"]
            if (v.get("move") or v.get("switch")) == name and (not rest or (v.get("target"), v["mega"]) == tuple(rest)):
                out.append(k)
                break
        else:
            raise AssertionError(f"no {name} in the menu")
    return out


@needs_rust
class Turn(unittest.TestCase):
    def setUp(self):
        self.session = fresh()
        self.game = self.session.start({"bring": [1, 0, 3, 4]})["game"]

    def tearDown(self):
        self.session.drop()

    def test_the_game_opens_on_a_menu_that_is_the_engines_and_pairs_that_are_the_legal_ones(self):
        now = self.game["now"]
        battle = restore(self.session.game.snaps[-1])
        per_slot = [per for _, per in sorted(actions.slot_choices(battle, 0).items())]
        self.assertEqual(now["kind"], "choose")
        self.assertEqual([[o["choice"] for o in slot] for slot in now["menu"]], [[c.to_dict() for c in per] for per in per_slot])
        legal = {tuple(repr(c.to_dict().items()) for c in combo) for combo in actions.joint_actions(battle, 0)}
        pairs = {tuple(repr(per[k].to_dict().items()) for per, k in zip(per_slot, ks)) for ks in now["pairs"]}
        self.assertEqual(pairs, legal)
        self.assertEqual(len(now["pairs"]), 158)
        self.assertTrue(all("expected" not in o for slot in now["menu"] for o in slot))

    def test_a_game_has_the_states_and_never_the_engines_snapshot(self):
        self.assertEqual((self.game["at"], len(self.game["nodes"]), self.game["seed"], self.game["bring"]), (0, 1, 1, [1, 0, 3, 4]))
        self.assertNotIn("state", self.game["nodes"][0])
        self.assertEqual(self.session.start_data()["game"]["nodes"], self.game["nodes"])

    def test_a_pick_outside_the_menu_or_the_pairs_is_refused(self):
        with self.assertRaisesRegex(api.ApiError, "isn't one of your choices"):
            self.session.lock({"picks": [99, 0]})
        both = pick(self.game, (0, "Archaludon"))
        both += [next(k for k, o in enumerate(self.game["now"]["menu"][1]) if o["view"].get("switch") == "Archaludon")]
        with self.assertRaisesRegex(api.ApiError, "Both can't switch to Archaludon"):
            self.session.lock({"picks": both})
        with self.assertRaisesRegex(api.ApiError, "choose once"):
            self.session.lock({"picks": both[:1]})
        self.assertIsNotNone(self.session.game.entry)                     # a refusal keeps the search

    def test_the_engine_never_sees_my_pick(self):
        results = []
        for picks in (((0, "Fake Out", "Charizard", False), (1, "Protect")),
                      ((0, "Light Screen"), (1, "Flamethrower", "Farigiraf", True))):
            session = fresh()
            game = session.start({"bring": [1, 0, 3, 4]})["game"]
            node = session.lock({"picks": pick(game, *picks)})["game"]["nodes"][0]
            results.append((node["engine"]["choices"], node["engine"]["p"], [o["p"] for o in node["reveal"]["options"]]))
            session.drop()
        self.assertEqual(results[0], results[1])

    def test_a_lock_in_plays_the_turn_and_says_what_the_engine_thought(self):
        reply = self.session.lock({"picks": pick(self.game, (0, "Fake Out", "Charizard", False), (1, "Protect"))})["game"]
        node = reply["nodes"][0]
        self.assertEqual((reply["at"], len(reply["nodes"]), node["turn"]), (1, 1, 1))
        self.assertEqual(node["thought"]["stopped_by"], "fixed")
        self.assertEqual(node["thought"]["iterations"], FAST)
        self.assertEqual(self.session.game.record["turns"][0]["seed"], play.turn_seed(1, 1))
        self.assertEqual(sum(1 for o in node["reveal"]["options"] if o["played"]), 1)
        self.assertEqual(node["engine"]["choices"], self.session.game.record["turns"][0]["col"])
        self.assertGreaterEqual(node["engine"]["contenders"], 1)
        self.assertEqual(node["analysis"]["table"], node["reveal"]["table"])
        self.assertEqual(reply["now"]["kind"], "choose")                       # the next turn is already open
        self.assertEqual(len(self.session.start_data()["game"]["nodes"]), 2)

    def test_my_pick_and_its_played_column_are_marked_in_the_matrix(self):
        mine = pick(self.game, (0, "Light Screen"), (1, "Protect"))
        node = self.session.lock({"picks": mine})["game"]["nodes"][0]
        table = node["reveal"]["table"]
        self.assertEqual(table["rows"][table["played"]["row"]]["choices"], node["mine"]["choices"])
        self.assertEqual(table["cols"][table["played"]["col"]]["choices"], node["engine"]["choices"])
        self.assertEqual(len(table["cells"]), len(table["rows"]))
        self.assertEqual(len(table["tries"][0]), len(table["cols"]))

    def test_no_turn_is_open_after_the_game_ends_or_before_it_starts(self):
        with self.assertRaisesRegex(api.ApiError, "no game is open"):
            fresh().lock({"picks": [0, 0]})
        self.assertEqual(self.session.new_game({}), {"game": None})
        with self.assertRaisesRegex(api.ApiError, "no game is open"):
            self.session.hint({})

    def test_starting_again_drops_the_game_and_its_search(self):
        first = self.session.game.entry["search"]
        self.session.start({"bring": [0, 1, 2, 3]})
        self.assertIsNot(self.session.game.entry["search"], first)
        self.assertEqual(len(self.session.game.nodes), 1)

    def play_on(self):
        """One turn with my first legal pair; a replacement, if asked for, is my first option."""
        game = self.session.lock({"picks": self.session.game.entry["pairs"][0]})["game"]
        if game["now"]["kind"] == "replace":
            game = self.session.replace({"pick": 0})["game"]
        return game

    def test_a_finished_game_replays_to_the_same_turns(self):
        played = []
        for _ in range(4):
            if self.session.game.nodes[-1]["winner"] is not None:
                break
            self.play_on()
            played.append(self.session.game.snaps[-1])
        again = list(play.replay(self.session.game.record))
        self.assertEqual([r["state"] for r, _ in again], played)

    def test_a_record_missing_a_replacement_pick_is_reported(self):
        for _ in range(8):
            self.play_on()
            record = self.session.game.record
            if "replace" in record["turns"][-1] or self.session.game.nodes[-1]["winner"] is not None:
                break
        if "replace" not in record["turns"][-1]:
            self.skipTest("nobody of mine fainted with someone waiting in these turns")
        del record["turns"][-1]["replace"]
        with self.assertRaisesRegex(ValueError, "waited on a replacement pick"):
            list(play.replay(record))

    def test_the_game_waits_on_my_pick_of_who_comes_in(self):
        session = fresh("play-back-order", iterations=4000)
        game = session.start({"bring": [1, 0, 3, 4]})["game"]
        game = session.lock({"picks": pick(game, (0, "Light Screen"), (1, "Protect"))})["game"]
        now = game["now"]
        self.assertEqual((now["kind"], now["slots"]), ("replace", [0]))
        self.assertEqual([o["view"][0]["switch"] for o in now["options"]], ["Archaludon", "Basculegion Male"])
        for refused in ("hint", "value"):
            with self.assertRaisesRegex(api.ApiError, "choose who comes in first"):
                getattr(session, refused)({})
        with self.assertRaisesRegex(api.ApiError, "choose who comes in first"):
            session.lock({"picks": [0, 0]})
        with self.assertRaisesRegex(api.ApiError, "index"):
            session.replace({"pick": 5})
        reload = session.start_data()["game"]                                     # a reload comes back on the question
        self.assertEqual(reload["now"], now)
        done = session.replace({"pick": 1})["game"]
        self.assertEqual(done["at"], 1)
        self.assertEqual(done["nodes"][0]["replaced"]["view"][0]["switch"], "Basculegion Male")
        self.assertEqual(done["now"]["kind"], "choose")
        with self.assertRaisesRegex(api.ApiError, "nobody is waiting"):
            session.replace({"pick": 0})
        session.drop()

    def test_a_live_search_waits_out_the_floor(self):
        session = fresh(iterations=None, floor=0.6)
        game = session.start({"bring": [1, 0, 3, 4]})["game"]
        started = time.monotonic()
        node = session.lock({"picks": pick(game, (0, "Fake Out", "Charizard", False), (1, "Protect"))})["game"]["nodes"][0]
        self.assertGreaterEqual(time.monotonic() - started, 0.5)
        self.assertEqual(node["thought"]["stopped_by"], "you")
        self.assertGreater(node["thought"]["iterations"], 0)
        self.assertGreater(node["thought"]["tree_mb"], 0)
        session.drop()

    def test_a_search_left_running_stops_at_the_cap_and_a_late_lock_in_answers_at_once(self):
        session = fresh(iterations=None, floor=0, cap_mb=20)
        game = session.start({"bring": [1, 0, 3, 4]})["game"]
        time.sleep(4)
        started = time.monotonic()
        node = session.lock({"picks": pick(game, (0, "Fake Out", "Charizard", False), (1, "Protect"))})["game"]["nodes"][0]
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(node["thought"]["stopped_by"], "cap")
        self.assertLess(node["thought"]["tree_mb"], 20 + 60)
        session.drop()


@needs_rust
class Hint(unittest.TestCase):
    def setUp(self):
        self.session = fresh()
        self.game = self.session.start({"bring": [1, 0, 3, 4]})["game"]

    def tearDown(self):
        self.session.drop()

    def test_the_hint_has_up_to_six_rows_biggest_share_first_and_the_best_reply(self):
        hint = self.session.hint({})
        self.assertEqual(hint["stopped_by"], "fixed")
        self.assertEqual(hint["iterations"], FAST)
        options = hint["options"]
        self.assertTrue(1 <= len(options) <= 6)
        self.assertEqual([o["p"] for o in options], sorted((o["p"] for o in options), reverse=True))
        self.assertTrue(all(o["picks"] in self.game["now"]["pairs"] for o in options))
        self.assertTrue(all(isinstance(o["score"], float) and len(o["choices"]) == 2 for o in options))
        top = max(range(len(options)), key=lambda k: (options[k]["score"], options[k]["p"], -k))
        self.assertEqual(hint["best"], top)
        self.assertEqual(hint["table"]["value"], hint["value"])
        self.assertEqual([r["choices"] for r in hint["table"]["rows"][:6]], [o["choices"] for o in options])
        self.assertEqual(hint["table"]["played"], {"row": None, "col": None})

    def test_the_hint_equals_what_the_drawer_says_after_lock_in_in_a_case(self):
        hint = self.session.hint({})
        row = hint["options"][0]
        node = self.session.lock({"picks": row["picks"]})["game"]["nodes"][0]
        self.assertAlmostEqual(node["reveal"]["yours"]["score"], row["score"], places=9)
        self.assertAlmostEqual(node["reveal"]["value"], hint["value"], places=9)
        self.assertEqual(node["reveal"]["best"]["choices"], hint["options"][hint["best"]]["choices"])
        self.assertEqual(node["reveal"]["table"]["rows"][:play.KEPT], hint["table"]["rows"][:play.KEPT])

    def test_the_engine_never_sees_a_hint_and_the_turn_remembers_it(self):
        results = []
        for hints in (0, 3):
            session = fresh()
            game = session.start({"bring": [1, 0, 3, 4]})["game"]
            for _ in range(hints):
                session.hint({})
            node = session.lock({"picks": pick(game, (0, "Fake Out"), (1, "Protect"))})["game"]["nodes"][0]
            results.append((node["engine"]["choices"], node["engine"]["p"], [o["p"] for o in node["reveal"]["options"]],
                            node["thought"]["iterations"], session.game.snaps[-1], len(node["hinted"])))
            session.drop()
        self.assertEqual(results[0][:5], results[1][:5])
        self.assertEqual((results[0][5], results[1][5]), (0, 3))

    def test_the_value_reads_the_search_and_counts_as_no_hint(self):
        value = self.session.value({})
        self.assertEqual((value["stopped_by"], value["iterations"]), ("fixed", FAST))
        self.assertTrue(-1 <= value["value"] <= 1)
        self.assertEqual(len(value["table"]["rows"]), value["table"]["tried"][0])
        self.assertEqual(self.session.game.entry["hinted"], [])
        self.assertAlmostEqual(value["value"], self.session.hint({})["value"], places=9)

    def test_a_hint_waits_out_the_floor_in_a_real_game(self):
        session = fresh(iterations=None, floor=0.6)
        game = session.start({"bring": [1, 0, 3, 4]})["game"]
        started = time.monotonic()
        hint = session.hint({})
        self.assertGreaterEqual(time.monotonic() - started, 0.5)
        self.assertEqual(hint["stopped_by"], "peek")
        later = session.hint({})
        self.assertGreaterEqual(later["iterations"], hint["iterations"])
        node = session.lock({"picks": pick(game, (0, "Fake Out"), (1, "Protect"))})["game"]["nodes"][0]
        self.assertGreaterEqual(node["thought"]["iterations"], later["iterations"])          # the search ran on
        session.drop()

    def test_a_hint_after_the_cap_answers_at_once_with_the_final_result_lock_in_then_uses(self):
        session = fresh(iterations=None, floor=0, cap_mb=20)
        game = session.start({"bring": [1, 0, 3, 4]})["game"]
        time.sleep(4)
        started = time.monotonic()
        hint = session.hint({})
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(hint["stopped_by"], "nodes")
        node = session.lock({"picks": pick(game, (0, "Fake Out"), (1, "Protect"))})["game"]["nodes"][0]
        self.assertEqual(node["thought"]["iterations"], hint["iterations"])
        self.assertEqual(node["thought"]["stopped_by"], "cap")
        session.drop()


@needs_rust
class Endpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Server(fresh())
        cls.srv = serve(cls.app, 0)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.app.play.drop()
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

    def test_get_api_play_is_what_a_page_starts_from(self):
        code, body = self.call("/api/play")
        data = json.loads(body)
        self.assertEqual(code, 200)
        for key in ("team", "vs", "seed", "think", "sprites", "typeicons", "stats", "game"):
            self.assertIn(key, data)
        self.assertEqual(data["team"]["name"], "LexiconVGC")

    def test_a_game_through_the_endpoints_survives_a_reload_and_a_refusal_is_a_400(self):
        code, body = self.call("/api/play/start", {"bring": [1, 0, 3, 4]})
        self.assertEqual(code, 200)
        game = json.loads(body)["game"]
        self.assertEqual(game["at"], 0)
        code, body = self.call("/api/play/lock", {"picks": [99, 0]})
        self.assertEqual(code, 400)
        code, body = self.call("/api/play/lock", {"picks": game["now"]["pairs"][0]})
        self.assertEqual(code, 200, body)
        self.assertLess(len(body), 200000)
        reloaded = json.loads(self.call("/api/play")[1])["game"]
        self.assertEqual((reloaded["at"], len(reloaded["nodes"])), (0, 2))
        self.assertIsNone(json.loads(self.call("/api/play/new", {})[1])["game"])
        self.assertIsNone(json.loads(self.call("/api/play")[1])["game"])
        self.assertEqual(self.call("/api/play/bogus", {})[0], 404)
        self.assertEqual(self.call("/api/play/think", {})[0], 404)               # gone


class Refusals(unittest.TestCase):
    def test_a_team_file_that_does_not_exist_is_refused_naming_it(self):
        with self.assertRaisesRegex(play.PlayError, "nowhere.json: no such team file"):
            play.make_play("nowhere.json")

    def test_the_page_is_at_the_root(self):
        app = Server(fresh())
        srv = serve(app, 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            import http.client
            conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1])
            conn.request("GET", "/play")
            reply = conn.getresponse()
            self.assertEqual((reply.status, reply.getheader("Location")), (302, "/"))
            conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1])
            conn.request("GET", "/")
            body = conn.getresponse().read()
            self.assertIn(b"Play against MCTS", body)
            self.assertNotIn(b"__DATA__", body)
            self.assertIn(b'"closed_page"', body)                 # the closed sheet is the default (040)
            conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1])
            conn.request("GET", "/open")
            self.assertNotIn(b'"closed_page"', conn.getresponse().read())       # Open sheet and vs Engine
            conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1])
            conn.request("GET", "/new")
            self.assertEqual(conn.getresponse().status, 404)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
