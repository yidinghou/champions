"""The explorer: its page, its endpoints, the board it draws and the cases it opens."""
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from champions.engine.recorder import record_start
from champions.engine import game, labels
from champions.engine.actions import Move
from champions.engine.replay import restore, snapshot
from champions.engine.teams import build_battle
from champions.explore import api, board, cases, play
from champions.explore.server import FILES, STATIC, Explorer, serve
from tests.rust_support import needs_rust, why_not

BUDGET = 0.2


def spec(species, ability, moves, **extra):
    return {"species": species, "ability": ability, "moves": moves, **extra}


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Explorer(cases.build(cases.DEFAULT_TEAMS, 1, "defaults", record_start), budget=BUDGET)
        cls.srv = serve(cls.app, 0)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.start = json.loads(json.dumps(cls.app.start))

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def post(self, path, body, raw=False):
        data = body if raw else json.dumps(body).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, method="POST")) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def analyzed(self, state=None):
        if why_not():
            self.skipTest(why_not())                    # Analyze searches in Rust
        code, reply = self.post("/api/analyze", {"state": state or self.start["state"], "budget": BUDGET})
        self.assertEqual(code, 200, reply)
        return reply

    def stepped(self, reply, i=0, j=0, seed=7, state=None):
        return self.post("/api/step", {"state": state or self.start["state"], "row": reply["options"][i]["choices"],
                                       "col": reply["table"]["cols"][j]["choices"], "seed": seed})

    # ---- the page
    def test_the_page_is_filled_in_and_serves_its_modules(self):
        code, headers, body = self.get("/")
        self.assertEqual((code, headers.get_content_type(), headers["Cache-Control"]), (200, "text/html", "no-store"))
        self.assertNotIn(b"__DATA__", body)
        self.assertIn(b'"start":', body)
        for name in FILES:
            with self.subTest(name):
                code, headers, _ = self.get(f"/static/{name}")
                self.assertEqual((code, headers["Cache-Control"]), (200, "no-store"))
        self.assertEqual(sorted(FILES), sorted(p.name for p in STATIC.iterdir() if p.name not in ("index.html", "play.html")))

    def test_start_data_cannot_close_the_script(self):
        text = self.app.page()
        data = text.split('id="start-data">')[1].split("</script>")[0]
        self.assertEqual(json.loads(data)["start"]["turn"], 0)

    def test_the_page_has_no_inline_handlers(self):
        for path in STATIC.iterdir():
            with self.subTest(path.name):
                self.assertNotRegex(path.read_text(), r'\son(click|mouseenter|mouseleave|change|input)="')

    def test_icons_and_unknown_paths(self):
        code, headers, _ = self.get("/icon/garchomp.png")
        self.assertEqual((code, headers.get_content_type(), headers["Cache-Control"]), (200, "image/png", "max-age=86400"))
        for path in ("/nope", "/icon/../server.py", "/icon/zzz.png", "/static/../server.py", "/static/index.html"):
            with self.subTest(path):
                self.assertEqual(self.get(path)[0], 404)

    # ---- analyze
    def test_analyze_sends_only_what_the_grid_shows(self):
        r = self.analyzed()
        self.assertEqual(sorted(r), ["iterations", "options", "sprites", "table", "value"])
        table = r["table"]
        self.assertEqual(len(r["options"]), len(table["cells"]))
        self.assertTrue(0 < len(r["options"]) <= 6 and 0 < len(table["cols"]) <= 6)
        for row in table["cells"] + table["tries"]:
            self.assertEqual(len(row), len(table["cols"]))
        for option in r["options"] + table["cols"]:
            self.assertEqual(sorted(option), ["choices", "combo", "p", "score"])
        shares = [o["p"] for o in r["options"]]
        self.assertEqual(shares, sorted(shares, reverse=True))

    def test_analyze_offers_no_status_move_but_protect(self):
        r = self.analyzed()
        for option in r["options"] + r["table"]["cols"]:
            for slot in option["combo"]:
                if slot.get("cat") == "status":
                    self.assertEqual(slot["move"], "Protect")

    @needs_rust
    def test_the_coin_flip_goes_both_ways(self):
        """All four at 1 HP. One pair wins for Player 1; another leaves a lone Snorlax with no Protect against two
        faster foes, and the search reads that state as lost."""
        teams = [[spec("garchomp", "sandveil", ["dragonclaw", "rockslide", "protect"], hp=1),
                  spec("snorlax", "thickfat", ["bodyslam"], hp=1)],
                 [spec("dragonite", "innerfocus", ["dragonclaw", "protect"], hp=1),
                  spec("gyarados", "intimidate", ["icebeam", "protect"], hp=1)]]
        start = api.node(cases.build(teams, 1, "coin"))["state"]

        def move(side, slot, name, target=None):
            return {"side": side, "slot": slot, "move": name, "target": target}

        def outcomes(row, col):
            return [api.step({"state": start, "row": row, "col": col, "seed": s}) for s in range(20)]

        wins = outcomes([move(0, 0, "rockslide", [1, 0]), move(0, 1, "bodyslam", [1, 0])],
                        [move(1, 0, "dragonclaw", [0, 0]), move(1, 1, "icebeam", [0, 0])])
        self.assertIn(0, [r["winner"] for r in wins])
        lost = outcomes([move(0, 0, "dragonclaw", [1, 0]), move(0, 1, "bodyslam", [1, 0])],
                        [move(1, 0, "protect"), move(1, 1, "icebeam", [0, 0])])[0]
        self.assertIsNone(lost["winner"])
        self.assertLess(api.analyze({"state": lost["state"], "budget": BUDGET})["value"], -0.9)
        with self.assertRaisesRegex(api.ApiError, "the game is over"):
            api.analyze({"state": next(r for r in wins if r["winner"] == 0)["state"], "budget": BUDGET})

    @needs_rust
    def test_two_analyses_run_side_by_side(self):
        budget, took, codes = 1.5, [], []

        def one():
            start = time.perf_counter()
            codes.append(self.post("/api/analyze", {"state": self.start["state"], "budget": budget})[0])
            took.append(time.perf_counter() - start)

        threads = [threading.Thread(target=one) for _ in range(2)]
        start = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(codes, [200, 200])
        self.assertLess(time.perf_counter() - start, 1.6 * budget, took)     # not one after the other

    @needs_rust
    def test_a_state_rust_cannot_search_is_a_400_naming_it(self):
        state = json.loads(json.dumps(self.start["state"]))
        state["sides"][0]["team"][0]["volatiles"]["smackdown"] = True
        self.assertEqual(self.post("/api/analyze", {"state": state, "budget": BUDGET}),
                         (400, {"error": "volatile not modeled: smackdown"}))
        self.analyzed()                                                       # and the server carries on

    # ---- step
    def test_the_same_seed_gives_the_same_reply(self):
        r = self.analyzed()
        first, second = self.stepped(r), self.stepped(r)
        self.assertEqual(first[0], 200, first[1])
        for reply in (first[1], second[1]):
            reply.pop("sprites")
        self.assertEqual(first, second)
        self.assertEqual(sorted(first[1]), ["after", "arena_before", "before", "field", "log", "seed", "state",
                                            "steps", "turn", "winner"])
        self.assertEqual(first[1]["turn"], 1)
        self.assertLessEqual(len(first[1]["log"]), 80)
        self.assertFalse([line for line in first[1]["log"] if line.startswith("(roll")])

    def test_the_start_carries_the_opening(self):
        self.assertEqual(self.start["arena_before"], {"weather": None, "terrain": None})
        self.assertFalse([m for team in self.start["before"] for m in team if m["active"]])
        self.assertEqual(self.start["steps"][0]["k"], "leads")
        card_only = {"set", "mega", "effects"}
        now = [[{k: v for k, v in m.items() if k not in card_only} for m in team] for team in self.start["board"]]
        self.assertEqual(self.start["steps"][-1]["board"], now)
        self.assertEqual(self.start["state"], snapshot(cases.build(cases.DEFAULT_TEAMS, 1, "defaults")))

    def test_a_step_reply_carries_the_turns_animation(self):
        code, reply = self.stepped(self.analyzed())
        self.assertEqual(code, 200, reply)
        self.assertEqual(reply["arena_before"], {"weather": None, "terrain": None})
        self.assertTrue(reply["steps"])
        card_only = {"set", "mega", "effects"}
        after = [[{k: v for k, v in m.items() if k not in card_only} for m in team] for team in reply["after"]]
        self.assertEqual(reply["steps"][-1]["board"], after)
        for step in reply["steps"]:
            self.assertLessEqual({"k", "board", "arena"}, set(step))

    @needs_rust
    def test_stepping_leaves_the_state_it_came_from_alone(self):
        before = json.dumps(self.start["state"])
        r = api.analyze({"state": self.start["state"], "budget": BUDGET})
        api.step({"state": self.start["state"], "row": r["options"][0]["choices"],
                  "col": r["table"]["cols"][0]["choices"], "seed": 3})
        self.assertEqual(json.dumps(self.start["state"]), before)

    def test_restore_shares_nothing_with_the_snapshot(self):
        b = cases.build(cases.DEFAULT_TEAMS, 1, "defaults")
        d = snapshot(b)
        r = restore(d)
        r.sides[0].team[0].pp["protect"] = 0
        r.sides[0].team[0].stages["atk"] = 2
        r.arena["weather"] = "rain"
        self.assertEqual(d, snapshot(b))

    # ---- refusals
    def test_refusals_are_400_with_a_message(self):
        r = self.analyzed()
        row, col = r["options"][0]["choices"], r["table"]["cols"][0]["choices"]
        state = self.start["state"]
        bad = [("/api/step", {"state": state, "row": [{"side": 0, "slot": 0, "move": "surf", "target": [1, 0]}],
                              "col": col, "seed": 1}),
               ("/api/step", {"state": {"nope": 1}, "row": row, "col": col, "seed": 1}),
               ("/api/step", {"state": state, "row": row, "seed": 1}),
               ("/api/step", {"state": state, "row": [{"slot": 0}], "col": col, "seed": 1}),
               ("/api/step", {"state": state, "row": row, "col": col}),
               ("/api/analyze", {"state": state, "budget": -1}),
               ("/api/analyze", {"state": state, "budget": 121}),
               ("/api/analyze", {"state": state, "budget": "3"}),
               ("/api/analyze", {"budget": 1})]
        for path, body in bad:
            with self.subTest(path=path, body=str(body)[:60]):
                code, reply = self.post(path, body)
                self.assertEqual(code, 400, reply)
                self.assertTrue(reply["error"])
        self.assertIn("does not know", self.post(*bad[0])[1]["error"])
        self.assertIn("bad choices", self.post(*bad[2])[1]["error"])
        for raw in (b"not json", b"[1]", b""):
            with self.subTest(raw=raw):
                self.assertEqual(self.post("/api/analyze", raw, raw=True)[0], 400)
        self.assertEqual(self.post("/api/nope", {})[0], 404)

    def test_a_finished_game_is_refused_by_both(self):
        state = {**self.start["state"], "winner": 0}
        for path, body in (("/api/analyze", {"state": state}),
                           ("/api/step", {"state": state, "row": [], "col": [], "seed": 1})):
            with self.subTest(path):
                self.assertEqual(self.post(path, body), (400, {"error": "the game is over"}))

    def test_sprites_travel_once(self):
        r = self.analyzed()
        self.assertEqual(self.analyzed()["sprites"], {})
        self.assertIn("garchomp", self.app.sprites.cache)
        self.assertEqual(self.stepped(r)[1]["sprites"], {})


class AimedAt(unittest.TestCase):
    def setUp(self):
        moves = ["dragonclaw", "rockslide", "earthquake", "helpinghand", "protect", "tailwind", "raindance", "counter"]
        self.b = build_battle([[spec("garchomp", "sandveil", moves), spec("dragonite", "innerfocus", ["protect"])],
                               [spec("gengar", "cursedbody", ["protect"]), spec("gyarados", "intimidate", ["protect"])]])

    def aimed(self, move, target=(1, 0)):
        return board.aimed_at(self.b, Move(0, 0, move, target))

    def test_a_single_target_is_the_chosen_one_partner_included(self):
        self.assertEqual(self.aimed("dragonclaw", (1, 1)), [[1, 1]])
        self.assertEqual(self.aimed("dragonclaw", (0, 1)), [[0, 1]])

    def test_spread_moves_reach_every_living_foe_and_earthquake_the_partner(self):
        self.assertEqual(self.aimed("rockslide"), [[1, 0], [1, 1]])
        self.assertEqual(self.aimed("earthquake"), [[1, 0], [1, 1], [0, 1]])
        self.b.sides[1].team[0].hp = 0
        self.assertEqual(self.aimed("rockslide"), [[1, 1]])

    def test_helping_hand_points_at_the_partner(self):
        self.assertEqual(self.aimed("helpinghand"), [[0, 1]])

    def test_moves_on_the_user_its_side_or_the_field_point_at_nobody(self):
        for move in ("protect", "tailwind", "raindance", "counter"):
            with self.subTest(move):
                self.assertEqual(self.aimed(move), [])

    def test_user_is_a_team_index_whatever_the_field_slot(self):
        self.b.sides[0].active = [1, 0]
        view = board.slot_view(self.b, Move(0, 1, "dragonclaw", (1, 0)))
        self.assertEqual((view["user"], view["mon"], view["target"]), (0, "Garchomp", "Gengar"))

    def test_the_target_name_shows_only_when_there_is_a_choice(self):
        self.b.sides[1].team[1].hp = 0
        self.assertIsNone(board.slot_view(self.b, Move(0, 0, "dragonclaw", (1, 0)))["target"])


class Movesets(unittest.TestCase):
    def test_the_board_names_ability_and_item_and_counts_pp_down(self):
        b = game.start([[spec("garchomp", "sandveil", ["dragonclaw"], item="sitrusberry")],
                        [spec("gengar", "cursedbody", ["protect"])]], 1)
        mon = board.board(b)[0][0]
        self.assertEqual((mon["ability"], mon["item"]), ("Sand Veil", "Sitrus Berry"))
        full = mon["moves"][0]["pp"]
        game.play_turn(b, [Move(0, 0, "dragonclaw", (1, 0)), Move(1, 0, "protect", None)])
        move = board.board(b)[0][0]["moves"][0]
        self.assertEqual((move["pp"], move["max"]), (full - 1, full))
        self.assertEqual(mon["set"]["sp"], "0/0/0/0/0/0")


class FieldAndEffects(unittest.TestCase):
    def test_rain_tailwind_and_taunt_show_their_turns_and_one_turn_effects_do_not(self):
        b = build_battle([[spec("garchomp", "sandveil", ["protect"],
                                volatiles={"taunt": 2, "protect": True, "flinch": True, "followme": 1})],
                          [spec("gengar", "cursedbody", ["protect"])]])
        b.arena.update(weather="rain", weather_turns=4)
        b.sides[0].conditions["tailwind"] = 3
        self.assertEqual(board.board(b)[0][0]["effects"], ["Taunted · 2 left"])
        field = board.field(b)
        self.assertEqual(field["all"], [{"name": "Rain", "left": 4}])
        self.assertEqual(field["sides"], [[{"name": "Tailwind", "left": 3}], []])

    def test_labels_come_from_the_engine_tables(self):
        b = build_battle([[spec("garchomp", "sandveil", ["protect"])], [spec("gengar", "cursedbody", ["protect"])]])
        for kind, name in labels.WEATHER_NAMES.items():
            b.arena.update(weather=kind, weather_turns=2)
            self.assertEqual(board.field(b)["all"][0]["name"], name)
        b.arena = {}
        for kind, name in labels.TERRAIN_WORDS.items():
            b.arena.update(terrain=kind, terrain_turns=2)
            self.assertEqual(board.field(b)["all"][0]["name"], name)
        b.arena = {"trick_room": 3}
        self.assertEqual(board.field(b)["all"], [{"name": labels.TRICK_ROOM_NAME, "left": 3}])
        for kind, name in labels.SIDE_WORDS.items():
            b.sides[1].conditions = {kind: 1}
            self.assertEqual(board.field(b)["sides"][1], [{"name": name, "left": 1}])
        for kind, name in labels.EFFECT_NAMES.items():
            mon = b.sides[0].team[0]
            mon.item = "choicescarf"
            mon.volatiles = {kind: {"move": "protect", "turns": 2, "hp": 9} if kind in ("encore", "disable", "substitute")
                             else "protect" if kind == "choicelock" else 2}
            self.assertTrue(board.board(b)[0][0]["effects"][0].startswith(name), kind)

    def test_the_explorer_defines_no_labels_of_its_own(self):
        here = Path(api.__file__).parent
        source = "".join(p.read_text() for p in [*here.glob("*.py"), *here.glob("static/*.js")])
        for name in [*labels.WEATHER_NAMES.values(), *labels.TERRAIN_WORDS.values(), *labels.SIDE_WORDS.values(),
                     "Taunted", "Confused"]:
            self.assertNotRegex(source, f'["\']{name}["\']')


class SeededCases(unittest.TestCase):
    def test_every_case_opens(self):
        self.assertIn("explorer-tour", cases.names())
        for name in cases.names():
            if play.is_play_case(name):
                continue                                    # opened by champions play
            with self.subTest(name):
                case, opening = cases.load_case(name, record_start)
                Explorer(opening)
                self.assertTrue(case["title"] and case["look_for"])
                self.assertIn(f"  1. {case['look_for'][0]}", cases.describe(case))

    def test_an_unknown_name_lists_the_cases(self):
        with self.assertRaises(cases.CaseError) as c:
            cases.load_case("nope")
        self.assertEqual(str(c.exception), f"no case 'nope'; cases: {', '.join(cases.names())}")

    def test_a_bad_case_names_the_file_and_the_problem(self):
        good = {"title": "t", "look_for": ["x"], "teams": [[spec("garchomp", "sandveil", ["protect"])]] * 2}
        mon = spec("garchomp", "sandveil", ["protect"])
        bad = {"no teams": ({"title": "t", "look_for": []}, "teams"),
               "species": ({**good, "teams": [[{**mon, "species": "agumon"}], [mon]]}, "agumon"),
               "move": ({**good, "teams": [[{**mon, "moves": ["splashattack"]}], [mon]]}, "splashattack"),
               "ability": ({**good, "teams": [[{**mon, "ability": "nope"}], [mon]]}, "nope"),
               "item": ({**good, "teams": [[{**mon, "item": "nopeberry"}], [mon]]}, "nopeberry"),
               "turns": ({**good, "turns": [[]]}, "turns"),
               "not json": ("{", "JSON")}
        with tempfile.TemporaryDirectory() as tmp:
            for label, (content, word) in bad.items():
                path = Path(tmp) / "bad.json"
                path.write_text(content if isinstance(content, str) else json.dumps(content))
                with self.subTest(label), self.assertRaises(cases.CaseError) as c:
                    cases.load_case(str(path))
                self.assertIn(str(path), str(c.exception))
                self.assertIn(word, str(c.exception))


if __name__ == "__main__":
    unittest.main()
